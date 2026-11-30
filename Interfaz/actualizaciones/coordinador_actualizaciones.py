# Integra la experiencia de actualizaciones sin ejecutar instaladores dentro del ciclo Qt.
import logging
from dataclasses import dataclass
from pathlib import Path
import weakref

from PySide6.QtCore import QIODevice, QObject, QSaveFile, QTimer, Slot
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox
from shiboken6 import isValid

from Interfaz.actualizaciones.control_actualizaciones import ControlActualizaciones, EstadoActualizaciones
from Interfaz.actualizaciones.textos_actualizaciones import traducciones_actualizaciones
from Interfaz.actualizaciones.trabajadores_actualizaciones import ErrorOperacion
from Interfaz.actualizaciones.ventana_actualizacion import DecisionActualizacion, VentanaActualizacion
from Interfaz.actualizaciones.ventana_descarga import VentanaDescarga
from Interfaz.actualizaciones.ventana_instalacion import DecisionInstalacion, VentanaInstalacion
from Motor.actualizaciones.ejecutor_instalador import EjecutorInstalador, ErrorInstalacion
from Motor.actualizaciones.modelos import ResultadoBusqueda
from Motor.actualizaciones.registro_instalador import RegistroInstalador
from Motor.configuracion.preferencias_aplicacion import PreferenciasAplicacion


@dataclass(frozen=True)
class SolicitudInstalacion:
    resultado: ResultadoBusqueda
    ruta: Path


class CoordinadorActualizaciones(QObject):
    def __init__(self, ventana, *, control=None, ejecutor=None):
        super().__init__(ventana)
        self._ventana = weakref.ref(ventana)
        self.control = control if control is not None else ControlActualizaciones(self, registro=RegistroInstalador())
        if self.control.parent() is None:
            self.control.setParent(self)
        self._ejecutor = ejecutor if ejecutor is not None else EjecutorInstalador()
        self._logger = logging.getLogger('TecNetFinder')
        self._dialogo = None
        self._pendiente = None
        self._recuperacion_pendiente = False
        self._solicitud = None
        self._cerrando = False
        self._cierre_confirmado = False
        self._inicio = QTimer(self)
        self._inicio.setSingleShot(True)
        self._inicio.timeout.connect(self._buscar_inicio)
        self._aviso = QTimer(self)
        self._aviso.setInterval(150)
        self._aviso.timeout.connect(self._presentar_pendiente)
        self.control.actualizacion_disponible.connect(self._recibir_publicacion)
        self.control.progreso_descarga.connect(self._progreso)
        self.control.descarga_verificada.connect(self._verificada)
        self.control.instalador_recuperado.connect(self._recuperada)
        self.control.descarga_cancelada.connect(self._cancelada)
        self.control.error.connect(self._error)

    def _t(self, clave):
        return traducciones_actualizaciones(PreferenciasAplicacion().idioma_interfaz()).traducir('actualizaciones.' + clave)

    def programar_inicio(self):
        if not self._cerrando:
            self._inicio.start(500)

    @Slot()
    def _buscar_inicio(self):
        self.buscar()

    def aviso_pendiente(self):
        return self._pendiente is not None

    def puede_operar_mantenimiento(self):
        return (not self._cerrando and self._dialogo is None and self._pendiente is None
                and self.control._puede_iniciar())

    def buscar(self, *, manual=False):
        # La fase 5 reutilizará esta entrada; no inicia otra operación si hay un diálogo pendiente.
        if self._cerrando or self._dialogo is not None or self._pendiente is not None:
            return False
        aceptada = self.control.buscar(manual=manual)
        if aceptada:
            self._inicio.stop()
        return aceptada

    def recuperar_instalador(self):
        if self._cerrando or self._dialogo is not None or self._pendiente is not None:
            return False
        aceptada = self.control.recuperar_instalador()
        if aceptada:
            self._inicio.stop()
        return aceptada

    @Slot(object)
    def _recuperada(self, ruta):
        if not self._cerrando and self.control.resultado_disponible is not None:
            self._recuperacion_pendiente = True
            self._recibir_publicacion(self.control.resultado_disponible)

    @Slot(object)
    def _recibir_publicacion(self, resultado):
        if not self._cerrando:
            self._pendiente = resultado
            self._aviso.start()  # No abrir un diálogo dentro de las señales de fin del trabajador.

    @Slot()
    def _presentar_pendiente(self):
        ventana = self._ventana()
        if self._cerrando or self._pendiente is None or ventana is None or not isValid(ventana):
            self._aviso.stop()
            return
        if (not ventana.isVisible() or ventana.isMinimized() or ventana.transicion_ventana_activa
                or QApplication.activeModalWidget() is not None or self._dialogo is not None):
            return
        resultado, self._pendiente = self._pendiente, None
        self._aviso.stop()
        recuperada, self._recuperacion_pendiente = self._recuperacion_pendiente, False
        if recuperada:
            if self.control.estado is EstadoActualizaciones.VERIFICADO and self.control.ruta_verificada is not None:
                self._abrir(VentanaInstalacion(resultado, ventana))
        else:
            self._abrir(VentanaActualizacion(resultado, ventana))

    def _abrir(self, dialogo):
        self._dialogo = dialogo
        ventana = self._ventana()
        configuracion = getattr(ventana, "control_configuracion", None)
        if configuracion is not None:
            configuracion.gestor_tipografia.preparar_ventana(dialogo)
        if isinstance(dialogo, VentanaInstalacion):
            dialogo.preparar_geometria()
        dialogo.finished.connect(self._dialogo_finalizado)
        dialogo.open()  # Modalidad de ventana sin bucle exec anidado.

    @Slot(int)
    def _dialogo_finalizado(self, decision):
        dialogo, self._dialogo = self._dialogo, None
        if dialogo is None:
            return
        dialogo.deleteLater()
        if self._cerrando:
            return
        ventana = self._ventana()
        if ventana is None or not isValid(ventana):
            return
        resultado = self.control.resultado_disponible
        if isinstance(dialogo, VentanaActualizacion):
            if decision == DecisionActualizacion.OMITIR:
                if not self.control.omitir_version():
                    QMessageBox.warning(ventana, self._t('titulo'), self._t('error_omision'))
            elif decision == DecisionActualizacion.DESCARGAR and resultado is not None:
                descarga = VentanaDescarga(resultado, ventana)
                descarga.cancelacion_solicitada.connect(self.control.cancelar_descarga)
                descarga.reintento_solicitado.connect(self._reintentar)
                self._abrir(descarga)
                self._iniciar_descarga()
        elif isinstance(dialogo, VentanaDescarga):
            if (decision == QDialog.DialogCode.Accepted and resultado is not None
                    and self.control.estado is EstadoActualizaciones.VERIFICADO
                    and self.control.ruta_verificada is not None):
                self._abrir(VentanaInstalacion(resultado, ventana))
        elif isinstance(dialogo, VentanaInstalacion):
            if (decision == DecisionInstalacion.INSTALAR and resultado is not None
                    and self.control.estado is EstadoActualizaciones.VERIFICADO
                    and self.control.ruta_verificada is not None):
                self._solicitar_instalacion(resultado, self.control.ruta_verificada)

    def _iniciar_descarga(self):
        if not self.control.descargar():
            self._error(ErrorOperacion('descarga', 'error_inesperado'))

    @Slot()
    def _reintentar(self):
        if isinstance(self._dialogo, VentanaDescarga) and not self._cerrando:
            self._dialogo.reiniciar()
            self._iniciar_descarga()

    @Slot(object, object)
    def _progreso(self, recibidos, total):
        if isinstance(self._dialogo, VentanaDescarga) and not self._cerrando:
            self._dialogo.actualizar_progreso(recibidos, total)

    @Slot(object)
    def _verificada(self, ruta):
        if isinstance(self._dialogo, VentanaDescarga) and not self._cerrando:
            self._dialogo.marcar_verificada(ruta)

    @Slot()
    def _cancelada(self):
        if isinstance(self._dialogo, VentanaDescarga) and not self._cerrando:
            self._dialogo.marcar_cancelada()

    @Slot(object)
    def _error(self, error):
        self._logger.warning('Actualizaciones: %s / %s', error.operacion, error.codigo)
        if isinstance(self._dialogo, VentanaDescarga) and not self._cerrando:
            self._dialogo.mostrar_error(error)

    def _guardar_o_descartar_codigo(self, ventana):
        # El editor actual no administra archivos de proyecto ni una ruta de guardado.
        codigo = ventana.editor_codigo.toPlainText()
        if not codigo:
            return True
        aviso = QMessageBox(ventana)
        aviso.setWindowTitle(self._t('titulo'))
        aviso.setIcon(QMessageBox.Icon.Question)
        aviso.setText(self._t('guardar_aviso'))
        guardar = aviso.addButton(self._t('guardar_codigo'), QMessageBox.ButtonRole.AcceptRole)
        descartar = aviso.addButton(self._t('descartar_codigo'), QMessageBox.ButtonRole.DestructiveRole)
        cancelar = aviso.addButton(self._t('instalacion_despues'), QMessageBox.ButtonRole.RejectRole)
        aviso.setDefaultButton(cancelar)
        aviso.setEscapeButton(cancelar)
        aviso.exec()
        elegido = aviso.clickedButton()
        # Consultar la decisión antes de destruir los botones del QMessageBox.
        guardar_elegido = elegido is guardar
        descartar_elegido = elegido is descartar
        aviso.deleteLater()
        if descartar_elegido:
            return True
        if not guardar_elegido:
            return False
        ruta, _ = QFileDialog.getSaveFileName(ventana, self._t('guardar_codigo'), 'TecNetFinder-codigo.txt', 'TXT (*.txt);;*')
        if not ruta:
            return False
        archivo = QSaveFile(ruta)
        datos = codigo.encode('utf-8')
        if (not archivo.open(QIODevice.OpenModeFlag.WriteOnly)
                or archivo.write(datos) != len(datos) or not archivo.commit()):
            archivo.cancelWriting()
            QMessageBox.warning(ventana, self._t('titulo'), self._t('guardar_error'))
            return False
        return True

    def _solicitar_instalacion(self, resultado, ruta):
        ventana = self._ventana()
        if ventana is None or not isValid(ventana) or self._cerrando or ventana.transicion_ventana_activa:
            return
        if not self._guardar_o_descartar_codigo(ventana) or self._cerrando:
            return
        if ventana.transicion_ventana_activa:
            return
        self._solicitud = SolicitudInstalacion(resultado, Path(ruta))
        ventana.close()  # La animación rechaza la primera solicitud; no interpretar False como cancelación.
        if not self._cerrando:
            self._solicitud = None  # No se inició el cierre normal.

    def preparar_cierre(self):
        # Invocado solo cuando la ventana acepta iniciar la transición de cierre.
        if self._cerrando:
            return
        self._cerrando = True
        self._inicio.stop()
        self._aviso.stop()
        self._pendiente = None
        self._recuperacion_pendiente = False
        self.control.finalizar(0)  # Solicita cancelación; la espera final ocurre fuera del bucle GUI.
        if self._dialogo is not None:
            self._dialogo.done(0)  # El controlador ya está cerrando, no esperar señales que se han suprimido.

    def confirmar_cierre(self):
        # Solo el closeEvent definitivo puede autorizar la entrega de la solicitud.
        self._cierre_confirmado = True

    def finalizar(self):
        self.preparar_cierre()
        self.control.finalizar()

    def ejecutar_tras_cierre(self, codigo_salida):
        """Llamar únicamente tras el cierre normal y la limpieza de todos los recursos."""
        solicitud, self._solicitud = self._solicitud, None
        if (codigo_salida != 0 or not self._cerrando or not self._cierre_confirmado
                or self.control.estado is not EstadoActualizaciones.CERRADO or solicitud is None):
            return codigo_salida
        try:
            self._ejecutor.ejecutar(solicitud.resultado, solicitud.ruta, autorizado=True)
        except ErrorInstalacion as error:
            self._logger.error('Instalación no iniciada: %s', error.estado.value)
            QMessageBox.critical(None, self._t('titulo'), self._t('instalacion_error_' + error.estado.value))
            return 1
        except Exception:
            self._logger.exception('Error inesperado al iniciar el instalador')
            QMessageBox.critical(None, self._t('titulo'), self._t('instalacion_error_error_ejecucion'))
            return 1
        return codigo_salida

# ============================================================
# Proyecto: TecNet Finder
# Presenta el progreso y solicita acciones; no descarga ni ejecuta.
# El controlador conserva la propiedad del trabajador y del archivo.
# ============================================================
from enum import Enum

from PySide6.QtCore import Qt, QTimer, Signal, Slot
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton

from Interfaz.actualizaciones.textos_actualizaciones import traducciones_actualizaciones
from Interfaz.ventanas.marco_dialogo import preparar_dialogo_con_barra
from Motor.actualizaciones.descargador_instalador import EstadoDescarga
from Motor.actualizaciones.modelos import ResultadoBusqueda
from Motor.configuracion.catalogo_temas import obtener_tema
from Motor.configuracion.preferencias_aplicacion import PreferenciasAplicacion
from Motor.configuracion.preferencias_tema import PreferenciasTema


class EstadoVentanaDescarga(str, Enum):
    PREPARANDO = 'preparando'
    DESCARGANDO = 'descargando'
    VERIFICANDO = 'verificando'
    CANCELANDO = 'cancelando'
    CANCELADA = 'cancelada'
    ERROR = 'error'
    VERIFICADA = 'verificada'


_ACTIVOS = frozenset((EstadoVentanaDescarga.PREPARANDO, EstadoVentanaDescarga.DESCARGANDO,
                      EstadoVentanaDescarga.VERIFICANDO, EstadoVentanaDescarga.CANCELANDO))
_ERRORES = frozenset(e.value for e in EstadoDescarga if e is not EstadoDescarga.CANCELADA) | {'error_hilo', 'error_inesperado'}


class VentanaDescarga(QDialog):
    cancelacion_solicitada = Signal()
    reintento_solicitado = Signal()

    def __init__(self, resultado: ResultadoBusqueda, padre=None):
        if not resultado.instalador_verificable or resultado.release is None:
            raise ValueError('Se requiere un instalador verificable.')
        instalador = resultado.release.instalador
        if instalador is None or type(instalador.tamano) is not int or instalador.tamano <= 0:
            raise ValueError('Se requiere un tamaño positivo.')
        super().__init__(padre)
        self.resultado_busqueda = resultado
        self.total = instalador.tamano
        self.recibidos = 0
        self.estado = EstadoVentanaDescarga.PREPARANDO
        self.traducciones = traducciones_actualizaciones(PreferenciasAplicacion().idioma_interfaz())
        self.colores = obtener_tema(PreferenciasTema().tema())
        self.setObjectName('VentanaDescarga')
        self.setWindowTitle(self._t('titulo'))
        self.setMinimumWidth(500)
        self.resize(640, 330)
        diseno = preparar_dialogo_con_barra(self, self.windowTitle(), margenes=(20, 18, 20, 18))
        if padre is not None:
            self.setWindowModality(Qt.WindowModality.WindowModal)
        self.barra_titulo.boton_cerrar.setToolTip(self._t('cerrar'))
        self.barra_titulo.boton_cerrar.setAccessibleName(self._t('cerrar'))
        self.barra_titulo.boton_cerrar.setStyleSheet('''
            QPushButton#BotonCerrar { background: transparent; border: none; border-top-right-radius: 12px; }
            QPushButton#BotonCerrar:hover { background: #c42b1c; }
            QPushButton#BotonCerrar:pressed { background: #a52016; }
        ''')
        self.etiqueta_estado = self._etiqueta('', 'DescargaTitulo')
        diseno.addWidget(self.etiqueta_estado)
        self.etiqueta_archivo = self._etiqueta(instalador.nombre, 'DescargaSecundario')
        diseno.addWidget(self.etiqueta_archivo)
        fila = QHBoxLayout()
        self.etiqueta_porcentaje = self._etiqueta('0%', 'DescargaPorcentaje')
        self.etiqueta_transferencia = self._etiqueta('', 'DescargaSecundario')
        fila.addWidget(self.etiqueta_porcentaje)
        fila.addStretch()
        fila.addWidget(self.etiqueta_transferencia)
        diseno.addLayout(fila)
        self.barra_progreso = QProgressBar(self)
        self.barra_progreso.setObjectName('DescargaProgreso')
        self.barra_progreso.setRange(0, 100)
        self.barra_progreso.setTextVisible(False)
        self.barra_progreso.setAccessibleName(self._t('descarga_progreso'))
        diseno.addWidget(self.barra_progreso)
        self.etiqueta_detalle = self._etiqueta('', 'DescargaSecundario')
        diseno.addWidget(self.etiqueta_detalle)
        diseno.addStretch()
        acciones = QHBoxLayout()
        acciones.addStretch()
        self.boton_cancelar = self._boton('descarga_cancelar', self._cancelar_o_cerrar)
        self.boton_reintentar = self._boton('descarga_reintentar', self._solicitar_reintento)
        self.boton_continuar = self._boton('descarga_continuar', self.accept, 'DescargaAccionPrincipal')
        for boton in (self.boton_cancelar, self.boton_reintentar, self.boton_continuar):
            acciones.addWidget(boton)
        diseno.addLayout(acciones)
        self._aplicar_estilos()
        self._presentar()
        self.boton_cancelar.setFocus()

    def _t(self, clave, **variables):
        return self.traducciones.traducir('actualizaciones.' + clave, **variables)

    def _etiqueta(self, texto, nombre):
        etiqueta = QLabel()
        etiqueta.setTextFormat(Qt.TextFormat.PlainText)
        etiqueta.setText(texto)
        etiqueta.setWordWrap(True)
        etiqueta.setObjectName(nombre)
        return etiqueta

    def _boton(self, clave, accion, nombre=''):
        boton = QPushButton(self._t(clave))
        boton.setAutoDefault(False)
        boton.setDefault(False)
        boton.setCursor(Qt.CursorShape.PointingHandCursor)
        if nombre:
            boton.setObjectName(nombre)
        boton.clicked.connect(accion)
        return boton

    def _mib(self, cantidad):
        valor = f'{cantidad / 1048576:.2f}'
        return valor.replace('.', ',') if self.traducciones.idioma in ('es', 'pt', 'fr', 'de') else valor

    def _presentar(self, detalle=None):
        estado = self.estado
        porcentaje = self.recibidos * 100 // self.total
        self.barra_progreso.setValue(porcentaje)
        self.etiqueta_porcentaje.setText(f'{porcentaje}%')
        self.etiqueta_transferencia.setText(self._t('descarga_transferencia', recibidos=self._mib(self.recibidos), total=self._mib(self.total)))
        self.etiqueta_estado.setText(self._t('descarga_' + estado.value))
        self.etiqueta_detalle.setText(self._t(detalle or ('descarga_detalle_' + estado.value)))
        self.boton_cancelar.setText(self._t('descarga_cancelar' if estado in _ACTIVOS else 'cerrar'))
        self.boton_cancelar.setEnabled(estado is not EstadoVentanaDescarga.CANCELANDO)
        self.boton_reintentar.setVisible(estado in (EstadoVentanaDescarga.ERROR, EstadoVentanaDescarga.CANCELADA))
        self.boton_continuar.setVisible(estado is EstadoVentanaDescarga.VERIFICADA)
        self.boton_continuar.setEnabled(estado is EstadoVentanaDescarga.VERIFICADA)

    @Slot(object, object)
    def actualizar_progreso(self, recibidos, total):
        # Un 100% de transferencia todavía no demuestra integridad SHA-256.
        if self.estado not in (EstadoVentanaDescarga.PREPARANDO, EstadoVentanaDescarga.DESCARGANDO, EstadoVentanaDescarga.VERIFICANDO):
            return
        if type(recibidos) is not int or type(total) is not int or total != self.total or not self.recibidos <= recibidos <= total:
            return  # Ignora muestras inconsistentes o anteriores.
        self.recibidos = recibidos
        self.estado = EstadoVentanaDescarga.VERIFICANDO if recibidos == total else EstadoVentanaDescarga.DESCARGANDO
        self._presentar()

    @Slot()
    def solicitar_cancelacion(self):
        if self.estado in _ACTIVOS and self.estado is not EstadoVentanaDescarga.CANCELANDO:
            self.estado = EstadoVentanaDescarga.CANCELANDO
            self._presentar()
            self.cancelacion_solicitada.emit()

    @Slot()
    def marcar_cancelada(self):
        if self.estado in _ACTIVOS:
            self.estado = EstadoVentanaDescarga.CANCELADA
            self._presentar()

    @Slot(object)
    def mostrar_error(self, error):
        if self.estado not in _ACTIVOS:
            return
        # Traduce únicamente códigos conocidos, nunca trazas o rutas de red.
        codigo = getattr(error, 'codigo', '')
        codigo = codigo if isinstance(codigo, str) and codigo in _ERRORES else 'error_inesperado'
        self.estado = EstadoVentanaDescarga.ERROR
        self._presentar('descarga_error_' + codigo)

    @Slot(object)
    def marcar_verificada(self, _ruta):
        # Solo la señal de éxito del controlador permite continuar.
        if self.estado not in (EstadoVentanaDescarga.PREPARANDO, EstadoVentanaDescarga.DESCARGANDO, EstadoVentanaDescarga.VERIFICANDO):
            return
        self.recibidos = self.total
        self.estado = EstadoVentanaDescarga.VERIFICADA
        self._presentar()

    @Slot()
    def reiniciar(self):
        # El coordinador invoca este método cuando acepta un nuevo intento.
        if self.estado in (EstadoVentanaDescarga.CANCELADA, EstadoVentanaDescarga.ERROR):
            self.recibidos = 0
            self.estado = EstadoVentanaDescarga.PREPARANDO
            self._presentar()

    @Slot()
    def _solicitar_reintento(self):
        if self.estado in (EstadoVentanaDescarga.CANCELADA, EstadoVentanaDescarga.ERROR):
            self.reintento_solicitado.emit()

    @Slot()
    def _cancelar_o_cerrar(self):
        self.reject()

    def reject(self):
        if self.estado in _ACTIVOS:
            self.solicitar_cancelacion()  # Escape solicita cancelar, no destruye la ventana.
        else:
            super().reject()

    def accept(self):
        if self.estado is EstadoVentanaDescarga.VERIFICADA:
            super().accept()

    def closeEvent(self, evento):
        if self.estado in _ACTIVOS:
            evento.ignore()
            self.solicitar_cancelacion()
        else:
            super().closeEvent(evento)

    def _aplicar_estilos(self):
        c = self.colores
        self.setStyleSheet(self.styleSheet() + f'''
            QWidget#CuerpoDialogoTecNet QLabel {{ color: {c['texto']}; background: transparent; border: none; }}
            QLabel#DescargaTitulo {{ font-size: 21px; font-weight: 700; }}
            QWidget#CuerpoDialogoTecNet QLabel#DescargaSecundario {{ color: {c['texto_secundario']}; }}
            QWidget#CuerpoDialogoTecNet QLabel#DescargaPorcentaje {{ font-size: 25px; font-weight: 700; color: {c['acento']}; }}
            QProgressBar#DescargaProgreso {{ background: {c['panel']}; border: 1px solid {c['borde_fuerte']}; border-radius: 7px; min-height: 14px; max-height: 14px; }}
            QProgressBar#DescargaProgreso::chunk {{ background: {c['acento']}; border-radius: 6px; }}
            QWidget#CuerpoDialogoTecNet QPushButton {{ color: {c['texto']}; background: {c['superficie']}; border: 1px solid {c['borde_fuerte']}; border-radius: 8px; padding: 9px 12px; }}
            QWidget#CuerpoDialogoTecNet QPushButton:hover {{ background: {c['superficie_hover']}; }}
            QWidget#CuerpoDialogoTecNet QPushButton:pressed {{ background: {c['superficie_presionada']}; }}
            QWidget#CuerpoDialogoTecNet QPushButton#DescargaAccionPrincipal {{ background: {c['acento']}; color: {c['texto_inverso']}; font-weight: 600; }}
            QWidget#CuerpoDialogoTecNet QPushButton#DescargaAccionPrincipal:hover {{ background: {c['acento_hover']}; }}
            QWidget#CuerpoDialogoTecNet QPushButton:disabled {{ background: {c['fondo_deshabilitado']}; color: {c['texto_deshabilitado']}; }}
        ''')


def _demostracion():
    # Temporizador de la propia ventana; ninguna conexión ni archivo real.
    import sys
    from PySide6.QtWidgets import QApplication
    from Motor.actualizaciones.modelos import EstadoBusqueda, InstaladorPublicado, ReleaseEstable, VersionEstable
    app = QApplication(sys.argv)
    version = VersionEstable.desde_texto('1.3.1')
    instalador = InstaladorPublicado('TecNet.Finder.1.3.1.Setup.exe', '', 56015714, 'a' * 64)
    release = ReleaseEstable(version, 'v1.3.1', 'Demostración', '', '', instalador)
    ventana = VentanaDescarga(ResultadoBusqueda(EstadoBusqueda.ACTUALIZACION_DISPONIBLE, VersionEstable.desde_texto('1.3.0'), release))
    ventana.setWindowTitle('Demostración — sin descarga real')
    ventana.etiqueta_archivo.setText(instalador.nombre + '\nDemostración: no se descargará ningún archivo.')
    temporizador = QTimer(ventana)
    temporizador.setInterval(160)

    def avanzar():
        if ventana.estado is EstadoVentanaDescarga.VERIFICANDO:
            temporizador.stop()
            ventana.marcar_verificada(None)  # Éxito exclusivamente simulado.
        else:
            ventana.actualizar_progreso(min(ventana.total, ventana.recibidos + 1500000), ventana.total)

    def cancelar():
        temporizador.stop()
        ventana.marcar_cancelada()

    def reintentar():
        ventana.reiniciar()
        temporizador.start()

    temporizador.timeout.connect(avanzar)
    ventana.cancelacion_solicitada.connect(cancelar)
    ventana.reintento_solicitado.connect(reintentar)
    temporizador.start()
    try:
        ventana.exec()
    finally:
        temporizador.stop()
        temporizador.timeout.disconnect(avanzar)
        ventana.cancelacion_solicitada.disconnect(cancelar)
        ventana.reintento_solicitado.disconnect(reintentar)
    print('Demostración finalizada. No se descargó ni ejecutó ningún archivo.')
    return 0


if __name__ == '__main__':
    raise SystemExit(_demostracion())

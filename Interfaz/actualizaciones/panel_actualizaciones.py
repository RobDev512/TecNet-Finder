# Categoría de Configuración: usa el único coordinador de la aplicación.
from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout
from shiboken6 import isValid
import weakref

from Interfaz.configuracion.boton_casilla_configuracion import BotonCasillaConfiguracion
from Interfaz.actualizaciones.control_actualizaciones import EstadoActualizaciones as Estado
from Interfaz.actualizaciones.textos_actualizaciones import traducciones_actualizaciones
from Motor.configuracion.version_aplicacion import VERSION_VISIBLE


class PanelActualizaciones(QFrame):
    def __init__(self, coordinador, idioma, padre=None):
        super().__init__(padre)
        self.setObjectName('PanelConfiguracionActualizaciones')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self._coordinador = lambda: None
        self._textos_estaticos = []
        self._traducciones = traducciones_actualizaciones(idioma)
        self._solicitud = None
        self._mensaje = ''
        # Temporizadores propios: agrupan avisos y se destruyen junto con la pestaña.
        self._temporizador_refresco = QTimer(self)
        self._temporizador_refresco.setSingleShot(True)
        self._temporizador_refresco.timeout.connect(self.refrescar)
        self._temporizador_cierre = QTimer(self)
        self._temporizador_cierre.setSingleShot(True)
        self._temporizador_cierre.timeout.connect(self._cerrar_para_aviso)
        # La navegación de Configuración ya proporciona un área de desplazamiento.
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(16, 16, 16, 16)
        exterior.setSpacing(12)
        diseno = exterior
        consulta = self._tarjeta(diseno, 'titulo')
        self.version = self._etiqueta(consulta)
        self.ultima = self._etiqueta(consulta)
        self.estado = self._etiqueta(consulta)
        self.boton_buscar = self._boton(consulta, 'mant_buscar', self._buscar)
        ajustes = self._tarjeta(diseno, 'mant_preferencias')
        fila_inicio = QHBoxLayout()
        fila_inicio.setSpacing(9)
        self.opcion_inicio = BotonCasillaConfiguracion(self._t('mant_inicio'), self)
        self.etiqueta_inicio = QLabel(self._t('mant_inicio'))
        self.etiqueta_inicio.setWordWrap(True)
        self.etiqueta_inicio.setObjectName('TextoConfiguracion')
        self._textos_estaticos.append((self.etiqueta_inicio, 'mant_inicio'))
        fila_inicio.addWidget(self.opcion_inicio)
        fila_inicio.addWidget(self.etiqueta_inicio, 1)
        ajustes.addLayout(fila_inicio)
        self.opcion_inicio.toggled.connect(self._cambiar_inicio)
        self.omitida = self._etiqueta(ajustes)
        self.boton_omision = self._boton(ajustes, 'mant_quitar', self._quitar)
        instalacion = self._tarjeta(diseno, 'mant_pendiente')
        self.pendiente = self._etiqueta(instalacion)
        explicacion = self._etiqueta(instalacion, self._t('mant_explicacion'))
        explicacion.setObjectName('DescripcionConfiguracion')
        self._textos_estaticos.append((explicacion, 'mant_explicacion'))
        self.boton_recuperar = self._boton(instalacion, 'mant_recuperar', self._recuperar)
        self.boton_olvidar = self._boton(instalacion, 'mant_olvidar', self._olvidar)
        nota = self._etiqueta(ajustes, self._t('config_guardado_inmediato'))
        nota.setObjectName('DescripcionConfiguracion')
        self._textos_estaticos.append((nota, 'config_guardado_inmediato'))
        self.mensaje = self._etiqueta(exterior)
        self.mensaje.setObjectName('DescripcionConfiguracion')
        diseno.addStretch()
        self.vincular_coordinador(coordinador)

    def vincular_coordinador(self, coordinador):
        # Configuración puede construirse antes de que exista el coordinador.
        if coordinador is not None and self._obtener() is None:
            self._coordinador = weakref.ref(coordinador)
            control = coordinador.control
            control.estado_cambiado.connect(self._programar)
            control.mantenimiento_cambiado.connect(self._programar)
            control.busqueda_finalizada.connect(self._fin_busqueda)
            control.actualizacion_disponible.connect(self._publicacion)
            control.instalador_recuperado.connect(self._recuperado)
            control.error.connect(self._error)
        self.refrescar()

    def aplicar_idioma(self, idioma):
        if not self._traducciones.establecer_idioma(idioma):
            return False
        for widget, clave in self._textos_estaticos:
            widget.setText(self._t(clave))
        self.opcion_inicio.setAccessibleName(self._t('mant_inicio'))
        self.refrescar()
        return True

    def _t(self, clave):
        return self._traducciones.traducir('actualizaciones.' + clave)

    def _tarjeta(self, diseno, clave):
        marco = QFrame()
        marco.setObjectName('TarjetaConfiguracion')
        marco.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        caja = QVBoxLayout(marco)
        caja.setContentsMargins(22, 16, 22, 16)
        caja.setSpacing(8)
        titulo = self._etiqueta(caja, self._t(clave))
        titulo.setObjectName('SubtituloConfiguracion')
        self._textos_estaticos.append((titulo, clave))
        diseno.addWidget(marco)
        return caja

    def _etiqueta(self, diseno, texto=''):
        etiqueta = QLabel(texto)
        etiqueta.setTextFormat(Qt.TextFormat.PlainText)
        etiqueta.setWordWrap(True)
        etiqueta.setObjectName('TextoConfiguracion')
        diseno.addWidget(etiqueta)
        return etiqueta

    def _boton(self, diseno, clave, accion):
        boton = QPushButton(self._t(clave))
        boton.setObjectName("BotonAccionActualizaciones")  # Permite aplicar el tema sin afectar otras categorías.
        boton.setCursor(Qt.CursorShape.PointingHandCursor)
        boton.clicked.connect(accion)
        self._textos_estaticos.append((boton, clave))
        fila = QHBoxLayout()
        fila.addWidget(boton)
        fila.addStretch()
        diseno.addLayout(fila)
        return boton

    def _obtener(self):
        c = self._coordinador()
        return c if c is not None and isValid(c) else None

    @Slot()
    @Slot(object)
    def _programar(self, *_):
        # La señal puede emitirse antes de terminar las notificaciones del trabajador.
        self._temporizador_refresco.start(0)

    @Slot()
    def refrescar(self):
        c = self._obtener()
        disponible = c is not None and c.puede_operar_mantenimiento()
        p = c.control.preferencias.leer() if c is not None else None
        registro = c.control.instalador_pendiente() if c is not None else None
        ultima = p.ultima_busqueda if p else None
        ninguna = self._t('mant_ninguno')
        self.version.setText(self._t('instalada') + ': ' + VERSION_VISIBLE)
        self.ultima.setText(self._t('mant_ultima') + ': ' + (ultima.fecha_utc.astimezone().strftime('%Y-%m-%d %H:%M:%S %z') if ultima else ninguna))
        resultado = self._t('mant_resultado_' + ultima.estado.value) if ultima else ninguna
        if ultima and ultima.version_publicada:
            resultado += ' · v' + str(ultima.version_publicada)
        self.estado.setText(self._t('mant_resultado') + ': ' + resultado)
        # Bloquear temporalmente señales evita escribir preferencias al refrescar.
        anterior = self.opcion_inicio.blockSignals(True)
        activada = p.buscar_al_iniciar if p else False
        try:
            self.opcion_inicio.setChecked(activada)
        finally:
            self.opcion_inicio.blockSignals(anterior)
        # El bloqueo también inhibe la señal que dibuja la marca del botón.
        if self.opcion_inicio.text() != ("✓" if activada else ""):
            self.opcion_inicio._actualizar_apariencia(activada)
        self.omitida.setText(self._t('mant_omitida') + ': ' + ('v' + str(p.version_omitida) if p and p.version_omitida else ninguna))
        self.pendiente.setText('v' + str(registro.version) + ' · ' + registro.nombre if registro else ninguna)
        self.opcion_inicio.setEnabled(disponible)
        self.boton_buscar.setEnabled(disponible)
        self.boton_omision.setEnabled(disponible and bool(p and p.version_omitida))
        self.boton_recuperar.setEnabled(disponible and registro is not None)
        self.boton_olvidar.setEnabled(disponible and registro is not None)
        mensaje = self._t(self._mensaje) if self._mensaje else ''
        if c is None:
            mensaje = self._t('mant_no_control')
        elif c.control.estado is Estado.BUSCANDO:
            mensaje = self._t('mant_buscando')
        elif c.control.estado is Estado.RECUPERANDO:
            mensaje = self._t('mant_recuperando')
        elif c.aviso_pendiente():
            mensaje = self._t('mant_cerrar_aviso')
        self.mensaje.setText(mensaje)

    @Slot()
    def _buscar(self):
        c = self._obtener()
        self._mensaje = ''
        self._solicitud = 'busqueda'
        if c is None or not c.buscar(manual=True):
            self._rechazada()
        self.refrescar()

    @Slot()
    def _recuperar(self):
        c = self._obtener()
        self._mensaje = ''
        self._solicitud = 'recuperacion'
        if c is None or not c.recuperar_instalador():
            self._rechazada()
        self.refrescar()

    def _rechazada(self):
        self._solicitud = None
        self._mensaje = 'mant_no_operacion'

    @Slot(bool)
    def _cambiar_inicio(self, activada):
        self._cambiar('establecer_busqueda_automatica', activada)

    @Slot()
    def _quitar(self):
        self._cambiar('quitar_omision')

    @Slot()
    def _olvidar(self):
        self._cambiar('olvidar_instalador')

    def _cambiar(self, metodo, *args):
        c = self._obtener()
        self._mensaje = ''
        if c is None or not c.puede_operar_mantenimiento() or not getattr(c.control, metodo)(*args):
            self._rechazada()
        else:
            self._mensaje = 'mant_guardado'
        self.refrescar()

    @Slot(object)
    def _fin_busqueda(self, resultado):
        if self._solicitud == 'busqueda' and not resultado.actualizacion_disponible:
            self._solicitud = None
            self._mensaje = 'mant_resultado_' + resultado.estado.value
        self._programar()

    @Slot(object)
    def _publicacion(self, _resultado):
        if self._solicitud == 'busqueda':
            self._solicitud = None
            self._temporizador_cierre.start(0)
        self._programar()

    @Slot(object)
    def _recuperado(self, _ruta):
        if self._solicitud == 'recuperacion':
            self._solicitud = None
            self._temporizador_cierre.start(0)
        self._programar()

    @Slot()
    def _cerrar_para_aviso(self):
        # El coordinador ya tiene el aviso y lo abrirá al terminar la modalidad.
        if self.isVisible():
            # No aceptar ni descartar cambios ajenos a Actualizaciones.
            ventana = self.window()
            if hasattr(ventana, 'cerrar_para_actualizacion'):
                ventana.cerrar_para_actualizacion()

    @Slot(object)
    def _error(self, error):
        if error.operacion == 'recuperacion':
            self._solicitud = None
            clave = 'mant_recuperacion_' + error.codigo
            texto = self._t(clave)
            if texto == '[actualizaciones.' + clave + ']':
                clave = 'mant_recuperacion_error'
            self._mensaje = clave
        else:
            if error.operacion == 'busqueda':
                self._solicitud = None
            self._mensaje = 'mant_no_operacion'
        self._programar()

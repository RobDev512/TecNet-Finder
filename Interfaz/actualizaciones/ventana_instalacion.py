# ============================================================
# Proyecto: TecNet Finder
# Solicita consentimiento para instalar; nunca ejecuta archivos.
# ============================================================
from enum import IntEnum

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton

from Interfaz.actualizaciones.textos_actualizaciones import traducciones_actualizaciones
from Interfaz.actualizaciones.dialogo_actualizaciones import DialogoActualizaciones, estilos_botones_actualizaciones
from Interfaz.ventanas.marco_dialogo import preparar_dialogo_con_barra
from Motor.actualizaciones.descargador_instalador import ErrorDescarga, _validar_instalador
from Motor.configuracion.catalogo_temas import obtener_tema
from Motor.configuracion.preferencias_aplicacion import PreferenciasAplicacion
from Motor.configuracion.preferencias_tema import PreferenciasTema


class DecisionInstalacion(IntEnum):
    DESPUES = 0
    INSTALAR = 1


class VentanaInstalacion(DialogoActualizaciones):
    def __init__(self, resultado, padre=None):
        # La integración solo abrirá este diálogo tras una descarga verificada.
        try:
            instalador = _validar_instalador(resultado)
        except ErrorDescarga as error:
            raise ValueError('Se requiere un instalador con metadatos válidos.') from error
        super().__init__(padre)
        self.traducciones = traducciones_actualizaciones(PreferenciasAplicacion().idioma_interfaz())
        self.colores = obtener_tema(PreferenciasTema().tema())
        self.setObjectName('VentanaInstalacion')
        self.setWindowTitle(self._t('titulo'))
        self.setMinimumWidth(510)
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
        diseno.addWidget(self._etiqueta(self._t('instalacion_titulo'), 'InstalacionTitulo'))
        self.etiqueta_version = self._etiqueta(f'v{resultado.version_instalada}  →  v{resultado.release.version}', 'InstalacionVersion')
        diseno.addWidget(self.etiqueta_version)
        self.etiqueta_archivo = self._etiqueta(instalador.nombre, 'InstalacionSecundario')
        diseno.addWidget(self.etiqueta_archivo)
        diseno.addWidget(self._etiqueta(self._t('instalacion_integridad'), 'InstalacionSecundario'))
        diseno.addWidget(self._etiqueta(self._t('instalacion_aviso'), 'InstalacionAviso'))
        diseno.addWidget(self._etiqueta(self._t('instalacion_posponer'), 'InstalacionSecundario'))
        diseno.addStretch()
        acciones = QHBoxLayout()
        acciones.addStretch()
        self.boton_despues = self._boton('instalacion_despues', self.reject)
        self.boton_instalar = self._boton('instalacion_instalar', self._autorizar, 'InstalacionAccionPrincipal')
        acciones.addWidget(self.boton_despues)
        acciones.addWidget(self.boton_instalar)
        diseno.addLayout(acciones)
        self._aplicar_estilos()
        self.boton_despues.setFocus()
        self.preparar_geometria()

    def preparar_geometria(self):
        # El texto envuelto necesita una altura calculada para el ancho real.
        # Repetir después de aplicar tipografía, antes de abrir el diálogo nativo.
        self.ensurePolished()
        diseno = self.layout()
        diseno.invalidate()
        diseno.activate()
        ancho = max(620, self.minimumWidth(), self.minimumSizeHint().width())
        alto = max(320, self.minimumHeight(), self.minimumSizeHint().height(),
                   self.sizeHint().height(), diseno.totalHeightForWidth(ancho))
        self.resize(ancho, alto)


    def _t(self, clave):
        return self.traducciones.traducir('actualizaciones.' + clave)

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

    @Slot()
    def _autorizar(self):
        self.done(int(DecisionInstalacion.INSTALAR))

    def _aplicar_estilos(self):
        c = self.colores
        self._estilo_actualizacion(f'''
            QWidget#CuerpoDialogoTecNet QLabel {{ color: {c['texto']}; background: transparent; border: none; }}
            QLabel#InstalacionTitulo {{ font-size: 21px; font-weight: 700; }}
            QWidget#CuerpoDialogoTecNet QLabel#InstalacionVersion {{ font-size: 22px; font-weight: 700; color: {c['acento']}; }}
            QWidget#CuerpoDialogoTecNet QLabel#InstalacionSecundario {{ color: {c['texto_secundario']}; }}
            QLabel#InstalacionAviso {{ font-weight: 600; }}
        ''' + estilos_botones_actualizaciones(c, 'InstalacionAccionPrincipal'))


def _demostracion():
    # Datos ficticios y ninguna invocación al ejecutor.
    import sys
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QCoreApplication, QEvent
    from Motor.actualizaciones.modelos import EstadoBusqueda, InstaladorPublicado, ReleaseEstable, ResultadoBusqueda, VersionEstable
    from Motor.configuracion.version_aplicacion import URL_REPOSITORIO
    app = QApplication(sys.argv)
    version = VersionEstable(1, 3, 1)
    nombre = f'TecNet.Finder.{version}.Setup.exe'
    release = ReleaseEstable(version, f'v{version}', 'Demostración', '',
        f'{URL_REPOSITORIO}/releases/tag/v{version}',
        InstaladorPublicado(nombre, f'{URL_REPOSITORIO}/releases/download/v{version}/{nombre}', 56015714, 'a' * 64))
    ventana = VentanaInstalacion(ResultadoBusqueda(EstadoBusqueda.ACTUALIZACION_DISPONIBLE, VersionEstable(1, 3, 0), release))
    decision = DecisionInstalacion(ventana.exec())
    ventana.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    print(f'Decisión simulada: {decision.name}. No se ejecutó ningún archivo.')
    return 0


if __name__ == '__main__':
    raise SystemExit(_demostracion())

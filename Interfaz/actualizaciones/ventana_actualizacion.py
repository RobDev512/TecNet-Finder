# ============================================================
# Proyecto: TecNet Finder
# Aviso de publicación disponible. No realiza operaciones de red
# ni guarda preferencias: el controlador interpreta la decisión.
# ============================================================
from enum import IntEnum

from PySide6.QtCore import Qt, QUrl, Slot
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QPlainTextEdit, QVBoxLayout

from Interfaz.apariencia.recursos_tema import ruta_marca
from Interfaz.ventanas.marco_dialogo import preparar_dialogo_con_barra
from Interfaz.actualizaciones.textos_actualizaciones import (
    tamano_instalador, traducciones_actualizaciones, url_publicacion_oficial,
)
from Motor.actualizaciones.modelos import ResultadoBusqueda
from Motor.configuracion.catalogo_temas import obtener_tema
from Motor.configuracion.preferencias_aplicacion import PreferenciasAplicacion
from Motor.configuracion.preferencias_tema import PreferenciasTema


class DecisionActualizacion(IntEnum):
    DESPUES = 0  # Cerrar con X o Escape equivale a posponer.
    DESCARGAR = 1
    OMITIR = 2


class VentanaActualizacion(QDialog):
    def __init__(self, resultado: ResultadoBusqueda, padre=None):
        if not resultado.actualizacion_disponible or resultado.release is None:
            raise ValueError('Se requiere una actualización disponible.')
        super().__init__(padre)
        self.resultado = resultado
        self.traducciones = traducciones_actualizaciones(PreferenciasAplicacion().idioma_interfaz())
        self.colores = obtener_tema(PreferenciasTema().tema())
        self.setObjectName('VentanaActualizacion')
        self.setWindowTitle(self._t('titulo'))
        self.setMinimumSize(530, 420)
        self.resize(670, 560)
        if padre is not None:
            self.setWindowModality(Qt.WindowModality.WindowModal)
        icono = ruta_marca('LogoTNF.ico')
        if icono.is_file():
            self.setWindowIcon(QIcon(str(icono)))
        self._construir()
        self._aplicar_estilos()

    def _t(self, clave):
        return self.traducciones.traducir('actualizaciones.' + clave)

    def _etiqueta(self, texto, nombre=''):
        etiqueta = QLabel()
        etiqueta.setTextFormat(Qt.TextFormat.PlainText)  # Nunca interpretar HTML de GitHub.
        etiqueta.setText(texto)
        etiqueta.setWordWrap(True)
        if nombre:
            etiqueta.setObjectName(nombre)
        return etiqueta

    def _boton(self, clave, accion, nombre=''):
        boton = QPushButton(self._t(clave))
        boton.setAutoDefault(False)  # Enter no autoriza una descarga accidentalmente.
        boton.setDefault(False)
        boton.setCursor(Qt.CursorShape.PointingHandCursor)
        if nombre:
            boton.setObjectName(nombre)
        boton.clicked.connect(accion)
        return boton

    def _construir(self):
        release = self.resultado.release
        diseno = preparar_dialogo_con_barra(self, self.windowTitle(), margenes=(20, 18, 20, 18))
        self.barra_titulo.boton_cerrar.setToolTip(self._t('cerrar'))
        self.barra_titulo.boton_cerrar.setAccessibleName(self._t('cerrar'))
        self.barra_titulo.boton_cerrar.setStyleSheet("""
            QPushButton#BotonCerrar { background: transparent; border: none; border-top-right-radius: 12px; }
            QPushButton#BotonCerrar:hover { background: #c42b1c; }
            QPushButton#BotonCerrar:pressed { background: #a52016; }
        """)
        diseno.addWidget(self._etiqueta(self._t('disponible'), 'ActualizacionTitulo'))
        self.etiqueta_publicacion = self._etiqueta(release.titulo[:240], 'ActualizacionSubtitulo')
        diseno.addWidget(self.etiqueta_publicacion)

        tarjeta = QFrame()
        tarjeta.setObjectName('ActualizacionResumen')
        fila = QHBoxLayout(tarjeta)
        for clave, version, nombre in (
            ('instalada', self.resultado.version_instalada, 'ActualizacionVersionInstalada'),
            ('publicada', release.version, 'ActualizacionVersionNueva'),
        ):
            columna = QVBoxLayout()
            columna.addWidget(self._etiqueta(self._t(clave), 'ActualizacionSecundario'))
            columna.addWidget(self._etiqueta(f'v{version}', nombre))
            fila.addLayout(columna, 1)
        diseno.addWidget(tarjeta)
        self.etiqueta_tamano = self._etiqueta(f"{self._t('tamano')}: {tamano_instalador(self.resultado, self.traducciones)}", 'ActualizacionSecundario')
        diseno.addWidget(self.etiqueta_tamano)
        diseno.addWidget(self._etiqueta(self._t('notas'), 'ActualizacionEncabezado'))
        self.notas = QPlainTextEdit()
        self.notas.setObjectName('ActualizacionNotas')
        self.notas.setReadOnly(True)
        self.notas.setPlainText(release.novedades if release.novedades.strip() else self._t('sin_notas'))
        diseno.addWidget(self.notas, 1)

        self.etiqueta_estado = self._etiqueta(self._t('seguridad' if self.resultado.instalador_verificable else 'sin_verificacion'), 'ActualizacionSecundario')
        diseno.addWidget(self.etiqueta_estado)
        fila_enlaces = QHBoxLayout()
        self.boton_publicacion = self._boton('publicacion', self._abrir_publicacion)
        self.boton_publicacion.setEnabled(url_publicacion_oficial(self.resultado) is not None)
        self.boton_omitir = self._boton('omitir', self._omitir)
        fila_enlaces.addWidget(self.boton_publicacion)
        fila_enlaces.addStretch()
        fila_enlaces.addWidget(self.boton_omitir)
        diseno.addLayout(fila_enlaces)
        fila_acciones = QHBoxLayout()
        fila_acciones.addStretch()
        self.boton_despues = self._boton('despues', self.reject)
        self.boton_descargar = self._boton('descargar', self._descargar, 'ActualizacionAccionPrincipal')
        self.boton_descargar.setEnabled(self.resultado.instalador_verificable)
        fila_acciones.addWidget(self.boton_despues)
        fila_acciones.addWidget(self.boton_descargar)
        diseno.addLayout(fila_acciones)
        self.boton_despues.setFocus()

    @Slot()
    def _descargar(self):
        if self.resultado.instalador_verificable:
            self.done(int(DecisionActualizacion.DESCARGAR))

    @Slot()
    def _omitir(self):
        self.done(int(DecisionActualizacion.OMITIR))

    @Slot()
    def _abrir_publicacion(self):
        url = url_publicacion_oficial(self.resultado)
        if url is not None and not QDesktopServices.openUrl(QUrl(url)):
            self.etiqueta_estado.setText(self._t('error_enlace'))

    def _aplicar_estilos(self):
        c = self.colores
        # Limita las reglas al contenido de este diálogo, sin modificar otros marcos.
        self.setStyleSheet(self.styleSheet() + f'''
            QWidget#CuerpoDialogoTecNet QLabel {{ color: {c['texto']}; background: transparent; border: none; }}
            QLabel#ActualizacionTitulo {{ font-size: 21px; font-weight: 700; }}
            QWidget#CuerpoDialogoTecNet QLabel#ActualizacionSubtitulo, QWidget#CuerpoDialogoTecNet QLabel#ActualizacionSecundario {{ color: {c['texto_secundario']}; }}
            QLabel#ActualizacionEncabezado {{ font-weight: 600; }}
            QFrame#ActualizacionResumen {{ background: {c['panel']}; border: 1px solid {c['borde']}; border-radius: 10px; }}
            QLabel#ActualizacionVersionInstalada, QLabel#ActualizacionVersionNueva {{ font-size: 22px; font-weight: 700; }}
            QWidget#CuerpoDialogoTecNet QLabel#ActualizacionVersionNueva {{ color: {c['acento']}; }}
            QPlainTextEdit#ActualizacionNotas {{ background: {c['panel']}; color: {c['texto']}; border: 1px solid {c['borde_fuerte']}; border-radius: 9px; padding: 8px; selection-background-color: {c['acento']}; selection-color: {c['texto_inverso']}; }}
            QWidget#CuerpoDialogoTecNet QPushButton {{ color: {c['texto']}; background: {c['superficie']}; border: 1px solid {c['borde_fuerte']}; border-radius: 8px; padding: 9px 12px; }}
            QWidget#CuerpoDialogoTecNet QPushButton:hover {{ background: {c['superficie_hover']}; }}
            QWidget#CuerpoDialogoTecNet QPushButton:pressed {{ background: {c['superficie_presionada']}; }}
            QWidget#CuerpoDialogoTecNet QPushButton#ActualizacionAccionPrincipal {{ background: {c['acento']}; color: {c['texto_inverso']}; font-weight: 600; }}
            QWidget#CuerpoDialogoTecNet QPushButton#ActualizacionAccionPrincipal:hover {{ background: {c['acento_hover']}; }}
            QWidget#CuerpoDialogoTecNet QPushButton:disabled, QWidget#CuerpoDialogoTecNet QPushButton#ActualizacionAccionPrincipal:disabled {{ background: {c['fondo_deshabilitado']}; color: {c['texto_deshabilitado']}; border-color: {c['borde_deshabilitado']}; }}
        ''')


def _demostracion():
    # Solo datos ficticios; no se consulta GitHub ni se ejecuta el instalador.
    from PySide6.QtWidgets import QApplication
    from Motor.actualizaciones.modelos import EstadoBusqueda, InstaladorPublicado, ReleaseEstable, VersionEstable
    from Motor.configuracion.version_aplicacion import URL_REPOSITORIO
    import sys
    app = QApplication(sys.argv)
    version = VersionEstable.desde_texto('1.3.1')
    etiqueta = 'v1.3.1'
    release = ReleaseEstable(version, etiqueta, 'Update & Maintenance (demostración)',
        'Actualizaciones integradas desde GitHub.\nDescarga segura del instalador.\nMejoras de estabilidad y mantenimiento.\n\nDatos simulados: no se descargará ningún archivo.',
        f'{URL_REPOSITORIO}/releases/tag/{etiqueta}',
        InstaladorPublicado('TecNet.Finder.1.3.1.Setup.exe', f'{URL_REPOSITORIO}/releases/download/{etiqueta}/TecNet.Finder.1.3.1.Setup.exe', 56015714, 'a'*64))
    ventana = VentanaActualizacion(ResultadoBusqueda(EstadoBusqueda.ACTUALIZACION_DISPONIBLE, VersionEstable.desde_texto('1.3.0'), release))
    # El enlace también queda deshabilitado en la demostración.
    ventana.boton_publicacion.setEnabled(False)
    decision = ventana.exec()
    print('Decisión simulada:', DecisionActualizacion(decision).name, flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(_demostracion())

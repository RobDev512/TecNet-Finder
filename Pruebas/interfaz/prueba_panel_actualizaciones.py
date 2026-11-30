# Pruebas con el coordinador real y operaciones externas simuladas.
from dataclasses import replace
import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QTabWidget
from shiboken6 import isValid
from Interfaz.ventanas.ventana_mantenimiento import VentanaMantenimiento
from Interfaz.configuracion.ventana_configuracion_extendida import VentanaConfiguracionExtendida
from AsistenteIA.infraestructura.gestor_componente_ia import GestorComponenteIA
from AsistenteIA.infraestructura.gestor_ollama import GestorOllama
from AsistenteIA.preferencias.preferencias_ia import PreferenciasIA
from Motor.configuracion.preferencias_aplicacion import PreferenciasAplicacion
from Interfaz.actualizaciones.ventana_actualizacion import VentanaActualizacion
from Interfaz.actualizaciones.ventana_instalacion import VentanaInstalacion
from Motor.actualizaciones.modelos import EstadoBusqueda
from Motor.actualizaciones.registro_instalador import RegistroInstalador
from Pruebas.actualizaciones.prueba_descargador_instalador import _resultado, _descargador
from Pruebas.interfaz.prueba_control_actualizaciones import _esperar
from Pruebas.interfaz.prueba_coordinador_actualizaciones import crear


@pytest.fixture
def abrir(crear, aplicacion_qt_compartida, tmp_path):
    dialogos = []
    def construir(**opciones):
        ventana, c, llamadas = crear(**opciones)
        ventana.coordinador_actualizaciones = c
        componente = GestorComponenteIA(tmp_path)
        dialogo = VentanaConfiguracionExtendida(
            gestor_ollama=GestorOllama(componente_ia=componente), componente_ia=componente,
            preferencias_ia=PreferenciasIA(tmp_path), asistencia_disponible_inicial=False,
            preferencias_aplicacion=PreferenciasAplicacion(tmp_path), padre=ventana)
        dialogos.append(dialogo)
        dialogo.lista_secciones.setCurrentRow(dialogo.claves_secciones.index('actualizaciones'))
        dialogo.open()
        return dialogo, c, llamadas, dialogo.panel_actualizaciones
    yield construir
    for dialogo in dialogos:
        if isValid(dialogo):
            dialogo.hide()
    # Procesar los eventos mientras los objetos siguen vivos, como en el fixture general.
    aplicacion_qt_compartida.processEvents()
    for dialogo in dialogos:
        if isValid(dialogo):
            dialogo.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert all(not isValid(dialogo) for dialogo in dialogos)
    aplicacion_qt_compartida.processEvents()


def prueba_pestanas_y_preferencias(abrir):
    dialogo, c, _, panel = abrir()
    assert dialogo.claves_secciones.count('actualizaciones') == 1
    assert dialogo.paneles.currentWidget().widget() is panel
    assert dialogo.preferencias_aplicacion.ultima_seccion_configuracion() == 'actualizaciones'
    assert panel.opcion_inicio.isChecked()
    assert panel.opcion_inicio.text() == '✓'
    assert panel.opcion_inicio.objectName() == 'BotonPrincipal'
    panel.opcion_inicio.click()
    assert not c.control.preferencias.leer().buscar_al_iniciar
    assert panel.opcion_inicio.text() == ''
    assert panel.opcion_inicio.objectName() == 'CasillaIA'
    # Refrescar con señales bloqueadas también debe actualizar la apariencia.
    c.control.preferencias.establecer_busqueda_automatica(True)
    panel.refrescar()
    assert panel.opcion_inicio.isChecked()
    assert panel.opcion_inicio.text() == '✓'
    assert panel.opcion_inicio.objectName() == 'BotonPrincipal'
    c.control.preferencias.omitir_version('1.3.1')
    panel.refrescar()
    assert panel.boton_omision.isEnabled()
    panel.boton_omision.click()
    assert c.control.preferencias.leer().version_omitida is None


def prueba_busqueda_manual_sin_novedades(abrir):
    resultado = replace(_resultado(), estado=EstadoBusqueda.SIN_ACTUALIZACION)
    dialogo, c, llamadas, panel = abrir(resultado=resultado)
    c.control.preferencias.establecer_busqueda_automatica(False)
    panel.refrescar()
    panel.boton_buscar.click()
    assert not panel.boton_buscar.isEnabled()
    _esperar(lambda: panel.boton_buscar.isEnabled())
    assert llamadas.busquedas == [True]
    assert dialogo.isVisible() and c._dialogo is None
    assert panel._t('mant_resultado_sin_actualizacion') in panel.estado.text()


def prueba_busqueda_manual_abre_aviso(abrir):
    dialogo, c, llamadas, panel = abrir()
    panel.boton_buscar.click()
    _esperar(lambda: isinstance(c._dialogo, VentanaActualizacion))
    assert not dialogo.isVisible() and not llamadas.descargas
    c._dialogo.boton_despues.click()


def prueba_recuperacion_desde_pestana(abrir, tmp_path):
    dialogo, c, llamadas, panel = abrir()
    registro = RegistroInstalador(tmp_path / 'descargas')
    registro.guardar(_resultado(), _descargador(registro.directorio).descargar(_resultado()))
    c.control.registro = registro
    panel.refrescar()
    panel.boton_recuperar.click()
    _esperar(lambda: isinstance(c._dialogo, VentanaInstalacion))
    assert not dialogo.isVisible() and not llamadas.descargas and not llamadas.instalaciones
    c._dialogo.boton_despues.click()
    assert registro.leer() is not None


def prueba_olvidar_no_borra_archivo(abrir, tmp_path):
    _, c, _, panel = abrir()
    registro = RegistroInstalador(tmp_path / 'descargas')
    ruta = _descargador(registro.directorio).descargar(_resultado())
    registro.guardar(_resultado(), ruta)
    c.control.registro = registro
    panel.refrescar()
    panel.boton_olvidar.click()
    assert registro.leer() is None and ruta.exists()
    assert not panel.boton_recuperar.isEnabled()


def prueba_busqueda_manual_error_conexion(abrir):
    resultado = replace(_resultado(), estado=EstadoBusqueda.ERROR_CONEXION, release=None)
    dialogo, c, _, panel = abrir(resultado=resultado)
    panel.boton_buscar.click()
    _esperar(lambda: panel.boton_buscar.isEnabled())
    assert dialogo.isVisible() and c._dialogo is None
    assert panel._t('mant_resultado_error_conexion') in panel.estado.text()


def prueba_recuperacion_fallida_permanece_en_configuracion(abrir, tmp_path):
    resultado = replace(_resultado(), estado=EstadoBusqueda.ERROR_CONEXION, release=None)
    dialogo, c, llamadas, panel = abrir(resultado=resultado)
    registro = RegistroInstalador(tmp_path / 'descargas')
    registro.guardar(_resultado(), _descargador(registro.directorio).descargar(_resultado()))
    c.control.registro = registro
    panel.refrescar()
    panel.boton_recuperar.click()
    _esperar(lambda: panel.boton_recuperar.isEnabled())
    assert dialogo.isVisible() and c._dialogo is None
    assert not llamadas.instalaciones and not llamadas.descargas
    assert panel.mensaje.text() == panel._t('mant_recuperacion_error_conexion')


def prueba_destruccion_con_refresco_y_apertura_pendientes(abrir, aplicacion_qt_compartida):
    dialogo, c, _, panel = abrir()
    mantenimiento = VentanaMantenimiento(dialogo.parentWidget())
    ajuste = mantenimiento._ajuste_mantenimiento
    panel._programar()
    ajuste._temporizador_apertura.start(0)
    assert panel._temporizador_refresco.isActive()
    assert ajuste._temporizador_apertura.isActive()
    dialogo.hide()
    mantenimiento.hide()
    dialogo.deleteLater()
    mantenimiento.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not isValid(dialogo) and not isValid(panel) and not isValid(ajuste)
    aplicacion_qt_compartida.processEvents()
    assert c.puede_operar_mantenimiento()


def prueba_copia_informacion_tecnica(abrir, aplicacion_qt_compartida):
    configuracion, _, _, _ = abrir()
    dialogo = VentanaMantenimiento(configuracion.parentWidget())
    try:
        assert dialogo.findChild(QTabWidget, 'MantenimientoPestanas').count() == 2
        assert not hasattr(dialogo, 'panel_actualizaciones')
        dialogo.boton_copiar_tecnica.click()
        texto = aplicacion_qt_compartida.clipboard().text()
        assert texto.startswith("TecNet Finder v")
        assert "Python:" in texto and "PySide6:" in texto and "Qt:" in texto
        assert dialogo.estado_copia_tecnica.text() == dialogo._t("mantenimiento.tecnica.copiado")
    finally:
        dialogo.hide()
        dialogo.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def prueba_aviso_no_cierra_configuracion_con_cambios_pendientes(abrir):
    dialogo, c, llamadas, panel = abrir()
    preferencias = dialogo.preferencias_temporales
    preferencias.establecer_ajuste_linea_editor_activado(not preferencias.ajuste_linea_editor_activado())
    assert dialogo._obtener_todos_los_cambios_pendientes()
    panel.boton_buscar.click()
    _esperar(lambda: c.aviso_pendiente())
    _esperar(lambda: not panel._temporizador_cierre.isActive())
    assert dialogo.isVisible() and c._dialogo is None
    assert dialogo._obtener_todos_los_cambios_pendientes()
    dialogo.reject()
    _esperar(lambda: isinstance(c._dialogo, VentanaActualizacion))
    assert not llamadas.descargas
    c._dialogo.boton_despues.click()


def prueba_traduce_panel_y_navegacion(abrir):
    dialogo, _, _, panel = abrir()
    assert dialogo._aplicar_idioma_visual('en')
    indice = dialogo.claves_secciones.index('actualizaciones')
    assert dialogo.lista_secciones.item(indice).text() == 'Updates'
    assert panel.boton_buscar.text() == panel._t('mant_buscar')
    assert panel.opcion_inicio.accessibleName() == panel._t('mant_inicio')


def prueba_estilo_botones_actualizaciones_sigue_tema(abrir):
    from PySide6.QtCore import Qt
    from Interfaz.apariencia.aplicador_tema_componentes import aplicar_botones_actualizaciones_configuracion
    from Motor.configuracion.catalogo_temas import obtener_tema

    dialogo, _, _, panel = abrir()
    botones = (panel.boton_buscar, panel.boton_omision, panel.boton_recuperar, panel.boton_olvidar)
    estilo_casilla = panel.opcion_inicio.styleSheet()
    estilo_aceptar = dialogo.boton_aceptar.styleSheet()
    for tema in ('oscuro_oceano', 'claro_marfil'):
        paleta = obtener_tema(tema)
        aplicar_botones_actualizaciones_configuracion(dialogo, paleta)
        for boton in botones:
            assert boton.objectName() == 'BotonAccionActualizaciones'
            assert boton.testAttribute(Qt.WidgetAttribute.WA_Hover)
            estilo = boton.styleSheet()
            assert ':enabled:hover' in estilo and ':enabled:pressed' in estilo
            assert ':disabled' in estilo
            assert paleta['superficie_hover'] in estilo
            assert paleta['fondo_deshabilitado'] in estilo
        assert panel.boton_buscar.isEnabled()
        assert not panel.boton_omision.isEnabled()
        assert panel.opcion_inicio.styleSheet() == estilo_casilla
        assert dialogo.boton_aceptar.styleSheet() == estilo_aceptar

"""Pruebas de integración visual con resultados nativos simulados."""
from PySide6.QtCore import Qt, QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication
import pytest

from Interfaz.resultados.visor_codigo_objeto import VisorCodigoObjeto
from Motor.compilacion.trabajo_ejecucion import ResultadoTrabajoNativo
from Motor.compilacion.integracion_ejecucion_nativa import ejecutar_compilacion
from Pruebas.motor.prueba_integracion_ejecucion_nativa import (
    FUENTE, compilar_simulado, servicio_simulado,
)


class TrabajoSimulado:
    def __init__(self, compilacion):
        self.compilacion = compilacion
        self.cancelado = False
        self.respuesta = None

    def cancelar(self, *_):
        self.cancelado = True

    def consultar(self):
        r, self.respuesta = self.respuesta, None
        return r


@pytest.fixture
def visor(aplicacion_qt_compartida):
    v = VisorCodigoObjeto()
    v.visor_ejecucion.fabrica_trabajo = TrabajoSimulado
    try:
        yield v
    finally:
        v.limpiar()
        v.hide()
        v.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def cargar(visor):
    compilacion = compilar_simulado(FUENTE)
    visor.mostrar_resultado(compilacion, FUENTE)
    return compilacion, visor.visor_ejecucion


def completar(panel, compilacion):
    salida = ejecutar_compilacion(compilacion, servicio_simulado())
    panel.trabajo.respuesta = ResultadoTrabajoNativo(salida=salida)
    panel.recoger()
    return salida


def prueba_ejecucion_explicita_y_resultados(visor):
    assert not visor.visor_ejecucion.boton_ejecutar.isEnabled()
    c, p = cargar(visor)
    assert p.trabajo is None and p.salida is None
    assert p.boton_ejecutar.isEnabled()
    p.ejecutar()
    trabajo = p.trabajo
    p.ejecutar()
    assert p.trabajo is trabajo and not p.boton_ejecutar.isEnabled()
    completar(p, c)
    assert p.tabla.rowCount() == 4 and p.tabla.columnCount() == 9
    assert p.tabla.item(0, 0).text() == 'Oficina'
    assert p.tabla.item(0, 3).text() == '192.168.1.0'
    p.vistas.setCurrentIndex(1)
    assert 'Oficina | 50 | 62' in p.texto.toPlainText()
    p.copiar()
    assert QApplication.clipboard().text() == p.texto_salida()


def prueba_invalidar_descarta_respuesta_tardia(visor):
    c, p = cargar(visor)
    p.ejecutar()
    trabajo = p.trabajo
    visor.limpiar()
    assert trabajo.cancelado and p.salida is None
    nueva, _ = cargar(visor)
    assert nueva is not c and not p.boton_ejecutar.isEnabled()
    completar(p, c)
    assert p.salida is None and p.tabla.rowCount() == 0
    assert p.boton_ejecutar.isEnabled()


def prueba_cancelacion_no_publica_resultados(visor):
    c, p = cargar(visor)
    p.ejecutar()
    p.cancelar()
    assert p.trabajo.cancelado
    completar(p, c)
    assert p.salida is None and p.boton_ejecutar.isEnabled()


def prueba_error_y_detalle(visor):
    _, p = cargar(visor)
    p.ejecutar()
    p.trabajo.respuesta = ResultadoTrabajoNativo(error='FALLO_SUBPROCESO: detalle')
    p.recoger()
    assert 'detalle' in p.detalles.toPlainText()
    assert not p.boton_copiar.isEnabled() and p.boton_ejecutar.isEnabled()


def prueba_selector_y_divisor(visor):
    c, p = cargar(visor)
    p.ejecutar()
    completar(p, c)
    p.vistas.setCurrentIndex(1)
    visor.resize(1800, 600)
    visor._ajustar_divisor()
    assert visor.divisor.orientation() == Qt.Orientation.Horizontal
    visor.resize(650, 600)
    visor._ajustar_divisor()
    assert visor.divisor.orientation() == Qt.Orientation.Vertical
    assert p.vistas.currentIndex() == 1 and p.salida is not None
    assert visor.selector_vista.count() == 4


@pytest.mark.parametrize('idioma', ['es','en','pt','fr','de','la'])
def prueba_idiomas(visor, idioma):
    c, p = cargar(visor)
    p.ejecutar()
    completar(p, c)
    visor.establecer_idioma(idioma)
    assert p.gestor.idioma == idioma
    assert '[' not in p.titulo.text() and '[' not in p.estado.text()
    assert p.tabla.item(0, 3).text() == '192.168.1.0'


def prueba_salida_parcial(visor):
    fuente = FUENTE + '\nIP 172.16.0.0 MASK /30 HOSTS 50'
    c = compilar_simulado(fuente)
    visor.mostrar_resultado(c, fuente)
    p = visor.visor_ejecucion
    p.ejecutar()
    completar(p, c)
    assert p.salida.parcial
    assert 'Solo bloques válidos' in p.estado.text()


def prueba_exportacion_txt(visor, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    c, p = cargar(visor)
    p.ejecutar()
    completar(p, c)
    destino = tmp_path / 'nativa.txt'
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', lambda *a: (str(destino), 'TXT'))
    p.guardar()
    assert 'Equivalencia con triplos: correcta' in destino.read_text(encoding='utf-8')


@pytest.mark.parametrize('objeto', [False, True])
def prueba_copia_externa(visor, objeto):
    from Motor.compilacion.ejecucion_externa import generar_script_powershell
    c, p = cargar(visor)
    p.copiar_externo(objeto)
    assert QApplication.clipboard().text() == generar_script_powershell(c, usar_objeto=objeto)
    assert p.salida is None and p.trabajo is None


def prueba_selectores_fijos_y_limites(visor):
    visor.resize(1800, 600)
    visor.show()
    QApplication.processEvents()
    visor._ajustar_divisor()
    anchos = (visor.marco_vista.width(), visor.marco_selector.width())
    izquierda, derecha = visor._minimos_horizontales()
    for tamanos in ([1, 2000], [2000, 1]):
        visor.divisor.setSizes(tamanos)
        visor._limitar_divisor()
        QApplication.processEvents()
        a, b = visor.divisor.sizes()
        assert a >= izquierda and b >= derecha
        assert (visor.marco_vista.width(), visor.marco_selector.width()) == anchos
    visor.resize(650, 600)
    QApplication.processEvents()
    assert visor.divisor.orientation() == Qt.Orientation.Vertical


def prueba_tabla_adaptativa(visor):
    c, p = cargar(visor)
    p.ejecutar()
    completar(p, c)
    visor.resize(1800, 600)
    visor.show()
    p.vistas.setCurrentIndex(0)
    QApplication.processEvents()
    p._ajustar_columnas()
    minimo = sum(p._anchos_base)
    for tamanos in ([1, 2000], [2000, 1]):
        visor.divisor.setSizes(tamanos)
        visor._limitar_divisor()
        QApplication.processEvents()
        p._ajustar_columnas()
        assert p.tabla.horizontalHeader().length() == max(minimo, p.tabla.viewport().width())
        assert p.tabla.columnWidth(4) == p._anchos_base[4]
    assert p.tabla.rowCount() == 4


def prueba_iconos_tematicos(visor):
    from Motor.configuracion.catalogo_temas import obtener_tema
    p = visor.visor_ejecucion
    for tema in ('oscuro_oceano', 'claro_tecnet'):
        p.aplicar_tema(obtener_tema(tema))
        for boton in (p.boton_ejecutar, p.boton_cancelar, p.boton_externo):
            assert not boton.icon().isNull()
            assert boton.width() == boton.height() == 32
    assert p.vistas.count() == 2
    assert p.vistas.tabText(0) == p._t('tabla')
    assert p.vistas.tabText(1) == p._t('texto')


def prueba_copia_codigo_visible(visor):
    from dataclasses import replace

    compilacion, p = cargar(visor)

    # Comprobar que un listado ausente no permite copiar texto vacio.
    visor.selector_vista.setCurrentIndex(
        visor.selector_vista.findData("listado")
    )
    assert not visor.texto.toPlainText()
    assert not p.accion_codigo.isEnabled()

    # Preparar un listado simulado coherente con sus bytes.
    numero = next(
        i for i, linea in enumerate(
            compilacion.ensamblador.splitlines(), 1
        )
        if linea.strip() == "mov r9d, 64"
    )

    compilacion.codigo_objeto = replace(
        compilacion.codigo_objeto,
        listado=f"{numero:5d} 00000000 41B940000000 mov r9d, 64",
        codigo_maquina=bytes.fromhex("41B940000000"),
    )

    visor.mostrar_resultado(compilacion, FUENTE)
    visor.selector_vista.setCurrentIndex(
        visor.selector_vista.findData("asm")
    )

    assert p.accion_codigo.isEnabled()
    for modo in ("asm", "listado", "hex", "bin"):
        visor.selector_vista.setCurrentIndex(visor.selector_vista.findData(modo))
        esperado = visor.texto.toPlainText()
        assert esperado
        p.accion_codigo.trigger()
        assert QApplication.clipboard().text() == esperado
        assert p._t("codigo_copiado") in p.estado.text()
    visor.selector_vista.setCurrentIndex(visor.selector_vista.findData("asm"))
    visor.selector_instruccion.setCurrentIndex(1)
    p.accion_codigo.trigger()
    assert QApplication.clipboard().text() == visor.texto.toPlainText()
    visor.limpiar()
    assert not p.accion_codigo.isEnabled()


def prueba_centrado_completo_y_barra(visor):
    c, p = cargar(visor)
    p.ejecutar()
    completar(p, c)
    visor.resize(1800, 600)
    visor.show()
    QApplication.processEvents()
    for i in range(p.tabla.rowCount()):
        for j in range(9):
            assert p.tabla.item(i, j).textAlignment() == Qt.AlignmentFlag.AlignCenter
    for boton in (p.boton_copiar, p.boton_guardar, p.boton_externo):
        assert p.barra_acciones.rect().contains(boton.geometry())
    assert p.vistas.cornerWidget(Qt.Corner.TopRightCorner) is None


def prueba_ancho_minimo_selector_origen(visor):
    cargar(visor)
    for idioma in ('es', 'en', 'pt', 'fr', 'de', 'la'):
        visor.establecer_idioma(idioma)
        selector = visor.selector_instruccion
        ancho_texto = max(selector.fontMetrics().horizontalAdvance(selector.itemText(i))
                         for i in range(selector.count()))
        assert selector.width() >= ancho_texto + 70
        assert visor._minimos_horizontales()[0] >= 400

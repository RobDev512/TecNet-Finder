"""Regresiones de las nuevas pestañas y del guardado COFF."""
import shutil
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QApplication, QPlainTextEdit, QTabWidget
from PySide6.QtCore import QCoreApplication, QEvent
from shiboken6 import isValid

from Interfaz.resultados.panel_resultados import PanelResultados
from Motor.compilacion.flujo_compilacion import FlujoCompilacion
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto, ErrorEnsamblado
from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto, extraer_codigo_maquina
from Pruebas.motor.prueba_ensamblador_objeto import objeto_ejemplo, MAQUINA

FUENTE = "IP 192.168.1.0 MASK /24 HOSTS 50,30,10 NAME Oficina\nIP 10.0.0.0 MASK /24 HOSTS 20 NAME Otra"


@pytest.fixture
def panel(aplicacion_qt_compartida):
    p = PanelResultados(QPlainTextEdit(), QTabWidget(), lambda: None, lambda: None)
    try:
        yield p
    finally:
        p.hide()
        aplicacion_qt_compartida.processEvents()
        p.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert not isValid(p)


def cargar(panel, fallo=False, fuente=FUENTE):
    servicio = Mock(spec=EnsambladorObjeto)
    if fallo:
        servicio.ensamblar.side_effect = ErrorEnsamblado("NASM no disponible")
    else:
        # COFF sintético para verificar la copia exacta, no la traducción real.
        servicio.ensamblar.side_effect = lambda asm: ResultadoCodigoObjeto(
            asm, objeto_ejemplo(), "listado de prueba", MAQUINA)
    r = FlujoCompilacion(servicio).analizar(fuente)
    panel.editor_codigo.setPlainText(fuente)
    panel.mostrar_resultado(r)
    return r


def prueba_paneles_y_botones(panel):
    r = cargar(panel)
    opt, obj = panel.visor_optimizacion, panel.visor_codigo_objeto
    assert opt.cantidad_visible == 14
    assert len(r.codigo_intermedio.triplos) == 30
    assert "OPT001" in "\n".join(opt.comprobaciones.values())
    assert "Eliminados: 16" in opt.resumen.text()
    for boton in (opt.boton_copiar, obj.boton_copiar, obj.boton_guardar):
        assert boton.isEnabled() and boton.text() == ""
        assert boton.width() == boton.height() == 32
        assert boton.objectName() == "BotonFlotantePanel"
        assert not boton.icon().isNull()
    assert obj.boton_guardar.property("recurso_tema") == "Guardar.png"


def prueba_filtrado_optimizacion_y_copia(panel):
    cargar(panel)
    opt = panel.visor_optimizacion
    opt.selector_instruccion.setCurrentIndex(2)
    assert opt.cantidad_visible == 4
    assert opt.tabla.item(0, 0).text() == "(10)"
    assert opt.campo_fuente.text() == FUENTE.splitlines()[1]
    opt.boton_copiar.click()
    assert "OPT001" in QApplication.clipboard().text()
    assert "192.168.1.0" not in QApplication.clipboard().text()


def prueba_codigo_objeto_copia_y_guarda_completo(panel, tmp_path):
    r = cargar(panel)
    obj = panel.visor_codigo_objeto
    obj.selector_instruccion.setCurrentIndex(2)
    assert obj.campo_fuente.text() == FUENTE.splitlines()[1]
    assert "0x0A000000" in obj.texto.toPlainText()
    assert "0xC0A80100" not in obj.texto.toPlainText()
    obj.boton_copiar.click()
    assert QApplication.clipboard().text() == obj.texto.toPlainText()
    destino = tmp_path / "programa.obj"
    obj.guardar_objeto(destino)
    assert destino.read_bytes() == r.codigo_objeto.objeto
    assert extraer_codigo_maquina(destino.read_bytes()) == MAQUINA
    obj.selector_vista.setCurrentIndex(obj.selector_vista.findData("hex"))
    assert not obj.selector_instruccion.isEnabled()  # Listado sintético no verificable.
    assert "B8 40 00 00 00 C3" in obj.texto.toPlainText()
    obj.selector_vista.setCurrentIndex(obj.selector_vista.findData("bin"))
    assert "10111000" in obj.texto.toPlainText()


def prueba_fallo_nasm_conserva_asm(panel):
    cargar(panel, fallo=True)
    obj = panel.visor_codigo_objeto
    assert obj.boton_copiar.isEnabled()
    assert not obj.boton_guardar.isEnabled()
    assert "NASM no disponible" in obj.etiqueta_estado.text()
    assert panel.visor_optimizacion.boton_copiar.isEnabled()


def prueba_editar_invalida_ambos_visores(panel, tmp_path):
    cargar(panel)
    panel.editor_codigo.setPlainText("IP 10.0.0.0 MASK /24 HOSTS 2")
    opt, obj = panel.visor_optimizacion, panel.visor_codigo_objeto
    assert opt.tabla.rowCount() == 0 and not opt.boton_copiar.isEnabled()
    assert not obj.texto.toPlainText() and not obj.boton_guardar.isEnabled()
    with pytest.raises(OSError):
        obj.guardar_objeto(tmp_path / "obsoleto.obj")
    assert not (tmp_path / "obsoleto.obj").exists()


def prueba_idioma_conserva_seleccion(panel):
    cargar(panel)
    opt, obj = panel.visor_optimizacion, panel.visor_codigo_objeto
    opt.selector_instruccion.setCurrentIndex(2)
    obj.selector_instruccion.setCurrentIndex(2)
    opt.establecer_idioma("en")
    obj.establecer_idioma("en")
    assert opt.cantidad_visible == 4 and "Removed: 16" in opt.resumen.text()
    assert "constant folding" in "\n".join(opt.comprobaciones.values())
    assert obj.boton_guardar.toolTip() == "Save object code"
    assert obj.campo_fuente.text() == FUENTE.splitlines()[1]


def prueba_sin_red_valida_bloquea_guardado(panel):
    cargar(panel, fuente="IP 192.168.1.0 MASK /31 HOSTS 1")
    assert not panel.visor_codigo_objeto.boton_guardar.isEnabled()
    assert not panel.visor_optimizacion.boton_copiar.isEnabled()


@pytest.mark.skipif(not shutil.which("nasm"), reason="NASM no disponible")
def prueba_listado_real_y_objeto_exportado(panel, tmp_path):
    r = FlujoCompilacion().analizar(FUENTE)
    assert r.codigo_objeto is not None
    panel.editor_codigo.setPlainText(FUENTE)
    panel.mostrar_resultado(r)
    obj = panel.visor_codigo_objeto
    assert obj.filas is not None
    obj.selector_vista.setCurrentIndex(obj.selector_vista.findData("hex"))
    obj.selector_instruccion.setCurrentIndex(2)
    assert "41 B9 20 00 00 00" in obj.texto.toPlainText()
    assert "41 B9 40 00 00 00" not in obj.texto.toPlainText()
    ruta = tmp_path / "real.obj"
    obj.guardar_objeto(ruta)
    assert ruta.read_bytes() == r.codigo_objeto.objeto


def prueba_presentacion_mayusculas_sin_modificar_objeto(panel, tmp_path):
    r = cargar(panel)
    obj = panel.visor_codigo_objeto
    assert "MOV R9D, 64" in obj.texto.toPlainText()
    assert "JNZ .error_red" in obj.texto.toPlainText()
    assert "mov r9d, 64" in r.ensamblador
    obj.boton_copiar.click()
    assert QApplication.clipboard().text() == obj.texto.toPlainText()
    destino = tmp_path / "mayusculas.obj"
    obj.guardar_objeto(destino)
    assert destino.read_bytes() == r.codigo_objeto.objeto

"""Regresiones de las nuevas pestañas y del guardado COFF."""  # Describe el objetivo del módulo de pruebas.
import shutil  # Importa shutil para localizar los ejecutables requeridos por las pruebas.
from unittest.mock import Mock  # Importa Mock para sustituir dependencias externas por servicios controlados desde unittest.mock.

import pytest  # Importa pytest para definir pruebas, parametrizaciones y excepciones esperadas.
from PySide6.QtWidgets import QApplication, QPlainTextEdit, QTabWidget  # Importa QApplication para acceder al contexto gráfico y al portapapeles, QPlainTextEdit, QTabWidget desde PySide6.QtWidgets.
from PySide6.QtCore import QCoreApplication, QEvent  # Importa QCoreApplication para procesar los eventos diferidos de Qt, QEvent para identificar el evento de destrucción diferida desde PySide6.QtCore.
from shiboken6 import isValid  # Importa isValid para comprobar si el objeto nativo de Qt continúa existiendo desde shiboken6.

from Interfaz.resultados.panel_resultados import PanelResultados  # Importa PanelResultados desde Interfaz.resultados.panel_resultados.
from Motor.compilacion.flujo_compilacion import FlujoCompilacion  # Importa FlujoCompilacion para probar las etapas a partir del DSL desde Motor.compilacion.flujo_compilacion.
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto, ErrorEnsamblado  # Importa EnsambladorObjeto para comprobar el servicio de generación COFF, ErrorEnsamblado para simular o comprobar fallos controlados de NASM desde Motor.compilacion.ensamblador_objeto.
from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto, extraer_codigo_maquina  # Importa ResultadoCodigoObjeto para construir o comprobar una salida de ensamblado, extraer_codigo_maquina para comprobar los bytes de la sección .text desde Motor.compilacion.codigo_objeto.
from Pruebas.motor.prueba_ensamblador_objeto import objeto_ejemplo, MAQUINA  # Importa objeto_ejemplo, MAQUINA desde Pruebas.motor.prueba_ensamblador_objeto.

FUENTE = "IP 192.168.1.0 MASK /24 HOSTS 50,30,10 NAME Oficina\nIP 10.0.0.0 MASK /24 HOSTS 20 NAME Otra"  # Establece FUENTE con 'IP 192.168.1.0 MASK /24 HOSTS 50,30,10 NAME Oficina\nIP 10.0.0.0 MASK /24 HOSTS 20 NAME Otra' para preparar o registrar el estado de prueba.


@pytest.fixture  # Registra una preparación reutilizable de pytest con su ciclo de vida de prueba.
def panel(aplicacion_qt_compartida):  # Define el fixture que crea y libera el panel gráfico usado por cada prueba.
    p = PanelResultados(QPlainTextEdit(), QTabWidget(), lambda: None, lambda: None)  # Guarda en p el resultado de PanelResultados(QPlainTextEdit(), QTabWidget(), lambda: None, lambda: None).
    try:  # Protege las operaciones de prueba para ejecutar también su manejo de excepciones o limpieza.
        yield p  # Entrega p a la prueba y reanuda la limpieza después de ella.
    finally:  # Garantiza la limpieza o liberación de recursos aunque falle la comprobación.
        p.hide()  # Oculta p antes de destruirlo o comprobar su visibilidad.
        aplicacion_qt_compartida.processEvents()  # Procesa los eventos pendientes de aplicacion_qt_compartida antes de verificar el estado de Qt.
        p.deleteLater()  # Solicita la destrucción diferida de p para liberar los objetos nativos.
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)  # Procesa los eventos publicados de Qt de tipo QEvent.Type.DeferredDelete para completar la destrucción.
        assert not isValid(p)  # Comprueba que no se cumpla isValid(p).


def cargar(panel, fallo=False, fuente=FUENTE):  # Prepara una compilación y la presenta en el panel de resultados de prueba.
    servicio = Mock(spec=EnsambladorObjeto)  # Guarda en servicio el resultado de Mock(spec=EnsambladorObjeto).
    if fallo:  # Selecciona este caso cuando fallo sea verdadero.
        servicio.ensamblar.side_effect = ErrorEnsamblado("NASM no disponible")  # Guarda en servicio.ensamblar.side_effect el resultado de ErrorEnsamblado('NASM no disponible').
    else:  # Selecciona el caso alternativo a la condición anterior.
        # COFF sintético para verificar la copia exacta, no la traducción real.
        servicio.ensamblar.side_effect = lambda asm: ResultadoCodigoObjeto(  # Establece servicio.ensamblar.side_effect con lambda asm: ResultadoCodigoObjeto(asm, objeto_ejemplo(), 'listado de prueba', MAQUINA) para preparar o registrar el estado de prueba.
            asm, objeto_ejemplo(), "listado de prueba", MAQUINA)  # Incluye asm, objeto_ejemplo(), "listado de prueba", MAQUINA) en los datos o argumentos de la expresión iniciada en la línea 38.
    r = FlujoCompilacion(servicio).analizar(fuente)  # Guarda en r el resultado de FlujoCompilacion(servicio).analizar(fuente).
    panel.editor_codigo.setPlainText(fuente)  # Sustituye el texto de panel.editor_codigo por fuente para simular la entrada del usuario.
    panel.mostrar_resultado(r)  # Presenta el resultado r en panel para comprobar sus controles.
    return r  # Devuelve r al llamador de la prueba.


def prueba_paneles_y_botones(panel):  # Define el caso de prueba: paneles y botones.
    r = cargar(panel)  # Guarda en r el resultado de cargar(panel).
    opt, obj = panel.visor_optimizacion, panel.visor_codigo_objeto  # Establece (opt, obj) con (panel.visor_optimizacion, panel.visor_codigo_objeto) para preparar o registrar el estado de prueba.
    assert opt.cantidad_visible == 14  # Comprueba que cantidad de triplos visibles de opt sea igual a 14.
    assert len(r.codigo_intermedio.triplos) == 30  # Comprueba que el número de elementos de secuencia de triplos de código intermedio original de r sea igual a 30.
    assert "OPT001" in "\n".join(opt.comprobaciones.values())  # Comprueba que 'OPT001' esté contenido en '\n'.join(opt.comprobaciones.values()).
    assert "Eliminados: 16" in opt.resumen.text()  # Comprueba que 'Eliminados: 16' esté contenido en texto visible de resumen de estadísticas de opt.
    for boton in (opt.boton_copiar, obj.boton_guardar):  # Recorre (opt.boton_copiar, obj.boton_guardar) y asigna cada elemento a boton.
        assert boton.isEnabled() and boton.text() == ""  # Comprueba que estado habilitado de boton sea verdadero y que texto visible de boton sea igual a ''.
        assert boton.width() == boton.height() == 32  # Comprueba que anchura de boton sea igual a altura de boton sea igual a 32.
        assert boton.objectName() == "BotonFlotantePanel"  # Comprueba que identificador de objeto Qt de boton sea igual a 'BotonFlotantePanel'.
        assert not boton.icon().isNull()  # Comprueba que no se cumpla estado nulo de icono de boton.
    assert obj.accion_copiar.isEnabled() and obj.accion_copiar.text()
    assert obj.boton_guardar.property("recurso_tema") == "Guardar.png"  # Comprueba que obj.boton_guardar.property('recurso_tema') sea igual a 'Guardar.png'.


def prueba_filtrado_optimizacion_y_copia(panel):  # Define el caso de prueba: filtrado optimizacion y copia.
    cargar(panel)  # Invoca cargar con panel.
    opt = panel.visor_optimizacion  # Establece opt con panel.visor_optimizacion para preparar o registrar el estado de prueba.
    opt.selector_instruccion.setCurrentIndex(2)  # Selecciona el índice 2 en opt.selector_instruccion para probar esa vista o filtro.
    assert opt.cantidad_visible == 4  # Comprueba que cantidad de triplos visibles de opt sea igual a 4.
    assert opt.tabla.item(0, 0).text() == "(10)"  # Comprueba que texto visible de opt.tabla.item(0, 0) sea igual a '(10)'.
    assert opt.campo_fuente.text() == FUENTE.splitlines()[1]  # Comprueba que texto visible de campo de fuente de opt sea igual a líneas de FUENTE en el índice 1.
    opt.boton_copiar.click()  # Simula la pulsación de opt.boton_copiar para activar su acción conectada.
    assert "OPT001" in QApplication.clipboard().text()  # Comprueba que 'OPT001' esté contenido en texto visible de portapapeles de QApplication.
    assert "192.168.1.0" not in QApplication.clipboard().text()  # Comprueba que '192.168.1.0' no esté contenido en texto visible de portapapeles de QApplication.


def prueba_codigo_objeto_copia_y_guarda_completo(panel, tmp_path):  # Define el caso de prueba: codigo objeto copia y guarda completo.
    r = cargar(panel)  # Guarda en r el resultado de cargar(panel).
    obj = panel.visor_codigo_objeto  # Establece obj con panel.visor_codigo_objeto para preparar o registrar el estado de prueba.
    obj.selector_vista.setCurrentIndex(obj.selector_vista.findData("asm"))
    obj.selector_instruccion.setCurrentIndex(2)  # Selecciona el índice 2 en obj.selector_instruccion para probar esa vista o filtro.
    assert obj.campo_fuente.text() == FUENTE.splitlines()[1]  # Comprueba que texto visible de campo de fuente de obj sea igual a líneas de FUENTE en el índice 1.
    assert "0x0A000000" in obj.texto.toPlainText()  # Comprueba que '0x0A000000' esté contenido en texto plano de obj.texto.
    assert "0xC0A80100" in obj.texto.toPlainText()  # El origen navega sin recortar el programa.
    assert "main:" in obj.texto.toPlainText()
    assert "; Triplo" in obj.texto.textCursor().block().text()
    obj.accion_copiar.trigger()  # Simula la pulsación de obj.accion_copiar para activar su acción conectada.
    assert QApplication.clipboard().text() == obj.texto.toPlainText()  # Comprueba que texto visible de portapapeles de QApplication sea igual a texto plano de obj.texto.
    destino = tmp_path / "programa.obj"  # Establece destino con tmp_path / 'programa.obj' para preparar o registrar el estado de prueba.
    obj.guardar_objeto(destino)  # Exporta todos los bytes del COFF a destino mediante el visor.
    assert destino.read_bytes() == r.codigo_objeto.objeto  # Comprueba que bytes leídos de destino sea igual a archivo COFF completo de resultado del ensamblado de r.
    assert extraer_codigo_maquina(destino.read_bytes()) == MAQUINA  # Comprueba que extraer_codigo_maquina(destino.read_bytes()) sea igual a MAQUINA.
    obj.selector_vista.setCurrentIndex(obj.selector_vista.findData("hex"))  # Selecciona el índice obj.selector_vista.findData('hex') en obj.selector_vista para probar esa vista o filtro.
    assert not obj.selector_instruccion.isEnabled()  # Listado sintético no verificable.
    assert "B8 40 00 00 00 C3" in obj.texto.toPlainText()  # Comprueba que 'B8 40 00 00 00 C3' esté contenido en texto plano de obj.texto.
    obj.selector_vista.setCurrentIndex(obj.selector_vista.findData("bin"))  # Selecciona el índice obj.selector_vista.findData('bin') en obj.selector_vista para probar esa vista o filtro.
    assert "10111000" in obj.texto.toPlainText()  # Comprueba que '10111000' esté contenido en texto plano de obj.texto.


def prueba_fallo_nasm_conserva_asm(panel):  # Define el caso de prueba: fallo nasm conserva asm.
    cargar(panel, fallo=True)  # Invoca cargar con panel, fallo=True.
    obj = panel.visor_codigo_objeto  # Establece obj con panel.visor_codigo_objeto para preparar o registrar el estado de prueba.
    assert obj.accion_copiar.isEnabled()  # Comprueba que estado habilitado de botón de copiar de obj sea verdadero.
    assert not obj.boton_guardar.isEnabled()  # Comprueba que no se cumpla estado habilitado de botón de guardar de obj.
    assert "NASM no disponible" in obj.etiqueta_estado.text()  # Comprueba que 'NASM no disponible' esté contenido en texto visible de etiqueta de estado de obj.
    assert panel.visor_optimizacion.boton_copiar.isEnabled()  # Comprueba que estado habilitado de botón de copiar de visor de optimización de panel sea verdadero.


def prueba_editar_invalida_ambos_visores(panel, tmp_path):  # Define el caso de prueba: editar invalida ambos visores.
    cargar(panel)  # Invoca cargar con panel.
    panel.editor_codigo.setPlainText("IP 10.0.0.0 MASK /24 HOSTS 2")  # Sustituye el texto de panel.editor_codigo por 'IP 10.0.0.0 MASK /24 HOSTS 2' para simular la entrada del usuario.
    opt, obj = panel.visor_optimizacion, panel.visor_codigo_objeto  # Establece (opt, obj) con (panel.visor_optimizacion, panel.visor_codigo_objeto) para preparar o registrar el estado de prueba.
    assert opt.tabla.rowCount() == 0 and not opt.boton_copiar.isEnabled()  # Comprueba que cantidad de filas de opt.tabla sea igual a 0 y que no se cumpla estado habilitado de botón de copiar de opt.
    assert not obj.texto.toPlainText() and not obj.boton_guardar.isEnabled()  # Comprueba que no se cumpla texto plano de obj.texto y que no se cumpla estado habilitado de botón de guardar de obj.
    with pytest.raises(OSError):  # Entra en el contexto pytest.raises(OSError) para comprobar el comportamiento indicado.
        obj.guardar_objeto(tmp_path / "obsoleto.obj")  # Exporta todos los bytes del COFF a tmp_path / 'obsoleto.obj' mediante el visor.
    assert not (tmp_path / "obsoleto.obj").exists()  # Comprueba que no se cumpla existencia de tmp_path / 'obsoleto.obj'.


def prueba_idioma_conserva_seleccion(panel):  # Define el caso de prueba: idioma conserva seleccion.
    cargar(panel)  # Invoca cargar con panel.
    opt, obj = panel.visor_optimizacion, panel.visor_codigo_objeto  # Establece (opt, obj) con (panel.visor_optimizacion, panel.visor_codigo_objeto) para preparar o registrar el estado de prueba.
    opt.selector_instruccion.setCurrentIndex(2)  # Selecciona el índice 2 en opt.selector_instruccion para probar esa vista o filtro.
    obj.selector_vista.setCurrentIndex(obj.selector_vista.findData("asm"))
    obj.selector_instruccion.setCurrentIndex(2)  # Selecciona el índice 2 en obj.selector_instruccion para probar esa vista o filtro.
    opt.establecer_idioma("en")  # Cambia el idioma de opt a 'en' para verificar la traducción de la vista.
    obj.establecer_idioma("en")  # Cambia el idioma de obj a 'en' para verificar la traducción de la vista.
    assert opt.cantidad_visible == 4 and "Removed: 16" in opt.resumen.text()  # Comprueba que cantidad de triplos visibles de opt sea igual a 4 y que 'Removed: 16' esté contenido en texto visible de resumen de estadísticas de opt.
    assert "constant folding" in "\n".join(opt.comprobaciones.values())  # Comprueba que 'constant folding' esté contenido en '\n'.join(opt.comprobaciones.values()).
    assert obj.boton_guardar.toolTip() == "Save object code"  # Comprueba que ayuda emergente de botón de guardar de obj sea igual a 'Save object code'.
    assert obj.campo_fuente.text() == FUENTE.splitlines()[1]  # Comprueba que texto visible de campo de fuente de obj sea igual a líneas de FUENTE en el índice 1.


def prueba_sin_red_valida_bloquea_guardado(panel):  # Define el caso de prueba: sin red valida bloquea guardado.
    cargar(panel, fuente="IP 192.168.1.0 MASK /31 HOSTS 1")  # Invoca cargar con panel, fuente='IP 192.168.1.0 MASK /31 HOSTS 1'.
    assert not panel.visor_codigo_objeto.boton_guardar.isEnabled()  # Comprueba que no se cumpla estado habilitado de botón de guardar de visor de código objeto de panel.
    assert not panel.visor_optimizacion.boton_copiar.isEnabled()  # Comprueba que no se cumpla estado habilitado de botón de copiar de visor de optimización de panel.


@pytest.mark.skipif(not shutil.which("nasm"), reason="NASM no disponible")  # Omite la prueba cuando no se cumplen sus requisitos de plataforma o herramientas.
def prueba_listado_real_y_objeto_exportado(panel, tmp_path):  # Define el caso de prueba: listado real y objeto exportado.
    r = FlujoCompilacion().analizar(FUENTE)  # Guarda en r el resultado de FlujoCompilacion().analizar(FUENTE).
    assert r.codigo_objeto is not None  # Comprueba que resultado del ensamblado de r no sea None (ausente).
    panel.editor_codigo.setPlainText(FUENTE)  # Sustituye el texto de panel.editor_codigo por FUENTE para simular la entrada del usuario.
    panel.mostrar_resultado(r)  # Presenta el resultado r en panel para comprobar sus controles.
    obj = panel.visor_codigo_objeto  # Establece obj con panel.visor_codigo_objeto para preparar o registrar el estado de prueba.
    assert obj.filas is not None  # Comprueba que obj.filas no sea None (ausente).
    obj.selector_vista.setCurrentIndex(obj.selector_vista.findData("hex"))  # Selecciona el índice obj.selector_vista.findData('hex') en obj.selector_vista para probar esa vista o filtro.
    obj.selector_instruccion.setCurrentIndex(2)  # Selecciona el índice 2 en obj.selector_instruccion para probar esa vista o filtro.
    assert "41 B9 20 00 00 00" in obj.texto.toPlainText()  # Comprueba que '41 B9 20 00 00 00' esté contenido en texto plano de obj.texto.
    assert "41 B9 40 00 00 00" not in obj.texto.toPlainText()  # Comprueba que '41 B9 40 00 00 00' no esté contenido en texto plano de obj.texto.
    ruta = tmp_path / "real.obj"  # Establece ruta con tmp_path / 'real.obj' para preparar o registrar el estado de prueba.
    obj.guardar_objeto(ruta)  # Exporta todos los bytes del COFF a ruta mediante el visor.
    assert ruta.read_bytes() == r.codigo_objeto.objeto  # Comprueba que bytes leídos de ruta sea igual a archivo COFF completo de resultado del ensamblado de r.


def prueba_presentacion_mayusculas_sin_modificar_objeto(panel, tmp_path):  # Define el caso de prueba: presentacion mayusculas sin modificar objeto.
    r = cargar(panel)  # Guarda en r el resultado de cargar(panel).
    obj = panel.visor_codigo_objeto  # Establece obj con panel.visor_codigo_objeto para preparar o registrar el estado de prueba.
    assert "MOV R9D, 64" in obj.texto.toPlainText()  # Comprueba que 'MOV R9D, 64' esté contenido en texto plano de obj.texto.
    assert "JNZ .error_red" in obj.texto.toPlainText()  # Comprueba que 'JNZ .error_red' esté contenido en texto plano de obj.texto.
    assert "mov r9d, 64" in r.ensamblador  # Comprueba que 'mov r9d, 64' esté contenido en texto ensamblador de r.
    obj.accion_copiar.trigger()  # Simula la pulsación de obj.accion_copiar para activar su acción conectada.
    assert QApplication.clipboard().text() == obj.texto.toPlainText()  # Comprueba que texto visible de portapapeles de QApplication sea igual a texto plano de obj.texto.
    destino = tmp_path / "mayusculas.obj"  # Establece destino con tmp_path / 'mayusculas.obj' para preparar o registrar el estado de prueba.
    obj.guardar_objeto(destino)  # Exporta todos los bytes del COFF a destino mediante el visor.
    assert destino.read_bytes() == r.codigo_objeto.objeto  # Comprueba que bytes leídos de destino sea igual a archivo COFF completo de resultado del ensamblado de r.

def prueba_programa_sasm_predeterminado_y_copia(panel):
    r = cargar(panel)
    obj = panel.visor_codigo_objeto
    assert obj.selector_vista.currentData() == "asm"
    assert obj.selector_vista.currentText() == "Ensamblador"
    assert [obj.selector_vista.itemData(i) for i in range(obj.selector_vista.count())] == ["asm", "listado", "hex", "bin"]
    assert obj.selector_instruccion.isEnabled()
    texto = obj.texto.toPlainText()
    assert texto.count("main:") == 1
    assert texto.count("tnf_calcular_vlsm:") == 1
    assert '%include "io64.inc"' in texto
    assert "MOV R9D, 64" in texto
    assert "MOV R9D, 32" in texto
    obj.selector_instruccion.setCurrentIndex(2)
    assert obj.texto.toPlainText() == texto
    assert obj.campo_fuente.text() == FUENTE.splitlines()[1]
    assert "; Triplo" in obj.texto.textCursor().block().text()
    obj.accion_copiar.trigger()
    assert QApplication.clipboard().text() == texto
    assert r.codigo_objeto.ensamblador == r.ensamblador
    assert "main:" not in r.ensamblador

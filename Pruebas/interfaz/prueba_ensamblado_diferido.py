"""Regresiones de la ventana: NASM lento, resultados vigentes y cierre."""  # Describe el objetivo del módulo de pruebas.
from threading import Event  # Importa Event para sincronizar los hilos de prueba sin esperas arbitrarias desde threading.
from time import monotonic  # Importa monotonic desde time.
from unittest.mock import Mock  # Importa Mock para sustituir dependencias externas por servicios controlados desde unittest.mock.

import pytest  # Importa pytest para definir pruebas, parametrizaciones y excepciones esperadas.
from PySide6.QtGui import QCloseEvent  # Importa QCloseEvent desde PySide6.QtGui.
from PySide6.QtTest import QTest  # Importa QTest desde PySide6.QtTest.

from Interfaz.internacionalizacion.control_cierre_interfaz import ControlCierreInterfaz  # Importa ControlCierreInterfaz desde Interfaz.internacionalizacion.control_cierre_interfaz.
from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto  # Importa ResultadoCodigoObjeto para construir o comprobar una salida de ensamblado desde Motor.compilacion.codigo_objeto.
from Motor.compilacion.ensamblador_objeto import ErrorEnsamblado  # Importa ErrorEnsamblado para simular o comprobar fallos controlados de NASM desde Motor.compilacion.ensamblador_objeto.
from Motor.compilacion.flujo_compilacion import FlujoCompilacion  # Importa FlujoCompilacion para probar las etapas a partir del DSL desde Motor.compilacion.flujo_compilacion.
from Pruebas.motor.prueba_ensamblador_objeto import objeto_ejemplo, MAQUINA  # Importa objeto_ejemplo, MAQUINA desde Pruebas.motor.prueba_ensamblador_objeto.

FUENTE = "IP 192.168.1.0 MASK /24 HOSTS 50,30,10 NAME Oficina"  # Establece FUENTE con 'IP 192.168.1.0 MASK /24 HOSTS 50,30,10 NAME Oficina' para preparar o registrar el estado de prueba.


@pytest.fixture  # Registra una preparación reutilizable de pytest con su ciclo de vida de prueba.
def ensamblado_lento(ventana_prueba):  # Prepara un servicio de ensamblado controlado por eventos para observar el comportamiento de la interfaz.
    ventana = ventana_prueba  # Establece ventana con ventana_prueba para preparar o registrar el estado de prueba.
    iniciado, liberar = Event(), Event()  # Establece (iniciado, liberar) con (Event(), Event()) para preparar o registrar el estado de prueba.
    servicio = Mock()  # Guarda en servicio el resultado de Mock().
    fallo = []  # Establece fallo con [] para preparar o registrar el estado de prueba.

    def ensamblar(asm):  # Define la función auxiliar ensamblar para preparar o comprobar el caso de prueba.
        iniciado.set()  # Activa el evento iniciado para comunicar la señal de sincronización.
        if not liberar.wait(5):  # Selecciona este caso cuando no se cumpla liberar.wait(5).
            raise ErrorEnsamblado("Tiempo agotado de prueba")  # Provoca el error ErrorEnsamblado('Tiempo agotado de prueba') para comprobar su tratamiento.
        if fallo:  # Selecciona este caso cuando fallo sea verdadero.
            raise ErrorEnsamblado("Fallo NASM simulado")  # Provoca el error ErrorEnsamblado('Fallo NASM simulado') para comprobar su tratamiento.
        return ResultadoCodigoObjeto(asm, objeto_ejemplo(), "listado de prueba", MAQUINA)  # Devuelve ResultadoCodigoObjeto(asm, objeto_ejemplo(), 'listado de prueba', MAQUINA) al llamador de la prueba.

    servicio.ensamblar.side_effect = ensamblar  # Establece servicio.ensamblar.side_effect con ensamblar para preparar o registrar el estado de prueba.
    ventana.flujo = FlujoCompilacion(servicio)  # Guarda en ventana.flujo el resultado de FlujoCompilacion(servicio).
    ventana.editor_codigo.setPlainText(FUENTE)  # Sustituye el texto de ventana.editor_codigo por FUENTE para simular la entrada del usuario.
    try:  # Protege las operaciones de prueba para ejecutar también su manejo de excepciones o limpieza.
        yield ventana, iniciado, liberar, fallo, servicio  # Entrega (ventana, iniciado, liberar, fallo, servicio) a la prueba y reanuda la limpieza después de ella.
    finally:  # Garantiza la limpieza o liberación de recursos aunque falle la comprobación.
        liberar.set()  # Activa el evento liberar para comunicar la señal de sincronización.
        if ventana._trabajo_ensamblado is not None:  # Selecciona este caso cuando ventana._trabajo_ensamblado no sea None (ausente).
            _, trabajo = ventana._trabajo_ensamblado  # Establece (_, trabajo) con ventana._trabajo_ensamblado para preparar o registrar el estado de prueba.
            trabajo._hilo.join(5)  # Espera hasta 5 a que el hilo trabajo._hilo finalice.
            ventana._recoger_ensamblado()  # Invoca ventana._recoger_ensamblado sin argumentos adicionales.


def _terminar(ventana, liberar):  # Completa la limpieza del ensamblado diferido antes de concluir la prueba.
    _, trabajo = ventana._trabajo_ensamblado  # Establece (_, trabajo) con ventana._trabajo_ensamblado para preparar o registrar el estado de prueba.
    liberar.set()  # Activa el evento liberar para comunicar la señal de sincronización.
    trabajo._hilo.join(5)  # Espera hasta 5 a que el hilo trabajo._hilo finalice.
    assert not trabajo._hilo.is_alive()  # Comprueba que no se cumpla estado activo del hilo trabajo._hilo.
    limite = monotonic() + 2  # Establece limite con monotonic() + 2 para preparar o registrar el estado de prueba.
    while ventana._trabajo_ensamblado is not None and monotonic() < limite:  # Repite el bloque mientras ventana._trabajo_ensamblado no sea None (ausente) y que monotonic() sea menor que limite.
        QTest.qWait(20)  # Deja que el temporizador real entregue la salida.
    assert ventana._trabajo_ensamblado is None  # Comprueba que ventana._trabajo_ensamblado sea exactamente None (ausente).


@pytest.mark.parametrize("localizado", [False, True])  # Parametriza la prueba para ejecutar cada caso de 'localizado' con los valores declarados.
def prueba_ensamblado_no_bloquea_ventana(ensamblado_lento, localizado, tmp_path):  # Define el caso de prueba: ensamblado no bloquea ventana.
    v, iniciado, liberar, _, servicio = ensamblado_lento  # Establece (v, iniciado, liberar, _, servicio) con ensamblado_lento para preparar o registrar el estado de prueba.
    if localizado:  # Selecciona este caso cuando localizado sea verdadero.
        control = ControlCierreInterfaz(v)  # Guarda en control el resultado de ControlCierreInterfaz(v).
        control._analizar_codigo()  # Invoca control._analizar_codigo sin argumentos adicionales.
    else:  # Selecciona el caso alternativo a la condición anterior.
        v._analizar_codigo()  # Invoca v._analizar_codigo sin argumentos adicionales.
    assert iniciado.wait(2)  # Comprueba que iniciado.wait(2) sea verdadero.
    panel = v.panel_resultados  # Establece panel con v.panel_resultados para preparar o registrar el estado de prueba.
    visor = panel.visor_codigo_objeto  # Establece visor con panel.visor_codigo_objeto para preparar o registrar el estado de prueba.
    r = panel.resultado_actual  # Establece r con panel.resultado_actual para preparar o registrar el estado de prueba.
    assert r.ensamblado_pendiente and not visor.boton_guardar.isEnabled()  # Comprueba que indicador de ensamblado pendiente de r sea verdadero y que no se cumpla estado habilitado de botón de guardar de visor.
    assert "NASM" in visor.etiqueta_estado.text()  # Comprueba que 'NASM' esté contenido en texto visible de etiqueta de estado de visor.
    assert len(r.subredes_vlsm) == 3 and panel.visor_optimizacion.boton_copiar.isEnabled()  # Comprueba que el número de elementos de subredes VLSM de r sea igual a 3 y que estado habilitado de botón de copiar de visor de optimización de panel sea verdadero.
    assert not panel.boton_analizar.isEnabled()  # Comprueba que no se cumpla estado habilitado de panel.boton_analizar.
    visor.selector_instruccion.setCurrentIndex(1)  # Selecciona el índice 1 en visor.selector_instruccion para probar esa vista o filtro.
    clave = visor.selector_instruccion.currentData()  # Guarda en clave el resultado de visor.selector_instruccion.currentData().
    assert visor.selector_instruccion.isEnabled() and clave is not None
    programa = visor.texto.toPlainText()
    assert "main:" in programa and "tnf_calcular_vlsm:" in programa
    v._analizar_codigo()  # No permite otra compilación mientras NASM trabaja.
    assert servicio.ensamblar.call_count == 1  # Comprueba que cantidad de llamadas de servicio.ensamblar sea igual a 1.
    _terminar(v, liberar)  # Invoca _terminar con v, liberar.
    assert not r.ensamblado_pendiente and r.codigo_objeto is not None  # Comprueba que no se cumpla indicador de ensamblado pendiente de r y que resultado del ensamblado de r no sea None (ausente).
    assert visor.boton_guardar.isEnabled() and panel.boton_analizar.isEnabled()  # Comprueba que estado habilitado de botón de guardar de visor sea verdadero y que estado habilitado de panel.boton_analizar sea verdadero.
    assert visor.selector_instruccion.currentData() == clave  # Comprueba que clave interna seleccionada en selector de procedencia de visor sea igual a clave.
    assert visor.texto.toPlainText() == programa
    ruta = tmp_path / "salida.obj"  # Establece ruta con tmp_path / 'salida.obj' para preparar o registrar el estado de prueba.
    visor.guardar_objeto(ruta)  # Exporta todos los bytes del COFF a ruta mediante el visor.
    assert ruta.read_bytes() == r.codigo_objeto.objeto  # Comprueba que bytes leídos de ruta sea igual a archivo COFF completo de resultado del ensamblado de r.


def prueba_edicion_descarta_objeto_tardio(ensamblado_lento):  # Define el caso de prueba: edicion descarta objeto tardio.
    v, iniciado, liberar, _, _ = ensamblado_lento  # Establece (v, iniciado, liberar, _, _) con ensamblado_lento para preparar o registrar el estado de prueba.
    v._analizar_codigo()  # Invoca v._analizar_codigo sin argumentos adicionales.
    assert iniciado.wait(2)  # Comprueba que iniciado.wait(2) sea verdadero.
    anterior = v.panel_resultados.resultado_actual  # Establece anterior con v.panel_resultados.resultado_actual para preparar o registrar el estado de prueba.
    # Incluso si el usuario restaura el mismo texto, el resultado fue invalidado.
    v.editor_codigo.setPlainText(FUENTE + "\n")  # Sustituye el texto de v.editor_codigo por FUENTE + '\n' para simular la entrada del usuario.
    v.editor_codigo.setPlainText(FUENTE)  # Sustituye el texto de v.editor_codigo por FUENTE para simular la entrada del usuario.
    _terminar(v, liberar)  # Invoca _terminar con v, liberar.
    assert v.panel_resultados.resultado_actual is None  # Comprueba que resultado activo de v.panel_resultados sea exactamente None (ausente).
    assert anterior.codigo_objeto is None  # Comprueba que resultado del ensamblado de anterior sea exactamente None (ausente).
    assert not v.panel_resultados.visor_codigo_objeto.boton_guardar.isEnabled()  # Comprueba que no se cumpla estado habilitado de botón de guardar de visor de código objeto de v.panel_resultados.
    assert v.panel_resultados.boton_analizar.isEnabled()  # Comprueba que estado habilitado de v.panel_resultados.boton_analizar sea verdadero.


def prueba_fallo_diferido_conserva_ensamblador(ensamblado_lento):  # Define el caso de prueba: fallo diferido conserva ensamblador.
    v, iniciado, liberar, fallo, _ = ensamblado_lento  # Establece (v, iniciado, liberar, fallo, _) con ensamblado_lento para preparar o registrar el estado de prueba.
    fallo.append(True)  # Agrega True a fallo para conservarlo durante la prueba.
    v._analizar_codigo()  # Invoca v._analizar_codigo sin argumentos adicionales.
    assert iniciado.wait(2)  # Comprueba que iniciado.wait(2) sea verdadero.
    _terminar(v, liberar)  # Invoca _terminar con v, liberar.
    r = v.panel_resultados.resultado_actual  # Establece r con v.panel_resultados.resultado_actual para preparar o registrar el estado de prueba.
    visor = v.panel_resultados.visor_codigo_objeto  # Establece visor con v.panel_resultados.visor_codigo_objeto para preparar o registrar el estado de prueba.
    assert r.codigo_objeto is None and not r.ensamblado_pendiente  # Comprueba que resultado del ensamblado de r sea exactamente None (ausente) y que no se cumpla indicador de ensamblado pendiente de r.
    assert r.fallo_etapa_posterior.etapa == "ensamblado"  # Comprueba que etapa de fallo técnico de una fase posterior de r sea igual a 'ensamblado'.
    assert visor.accion_copiar.isEnabled() and not visor.boton_guardar.isEnabled()  # Comprueba que estado habilitado de botón de copiar de visor sea verdadero y que no se cumpla estado habilitado de botón de guardar de visor.
    assert "Fallo NASM simulado" in visor.etiqueta_estado.text()  # Comprueba que 'Fallo NASM simulado' esté contenido en texto visible de etiqueta de estado de visor.


def prueba_cierre_detiene_consulta_sin_tocar_trabajador(ensamblado_lento):  # Define el caso de prueba: cierre detiene consulta sin tocar trabajador.
    v, iniciado, liberar, _, _ = ensamblado_lento  # Establece (v, iniciado, liberar, _, _) con ensamblado_lento para preparar o registrar el estado de prueba.
    v._analizar_codigo()  # Invoca v._analizar_codigo sin argumentos adicionales.
    assert iniciado.wait(2)  # Comprueba que iniciado.wait(2) sea verdadero.
    r, trabajo = v._trabajo_ensamblado  # Establece (r, trabajo) con v._trabajo_ensamblado para preparar o registrar el estado de prueba.
    try:  # Protege las operaciones de prueba para ejecutar también su manejo de excepciones o limpieza.
        v.cierre_autorizado = True  # Establece v.cierre_autorizado con True para preparar o registrar el estado de prueba.
        evento = QCloseEvent()  # Guarda en evento el resultado de QCloseEvent().
        v.closeEvent(evento)  # Invoca v.closeEvent con evento.
        assert evento.isAccepted() and not v._consulta_ensamblado.isActive()  # Comprueba que evento.isAccepted() sea verdadero y que no se cumpla v._consulta_ensamblado.isActive().
        assert v._trabajo_ensamblado is None  # Comprueba que v._trabajo_ensamblado sea exactamente None (ausente).
    finally:  # Garantiza la limpieza o liberación de recursos aunque falle la comprobación.
        liberar.set()  # Activa el evento liberar para comunicar la señal de sincronización.
        trabajo._hilo.join(5)  # Espera hasta 5 a que el hilo trabajo._hilo finalice.
    assert r.codigo_objeto is None  # Comprueba que resultado del ensamblado de r sea exactamente None (ausente).

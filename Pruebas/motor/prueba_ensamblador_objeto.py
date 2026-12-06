"""Pruebas del contrato COFF y del servicio de ensamblado."""  # Describe el objetivo del módulo de pruebas.
from pathlib import Path  # Importa Path para construir rutas temporales y localizar archivos del proyecto desde pathlib.
import shutil  # Importa shutil para localizar los ejecutables requeridos por las pruebas.
import struct  # Importa struct para construir o interpretar datos binarios de COFF.
import subprocess  # Importa subprocess para ejecutar procesos aislados y observar su código de salida.
import pytest  # Importa pytest para definir pruebas, parametrizaciones y excepciones esperadas.
from Motor.compilacion.codigo_objeto import extraer_codigo_maquina  # Importa extraer_codigo_maquina para comprobar los bytes de la sección .text desde Motor.compilacion.codigo_objeto.
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto, ErrorEnsamblado  # Importa EnsambladorObjeto para comprobar el servicio de generación COFF, ErrorEnsamblado para simular o comprobar fallos controlados de NASM desde Motor.compilacion.ensamblador_objeto.

ASM = "BITS 64\nsection .text\nglobal calcular_bloque\ncalcular_bloque:\n    mov eax, 64\n    ret\n"  # Establece ASM con 'BITS 64\nsection .text\nglobal calcular_bloque\ncalcular_bloque:\n mov eax, 64\n ret\n' para preparar o registrar el estado de prueba.
MAQUINA = bytes.fromhex("B840000000C3")  # Guarda en MAQUINA el resultado de bytes.fromhex('B840000000C3').


def objeto_ejemplo():  # Construye los datos COFF de referencia para probar la extracción y el guardado.
    # Objeto mínimo sintético para probar el lector, no una prueba de NASM.
    return (struct.pack("<HHIIIHH", 0x8664, 1, 0, 0, 0, 0, 0)  # Devuelve struct.pack('<HHIIIHH', 34404, 1, 0, 0, 0, 0, 0) + struct.pack('<8sIIIIIIHHI', b'.text', 0, 0, len(MAQUINA), 60, 0, 0, 0, 0, 1610612768) + MAQUINA al llamador de la prueba.
            + struct.pack("<8sIIIIIIHHI", b".text", 0, 0, len(MAQUINA), 60, 0, 0, 0, 0, 0x60000020)  # Incluye + struct.pack("<8sIIIIIIHHI", b".text", 0, 0, len(MAQUINA), 60, 0, 0, 0, 0, 0x60000020) en los datos o argumentos de la expresión iniciada en la línea 16.
            + MAQUINA)  # Incluye + MAQUINA) en los datos o argumentos de la expresión iniciada en la línea 16.


def prueba_extrae_text():  # Define el caso de prueba: extrae text.
    assert extraer_codigo_maquina(objeto_ejemplo()) == MAQUINA  # Comprueba que extraer_codigo_maquina(objeto_ejemplo()) sea igual a MAQUINA.


@pytest.mark.parametrize("objeto", [b"", objeto_ejemplo()[:19], b"\x4c\x01" + objeto_ejemplo()[2:], objeto_ejemplo()[:50], objeto_ejemplo()[:-1], objeto_ejemplo().replace(b".text", b".data")])  # Parametriza la prueba para ejecutar cada caso de 'objeto' con los valores declarados.
def prueba_rechaza_coff_invalido(objeto):  # Define el caso de prueba: rechaza coff invalido.
    with pytest.raises(ValueError):  # Entra en el contexto pytest.raises(ValueError) para comprobar el comportamiento indicado.
        extraer_codigo_maquina(objeto)  # Invoca extraer_codigo_maquina con objeto.


def prueba_falta_nasm(monkeypatch):  # Define el caso de prueba: falta nasm.
    monkeypatch.setattr(shutil, "which", lambda _: None)  # Sustituye temporalmente shutil.'which' por lambda _: None mediante monkeypatch.
    with pytest.raises(ErrorEnsamblado, match="NASM no"):  # Entra en el contexto pytest.raises(ErrorEnsamblado, match='NASM no') para comprobar el comportamiento indicado.
        EnsambladorObjeto().ensamblar(ASM)  # Invoca el servicio de ensamblado de EnsambladorObjeto() con ASM.


def prueba_error_nasm(monkeypatch):  # Define el caso de prueba: error nasm.
    monkeypatch.setattr(shutil, "which", lambda _: "nasm")  # Sustituye temporalmente shutil.'which' por lambda _: 'nasm' mediante monkeypatch.
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess(args, 1, "", "error"))  # Sustituye temporalmente subprocess.'run' por lambda *args, **kwargs: subprocess.CompletedProcess(args, 1, '', 'error') mediante monkeypatch.
    with pytest.raises(ErrorEnsamblado, match="código 1"):  # Entra en el contexto pytest.raises(ErrorEnsamblado, match='código 1') para comprobar el comportamiento indicado.
        EnsambladorObjeto().ensamblar(ASM)  # Invoca el servicio de ensamblado de EnsambladorObjeto() con ASM.


def prueba_timeout(monkeypatch):  # Define el caso de prueba: timeout.
    monkeypatch.setattr(shutil, "which", lambda _: "nasm")  # Sustituye temporalmente shutil.'which' por lambda _: 'nasm' mediante monkeypatch.
    def ejecutar(*args, **kwargs):  # Define la función auxiliar ejecutar para preparar o comprobar el caso de prueba.
        raise subprocess.TimeoutExpired(args, 30)  # Provoca el error subprocess.TimeoutExpired(args, 30) para comprobar su tratamiento.
    monkeypatch.setattr(subprocess, "run", ejecutar)  # Sustituye temporalmente subprocess.'run' por ejecutar mediante monkeypatch.
    with pytest.raises(ErrorEnsamblado):  # Entra en el contexto pytest.raises(ErrorEnsamblado) para comprobar el comportamiento indicado.
        EnsambladorObjeto().ensamblar(ASM)  # Invoca el servicio de ensamblado de EnsambladorObjeto() con ASM.


def prueba_servicio_y_limpieza(monkeypatch):  # Define el caso de prueba: servicio y limpieza.
    monkeypatch.setattr(shutil, "which", lambda _: "nasm")  # Sustituye temporalmente shutil.'which' por lambda _: 'nasm' mediante monkeypatch.
    carpetas = []  # Establece carpetas con [] para preparar o registrar el estado de prueba.
    def ejecutar(args, **kwargs):  # Define la función auxiliar ejecutar para preparar o comprobar el caso de prueba.
        assert args[1:3] == ["-f", "win64"]  # Comprueba que args en el índice 1:3 sea igual a ['-f', 'win64'].
        assert kwargs["timeout"] == 30  # Comprueba que kwargs en el índice 'timeout' sea igual a 30.
        assert Path(args[3]).read_text() == ASM  # Comprueba que texto leído de Path(args[3]) sea igual a ASM.
        carpetas.append(Path(kwargs["cwd"]))  # Agrega Path(kwargs['cwd']) a carpetas para conservarlo durante la prueba.
        Path(args[5]).write_bytes(objeto_ejemplo())  # Escribe los bytes de prueba objeto_ejemplo() en Path(args[5]).
        Path(args[7]).write_text("B840000000 C3", encoding="ascii")  # Escribe el contenido de prueba 'B840000000 C3' en Path(args[7]).
        return subprocess.CompletedProcess(args, 0, "", "")  # Devuelve subprocess.CompletedProcess(args, 0, '', '') al llamador de la prueba.
    monkeypatch.setattr(subprocess, "run", ejecutar)  # Sustituye temporalmente subprocess.'run' por ejecutar mediante monkeypatch.
    resultado = EnsambladorObjeto().ensamblar(ASM)  # Guarda en resultado el resultado de EnsambladorObjeto().ensamblar(ASM).
    assert resultado.codigo_maquina == MAQUINA  # Comprueba que bytes de la sección .text de resultado sea igual a MAQUINA.
    assert resultado.tamano_codigo == 6  # Comprueba que tamaño de .text de resultado sea igual a 6.
    assert resultado.tamano_objeto == len(objeto_ejemplo())  # Comprueba que tamaño total del COFF de resultado sea igual a el número de elementos de objeto_ejemplo().
    assert resultado.ensamblador == ASM  # Comprueba que texto ensamblador de resultado sea igual a ASM.
    assert resultado.listado == "B840000000 C3"  # Comprueba que listado NASM de resultado sea igual a 'B840000000 C3'.
    assert not carpetas[0].exists()  # Comprueba que no se cumpla existencia de carpetas en el índice 0.


@pytest.mark.skipif(not shutil.which("nasm"), reason="NASM no disponible")  # Omite la prueba cuando no se cumplen sus requisitos de plataforma o herramientas.
def prueba_nasm_real():  # Define el caso de prueba: nasm real.
    resultado = EnsambladorObjeto().ensamblar(ASM)  # Guarda en resultado el resultado de EnsambladorObjeto().ensamblar(ASM).
    assert resultado.codigo_maquina == MAQUINA  # Comprueba que bytes de la sección .text de resultado sea igual a MAQUINA.
    assert resultado.objeto[:2] == b"\x64\x86"  # Comprueba que archivo COFF completo de resultado en el índice :2 sea igual a b'd\x86'.
    assert "B840000000" in resultado.listado  # Comprueba que 'B840000000' esté contenido en listado NASM de resultado.
    assert resultado.tamano_objeto > resultado.tamano_codigo  # Comprueba que tamaño total del COFF de resultado sea mayor que tamaño de .text de resultado.


@pytest.mark.skipif(not shutil.which("nasm"), reason="NASM no disponible")  # Omite la prueba cuando no se cumplen sus requisitos de plataforma o herramientas.
def prueba_nasm_real_vlsm():  # Define el caso de prueba: nasm real vlsm.
    from Compilador.generador_codigo_objeto import GeneradorCodigoObjeto  # Importa GeneradorCodigoObjeto para traducir los triplos a ensamblador desde Compilador.generador_codigo_objeto.
    from Compilador.generador_triplos import GeneradorTriplos  # Importa GeneradorTriplos para producir el código intermedio original desde Compilador.generador_triplos.
    from Compilador.optimizador_local import OptimizadorLocal  # Importa OptimizadorLocal para obtener y verificar la representación optimizada desde Compilador.optimizador_local.
    from Motor.compilacion.modelos import BloqueRed  # Importa BloqueRed para representar una instrucción de red válida desde Motor.compilacion.modelos.

    original = GeneradorTriplos().generar([  # Guarda en original el resultado de GeneradorTriplos().generar([BloqueRed('192.168.1.0', '/24', [50, 30, 10], 'Oficina', 1)]).
        BloqueRed("192.168.1.0", "/24", [50, 30, 10], "Oficina", 1)  # Incluye BloqueRed("192.168.1.0", "/24", [50, 30, 10], "Oficina", 1) en los datos o argumentos de la expresión iniciada en la línea 90.
    ])  # Cierra la expresión iniciada en la línea 90.
    codigo = OptimizadorLocal().optimizar(original).codigo  # Establece codigo con OptimizadorLocal().optimizar(original).codigo para preparar o registrar el estado de prueba.
    resultado = EnsambladorObjeto().ensamblar(GeneradorCodigoObjeto().generar(codigo))  # Guarda en resultado el resultado de EnsambladorObjeto().ensamblar(GeneradorCodigoObjeto().generar(codigo)).
    assert resultado.objeto[:2] == b"\x64\x86"  # Comprueba que archivo COFF completo de resultado en el índice :2 sea igual a b'd\x86'.
    assert resultado.tamano_codigo > 6  # Comprueba que tamaño de .text de resultado sea mayor que 6.
    assert bytes.fromhex("41B940000000") in resultado.codigo_maquina  # Comprueba que bytes.fromhex('41B940000000') esté contenido en bytes de la sección .text de resultado.
    assert "tnf_calcular_vlsm" in resultado.listado  # Comprueba que 'tnf_calcular_vlsm' esté contenido en listado NASM de resultado.

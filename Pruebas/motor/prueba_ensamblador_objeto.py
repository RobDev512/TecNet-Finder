"""Pruebas del contrato COFF y del servicio de ensamblado."""
from pathlib import Path
import shutil
import struct
import subprocess
import pytest
from Motor.compilacion.codigo_objeto import extraer_codigo_maquina
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto, ErrorEnsamblado

ASM = "BITS 64\nsection .text\nglobal calcular_bloque\ncalcular_bloque:\n    mov eax, 64\n    ret\n"
MAQUINA = bytes.fromhex("B840000000C3")


def objeto_ejemplo():
    # Objeto mínimo sintético para probar el lector, no una prueba de NASM.
    return (struct.pack("<HHIIIHH", 0x8664, 1, 0, 0, 0, 0, 0)
            + struct.pack("<8sIIIIIIHHI", b".text", 0, 0, len(MAQUINA), 60, 0, 0, 0, 0, 0x60000020)
            + MAQUINA)


def prueba_extrae_text():
    assert extraer_codigo_maquina(objeto_ejemplo()) == MAQUINA


@pytest.mark.parametrize("objeto", [b"", objeto_ejemplo()[:19], b"\x4c\x01" + objeto_ejemplo()[2:], objeto_ejemplo()[:50], objeto_ejemplo()[:-1], objeto_ejemplo().replace(b".text", b".data")])
def prueba_rechaza_coff_invalido(objeto):
    with pytest.raises(ValueError):
        extraer_codigo_maquina(objeto)


def prueba_falta_nasm(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _: None)
    with pytest.raises(ErrorEnsamblado, match="NASM no"):
        EnsambladorObjeto().ensamblar(ASM)


def prueba_error_nasm(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _: "nasm")
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess(args, 1, "", "error"))
    with pytest.raises(ErrorEnsamblado, match="código 1"):
        EnsambladorObjeto().ensamblar(ASM)


def prueba_timeout(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _: "nasm")
    def ejecutar(*args, **kwargs):
        raise subprocess.TimeoutExpired(args, 30)
    monkeypatch.setattr(subprocess, "run", ejecutar)
    with pytest.raises(ErrorEnsamblado):
        EnsambladorObjeto().ensamblar(ASM)


def prueba_servicio_y_limpieza(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _: "nasm")
    carpetas = []
    def ejecutar(args, **kwargs):
        assert args[1:3] == ["-f", "win64"]
        assert kwargs["timeout"] == 30
        assert Path(args[3]).read_text() == ASM
        carpetas.append(Path(kwargs["cwd"]))
        Path(args[5]).write_bytes(objeto_ejemplo())
        Path(args[7]).write_text("B840000000 C3", encoding="ascii")
        return subprocess.CompletedProcess(args, 0, "", "")
    monkeypatch.setattr(subprocess, "run", ejecutar)
    resultado = EnsambladorObjeto().ensamblar(ASM)
    assert resultado.codigo_maquina == MAQUINA
    assert resultado.tamano_codigo == 6
    assert resultado.tamano_objeto == len(objeto_ejemplo())
    assert resultado.ensamblador == ASM
    assert resultado.listado == "B840000000 C3"
    assert not carpetas[0].exists()


@pytest.mark.skipif(not shutil.which("nasm"), reason="NASM no disponible")
def prueba_nasm_real():
    resultado = EnsambladorObjeto().ensamblar(ASM)
    assert resultado.codigo_maquina == MAQUINA
    assert resultado.objeto[:2] == b"\x64\x86"
    assert "B840000000" in resultado.listado
    assert resultado.tamano_objeto > resultado.tamano_codigo


@pytest.mark.skipif(not shutil.which("nasm"), reason="NASM no disponible")
def prueba_nasm_real_vlsm():
    from Compilador.generador_codigo_objeto import GeneradorCodigoObjeto
    from Compilador.generador_triplos import GeneradorTriplos
    from Compilador.optimizador_local import OptimizadorLocal
    from Motor.compilacion.modelos import BloqueRed

    original = GeneradorTriplos().generar([
        BloqueRed("192.168.1.0", "/24", [50, 30, 10], "Oficina", 1)
    ])
    codigo = OptimizadorLocal().optimizar(original).codigo
    resultado = EnsambladorObjeto().ensamblar(GeneradorCodigoObjeto().generar(codigo))
    assert resultado.objeto[:2] == b"\x64\x86"
    assert resultado.tamano_codigo > 6
    assert bytes.fromhex("41B940000000") in resultado.codigo_maquina
    assert "tnf_calcular_vlsm" in resultado.listado

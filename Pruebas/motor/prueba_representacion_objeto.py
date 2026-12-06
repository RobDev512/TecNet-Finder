"""Pruebas de presentación sin Qt; las direcciones provienen de .text."""
import json
from pathlib import Path
from string import Formatter

import pytest

from Interfaz.resultados.representacion_objeto import (
    origenes_asm, filas_listado, texto_maquina, formatear_asm,
)
from Compilador.generador_codigo_objeto import GeneradorCodigoObjeto
from Compilador.generador_triplos import GeneradorTriplos
from Compilador.optimizador_local import OptimizadorLocal
from Motor.compilacion.modelos import BloqueRed


MAQUINA = bytes.fromhex("41B940000000C3")
LISTADO = "  1 00000000 41B940000000  mov r9d, 64\n  2 00000006 C3 ret\n"


def prueba_origenes_asm_dos_redes():
    original = GeneradorTriplos().generar([
        BloqueRed("192.168.1.0", "/24", [50], "A", 2),
        BloqueRed("10.0.0.0", "/24", [30], "B", 4),
    ])
    opt = OptimizadorLocal().optimizar(original).codigo
    asm = GeneradorCodigoObjeto().generar(opt)
    grupos = origenes_asm(asm, opt.triplos)
    por_texto = {l.strip(): grupos[n] for n, l in enumerate(asm.splitlines(), 1)}
    assert por_texto["mov r9d, 64"] == (0, 2)
    assert por_texto["mov r9d, 32"] == (1, 4)
    assert por_texto["mov rax, 2"] is None
    assert por_texto["test rcx, rcx"] is None


def prueba_listado_coincide_con_bytes():
    assert filas_listado(LISTADO, MAQUINA) == [(1, 0, MAQUINA[:6]), (2, 6, b"\xc3")]


@pytest.mark.parametrize("listado", [LISTADO.replace("C3", "90"), LISTADO.replace("00000006", "00000007"), LISTADO.splitlines()[0], "listado no reconocido"])
def prueba_listado_inconsistente_no_se_fabrica(listado):
    assert filas_listado(listado, MAQUINA) is None


def prueba_bytes_en_hex_y_binario():
    assert texto_maquina(MAQUINA, "hex") == "00000000  41 B9 40 00 00 00 C3"
    assert texto_maquina(MAQUINA, "bin", [(2, 6, b"\xc3")]) == "00000006  11000011"
    assert texto_maquina(MAQUINA, "hex", []) == ""


def prueba_claves_nuevas_seis_idiomas():
    carpeta = Path(__file__).resolve().parents[2] / "Recursos" / "Idiomas"
    base = json.loads((carpeta / "es.json").read_text(encoding="utf-8"))
    claves = [k for k in base if k.startswith(("resultados.optimizacion.", "resultados.objeto."))]
    assert len(claves) == 19
    assert "resultados.objeto.ensamblando" in claves
    for idioma in ("es", "en", "pt", "fr", "de", "la"):
        datos = json.loads((carpeta / f"{idioma}.json").read_text(encoding="utf-8"))
        for clave in claves:
            assert datos[clave]
            campos = lambda s: {v for _, v, _, _ in Formatter().parse(s) if v}
            assert campos(datos[clave]) == campos(base[clave])


def prueba_formato_asm_conserva_etiquetas_y_comentarios():
    asm = ("BITS 64\nsection .text\nglobal tnf_calcular_vlsm\n"
           "tnf_calcular_vlsm:\n    ; Triplo 1: SOLICITUD mov rax\n"
           "    mov r8d, 0xC0A80100\n    lea rax, [r9 - 1]\n"
           "    jnz .error_red\n    mov dword [rcx + 8], eax\n"
           ".error_red:\n    ret\n")
    esperado = ("BITS 64\nSECTION .text\nGLOBAL tnf_calcular_vlsm\n"
                "tnf_calcular_vlsm:\n    ; Triplo 1: SOLICITUD mov rax\n"
                "    MOV R8D, 0xC0A80100\n    LEA RAX, [R9 - 1]\n"
                "    JNZ .error_red\n    MOV DWORD [RCX + 8], EAX\n"
                ".error_red:\n    RET\n")
    assert formatear_asm(asm) == esperado
    assert formatear_asm(esperado) == esperado
    assert formatear_asm("") == ""


def prueba_formato_listado_conserva_bytes_y_direcciones():
    listado = LISTADO.replace("41B940000000", "41b940000000")
    esperado = listado.replace("mov r9d", "MOV R9D").replace("ret", "RET")
    visible = formatear_asm(listado, listado=True)
    assert visible == esperado
    assert filas_listado(visible, MAQUINA) == filas_listado(listado, MAQUINA)

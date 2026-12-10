"""Pruebas de presentación sin Qt; las direcciones provienen de .text."""  # Describe el objetivo del módulo de pruebas.
import json  # Importa json para leer los datos serializados de las pruebas.
from pathlib import Path  # Importa Path para construir rutas temporales y localizar archivos del proyecto desde pathlib.
from string import Formatter  # Importa Formatter desde string.

import pytest  # Importa pytest para definir pruebas, parametrizaciones y excepciones esperadas.

from Interfaz.resultados.representacion_objeto import (  # Importa origenes_asm, filas_listado, texto_maquina, formatear_asm desde Interfaz.resultados.representacion_objeto.
    origenes_asm, filas_listado, texto_maquina, formatear_asm,  # Incorpora los nombres origenes_asm, filas_listado, texto_maquina, formatear_asm a la importación de Interfaz.resultados.representacion_objeto.
)  # Cierra la expresión iniciada en la línea 8.
from Compilador.generador_codigo_objeto import GeneradorCodigoObjeto  # Importa GeneradorCodigoObjeto para traducir los triplos a ensamblador desde Compilador.generador_codigo_objeto.
from Compilador.generador_triplos import GeneradorTriplos  # Importa GeneradorTriplos para producir el código intermedio original desde Compilador.generador_triplos.
from Compilador.optimizador_local import OptimizadorLocal  # Importa OptimizadorLocal para obtener y verificar la representación optimizada desde Compilador.optimizador_local.
from Motor.compilacion.modelos import BloqueRed  # Importa BloqueRed para representar una instrucción de red válida desde Motor.compilacion.modelos.


MAQUINA = bytes.fromhex("41B940000000C3")  # Guarda en MAQUINA el resultado de bytes.fromhex('41B940000000C3').
LISTADO = "  1 00000000 41B940000000  mov r9d, 64\n  2 00000006 C3 ret\n"  # Establece LISTADO con ' 1 00000000 41B940000000 mov r9d, 64\n 2 00000006 C3 ret\n' para preparar o registrar el estado de prueba.


def prueba_origenes_asm_dos_redes():  # Define el caso de prueba: origenes asm dos redes.
    original = GeneradorTriplos().generar([  # Guarda en original el resultado de GeneradorTriplos().generar([BloqueRed('192.168.1.0', '/24', [50], 'A', 2), BloqueRed('10.0.0.0', '/24', [30], 'B', 4)]).
        BloqueRed("192.168.1.0", "/24", [50], "A", 2),  # Incluye BloqueRed("192.168.1.0", "/24", [50], "A", 2) en los datos o argumentos de la expresión iniciada en la línea 22.
        BloqueRed("10.0.0.0", "/24", [30], "B", 4),  # Incluye BloqueRed("10.0.0.0", "/24", [30], "B", 4) en los datos o argumentos de la expresión iniciada en la línea 22.
    ])  # Cierra la expresión iniciada en la línea 22.
    opt = OptimizadorLocal().optimizar(original).codigo  # Establece opt con OptimizadorLocal().optimizar(original).codigo para preparar o registrar el estado de prueba.
    asm = GeneradorCodigoObjeto().generar(opt)  # Guarda en asm el resultado de GeneradorCodigoObjeto().generar(opt).
    grupos = origenes_asm(asm, opt.triplos)  # Guarda en grupos el resultado de origenes_asm(asm, opt.triplos).
    por_texto = {l.strip(): grupos[n] for n, l in enumerate(asm.splitlines(), 1)}  # Establece por_texto con {l.strip(): grupos[n] for n, l in enumerate(asm.splitlines(), 1)} para preparar o registrar el estado de prueba.
    assert por_texto["mov r9d, 64"] == (0, 2)  # Comprueba que por_texto en el índice 'mov r9d, 64' sea igual a (0, 2).
    assert por_texto["mov r9d, 32"] == (1, 4)  # Comprueba que por_texto en el índice 'mov r9d, 32' sea igual a (1, 4).
    assert por_texto["mov rax, 2"] is None  # Comprueba que por_texto en el índice 'mov rax, 2' sea exactamente None (ausente).
    assert por_texto["test rcx, rcx"] is None  # Comprueba que por_texto en el índice 'test rcx, rcx' sea exactamente None (ausente).


def prueba_listado_coincide_con_bytes():  # Define el caso de prueba: listado coincide con bytes.
    assert filas_listado(LISTADO, MAQUINA) == [(1, 0, MAQUINA[:6]), (2, 6, b"\xc3")]  # Comprueba que filas_listado(LISTADO, MAQUINA) sea igual a [(1, 0, MAQUINA[:6]), (2, 6, b'\xc3')].


@pytest.mark.parametrize("listado", [LISTADO.replace("C3", "90"), LISTADO.replace("00000006", "00000007"), LISTADO.splitlines()[0], "listado no reconocido"])  # Parametriza la prueba para ejecutar cada caso de 'listado' con los valores declarados.
def prueba_listado_inconsistente_no_se_fabrica(listado):  # Define el caso de prueba: listado inconsistente no se fabrica.
    assert filas_listado(listado, MAQUINA) is None  # Comprueba que filas_listado(listado, MAQUINA) sea exactamente None (ausente).


def prueba_bytes_en_hex_y_binario():  # Define el caso de prueba: bytes en hex y binario.
    assert texto_maquina(MAQUINA, "hex") == "00000000  41 B9 40 00 00 00 C3"  # Comprueba que texto_maquina(MAQUINA, 'hex') sea igual a '00000000 41 B9 40 00 00 00 C3'.
    assert texto_maquina(MAQUINA, "bin", [(2, 6, b"\xc3")]) == "00000006  11000011"  # Comprueba que texto_maquina(MAQUINA, 'bin', [(2, 6, b'\xc3')]) sea igual a '00000006 11000011'.
    assert texto_maquina(MAQUINA, "hex", []) == ""  # Comprueba que texto_maquina(MAQUINA, 'hex', []) sea igual a ''.


def prueba_claves_nuevas_seis_idiomas():  # Define el caso de prueba: claves nuevas seis idiomas.
    carpeta = Path(__file__).resolve().parents[2] / "Recursos" / "Idiomas"  # Establece carpeta con Path(__file__).resolve().parents[2] / 'Recursos' / 'Idiomas' para preparar o registrar el estado de prueba.
    base = json.loads((carpeta / "es.json").read_text(encoding="utf-8"))  # Guarda en base el resultado de json.loads((carpeta / 'es.json').read_text(encoding='utf-8')).
    claves = [k for k in base if k.startswith(("resultados.optimizacion.", "resultados.objeto."))]  # Establece claves con [k for k in base if k.startswith(('resultados.optimizacion.', 'resultados.objeto.'))] para preparar o registrar el estado de prueba.
    assert len(claves) == 21
    assert base["resultados.objeto.asm"] == "Ensamblador"
    assert "resultados.objeto.sasm" not in base
    assert "resultados.objeto.ensamblando" in claves  # Comprueba que 'resultados.objeto.ensamblando' esté contenido en claves.
    for idioma in ("es", "en", "pt", "fr", "de", "la"):  # Recorre ('es', 'en', 'pt', 'fr', 'de', 'la') y asigna cada elemento a idioma.
        datos = json.loads((carpeta / f"{idioma}.json").read_text(encoding="utf-8"))  # Guarda en datos el resultado de json.loads((carpeta / f'{idioma}.json').read_text(encoding='utf-8')).
        for clave in claves:  # Recorre claves y asigna cada elemento a clave.
            assert datos[clave]  # Comprueba que datos en el índice clave sea verdadero.
            campos = lambda s: {v for _, v, _, _ in Formatter().parse(s) if v}  # Establece campos con lambda s: {v for _, v, _, _ in Formatter().parse(s) if v} para preparar o registrar el estado de prueba.
            assert campos(datos[clave]) == campos(base[clave])  # Comprueba que campos(datos[clave]) sea igual a campos(base[clave]).


def prueba_formato_asm_conserva_etiquetas_y_comentarios():  # Define el caso de prueba: formato asm conserva etiquetas y comentarios.
    asm = ("BITS 64\nsection .text\nglobal tnf_calcular_vlsm\n"  # Prepara asm con los datos de prueba declarados en esta expresión.
           "tnf_calcular_vlsm:\n    ; Triplo 1: SOLICITUD mov rax\n"  # Incluye "tnf_calcular_vlsm:\n ; Triplo 1: SOLICITUD mov rax\n" en los datos o argumentos de la expresión iniciada en la línea 66.
           "    mov r8d, 0xC0A80100\n    lea rax, [r9 - 1]\n"  # Incluye " mov r8d, 0xC0A80100\n lea rax, [r9 - 1]\n" en los datos o argumentos de la expresión iniciada en la línea 66.
           "    jnz .error_red\n    mov dword [rcx + 8], eax\n"  # Incluye " jnz .error_red\n mov dword [rcx + 8], eax\n" en los datos o argumentos de la expresión iniciada en la línea 66.
           ".error_red:\n    ret\n")  # Incluye ".error_red:\n ret\n") en los datos o argumentos de la expresión iniciada en la línea 66.
    esperado = ("BITS 64\nSECTION .text\nGLOBAL tnf_calcular_vlsm\n"  # Prepara esperado con los datos de prueba declarados en esta expresión.
                "tnf_calcular_vlsm:\n    ; Triplo 1: SOLICITUD mov rax\n"  # Incluye "tnf_calcular_vlsm:\n ; Triplo 1: SOLICITUD mov rax\n" en los datos o argumentos de la expresión iniciada en la línea 71.
                "    MOV R8D, 0xC0A80100\n    LEA RAX, [R9 - 1]\n"  # Incluye " MOV R8D, 0xC0A80100\n LEA RAX, [R9 - 1]\n" en los datos o argumentos de la expresión iniciada en la línea 71.
                "    JNZ .error_red\n    MOV DWORD [RCX + 8], EAX\n"  # Incluye " JNZ .error_red\n MOV DWORD [RCX + 8], EAX\n" en los datos o argumentos de la expresión iniciada en la línea 71.
                ".error_red:\n    RET\n")  # Incluye ".error_red:\n RET\n") en los datos o argumentos de la expresión iniciada en la línea 71.
    assert formatear_asm(asm) == esperado  # Comprueba que formatear_asm(asm) sea igual a esperado.
    assert formatear_asm(esperado) == esperado  # Comprueba que formatear_asm(esperado) sea igual a esperado.
    assert formatear_asm("") == ""  # Comprueba que formatear_asm('') sea igual a ''.


def prueba_formato_listado_conserva_bytes_y_direcciones():  # Define el caso de prueba: formato listado conserva bytes y direcciones.
    listado = LISTADO.replace("41B940000000", "41b940000000")  # Guarda en listado el resultado de LISTADO.replace('41B940000000', '41b940000000').
    esperado = listado.replace("mov r9d", "MOV R9D").replace("ret", "RET")  # Guarda en esperado el resultado de listado.replace('mov r9d', 'MOV R9D').replace('ret', 'RET').
    visible = formatear_asm(listado, listado=True)  # Guarda en visible el resultado de formatear_asm(listado, listado=True).
    assert visible == esperado  # Comprueba que visible sea igual a esperado.
    assert filas_listado(visible, MAQUINA) == filas_listado(listado, MAQUINA)  # Comprueba que filas_listado(visible, MAQUINA) sea igual a filas_listado(listado, MAQUINA).

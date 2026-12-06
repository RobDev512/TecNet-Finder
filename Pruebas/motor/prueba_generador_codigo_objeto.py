"""Pruebas del generador escrito manualmente; no requieren NASM."""  # Describe el objetivo del módulo de pruebas.
import pytest  # Importa pytest para definir pruebas, parametrizaciones y excepciones esperadas.
from Compilador.generador_codigo_objeto import GeneradorCodigoObjeto  # Importa GeneradorCodigoObjeto para traducir los triplos a ensamblador desde Compilador.generador_codigo_objeto.
from Compilador.generador_triplos import GeneradorTriplos  # Importa GeneradorTriplos para producir el código intermedio original desde Compilador.generador_triplos.
from Compilador.optimizador_local import OptimizadorLocal  # Importa OptimizadorLocal para obtener y verificar la representación optimizada desde Compilador.optimizador_local.
from Motor.compilacion.modelos import BloqueRed  # Importa BloqueRed para representar una instrucción de red válida desde Motor.compilacion.modelos.
from Motor.compilacion.triplos import ReferenciaTriplo, ResultadoIntermedio  # Importa ReferenciaTriplo para construir dependencias entre operaciones, ResultadoIntermedio para construir secuencias de triplos de prueba desde Motor.compilacion.triplos.


def optimizar(bloques):  # Prepara triplos optimizados para las pruebas del generador.
    return OptimizadorLocal().optimizar(GeneradorTriplos().generar(bloques)).codigo  # Devuelve OptimizadorLocal().optimizar(GeneradorTriplos().generar(bloques)).codigo al llamador de la prueba.


@pytest.mark.parametrize("hosts", [1, 2, 3, 6, 7, 30, 31, 50, 62, 63, 16777214])  # Parametriza la prueba para ejecutar cada caso de 'hosts' con los valores declarados.
def prueba_tamano_y_traduccion(hosts):  # Define el caso de prueba: tamano y traduccion.
    codigo = optimizar([BloqueRed("10.0.0.0", "/8", [hosts], None, 1)])  # Guarda en codigo el resultado de optimizar([BloqueRed('10.0.0.0', '/8', [hosts], None, 1)]).
    anterior = codigo.triplos  # Establece anterior con codigo.triplos para preparar o registrar el estado de prueba.
    texto = GeneradorCodigoObjeto().generar(codigo)  # Guarda en texto el resultado de GeneradorCodigoObjeto().generar(codigo).
    assert codigo.triplos == anterior  # Comprueba que secuencia de triplos de codigo sea igual a anterior.
    assert f"mov r9d, {1 << (hosts + 1).bit_length()}\n" in texto  # Comprueba que f'mov r9d, {1 << (hosts + 1).bit_length()}\n' esté contenido en texto.
    assert f"mov dword [rcx + 12], {hosts}\n" in texto  # Comprueba que f'mov dword [rcx + 12], {hosts}\n' esté contenido en texto.
    assert "bsr eax, r9d" in texto  # Comprueba que 'bsr eax, r9d' esté contenido en texto.
    assert "lea r10, [r8 + r9 - 1]" in texto  # Comprueba que 'lea r10, [r8 + r9 - 1]' esté contenido en texto.
    assert "mov rax, 1\n" in texto  # Comprueba que 'mov rax, 1\n' esté contenido en texto.
    assert "cmp rdx, 1\n" in texto  # Comprueba que 'cmp rdx, 1\n' esté contenido en texto.
    assert "global tnf_calcular_vlsm" in texto  # Comprueba que 'global tnf_calcular_vlsm' esté contenido en texto.


def prueba_varias_redes_y_orden():  # Define el caso de prueba: varias redes y orden.
    codigo = optimizar([BloqueRed("192.168.1.0", "/24", [10, 50, 30], None, 1),  # Guarda en codigo el resultado de optimizar([BloqueRed('192.168.1.0', '/24', [10, 50, 30], None, 1), BloqueRed('172.16.0.0', '/16', [1000, 1000], None, 2)]).
                       BloqueRed("172.16.0.0", "/16", [1000, 1000], None, 2)])  # Incluye BloqueRed("172.16.0.0", "/16", [1000, 1000], None, 2)]) en los datos o argumentos de la expresión iniciada en la línea 30.
    texto = GeneradorCodigoObjeto().generar(codigo)  # Guarda en texto el resultado de GeneradorCodigoObjeto().generar(codigo).
    assert texto.count("mov r8d,") == 2  # Comprueba que texto.count('mov r8d,') sea igual a 2.
    assert texto.count("add rcx, 16") == 5  # Comprueba que texto.count('add rcx, 16') sea igual a 5.
    assert texto.index("mov r9d, 64\n") < texto.index("mov r9d, 32\n") < texto.index("mov r9d, 16\n")  # Comprueba que texto.index('mov r9d, 64\n') sea menor que texto.index('mov r9d, 32\n') sea menor que texto.index('mov r9d, 16\n').
    assert "mov rax, 5\n" in texto  # Comprueba que 'mov rax, 5\n' esté contenido en texto.
    assert all(f"Triplo {t.indice}: {t.operador}" in texto for t in codigo.triplos)  # Comprueba que se cumplan todas las condiciones del recorrido (f'Triplo {t.indice}: {t.operador}' in texto for t in codigo.triplos).


def prueba_vacio():  # Define el caso de prueba: vacio.
    texto = GeneradorCodigoObjeto().generar(ResultadoIntermedio())  # Guarda en texto el resultado de GeneradorCodigoObjeto().generar(ResultadoIntermedio()).
    assert "mov rax, 0\n" in texto  # Comprueba que 'mov rax, 0\n' esté contenido en texto.
    assert "test rcx, rcx" not in texto  # Comprueba que 'test rcx, rcx' no esté contenido en texto.


def prueba_rechaza_original():  # Define el caso de prueba: rechaza original.
    codigo = GeneradorTriplos().generar([BloqueRed("192.168.1.0", "/24", [50], None, 1)])  # Guarda en codigo el resultado de GeneradorTriplos().generar([BloqueRed('192.168.1.0', '/24', [50], None, 1)]).
    with pytest.raises(ValueError):  # Entra en el contexto pytest.raises(ValueError) para comprobar el comportamiento indicado.
        GeneradorCodigoObjeto().generar(codigo)  # Genera la representación de salida de codigo mediante GeneradorCodigoObjeto().


@pytest.mark.parametrize("tamano", [32, 52, 128])  # Parametriza la prueba para ejecutar cada caso de 'tamano' con los valores declarados.
def prueba_rechaza_constante_incorrecta(tamano):  # Define el caso de prueba: rechaza constante incorrecta.
    codigo = ResultadoIntermedio()  # Guarda en codigo el resultado de ResultadoIntermedio().
    codigo.agregar("INICIAR_RED", "192.168.1.0", "/24")  # Inserta un triplo 'INICIAR_RED' con los operandos '192.168.1.0', '/24' en codigo.
    codigo.agregar("SOLICITUD", 50, tamano)  # Inserta un triplo 'SOLICITUD' con los operandos 50, tamano en codigo.
    codigo.agregar("ASIGNAR_VLSM", ReferenciaTriplo(0), ReferenciaTriplo(1))  # Inserta un triplo 'ASIGNAR_VLSM' con los operandos ReferenciaTriplo(0), ReferenciaTriplo(1) en codigo.
    codigo.agregar("SIGUIENTE_CURSOR", ReferenciaTriplo(2))  # Inserta un triplo 'SIGUIENTE_CURSOR' con los operandos ReferenciaTriplo(2) en codigo.
    with pytest.raises(ValueError):  # Entra en el contexto pytest.raises(ValueError) para comprobar el comportamiento indicado.
        GeneradorCodigoObjeto().generar(codigo)  # Genera la representación de salida de codigo mediante GeneradorCodigoObjeto().


def prueba_rechaza_referencia_incorrecta():  # Define el caso de prueba: rechaza referencia incorrecta.
    codigo = ResultadoIntermedio()  # Guarda en codigo el resultado de ResultadoIntermedio().
    codigo.agregar("INICIAR_RED", "192.168.1.0", "/24")  # Inserta un triplo 'INICIAR_RED' con los operandos '192.168.1.0', '/24' en codigo.
    codigo.agregar("SOLICITUD", 50, 64)  # Inserta un triplo 'SOLICITUD' con los operandos 50, 64 en codigo.
    codigo.agregar("ASIGNAR_VLSM", ReferenciaTriplo(1), ReferenciaTriplo(1))  # Inserta un triplo 'ASIGNAR_VLSM' con los operandos ReferenciaTriplo(1), ReferenciaTriplo(1) en codigo.
    codigo.agregar("SIGUIENTE_CURSOR", ReferenciaTriplo(2))  # Inserta un triplo 'SIGUIENTE_CURSOR' con los operandos ReferenciaTriplo(2) en codigo.
    with pytest.raises(ValueError):  # Entra en el contexto pytest.raises(ValueError) para comprobar el comportamiento indicado.
        GeneradorCodigoObjeto().generar(codigo)  # Genera la representación de salida de codigo mediante GeneradorCodigoObjeto().


@pytest.mark.parametrize("red,mascara", [("10.0.0.0", "/7"), ("192.168.1.1", "/24"), ("192.168.1.0", "/31")])  # Parametriza la prueba para ejecutar cada caso de 'red,mascara' con los valores declarados.
def prueba_rechaza_red_invalida(red, mascara):  # Define el caso de prueba: rechaza red invalida.
    codigo = ResultadoIntermedio()  # Guarda en codigo el resultado de ResultadoIntermedio().
    codigo.agregar("INICIAR_RED", red, mascara)  # Inserta un triplo 'INICIAR_RED' con los operandos red, mascara en codigo.
    with pytest.raises(ValueError):  # Entra en el contexto pytest.raises(ValueError) para comprobar el comportamiento indicado.
        GeneradorCodigoObjeto().generar(codigo)  # Genera la representación de salida de codigo mediante GeneradorCodigoObjeto().

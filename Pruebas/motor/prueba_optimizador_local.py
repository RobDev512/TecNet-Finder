# Pruebas del optimizador local de TecNet Finder.
import pytest  # Importa pytest para definir pruebas, parametrizaciones y excepciones esperadas.

from Compilador.generador_triplos import GeneradorTriplos  # Importa GeneradorTriplos para producir el código intermedio original desde Compilador.generador_triplos.
from Compilador.optimizador_local import OptimizadorLocal  # Importa OptimizadorLocal para obtener y verificar la representación optimizada desde Compilador.optimizador_local.
from Motor.compilacion.interprete_triplos import InterpreteTriplos  # Importa InterpreteTriplos para evaluar las operaciones y sus referencias desde Motor.compilacion.interprete_triplos.
from Motor.compilacion.modelos import BloqueRed  # Importa BloqueRed para representar una instrucción de red válida desde Motor.compilacion.modelos.
from Motor.compilacion.triplos import OrigenTriplo, ReferenciaTriplo, ResultadoIntermedio  # Importa OrigenTriplo para comprobar la procedencia de cada operación, ReferenciaTriplo para construir dependencias entre operaciones, ResultadoIntermedio para construir secuencias de triplos de prueba desde Motor.compilacion.triplos.


def comprobar(bloques):  # Define la comprobación común de valores, referencias y estadísticas de los resultados.
    original = GeneradorTriplos().generar(bloques)  # Genera los triplos originales de los bloques recibidos antes de aplicar OPT001.
    anteriores = original.triplos  # Conserva una instantánea inmutable de la secuencia original para detectar modificaciones.
    resultado = OptimizadorLocal().optimizar(original)  # Ejecuta la optimización local sobre la representación que se acaba de generar.
    assert original.triplos == anteriores  # Comprueba que la secuencia original se haya conservado íntegra.
    assert resultado.codigo is not original  # Exige que el código optimizado sea una colección independiente, no la misma instancia.
    cantidad = sum(len(b.cantidades_hosts) for b in bloques)  # Cuenta todas las solicitudes HOSTS de las redes que se utilizarán para calcular las estadísticas esperadas.
    assert len(resultado.cambios) == cantidad  # Comprueba que se aplique una transformación por cada solicitud válida.
    assert resultado.cantidad_original == len(bloques) + 7 * cantidad  # Exige un triplo de inicio por red y siete triplos originales por solicitud.
    assert resultado.cantidad_optimizada == len(bloques) + 3 * cantidad  # Exige un triplo de inicio por red y tres triplos optimizados por solicitud.
    assert resultado.instrucciones_eliminadas == 4 * cantidad  # Comprueba que el plegado elimine exactamente cuatro instrucciones por solicitud.

    interprete = InterpreteTriplos()  # Crea el intérprete que calculará los valores de ambas representaciones.
    antes = interprete.ejecutar(original)  # Evalúa el código original para disponer de una referencia semántica.
    despues = interprete.ejecutar(resultado.codigo)  # Evalúa el código optimizado para comprobar que produce los mismos resultados retenidos.
    assert set(resultado.correspondencia.values()) == set(despues.valores)  # Comprueba que la correspondencia cubra todos los índices de la ejecución optimizada.
    for viejo, nuevo in resultado.correspondencia.items():  # Recorre los pares de índices original y nuevo que quedaron registrados.
        assert antes.valores[viejo] == despues.valores[nuevo]  # Exige igualdad de valores antes y después del plegado.
        assert anteriores[viejo].origen == resultado.codigo.triplos[nuevo].origen  # Exige que el origen del triplo retenido se mantenga aunque cambie su numeración.
    for cambio in resultado.cambios:  # Recorre cada transformación OPT001 que informó el optimizador.
        assert cambio.codigo == "OPT001"  # Verifica que la transformación se identifique mediante el código OPT001.
        assert len(cambio.indices_originales) == 5  # Exige que la transformación describa las cinco instrucciones originales del patrón.
        triplo = resultado.codigo.triplos[cambio.indice_optimizado]  # Recupera el triplo que reemplazó a las cinco instrucciones originales.
        assert triplo.operador == "SOLICITUD"  # Comprueba que el reemplazo conserve el operador SOLICITUD.
        assert triplo.argumento1 == cambio.hosts  # Comprueba que el primer operando conserve la cantidad de hosts.
        assert triplo.argumento2 == cambio.tamano_bloque  # Comprueba que el segundo operando sea el tamaño de bloque precalculado.
        assert cambio.tamano_bloque == 1 << (cambio.hosts + 1).bit_length()  # Contrasta el resultado del plegado con una fórmula entera independiente basada en bit_length.
        assert all(i not in resultado.correspondencia for i in cambio.indices_originales[:-1])  # Verifica que los cuatro resultados aritméticos eliminados ya no tengan entradas en el mapa de correspondencia.
    return resultado  # Devuelve la optimización verificada para que otras pruebas puedan reutilizarla.


@pytest.mark.parametrize("hosts", [1, 2, 3, 6, 7, 14, 15, 30, 31, 50, 62, 63, 16777214])  # Parametriza la prueba para ejecutar cada caso de 'hosts' con los valores declarados.
def prueba_equivalencia_hosts(hosts):  # Prueba la equivalencia en tamaños situados cerca de potencias de dos y en el máximo de hosts permitido.
    comprobar([BloqueRed("10.0.0.0", "/8", [hosts], "Prueba", 1)])  # Invoca comprobar con [BloqueRed('10.0.0.0', '/8', [hosts], 'Prueba', 1)].


def prueba_varias_redes_y_hosts_repetidos():  # Comprueba que el optimizador conserve el orden y procedencia de solicitudes repetidas entre distintas redes.
    comprobar([  # Invoca comprobar con [BloqueRed('192.168.1.0', '/24', [10, 50, 20, 20], 'Oficina', 1), BloqueRed('172.16.0.0', '/16', [1000, 500, 30], 'Laboratorio', 2)].
        BloqueRed("192.168.1.0", "/24", [10, 50, 20, 20], "Oficina", 1),  # Incluye BloqueRed("192.168.1.0", "/24", [10, 50, 20, 20], "Oficina", 1) en los datos o argumentos de la expresión iniciada en la línea 48.
        BloqueRed("172.16.0.0", "/16", [1000, 500, 30], "Laboratorio", 2),  # Incluye BloqueRed("172.16.0.0", "/16", [1000, 500, 30], "Laboratorio", 2) en los datos o argumentos de la expresión iniciada en la línea 48.
    ])  # Cierra la expresión iniciada en la línea 48.


def prueba_vacio():  # Comprueba el caso límite de una representación intermedia vacía.
    resultado = OptimizadorLocal().optimizar(ResultadoIntermedio())  # Guarda en resultado el resultado de OptimizadorLocal().optimizar(ResultadoIntermedio()).
    assert resultado.codigo.triplos == ()  # Comprueba que secuencia de triplos de resultado.codigo sea igual a ().
    assert resultado.cambios == ()  # Comprueba que transformaciones aplicadas de resultado sea igual a ().
    assert resultado.correspondencia == {}  # Comprueba que mapa de índices originales a optimizados de resultado sea igual a {}.
    assert resultado.instrucciones_eliminadas == 0  # Comprueba que cantidad de triplos eliminados de resultado sea igual a 0.


def prueba_idempotencia():  # Comprueba que ejecutar el optimizador dos veces no elimine nuevas instrucciones ni modifique el resultado.
    primero = comprobar([BloqueRed("192.168.1.0", "/24", [50, 30], None, 1)])  # Guarda en primero el resultado de comprobar([BloqueRed('192.168.1.0', '/24', [50, 30], None, 1)]).
    segundo = OptimizadorLocal().optimizar(primero.codigo)  # Guarda en segundo el resultado de OptimizadorLocal().optimizar(primero.codigo).
    assert segundo.codigo.triplos == primero.codigo.triplos  # Comprueba que secuencia de triplos de segundo.codigo sea igual a secuencia de triplos de primero.codigo.
    assert segundo.cambios == ()  # Comprueba que transformaciones aplicadas de segundo sea igual a ().
    assert segundo.instrucciones_eliminadas == 0  # Comprueba que cantidad de triplos eliminados de segundo sea igual a 0.


def cadena(suma_extra=2, origen_distinto=False):  # Construye una secuencia candidata a OPT001 para probar patrones y procedencias alteradas.
    codigo = ResultadoIntermedio()  # Guarda en codigo el resultado de ResultadoIntermedio().
    origen = OrigenTriplo(1, 0, 0)  # Guarda en origen el resultado de OrigenTriplo(1, 0, 0).
    codigo.agregar("+", 50, suma_extra, origen=origen)  # Inserta un triplo '+' con los operandos 50, suma_extra en codigo.
    codigo.agregar("LOG2", ReferenciaTriplo(0), origen=origen)  # Inserta un triplo 'LOG2' con los operandos ReferenciaTriplo(0) en codigo.
    codigo.agregar("CEIL", ReferenciaTriplo(1), origen=origen)  # Inserta un triplo 'CEIL' con los operandos ReferenciaTriplo(1) en codigo.
    codigo.agregar("^", 2, ReferenciaTriplo(2), origen=origen)  # Inserta un triplo '^' con los operandos 2, ReferenciaTriplo(2) en codigo.
    codigo.agregar("SOLICITUD", 50, ReferenciaTriplo(3),  # Inserta un triplo 'SOLICITUD' con los operandos 50, ReferenciaTriplo(3) en codigo.
                   origen=OrigenTriplo(2, 0, 0) if origen_distinto else origen)  # Configura los argumentos de esta llamada: origen=OrigenTriplo(2, 0, 0) if origen_distinto else origen).
    return codigo  # Devuelve codigo al llamador de la prueba.


@pytest.mark.parametrize("indice", [0, 3])  # Parametriza la prueba para ejecutar cada caso de 'indice' con los valores declarados.
def prueba_no_elimina_calculo_con_uso_adicional(indice):  # Comprueba que el optimizador no elimine operaciones aritméticas que todavía tienen consumidores adicionales.
    codigo = cadena()  # Guarda en codigo el resultado de cadena().
    codigo.agregar("+", ReferenciaTriplo(indice), 1)  # Inserta un triplo '+' con los operandos ReferenciaTriplo(indice), 1 en codigo.
    resultado = OptimizadorLocal().optimizar(codigo)  # Guarda en resultado el resultado de OptimizadorLocal().optimizar(codigo).
    assert resultado.codigo.triplos == codigo.triplos  # Comprueba que secuencia de triplos de resultado.codigo sea igual a secuencia de triplos de codigo.
    assert resultado.cambios == ()  # Comprueba que transformaciones aplicadas de resultado sea igual a ().


def prueba_no_modifica_patron_distinto():  # Comprueba que un patrón parecido pero con una suma distinta no se pliegue como si fuera OPT001.
    codigo = cadena(suma_extra=20)  # Guarda en codigo el resultado de cadena(suma_extra=20).
    resultado = OptimizadorLocal().optimizar(codigo)  # Guarda en resultado el resultado de OptimizadorLocal().optimizar(codigo).
    assert resultado.codigo.triplos == codigo.triplos  # Comprueba que secuencia de triplos de resultado.codigo sea igual a secuencia de triplos de codigo.
    assert resultado.cambios == ()  # Comprueba que transformaciones aplicadas de resultado sea igual a ().
    with pytest.raises(ValueError, match="tamaño de bloque incorrecto"):  # Entra en el contexto pytest.raises(ValueError, match='tamaño de bloque incorrecto') para comprobar el comportamiento indicado.
        InterpreteTriplos().ejecutar(resultado.codigo)  # Interpreta resultado.codigo para comprobar sus resultados.


def prueba_no_mezcla_origenes():  # Comprueba que no se combinen triplos pertenecientes a instrucciones de origen diferentes.
    codigo = cadena(origen_distinto=True)  # Guarda en codigo el resultado de cadena(origen_distinto=True).
    resultado = OptimizadorLocal().optimizar(codigo)  # Guarda en resultado el resultado de OptimizadorLocal().optimizar(codigo).
    assert resultado.codigo.triplos == codigo.triplos  # Comprueba que secuencia de triplos de resultado.codigo sea igual a secuencia de triplos de codigo.
    assert resultado.cambios == ()  # Comprueba que transformaciones aplicadas de resultado sea igual a ().


def prueba_remapea_referencia_a_solicitud():  # Comprueba que las referencias de asignaciones y cursores se ajusten a los nuevos índices tras optimizar.
    codigo = GeneradorTriplos().generar([  # Guarda en codigo el resultado de GeneradorTriplos().generar([BloqueRed('192.168.1.0', '/24', [50, 30], None, 1)]).
        BloqueRed("192.168.1.0", "/24", [50, 30], None, 1)  # Incluye BloqueRed("192.168.1.0", "/24", [50, 30], None, 1) en los datos o argumentos de la expresión iniciada en la línea 108.
    ])  # Cierra la expresión iniciada en la línea 108.
    resultado = OptimizadorLocal().optimizar(codigo)  # Guarda en resultado el resultado de OptimizadorLocal().optimizar(codigo).
    assert resultado.codigo.triplos[2].argumento2 == ReferenciaTriplo(1)  # Comprueba que segundo operando de secuencia de triplos de resultado.codigo en el índice 2 sea igual a ReferenciaTriplo(1).
    assert resultado.codigo.triplos[5].argumento1 == ReferenciaTriplo(3)  # Comprueba que primer operando de secuencia de triplos de resultado.codigo en el índice 5 sea igual a ReferenciaTriplo(3).
    assert resultado.codigo.triplos[5].argumento2 == ReferenciaTriplo(4)  # Comprueba que segundo operando de secuencia de triplos de resultado.codigo en el índice 5 sea igual a ReferenciaTriplo(4).

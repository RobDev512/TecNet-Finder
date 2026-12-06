"""Integración de optimización y objeto desde código fuente TNF."""  # Describe el objetivo del módulo de pruebas.
import shutil  # Importa shutil para localizar los ejecutables requeridos por las pruebas.
from unittest.mock import Mock  # Importa Mock para sustituir dependencias externas por servicios controlados desde unittest.mock.

import pytest  # Importa pytest para definir pruebas, parametrizaciones y excepciones esperadas.

from Compilador.generador_codigo_objeto import GeneradorCodigoObjeto  # Importa GeneradorCodigoObjeto para traducir los triplos a ensamblador desde Compilador.generador_codigo_objeto.
from Compilador.generador_triplos import GeneradorTriplos  # Importa GeneradorTriplos para producir el código intermedio original desde Compilador.generador_triplos.
from Compilador.optimizador_local import OptimizadorLocal  # Importa OptimizadorLocal para obtener y verificar la representación optimizada desde Compilador.optimizador_local.
from Motor.compilacion import flujo_compilacion as modulo  # Importa flujo_compilacion desde Motor.compilacion.
from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto, extraer_codigo_maquina  # Importa ResultadoCodigoObjeto para construir o comprobar una salida de ensamblado, extraer_codigo_maquina para comprobar los bytes de la sección .text desde Motor.compilacion.codigo_objeto.
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto, ErrorEnsamblado  # Importa EnsambladorObjeto para comprobar el servicio de generación COFF, ErrorEnsamblado para simular o comprobar fallos controlados de NASM desde Motor.compilacion.ensamblador_objeto.
from Motor.compilacion.flujo_compilacion import FlujoCompilacion  # Importa FlujoCompilacion para probar las etapas a partir del DSL desde Motor.compilacion.flujo_compilacion.
from Redes.calculadora_vlsm import ErrorCalculoVLSM  # Importa ErrorCalculoVLSM desde Redes.calculadora_vlsm.

FUENTE = "IP 192.168.1.0 MASK /24 HOSTS 50,30,10 NAME Oficina"  # Establece FUENTE con 'IP 192.168.1.0 MASK /24 HOSTS 50,30,10 NAME Oficina' para preparar o registrar el estado de prueba.


def servicio_simulado():  # Crea un servicio de NASM simulado para probar el contrato del flujo sin depender del ejecutable.
    # Prueba el contrato de integración, no la codificación binaria real.
    servicio = Mock(spec=EnsambladorObjeto)  # Guarda en servicio el resultado de Mock(spec=EnsambladorObjeto).
    servicio.ensamblar.side_effect = lambda texto: ResultadoCodigoObjeto(  # Establece servicio.ensamblar.side_effect con lambda texto: ResultadoCodigoObjeto(texto, b'objeto simulado', 'listado simulado', b'\xc3') para preparar o registrar el estado de prueba.
        texto, b"objeto simulado", "listado simulado", b"\xc3"  # Incluye texto, b"objeto simulado", "listado simulado", b"\xc3" en los datos o argumentos de la expresión iniciada en la línea 22.
    )  # Cierra la expresión iniciada en la línea 22.
    return servicio  # Devuelve servicio al llamador de la prueba.


def prueba_flujo_completo():  # Define el caso de prueba: flujo completo.
    servicio = servicio_simulado()  # Guarda en servicio el resultado de servicio_simulado().
    r = FlujoCompilacion(servicio).analizar(FUENTE)  # Guarda en r el resultado de FlujoCompilacion(servicio).analizar(FUENTE).
    assert not r.tiene_errores  # Comprueba que no se cumpla indicador de errores de r.
    assert r.fallo_etapa_posterior is None  # Comprueba que fallo técnico de una fase posterior de r sea exactamente None (ausente).
    assert len(r.codigo_intermedio.triplos) == 22  # Comprueba que el número de elementos de secuencia de triplos de código intermedio original de r sea igual a 22.
    assert r.optimizacion.cantidad_optimizada == 10  # Comprueba que cantidad de triplos optimizados de resultado de optimización de r sea igual a 10.
    assert r.optimizacion.instrucciones_eliminadas == 12  # Comprueba que cantidad de triplos eliminados de resultado de optimización de r sea igual a 12.
    assert r.optimizacion.codigo is not r.codigo_intermedio  # Comprueba que r.optimizacion.codigo no sea código intermedio original de r.
    assert r.ejecucion_optimizada is not r.ejecucion_intermedia  # Comprueba que ejecución optimizada de r no sea ejecución intermedia original de r.
    assert r.ensamblador == r.codigo_objeto.ensamblador  # Comprueba que texto ensamblador de r sea igual a texto ensamblador de resultado del ensamblado de r.
    servicio.ensamblar.assert_called_once_with(r.ensamblador)  # Comprueba que servicio.ensamblar se invocó una sola vez con r.ensamblador.
    assert "mov rax, 3\n" in r.ensamblador  # Comprueba que 'mov rax, 3\n' esté contenido en texto ensamblador de r.
    assert len(r.subredes_vlsm) == 3  # Comprueba que el número de elementos de subredes VLSM de r sea igual a 3.


@pytest.mark.parametrize("fuente", [FUENTE,  # Parametriza la prueba para ejecutar cada caso de 'fuente' con los valores declarados.
    "IP 10.0.0.0 MASK /8 HOSTS 16777214",  # Completa la parametrización o requisitos del decorador con "IP 10.0.0.0 MASK /8 HOSTS 16777214".
    "IP 172.16.0.0 MASK /16 HOSTS 20,1000,20\nIP 192.168.2.0 MASK /24 HOSTS 6,1",  # Completa la parametrización o requisitos del decorador con "IP 172.16.0.0 MASK /16 HOSTS 20,1000,20\nIP 192.168.2.0 MASK /24 HOSTS 6,1".
    "IP 255.255.255.252 MASK /30 HOSTS 2",  # Completa la parametrización o requisitos del decorador con "IP 255.255.255.252 MASK /30 HOSTS 2".
])  # Completa la parametrización o requisitos del decorador con ]).
def prueba_equivalencia_y_origen(fuente):  # Define el caso de prueba: equivalencia y origen.
    r = FlujoCompilacion(servicio_simulado()).analizar(fuente)  # Guarda en r el resultado de FlujoCompilacion(servicio_simulado()).analizar(fuente).
    assert r.codigo_objeto is not None, r.diagnosticos  # Comprueba que resultado del ensamblado de r no sea None (ausente).
    originales = r.codigo_intermedio.triplos  # Establece originales con r.codigo_intermedio.triplos para preparar o registrar el estado de prueba.
    optimizados = r.optimizacion.codigo.triplos  # Establece optimizados con r.optimizacion.codigo.triplos para preparar o registrar el estado de prueba.
    for viejo, nuevo in r.optimizacion.correspondencia.items():  # Recorre r.optimizacion.correspondencia.items() y asigna cada elemento a (viejo, nuevo).
        assert originales[viejo].origen == optimizados[nuevo].origen  # Comprueba que procedencia de originales en el índice viejo sea igual a procedencia de optimizados en el índice nuevo.
        assert r.ejecucion_intermedia.valores[viejo] == r.ejecucion_optimizada.valores[nuevo]  # Comprueba que resultados calculados de ejecución intermedia original de r en el índice viejo sea igual a resultados calculados de ejecución optimizada de r en el índice nuevo.
    asignaciones = [r.ejecucion_optimizada.valores[t.indice]  # Establece asignaciones con [r.ejecucion_optimizada.valores[t.indice] for t in optimizados if t.operador == 'ASIGNAR_VLSM'] para preparar o registrar el estado de prueba.
                    for t in optimizados if t.operador == "ASIGNAR_VLSM"]  # Completa el recorrido de la comprensión con for t in optimizados if t.operador == "ASIGNAR_VLSM"].
    assert len(asignaciones) == len(r.subredes_vlsm) > 0  # Comprueba que el número de elementos de asignaciones sea igual a el número de elementos de subredes VLSM de r sea mayor que 0.
    for a, s in zip(asignaciones, r.subredes_vlsm):  # Recorre zip(asignaciones, r.subredes_vlsm) y asigna cada elemento a (a, s).
        assert (str(a.subred.network_address), str(a.subred.broadcast_address),  # Comprueba que (str(a.subred.network_address), str(a.subred.broadcast_address), f'/{a.subred.prefixlen}', a.hosts) sea igual a (s.direccion_de_red, s.direccion_de_broadcast, s.nueva_mascara, s.hosts_solicitados).
                f"/{a.subred.prefixlen}", a.hosts) == (  # Completa la comparación de esta aserción con f"/{a.subred.prefixlen}", a.hosts) == (.
            s.direccion_de_red, s.direccion_de_broadcast, s.nueva_mascara, s.hosts_solicitados)  # Completa la comparación de esta aserción con s.direccion_de_red, s.direccion_de_broadcast, s.nueva_mascara, s.hosts_solicitados).


def prueba_recuperacion_parcial():  # Define el caso de prueba: recuperacion parcial.
    servicio = servicio_simulado()  # Guarda en servicio el resultado de servicio_simulado().
    r = FlujoCompilacion(servicio).analizar("IP 192.168.2.0 MASK /31 HOSTS 1\n" + FUENTE)  # Guarda en r el resultado de FlujoCompilacion(servicio).analizar('IP 192.168.2.0 MASK /31 HOSTS 1\n' + FUENTE).
    assert r.tiene_errores  # Comprueba que indicador de errores de r sea verdadero.
    assert r.codigo_objeto is not None  # Comprueba que resultado del ensamblado de r no sea None (ausente).
    assert len(r.subredes_vlsm) == 3  # Comprueba que el número de elementos de subredes VLSM de r sea igual a 3.
    assert all(t.origen.linea_origen == 2 for t in r.optimizacion.codigo.triplos)  # Comprueba que se cumplan todas las condiciones del recorrido (t.origen.linea_origen == 2 for t in r.optimizacion.codigo.triplos).
    assert "0xC0A80200" not in r.ensamblador  # Comprueba que '0xC0A80200' no esté contenido en texto ensamblador de r.
    servicio.ensamblar.assert_called_once()  # Comprueba que servicio.ensamblar se invocó exactamente una vez.


@pytest.mark.parametrize("fuente", ["", "IP 192.168.1.0 MASK /31 HOSTS 1"])  # Parametriza la prueba para ejecutar cada caso de 'fuente' con los valores declarados.
def prueba_sin_bloques(fuente):  # Define el caso de prueba: sin bloques.
    servicio = servicio_simulado()  # Guarda en servicio el resultado de servicio_simulado().
    r = FlujoCompilacion(servicio).analizar(fuente)  # Guarda en r el resultado de FlujoCompilacion(servicio).analizar(fuente).
    assert r.optimizacion.codigo.triplos == ()  # Comprueba que secuencia de triplos de r.optimizacion.codigo sea igual a ().
    assert r.ejecucion_optimizada.valores == {}  # Comprueba que resultados calculados de ejecución optimizada de r sea igual a {}.
    assert r.ensamblador is None and r.codigo_objeto is None  # Comprueba que texto ensamblador de r sea exactamente None (ausente) y que resultado del ensamblado de r sea exactamente None (ausente).
    assert r.fallo_etapa_posterior is None  # Comprueba que fallo técnico de una fase posterior de r sea exactamente None (ausente).
    servicio.ensamblar.assert_not_called()  # Comprueba que no se invocó servicio.ensamblar.


def prueba_fallo_optimizacion(monkeypatch):  # Define el caso de prueba: fallo optimizacion.
    servicio = servicio_simulado()  # Guarda en servicio el resultado de servicio_simulado().
    monkeypatch.setattr(OptimizadorLocal, "optimizar", Mock(side_effect=ValueError("fallo de prueba")))  # Sustituye temporalmente OptimizadorLocal.'optimizar' por Mock(side_effect=ValueError('fallo de prueba')) mediante monkeypatch.
    r = FlujoCompilacion(servicio).analizar(FUENTE)  # Guarda en r el resultado de FlujoCompilacion(servicio).analizar(FUENTE).
    assert r.fallo_etapa_posterior.etapa == "optimizacion"  # Comprueba que etapa de fallo técnico de una fase posterior de r sea igual a 'optimizacion'.
    assert r.optimizacion is None and r.ejecucion_optimizada is None  # Comprueba que resultado de optimización de r sea exactamente None (ausente) y que ejecución optimizada de r sea exactamente None (ausente).
    assert r.ensamblador is None and r.codigo_objeto is None  # Comprueba que texto ensamblador de r sea exactamente None (ausente) y que resultado del ensamblado de r sea exactamente None (ausente).
    assert len(r.codigo_intermedio.triplos) == 22 and len(r.subredes_vlsm) == 3  # Comprueba que el número de elementos de secuencia de triplos de código intermedio original de r sea igual a 22 y que el número de elementos de subredes VLSM de r sea igual a 3.
    servicio.ensamblar.assert_not_called()  # Comprueba que no se invocó servicio.ensamblar.


def prueba_correspondencia_incompleta(monkeypatch):  # Define el caso de prueba: correspondencia incompleta.
    original = OptimizadorLocal.optimizar  # Establece original con OptimizadorLocal.optimizar para preparar o registrar el estado de prueba.
    def optimizar(self, codigo):  # Prepara triplos optimizados para las pruebas del generador.
        r = original(self, codigo)  # Guarda en r el resultado de original(self, codigo).
        r.correspondencia.pop(0)  # Elimina la entrada 0 de r.correspondencia para simular el caso que se verificará.
        return r  # Devuelve r al llamador de la prueba.
    monkeypatch.setattr(OptimizadorLocal, "optimizar", optimizar)  # Sustituye temporalmente OptimizadorLocal.'optimizar' por optimizar mediante monkeypatch.
    servicio = servicio_simulado()  # Guarda en servicio el resultado de servicio_simulado().
    r = FlujoCompilacion(servicio).analizar(FUENTE)  # Guarda en r el resultado de FlujoCompilacion(servicio).analizar(FUENTE).
    assert r.fallo_etapa_posterior.etapa == "optimizacion"  # Comprueba que etapa de fallo técnico de una fase posterior de r sea igual a 'optimizacion'.
    assert r.optimizacion is None and r.codigo_objeto is None  # Comprueba que resultado de optimización de r sea exactamente None (ausente) y que resultado del ensamblado de r sea exactamente None (ausente).
    servicio.ensamblar.assert_not_called()  # Comprueba que no se invocó servicio.ensamblar.


def prueba_fallo_traduccion(monkeypatch):  # Define el caso de prueba: fallo traduccion.
    servicio = servicio_simulado()  # Guarda en servicio el resultado de servicio_simulado().
    monkeypatch.setattr(GeneradorCodigoObjeto, "generar", Mock(side_effect=ValueError("traducción inválida")))  # Sustituye temporalmente GeneradorCodigoObjeto.'generar' por Mock(side_effect=ValueError('traducción inválida')) mediante monkeypatch.
    r = FlujoCompilacion(servicio).analizar(FUENTE)  # Guarda en r el resultado de FlujoCompilacion(servicio).analizar(FUENTE).
    assert r.fallo_etapa_posterior.etapa == "traduccion"  # Comprueba que etapa de fallo técnico de una fase posterior de r sea igual a 'traduccion'.
    assert r.optimizacion is not None and r.ejecucion_optimizada is not None  # Comprueba que resultado de optimización de r no sea None (ausente) y que ejecución optimizada de r no sea None (ausente).
    assert r.ensamblador is None and r.codigo_objeto is None  # Comprueba que texto ensamblador de r sea exactamente None (ausente) y que resultado del ensamblado de r sea exactamente None (ausente).
    assert len(r.subredes_vlsm) == 3  # Comprueba que el número de elementos de subredes VLSM de r sea igual a 3.
    servicio.ensamblar.assert_not_called()  # Comprueba que no se invocó servicio.ensamblar.


@pytest.mark.parametrize("error", [ErrorEnsamblado("NASM no está disponible."),  # Parametriza la prueba para ejecutar cada caso de 'error' con los valores declarados.
                                   ErrorEnsamblado("Tiempo agotado"), OSError("Acceso denegado")])  # Completa la parametrización o requisitos del decorador con ErrorEnsamblado("Tiempo agotado"), OSError("Acceso denegado")]).
def prueba_fallo_ensamblado(error):  # Define el caso de prueba: fallo ensamblado.
    servicio = servicio_simulado()  # Guarda en servicio el resultado de servicio_simulado().
    servicio.ensamblar.side_effect = error  # Establece servicio.ensamblar.side_effect con error para preparar o registrar el estado de prueba.
    r = FlujoCompilacion(servicio).analizar(FUENTE)  # Guarda en r el resultado de FlujoCompilacion(servicio).analizar(FUENTE).
    assert r.fallo_etapa_posterior.etapa == "ensamblado"  # Comprueba que etapa de fallo técnico de una fase posterior de r sea igual a 'ensamblado'.
    assert r.fallo_etapa_posterior.detalle == str(error)  # Comprueba que detalle del error de fallo técnico de una fase posterior de r sea igual a str(error).
    assert r.ensamblador and r.codigo_objeto is None  # Comprueba que texto ensamblador de r sea verdadero y que resultado del ensamblado de r sea exactamente None (ausente).
    assert len(r.subredes_vlsm) == 3 and r.optimizacion.cantidad_optimizada == 10  # Comprueba que el número de elementos de subredes VLSM de r sea igual a 3 y que cantidad de triplos optimizados de resultado de optimización de r sea igual a 10.
    # La disponibilidad de la herramienta no es un error del código fuente.
    assert r.diagnosticos == [] and not r.tiene_errores  # Comprueba que diagnósticos del DSL de r sea igual a [] y que no se cumpla indicador de errores de r.


def prueba_fallo_intermedio(monkeypatch):  # Define el caso de prueba: fallo intermedio.
    servicio = servicio_simulado()  # Guarda en servicio el resultado de servicio_simulado().
    monkeypatch.setattr(GeneradorTriplos, "generar", Mock(side_effect=ValueError("fallo intermedio")))  # Sustituye temporalmente GeneradorTriplos.'generar' por Mock(side_effect=ValueError('fallo intermedio')) mediante monkeypatch.
    r = FlujoCompilacion(servicio).analizar(FUENTE)  # Guarda en r el resultado de FlujoCompilacion(servicio).analizar(FUENTE).
    assert any(d.codigo == "GEN-002" for d in r.diagnosticos)  # Comprueba que se cumpla al menos una condición del recorrido (d.codigo == 'GEN-002' for d in r.diagnosticos).
    assert r.codigo_intermedio is None and r.optimizacion is None  # Comprueba que código intermedio original de r sea exactamente None (ausente) y que resultado de optimización de r sea exactamente None (ausente).
    assert r.codigo_objeto is None and len(r.subredes_vlsm) == 3  # Comprueba que resultado del ensamblado de r sea exactamente None (ausente) y que el número de elementos de subredes VLSM de r sea igual a 3.
    servicio.ensamblar.assert_not_called()  # Comprueba que no se invocó servicio.ensamblar.


def prueba_fallo_calculo_previo(monkeypatch):  # Define el caso de prueba: fallo calculo previo.
    servicio = servicio_simulado()  # Guarda en servicio el resultado de servicio_simulado().
    monkeypatch.setattr(modulo, "calcular_vlsm", Mock(side_effect=ErrorCalculoVLSM(50, 0, "fallo")))  # Sustituye temporalmente modulo.'calcular_vlsm' por Mock(side_effect=ErrorCalculoVLSM(50, 0, 'fallo')) mediante monkeypatch.
    r = FlujoCompilacion(servicio).analizar(FUENTE)  # Guarda en r el resultado de FlujoCompilacion(servicio).analizar(FUENTE).
    assert any(d.codigo == "GEN-001" for d in r.diagnosticos)  # Comprueba que se cumpla al menos una condición del recorrido (d.codigo == 'GEN-001' for d in r.diagnosticos).
    assert r.codigo_intermedio is not None and r.optimizacion is None  # Comprueba que código intermedio original de r no sea None (ausente) y que resultado de optimización de r sea exactamente None (ausente).
    servicio.ensamblar.assert_not_called()  # Comprueba que no se invocó servicio.ensamblar.


def prueba_sin_resultados_obsoletos():  # Define el caso de prueba: sin resultados obsoletos.
    servicio = servicio_simulado()  # Guarda en servicio el resultado de servicio_simulado().
    flujo = FlujoCompilacion(servicio)  # Guarda en flujo el resultado de FlujoCompilacion(servicio).
    anterior = flujo.analizar(FUENTE)  # Guarda en anterior el resultado de flujo.analizar(FUENTE).
    servicio.ensamblar.side_effect = ErrorEnsamblado("Sin NASM")  # Guarda en servicio.ensamblar.side_effect el resultado de ErrorEnsamblado('Sin NASM').
    nuevo = flujo.analizar("IP 10.0.0.0 MASK /24 HOSTS 1")  # Guarda en nuevo el resultado de flujo.analizar('IP 10.0.0.0 MASK /24 HOSTS 1').
    vacio = flujo.analizar("")  # Guarda en vacio el resultado de flujo.analizar('').
    assert anterior.codigo_objeto is not None and anterior.fallo_etapa_posterior is None  # Comprueba que resultado del ensamblado de anterior no sea None (ausente) y que fallo técnico de una fase posterior de anterior sea exactamente None (ausente).
    assert nuevo.codigo_objeto is None and nuevo.fallo_etapa_posterior is not None  # Comprueba que resultado del ensamblado de nuevo sea exactamente None (ausente) y que fallo técnico de una fase posterior de nuevo no sea None (ausente).
    assert "0x0A000000" in nuevo.ensamblador  # Comprueba que '0x0A000000' esté contenido en texto ensamblador de nuevo.
    assert vacio.codigo_objeto is None and vacio.fallo_etapa_posterior is None  # Comprueba que resultado del ensamblado de vacio sea exactamente None (ausente) y que fallo técnico de una fase posterior de vacio sea exactamente None (ausente).
    assert servicio.ensamblar.call_count == 2  # Comprueba que cantidad de llamadas de servicio.ensamblar sea igual a 2.


@pytest.mark.skipif(not shutil.which("nasm"), reason="NASM no disponible")  # Omite la prueba cuando no se cumplen sus requisitos de plataforma o herramientas.
def prueba_objeto_real_desde_dsl():  # Define el caso de prueba: objeto real desde dsl.
    r = FlujoCompilacion().analizar(FUENTE)  # Guarda en r el resultado de FlujoCompilacion().analizar(FUENTE).
    assert r.fallo_etapa_posterior is None  # Comprueba que fallo técnico de una fase posterior de r sea exactamente None (ausente).
    assert r.codigo_objeto.objeto[:2] == b"\x64\x86"  # Comprueba que archivo COFF completo de resultado del ensamblado de r en el índice :2 sea igual a b'd\x86'.
    assert r.codigo_objeto.codigo_maquina == extraer_codigo_maquina(r.codigo_objeto.objeto)  # Comprueba que bytes de la sección .text de resultado del ensamblado de r sea igual a extraer_codigo_maquina(r.codigo_objeto.objeto).
    assert bytes.fromhex("41B940000000") in r.codigo_objeto.codigo_maquina  # Comprueba que bytes.fromhex('41B940000000') esté contenido en bytes de la sección .text de resultado del ensamblado de r.
    assert r.codigo_objeto.tamano_codigo > 0  # Comprueba que tamaño de .text de resultado del ensamblado de r sea mayor que 0.
    assert "tnf_calcular_vlsm" in r.codigo_objeto.listado  # Comprueba que 'tnf_calcular_vlsm' esté contenido en listado NASM de resultado del ensamblado de r.

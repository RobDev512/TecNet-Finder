"""Integración de optimización y objeto desde código fuente TNF."""
import shutil
from unittest.mock import Mock

import pytest

from Compilador.generador_codigo_objeto import GeneradorCodigoObjeto
from Compilador.generador_triplos import GeneradorTriplos
from Compilador.optimizador_local import OptimizadorLocal
from Motor.compilacion import flujo_compilacion as modulo
from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto, extraer_codigo_maquina
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto, ErrorEnsamblado
from Motor.compilacion.flujo_compilacion import FlujoCompilacion
from Redes.calculadora_vlsm import ErrorCalculoVLSM

FUENTE = "IP 192.168.1.0 MASK /24 HOSTS 50,30,10 NAME Oficina"


def servicio_simulado():
    # Prueba el contrato de integración, no la codificación binaria real.
    servicio = Mock(spec=EnsambladorObjeto)
    servicio.ensamblar.side_effect = lambda texto: ResultadoCodigoObjeto(
        texto, b"objeto simulado", "listado simulado", b"\xc3"
    )
    return servicio


def prueba_flujo_completo():
    servicio = servicio_simulado()
    r = FlujoCompilacion(servicio).analizar(FUENTE)
    assert not r.tiene_errores
    assert r.fallo_etapa_posterior is None
    assert len(r.codigo_intermedio.triplos) == 22
    assert r.optimizacion.cantidad_optimizada == 10
    assert r.optimizacion.instrucciones_eliminadas == 12
    assert r.optimizacion.codigo is not r.codigo_intermedio
    assert r.ejecucion_optimizada is not r.ejecucion_intermedia
    assert r.ensamblador == r.codigo_objeto.ensamblador
    servicio.ensamblar.assert_called_once_with(r.ensamblador)
    assert "mov rax, 3\n" in r.ensamblador
    assert len(r.subredes_vlsm) == 3


@pytest.mark.parametrize("fuente", [FUENTE,
    "IP 10.0.0.0 MASK /8 HOSTS 16777214",
    "IP 172.16.0.0 MASK /16 HOSTS 20,1000,20\nIP 192.168.2.0 MASK /24 HOSTS 6,1",
    "IP 255.255.255.252 MASK /30 HOSTS 2",
])
def prueba_equivalencia_y_origen(fuente):
    r = FlujoCompilacion(servicio_simulado()).analizar(fuente)
    assert r.codigo_objeto is not None, r.diagnosticos
    originales = r.codigo_intermedio.triplos
    optimizados = r.optimizacion.codigo.triplos
    for viejo, nuevo in r.optimizacion.correspondencia.items():
        assert originales[viejo].origen == optimizados[nuevo].origen
        assert r.ejecucion_intermedia.valores[viejo] == r.ejecucion_optimizada.valores[nuevo]
    asignaciones = [r.ejecucion_optimizada.valores[t.indice]
                    for t in optimizados if t.operador == "ASIGNAR_VLSM"]
    assert len(asignaciones) == len(r.subredes_vlsm) > 0
    for a, s in zip(asignaciones, r.subredes_vlsm):
        assert (str(a.subred.network_address), str(a.subred.broadcast_address),
                f"/{a.subred.prefixlen}", a.hosts) == (
            s.direccion_de_red, s.direccion_de_broadcast, s.nueva_mascara, s.hosts_solicitados)


def prueba_recuperacion_parcial():
    servicio = servicio_simulado()
    r = FlujoCompilacion(servicio).analizar("IP 192.168.2.0 MASK /31 HOSTS 1\n" + FUENTE)
    assert r.tiene_errores
    assert r.codigo_objeto is not None
    assert len(r.subredes_vlsm) == 3
    assert all(t.origen.linea_origen == 2 for t in r.optimizacion.codigo.triplos)
    assert "0xC0A80200" not in r.ensamblador
    servicio.ensamblar.assert_called_once()


@pytest.mark.parametrize("fuente", ["", "IP 192.168.1.0 MASK /31 HOSTS 1"])
def prueba_sin_bloques(fuente):
    servicio = servicio_simulado()
    r = FlujoCompilacion(servicio).analizar(fuente)
    assert r.optimizacion.codigo.triplos == ()
    assert r.ejecucion_optimizada.valores == {}
    assert r.ensamblador is None and r.codigo_objeto is None
    assert r.fallo_etapa_posterior is None
    servicio.ensamblar.assert_not_called()


def prueba_fallo_optimizacion(monkeypatch):
    servicio = servicio_simulado()
    monkeypatch.setattr(OptimizadorLocal, "optimizar", Mock(side_effect=ValueError("fallo de prueba")))
    r = FlujoCompilacion(servicio).analizar(FUENTE)
    assert r.fallo_etapa_posterior.etapa == "optimizacion"
    assert r.optimizacion is None and r.ejecucion_optimizada is None
    assert r.ensamblador is None and r.codigo_objeto is None
    assert len(r.codigo_intermedio.triplos) == 22 and len(r.subredes_vlsm) == 3
    servicio.ensamblar.assert_not_called()


def prueba_correspondencia_incompleta(monkeypatch):
    original = OptimizadorLocal.optimizar
    def optimizar(self, codigo):
        r = original(self, codigo)
        r.correspondencia.pop(0)
        return r
    monkeypatch.setattr(OptimizadorLocal, "optimizar", optimizar)
    servicio = servicio_simulado()
    r = FlujoCompilacion(servicio).analizar(FUENTE)
    assert r.fallo_etapa_posterior.etapa == "optimizacion"
    assert r.optimizacion is None and r.codigo_objeto is None
    servicio.ensamblar.assert_not_called()


def prueba_fallo_traduccion(monkeypatch):
    servicio = servicio_simulado()
    monkeypatch.setattr(GeneradorCodigoObjeto, "generar", Mock(side_effect=ValueError("traducción inválida")))
    r = FlujoCompilacion(servicio).analizar(FUENTE)
    assert r.fallo_etapa_posterior.etapa == "traduccion"
    assert r.optimizacion is not None and r.ejecucion_optimizada is not None
    assert r.ensamblador is None and r.codigo_objeto is None
    assert len(r.subredes_vlsm) == 3
    servicio.ensamblar.assert_not_called()


@pytest.mark.parametrize("error", [ErrorEnsamblado("NASM no está disponible."),
                                   ErrorEnsamblado("Tiempo agotado"), OSError("Acceso denegado")])
def prueba_fallo_ensamblado(error):
    servicio = servicio_simulado()
    servicio.ensamblar.side_effect = error
    r = FlujoCompilacion(servicio).analizar(FUENTE)
    assert r.fallo_etapa_posterior.etapa == "ensamblado"
    assert r.fallo_etapa_posterior.detalle == str(error)
    assert r.ensamblador and r.codigo_objeto is None
    assert len(r.subredes_vlsm) == 3 and r.optimizacion.cantidad_optimizada == 10
    # La disponibilidad de la herramienta no es un error del código fuente.
    assert r.diagnosticos == [] and not r.tiene_errores


def prueba_fallo_intermedio(monkeypatch):
    servicio = servicio_simulado()
    monkeypatch.setattr(GeneradorTriplos, "generar", Mock(side_effect=ValueError("fallo intermedio")))
    r = FlujoCompilacion(servicio).analizar(FUENTE)
    assert any(d.codigo == "GEN-002" for d in r.diagnosticos)
    assert r.codigo_intermedio is None and r.optimizacion is None
    assert r.codigo_objeto is None and len(r.subredes_vlsm) == 3
    servicio.ensamblar.assert_not_called()


def prueba_fallo_calculo_previo(monkeypatch):
    servicio = servicio_simulado()
    monkeypatch.setattr(modulo, "calcular_vlsm", Mock(side_effect=ErrorCalculoVLSM(50, 0, "fallo")))
    r = FlujoCompilacion(servicio).analizar(FUENTE)
    assert any(d.codigo == "GEN-001" for d in r.diagnosticos)
    assert r.codigo_intermedio is not None and r.optimizacion is None
    servicio.ensamblar.assert_not_called()


def prueba_sin_resultados_obsoletos():
    servicio = servicio_simulado()
    flujo = FlujoCompilacion(servicio)
    anterior = flujo.analizar(FUENTE)
    servicio.ensamblar.side_effect = ErrorEnsamblado("Sin NASM")
    nuevo = flujo.analizar("IP 10.0.0.0 MASK /24 HOSTS 1")
    vacio = flujo.analizar("")
    assert anterior.codigo_objeto is not None and anterior.fallo_etapa_posterior is None
    assert nuevo.codigo_objeto is None and nuevo.fallo_etapa_posterior is not None
    assert "0x0A000000" in nuevo.ensamblador
    assert vacio.codigo_objeto is None and vacio.fallo_etapa_posterior is None
    assert servicio.ensamblar.call_count == 2


@pytest.mark.skipif(not shutil.which("nasm"), reason="NASM no disponible")
def prueba_objeto_real_desde_dsl():
    r = FlujoCompilacion().analizar(FUENTE)
    assert r.fallo_etapa_posterior is None
    assert r.codigo_objeto.objeto[:2] == b"\x64\x86"
    assert r.codigo_objeto.codigo_maquina == extraer_codigo_maquina(r.codigo_objeto.objeto)
    assert bytes.fromhex("41B940000000") in r.codigo_objeto.codigo_maquina
    assert r.codigo_objeto.tamano_codigo > 0
    assert "tnf_calcular_vlsm" in r.codigo_objeto.listado

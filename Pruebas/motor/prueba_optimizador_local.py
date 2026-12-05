# Pruebas del optimizador local de TecNet Finder.
import pytest

from Compilador.generador_triplos import GeneradorTriplos
from Compilador.optimizador_local import OptimizadorLocal
from Motor.compilacion.interprete_triplos import InterpreteTriplos
from Motor.compilacion.modelos import BloqueRed
from Motor.compilacion.triplos import OrigenTriplo, ReferenciaTriplo, ResultadoIntermedio


def comprobar(bloques):
    original = GeneradorTriplos().generar(bloques)
    anteriores = original.triplos
    resultado = OptimizadorLocal().optimizar(original)
    assert original.triplos == anteriores
    assert resultado.codigo is not original
    cantidad = sum(len(b.cantidades_hosts) for b in bloques)
    assert len(resultado.cambios) == cantidad
    assert resultado.cantidad_original == len(bloques) + 7 * cantidad
    assert resultado.cantidad_optimizada == len(bloques) + 3 * cantidad
    assert resultado.instrucciones_eliminadas == 4 * cantidad

    interprete = InterpreteTriplos()
    antes = interprete.ejecutar(original)
    despues = interprete.ejecutar(resultado.codigo)
    assert set(resultado.correspondencia.values()) == set(despues.valores)
    for viejo, nuevo in resultado.correspondencia.items():
        assert antes.valores[viejo] == despues.valores[nuevo]
        assert anteriores[viejo].origen == resultado.codigo.triplos[nuevo].origen
    for cambio in resultado.cambios:
        assert cambio.codigo == "OPT001"
        assert len(cambio.indices_originales) == 5
        triplo = resultado.codigo.triplos[cambio.indice_optimizado]
        assert triplo.operador == "SOLICITUD"
        assert triplo.argumento1 == cambio.hosts
        assert triplo.argumento2 == cambio.tamano_bloque
        assert cambio.tamano_bloque == 1 << (cambio.hosts + 1).bit_length()
        assert all(i not in resultado.correspondencia for i in cambio.indices_originales[:-1])
    return resultado


@pytest.mark.parametrize("hosts", [1, 2, 3, 6, 7, 14, 15, 30, 31, 50, 62, 63, 16777214])
def prueba_equivalencia_hosts(hosts):
    comprobar([BloqueRed("10.0.0.0", "/8", [hosts], "Prueba", 1)])


def prueba_varias_redes_y_hosts_repetidos():
    comprobar([
        BloqueRed("192.168.1.0", "/24", [10, 50, 20, 20], "Oficina", 1),
        BloqueRed("172.16.0.0", "/16", [1000, 500, 30], "Laboratorio", 2),
    ])


def prueba_vacio():
    resultado = OptimizadorLocal().optimizar(ResultadoIntermedio())
    assert resultado.codigo.triplos == ()
    assert resultado.cambios == ()
    assert resultado.correspondencia == {}
    assert resultado.instrucciones_eliminadas == 0


def prueba_idempotencia():
    primero = comprobar([BloqueRed("192.168.1.0", "/24", [50, 30], None, 1)])
    segundo = OptimizadorLocal().optimizar(primero.codigo)
    assert segundo.codigo.triplos == primero.codigo.triplos
    assert segundo.cambios == ()
    assert segundo.instrucciones_eliminadas == 0


def cadena(suma_extra=2, origen_distinto=False):
    codigo = ResultadoIntermedio()
    origen = OrigenTriplo(1, 0, 0)
    codigo.agregar("+", 50, suma_extra, origen=origen)
    codigo.agregar("LOG2", ReferenciaTriplo(0), origen=origen)
    codigo.agregar("CEIL", ReferenciaTriplo(1), origen=origen)
    codigo.agregar("^", 2, ReferenciaTriplo(2), origen=origen)
    codigo.agregar("SOLICITUD", 50, ReferenciaTriplo(3),
                   origen=OrigenTriplo(2, 0, 0) if origen_distinto else origen)
    return codigo


@pytest.mark.parametrize("indice", [0, 3])
def prueba_no_elimina_calculo_con_uso_adicional(indice):
    codigo = cadena()
    codigo.agregar("+", ReferenciaTriplo(indice), 1)
    resultado = OptimizadorLocal().optimizar(codigo)
    assert resultado.codigo.triplos == codigo.triplos
    assert resultado.cambios == ()


def prueba_no_modifica_patron_distinto():
    codigo = cadena(suma_extra=20)
    resultado = OptimizadorLocal().optimizar(codigo)
    assert resultado.codigo.triplos == codigo.triplos
    assert resultado.cambios == ()
    with pytest.raises(ValueError, match="tamaño de bloque incorrecto"):
        InterpreteTriplos().ejecutar(resultado.codigo)


def prueba_no_mezcla_origenes():
    codigo = cadena(origen_distinto=True)
    resultado = OptimizadorLocal().optimizar(codigo)
    assert resultado.codigo.triplos == codigo.triplos
    assert resultado.cambios == ()


def prueba_remapea_referencia_a_solicitud():
    codigo = GeneradorTriplos().generar([
        BloqueRed("192.168.1.0", "/24", [50, 30], None, 1)
    ])
    resultado = OptimizadorLocal().optimizar(codigo)
    assert resultado.codigo.triplos[2].argumento2 == ReferenciaTriplo(1)
    assert resultado.codigo.triplos[5].argumento1 == ReferenciaTriplo(3)
    assert resultado.codigo.triplos[5].argumento2 == ReferenciaTriplo(4)

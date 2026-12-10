
"""Pruebas del servicio de enlazado mediante LLD."""

import subprocess
import sys

from pathlib import Path
from struct import pack
from unittest.mock import Mock

import pytest

from Motor.compilacion.enlazador_objeto import (
    EnlazadorObjeto,
    ErrorEnlazado,
)


@pytest.fixture
def objeto_coff():
    """Construye un COFF mínimo para las pruebas simuladas."""

    cabecera = pack(
        "<HHIIIHH",
        0x8664, 1, 0, 0, 0, 0, 0,
    )

    seccion = pack(
        "<8sIIIIIIHHI",
        b".text",
        0, 0, 1, 60, 0, 0, 0, 0, 0x20,
    )

    return cabecera + seccion + b"\xC3"


@pytest.fixture
def enlazador(monkeypatch):
    servicio = EnlazadorObjeto()

    monkeypatch.setattr(
        servicio,
        "resolver_ejecutable",
        lambda: "lld-link.exe",
    )

    return servicio


def prueba_objeto_invalido(enlazador, tmp_path):
    with pytest.raises(ErrorEnlazado):
        enlazador.enlazar(b"INVALIDO", tmp_path)

    assert not list(tmp_path.iterdir())


def prueba_enlazador_ausente(tmp_path):
    servicio = EnlazadorObjeto(
        tmp_path / "inexistente.exe"
    )

    with pytest.raises(ErrorEnlazado):
        servicio.resolver_ejecutable()


def prueba_resolucion_privada(monkeypatch, tmp_path):
    carpeta = tmp_path / "Dependencias" / "LLD"
    carpeta.mkdir(parents=True)

    ejecutable = carpeta / "lld-link.exe"
    ejecutable.write_bytes(b"PRUEBA")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(
        sys, "_MEIPASS", str(tmp_path), raising=False
    )

    assert EnlazadorObjeto().resolver_ejecutable() == str(
        ejecutable.resolve()
    )


def prueba_privado_ausente(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(
        sys, "_MEIPASS", str(tmp_path), raising=False
    )

    with pytest.raises(ErrorEnlazado):
        EnlazadorObjeto().resolver_ejecutable()


def prueba_carpeta_inexistente(
    enlazador, objeto_coff, tmp_path
):
    with pytest.raises(ErrorEnlazado):
        enlazador.enlazar(
            objeto_coff,
            tmp_path / "inexistente",
        )


def prueba_no_sobrescribir(
    enlazador, objeto_coff, tmp_path
):
    existente = tmp_path / "programa.obj"
    existente.write_bytes(b"ORIGINAL")

    with pytest.raises(ErrorEnlazado):
        enlazador.enlazar(objeto_coff, tmp_path)

    assert existente.read_bytes() == b"ORIGINAL"


def prueba_enlazado_correcto(
    monkeypatch, enlazador, objeto_coff, tmp_path
):
    def ejecutar(argumentos, **opciones):
        salida = next(
            argumento[5:]
            for argumento in argumentos
            if argumento.startswith("/out:")
        )

        Path(salida).write_bytes(b"MZ")

        return subprocess.CompletedProcess(
            argumentos, 0, "", ""
        )

    simulacion = Mock(side_effect=ejecutar)

    monkeypatch.setattr(subprocess, "run", simulacion)

    dll = enlazador.enlazar(objeto_coff, tmp_path)

    assert dll == tmp_path / "programa.dll"
    assert dll.read_bytes() == b"MZ"
    assert (tmp_path / "programa.obj").read_bytes() == objeto_coff

    argumentos = simulacion.call_args.args[0]

    assert "/dll" in argumentos
    assert "/noentry" in argumentos
    assert "/nodefaultlib" in argumentos
    assert "/machine:x64" in argumentos
    assert "/export:tnf_calcular_vlsm" in argumentos


def prueba_error_enlazado(
    monkeypatch, enlazador, objeto_coff, tmp_path
):
    monkeypatch.setattr(
        subprocess,
        "run",
        Mock(
            return_value=subprocess.CompletedProcess(
                [], 1, "", "Error de prueba"
            )
        ),
    )

    with pytest.raises(ErrorEnlazado, match="Error de prueba"):
        enlazador.enlazar(objeto_coff, tmp_path)


def prueba_tiempo_agotado(
    monkeypatch, enlazador, objeto_coff, tmp_path
):
    monkeypatch.setattr(
        subprocess,
        "run",
        Mock(
            side_effect=subprocess.TimeoutExpired(
                "lld-link.exe", 30
            )
        ),
    )

    with pytest.raises(ErrorEnlazado):
        enlazador.enlazar(objeto_coff, tmp_path)


def prueba_dll_no_generada(
    monkeypatch, enlazador, objeto_coff, tmp_path
):
    monkeypatch.setattr(
        subprocess,
        "run",
        Mock(
            return_value=subprocess.CompletedProcess(
                [], 0, "", ""
            )
        ),
    )

    with pytest.raises(ErrorEnlazado):
        enlazador.enlazar(objeto_coff, tmp_path)

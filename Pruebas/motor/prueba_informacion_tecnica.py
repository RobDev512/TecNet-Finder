import os
import sys
from pathlib import Path

import pytest

from Motor.configuracion.catalogo_idiomas import ORDEN_IDIOMAS
from Motor.configuracion.version_aplicacion import VERSION_VISIBLE
from Motor.infraestructura.informacion_tecnica import crear_informacion_tecnica
from Motor.internacionalizacion.gestor_traducciones import GestorTraducciones


@pytest.mark.parametrize("idioma", ORDEN_IDIOMAS)
def prueba_informacion_tecnica_traducida(idioma, monkeypatch):
    monkeypatch.setenv("TNF_SECRETO_PRUEBA", "token-no-compartir-123")
    gestor = GestorTraducciones(idioma)
    texto = crear_informacion_tecnica(idioma, "oscuro_tecnet", pyside="6.11.1", qt="6.11.1")
    assert texto.startswith(f"TecNet Finder {VERSION_VISIBLE}\n")
    assert "PySide6: 6.11.1" in texto and "Qt: 6.11.1" in texto
    assert "token-no-compartir-123" not in texto and str(Path.home()) not in texto
    for clave in ("copiar", "copiado", "sistema", "arquitectura", "modo", "empaquetado", "fuente", "idioma", "tema"):
        assert gestor.traducir("mantenimiento.tecnica." + clave) != f"[mantenimiento.tecnica.{clave}]"
    assert f"{gestor.traducir('mantenimiento.tecnica.idioma')}: {idioma}" in texto
    assert len(texto.splitlines()) == 9


def prueba_identifica_modo_empaquetado(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert "Modo de ejecución: Empaquetado" in crear_informacion_tecnica("es", "oscuro_tecnet", pyside="6", qt="6")


def prueba_favicon_oficial_presente():
    raiz = Path(__file__).resolve().parents[2]
    assert 'href="./assets/favicon.ico"' in (raiz / "site/index.html").read_text(encoding="utf-8")
    assert (raiz / "site/assets/favicon.ico").read_bytes() == (raiz / "Recursos/Marca/LogoTNF.ico").read_bytes()

"""Comprueba la preparación de LLD sin red ni ejecutables reales."""
import hashlib
import importlib.util
from pathlib import Path
import pytest

SPEC = importlib.util.spec_from_file_location(
    "preparar_lld_prueba", Path(__file__).resolve().parents[2] / "Empaquetado/preparar_lld.py")
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)

def prueba_lld_hash_incorrecto(tmp_path):
    ruta = tmp_path / "lld-link.exe"
    ruta.write_bytes(b"MZ falso")
    with pytest.raises(RuntimeError, match="no coincide"):
        MOD.verificar_binario(ruta)

def prueba_lld_aviso_ausente(tmp_path):
    with pytest.raises(RuntimeError, match="Falta el aviso"):
        MOD.validar_avisos(tmp_path)

def prueba_lld_preparado(tmp_path, monkeypatch):
    carpeta = tmp_path / "Dependencias/LLD"
    avisos = carpeta / "Avisos"
    avisos.mkdir(parents=True)
    binario = carpeta / "lld-link.exe"
    binario.write_bytes(b"MZ prueba")
    monkeypatch.setattr(MOD, "SHA256", hashlib.sha256(binario.read_bytes()).hexdigest())
    (avisos / "LLVM-LICENSE.txt").write_text("Apache License", encoding="utf-8")
    (avisos / "BLAKE3-LICENSE.txt").write_text("Aviso simulado", encoding="utf-8")
    (avisos / "PROCEDENCIA.txt").write_text("Prueba", encoding="utf-8")
    assert MOD.preparar_lld(tmp_path) == (binario, avisos)

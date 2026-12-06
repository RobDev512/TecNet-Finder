"""Regresiones del resolvedor y preparación de NASM para distribución."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import os
import shutil
import sys
import pytest
from Empaquetado import preparar_nasm as preparador
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto, ErrorEnsamblado


def prueba_distribucion_prefiere_binario_privado(monkeypatch, tmp_path):
    base = tmp_path / "_internal"
    nasm = base / "Dependencias" / "NASM" / "nasm.exe"
    nasm.parent.mkdir(parents=True)
    nasm.write_bytes(b"simulado")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(base), raising=False)
    monkeypatch.setattr(shutil, "which", lambda *_: pytest.fail("No debe consultar PATH"))
    assert EnsambladorObjeto("otro_nasm").resolver_ejecutable() == str(nasm.resolve())


@pytest.mark.parametrize("con_base", [False, True])
def prueba_distribucion_sin_nasm_no_recurre_al_path(monkeypatch, tmp_path, con_base):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    if con_base:
        monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    else:
        monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    monkeypatch.setattr(shutil, "which", lambda *_: pytest.fail("No debe consultar PATH"))
    with pytest.raises(ErrorEnsamblado, match="NASM no está disponible en la instalación"):
        EnsambladorObjeto().resolver_ejecutable()


def prueba_desarrollo_ignora_directorios_relativos(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    carpeta = tmp_path / "oficial"
    carpeta.mkdir()
    nombre = "nasm.exe" if os.name == "nt" else "nasm"
    for ruta in (tmp_path / nombre, carpeta / nombre):
        ruta.write_bytes(b"simulado")
        ruta.chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep.join(("", ".", "otro", str(carpeta))))
    assert EnsambladorObjeto().resolver_ejecutable() == str((carpeta / nombre).resolve())


def prueba_desarrollo_acepta_ruta_explicita(monkeypatch, tmp_path):
    nombre = "nasm.exe" if os.name == "nt" else "nasm"
    nasm = tmp_path / nombre
    nasm.write_bytes(b"simulado")
    nasm.chmod(0o755)
    monkeypatch.setenv("PATH", "")
    assert EnsambladorObjeto(nasm).resolver_ejecutable() == str(nasm.resolve())


def _archivo_sintetico(tmp_path, entradas):
    carpeta = tmp_path / "Dependencias" / "NASM"
    carpeta.mkdir(parents=True)
    archivo = carpeta / preparador.ARCHIVO
    with ZipFile(archivo, "w") as z:
        for ruta, contenido in entradas.items():
            z.writestr(ruta, contenido)
    return archivo


def prueba_preparacion_rechaza_archivo_ausente(tmp_path):
    with pytest.raises(RuntimeError, match="Falta"):
        preparador.preparar_nasm(tmp_path)


def prueba_preparacion_rechaza_hash_distinto(tmp_path):
    _archivo_sintetico(tmp_path, {"nasm.exe": b"MZ", "LICENSE": b"aviso"})
    with pytest.raises(RuntimeError, match="SHA-256"):
        preparador.preparar_nasm(tmp_path)


def prueba_preparacion_conserva_bytes_y_no_extrae_rutas(monkeypatch, tmp_path):
    archivo = _archivo_sintetico(tmp_path, {
        "nasm-3.02/nasm.exe": b"MZtest", "nasm-3.02/LICENSE": b"aviso\r\n",
        "../../fuera.txt": b"no extraer",
    })
    monkeypatch.setattr(preparador, "SHA256", sha256(archivo.read_bytes()).hexdigest())
    exe, licencia = preparador.preparar_nasm(tmp_path)
    assert exe.read_bytes() == b"MZtest"
    assert licencia.read_bytes() == b"aviso\r\n"
    assert not list(tmp_path.rglob("fuera.txt"))
    exe.write_bytes(b"alterado")
    preparador.preparar_nasm(tmp_path)
    assert exe.read_bytes() == b"MZtest"


@pytest.mark.parametrize("entradas, mensaje", [
    ({"nasm.exe": b"MZ"}, "licencia"),
    ({"LICENSE": b"aviso"}, "nasm.exe"),
    ({"nasm.exe": b"MZ", "otro/nasm.exe": b"MZ", "LICENSE": b"aviso"}, "nasm.exe"),
    ({"nasm.exe": b"no PE", "LICENSE": b"aviso"}, "no son válidos"),
])
def prueba_preparacion_rechaza_estructura_invalida(monkeypatch, tmp_path, entradas, mensaje):
    archivo = _archivo_sintetico(tmp_path, entradas)
    monkeypatch.setattr(preparador, "SHA256", sha256(archivo.read_bytes()).hexdigest())
    with pytest.raises(RuntimeError, match=mensaje):
        preparador.preparar_nasm(tmp_path)

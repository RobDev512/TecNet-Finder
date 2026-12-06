# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
from runpy import run_path

raiz_proyecto = Path(SPECPATH).resolve().parent

# La compilación falla si falta el paquete de NASM verificado.
preparar_nasm = run_path(str(raiz_proyecto / "Empaquetado" / "preparar_nasm.py"))["preparar_nasm"]
nasm, licencia_nasm = preparar_nasm(raiz_proyecto)
destino_nasm = "Dependencias/NASM"

datos = [
    (str(raiz_proyecto / "Recursos"), "Recursos"),
    (str(raiz_proyecto / "Ejemplos"), "Ejemplos"),
    (str(licencia_nasm), destino_nasm),
]

analisis = Analysis(
    [str(raiz_proyecto / "principal.py")],
    pathex=[str(raiz_proyecto)],
    binaries=[(str(nasm), destino_nasm)],
    datas=datos,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

python_empaquetado = PYZ(analisis.pure)

ejecutable = EXE(
    python_empaquetado,
    analisis.scripts,
    [],
    exclude_binaries=True,
    name="TecNetFinder",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(raiz_proyecto / "Recursos" / "Marca" / "LogoTNF.ico"),  # Utiliza el icono oficial desde la carpeta de identidad visual.
    version=str(raiz_proyecto / "Empaquetado" / "version_info.txt"),
)

distribucion = COLLECT(
    ejecutable,
    analisis.binaries,
    analisis.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="TecNetFinder",
)
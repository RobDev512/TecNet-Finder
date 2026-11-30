# Verifica la coherencia de la candidata sin construir ni ejecutar instaladores.
from pathlib import Path
import re

from Motor.configuracion.version_aplicacion import VERSION_ACTUAL
from Motor.actualizaciones.detector_actualizaciones import DetectorActualizaciones

RAIZ = Path(__file__).resolve().parents[2]


def prueba_metadatos_de_empaquetado_coinciden_con_actualizador():
    iss = (RAIZ / "Empaquetado/TecNetFinder.iss").read_text(encoding="utf-8-sig")
    info = (RAIZ / "Empaquetado/version_info.txt").read_text(encoding="utf-8-sig")
    version = re.search(r'^#define MyAppVersion "([^"]+)"$', iss, re.MULTILINE).group(1)
    salida = re.search(r'^OutputBaseFilename=(.+)$', iss, re.MULTILINE).group(1)
    assert version == VERSION_ACTUAL == str(DetectorActualizaciones().version_instalada)
    assert salida.replace("{#MyAppVersion}", version) + ".exe" == f"TecNet.Finder.{version}.Setup.exe"
    numerica = ", ".join(version.split(".") + ["0"])
    for campo in ("filevers", "prodvers"):
        assert f"{campo}=({numerica})" in info
    for campo in ("FileVersion", "ProductVersion"):
        assert f"StringStruct(u'{campo}', u'{version}')" in info
    # Conservar la identidad y la ubicación de instalación de las versiones anteriores.
    assert "AppId={{E97A8C8D-5D55-4B75-9A54-0E9E11417E64}" in iss
    assert r"DefaultDirName={localappdata}\Programs\TecNet Finder" in iss
    assert "PrivilegesRequired=lowest" in iss

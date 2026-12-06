"""Regresiones del resolvedor y preparación de NASM para distribución."""  # Describe el objetivo del módulo de pruebas.
from hashlib import sha256  # Importa sha256 para verificar la identidad de archivos binarios desde hashlib.
from pathlib import Path  # Importa Path para construir rutas temporales y localizar archivos del proyecto desde pathlib.
from zipfile import ZipFile  # Importa ZipFile para construir o leer paquetes de prueba desde zipfile.
import os  # Importa os para trabajar con el entorno del proceso.
import shutil  # Importa shutil para localizar los ejecutables requeridos por las pruebas.
import sys  # Importa sys para consultar el intérprete y la plataforma de ejecución.
import pytest  # Importa pytest para definir pruebas, parametrizaciones y excepciones esperadas.
from Empaquetado import preparar_nasm as preparador  # Importa preparar_nasm desde Empaquetado.
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto, ErrorEnsamblado  # Importa EnsambladorObjeto para comprobar el servicio de generación COFF, ErrorEnsamblado para simular o comprobar fallos controlados de NASM desde Motor.compilacion.ensamblador_objeto.


def prueba_distribucion_prefiere_binario_privado(monkeypatch, tmp_path):  # Define el caso de prueba: distribucion prefiere binario privado.
    base = tmp_path / "_internal"  # Establece base con tmp_path / '_internal' para preparar o registrar el estado de prueba.
    nasm = base / "Dependencias" / "NASM" / "nasm.exe"  # Establece nasm con base / 'Dependencias' / 'NASM' / 'nasm.exe' para preparar o registrar el estado de prueba.
    nasm.parent.mkdir(parents=True)  # Crea el directorio temporal nasm.parent requerido por la prueba.
    nasm.write_bytes(b"simulado")  # Escribe los bytes de prueba b'simulado' en nasm.
    monkeypatch.setattr(sys, "frozen", True, raising=False)  # Sustituye temporalmente sys.'frozen' por True mediante monkeypatch.
    monkeypatch.setattr(sys, "_MEIPASS", str(base), raising=False)  # Sustituye temporalmente sys.'_MEIPASS' por str(base) mediante monkeypatch.
    monkeypatch.setattr(shutil, "which", lambda *_: pytest.fail("No debe consultar PATH"))  # Sustituye temporalmente shutil.'which' por lambda *_: pytest.fail('No debe consultar PATH') mediante monkeypatch.
    assert EnsambladorObjeto("otro_nasm").resolver_ejecutable() == str(nasm.resolve())  # Comprueba que EnsambladorObjeto('otro_nasm').resolver_ejecutable() sea igual a str(nasm.resolve()).


@pytest.mark.parametrize("con_base", [False, True])  # Parametriza la prueba para ejecutar cada caso de 'con_base' con los valores declarados.
def prueba_distribucion_sin_nasm_no_recurre_al_path(monkeypatch, tmp_path, con_base):  # Define el caso de prueba: distribucion sin nasm no recurre al path.
    monkeypatch.setattr(sys, "frozen", True, raising=False)  # Sustituye temporalmente sys.'frozen' por True mediante monkeypatch.
    if con_base:  # Selecciona este caso cuando con_base sea verdadero.
        monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)  # Sustituye temporalmente sys.'_MEIPASS' por str(tmp_path) mediante monkeypatch.
    else:  # Selecciona el caso alternativo a la condición anterior.
        monkeypatch.delattr(sys, "_MEIPASS", raising=False)  # Elimina temporalmente sys.'_MEIPASS' para probar su ausencia.
    monkeypatch.setattr(shutil, "which", lambda *_: pytest.fail("No debe consultar PATH"))  # Sustituye temporalmente shutil.'which' por lambda *_: pytest.fail('No debe consultar PATH') mediante monkeypatch.
    with pytest.raises(ErrorEnsamblado, match="NASM no está disponible en la instalación"):  # Entra en el contexto pytest.raises(ErrorEnsamblado, match='NASM no está disponible en la instalación') para comprobar el comportamiento indicado.
        EnsambladorObjeto().resolver_ejecutable()  # Invoca EnsambladorObjeto().resolver_ejecutable sin argumentos adicionales.


def prueba_desarrollo_ignora_directorios_relativos(monkeypatch, tmp_path):  # Define el caso de prueba: desarrollo ignora directorios relativos.
    monkeypatch.chdir(tmp_path)  # Cambia temporalmente el directorio de trabajo a tmp_path para aislar la prueba.
    carpeta = tmp_path / "oficial"  # Establece carpeta con tmp_path / 'oficial' para preparar o registrar el estado de prueba.
    carpeta.mkdir()  # Crea el directorio temporal carpeta requerido por la prueba.
    nombre = "nasm.exe" if os.name == "nt" else "nasm"  # Establece nombre con 'nasm.exe' if os.name == 'nt' else 'nasm' para preparar o registrar el estado de prueba.
    for ruta in (tmp_path / nombre, carpeta / nombre):  # Recorre (tmp_path / nombre, carpeta / nombre) y asigna cada elemento a ruta.
        ruta.write_bytes(b"simulado")  # Escribe los bytes de prueba b'simulado' en ruta.
        ruta.chmod(0o755)  # Ajusta los permisos de ruta a 493 para simular un archivo ejecutable.
    monkeypatch.setenv("PATH", os.pathsep.join(("", ".", "otro", str(carpeta))))  # Configura temporalmente la variable de entorno 'PATH' con os.pathsep.join(('', '.', 'otro', str(carpeta))).
    assert EnsambladorObjeto().resolver_ejecutable() == str((carpeta / nombre).resolve())  # Comprueba que EnsambladorObjeto().resolver_ejecutable() sea igual a str((carpeta / nombre).resolve()).


def prueba_desarrollo_acepta_ruta_explicita(monkeypatch, tmp_path):  # Define el caso de prueba: desarrollo acepta ruta explicita.
    nombre = "nasm.exe" if os.name == "nt" else "nasm"  # Establece nombre con 'nasm.exe' if os.name == 'nt' else 'nasm' para preparar o registrar el estado de prueba.
    nasm = tmp_path / nombre  # Establece nasm con tmp_path / nombre para preparar o registrar el estado de prueba.
    nasm.write_bytes(b"simulado")  # Escribe los bytes de prueba b'simulado' en nasm.
    nasm.chmod(0o755)  # Ajusta los permisos de nasm a 493 para simular un archivo ejecutable.
    monkeypatch.setenv("PATH", "")  # Configura temporalmente la variable de entorno 'PATH' con ''.
    assert EnsambladorObjeto(nasm).resolver_ejecutable() == str(nasm.resolve())  # Comprueba que EnsambladorObjeto(nasm).resolver_ejecutable() sea igual a str(nasm.resolve()).


def _archivo_sintetico(tmp_path, entradas):  # Construye un ZIP de NASM simulado con las entradas que necesita cada prueba.
    carpeta = tmp_path / "Dependencias" / "NASM"  # Establece carpeta con tmp_path / 'Dependencias' / 'NASM' para preparar o registrar el estado de prueba.
    carpeta.mkdir(parents=True)  # Crea el directorio temporal carpeta requerido por la prueba.
    archivo = carpeta / preparador.ARCHIVO  # Establece archivo con carpeta / preparador.ARCHIVO para preparar o registrar el estado de prueba.
    with ZipFile(archivo, "w") as z:  # Entra en el contexto ZipFile(archivo, 'w') para comprobar el comportamiento indicado.
        for ruta, contenido in entradas.items():  # Recorre entradas.items() y asigna cada elemento a (ruta, contenido).
            z.writestr(ruta, contenido)  # Invoca z.writestr con ruta, contenido.
    return archivo  # Devuelve archivo al llamador de la prueba.


def prueba_preparacion_rechaza_archivo_ausente(tmp_path):  # Define el caso de prueba: preparacion rechaza archivo ausente.
    with pytest.raises(RuntimeError, match="Falta"):  # Entra en el contexto pytest.raises(RuntimeError, match='Falta') para comprobar el comportamiento indicado.
        preparador.preparar_nasm(tmp_path)  # Invoca preparador.preparar_nasm con tmp_path.


def prueba_preparacion_rechaza_hash_distinto(tmp_path):  # Define el caso de prueba: preparacion rechaza hash distinto.
    _archivo_sintetico(tmp_path, {"nasm.exe": b"MZ", "LICENSE": b"aviso"})  # Invoca _archivo_sintetico con tmp_path, {'nasm.exe': b'MZ', 'LICENSE': b'aviso'}.
    with pytest.raises(RuntimeError, match="SHA-256"):  # Entra en el contexto pytest.raises(RuntimeError, match='SHA-256') para comprobar el comportamiento indicado.
        preparador.preparar_nasm(tmp_path)  # Invoca preparador.preparar_nasm con tmp_path.


def prueba_preparacion_conserva_bytes_y_no_extrae_rutas(monkeypatch, tmp_path):  # Define el caso de prueba: preparacion conserva bytes y no extrae rutas.
    archivo = _archivo_sintetico(tmp_path, {  # Guarda en archivo el resultado de _archivo_sintetico(tmp_path, {'nasm-3.02/nasm.exe': b'MZtest', 'nasm-3.02/LICENSE': b'aviso\r\n', '../../fuera.txt': b'no extraer'}).
        "nasm-3.02/nasm.exe": b"MZtest", "nasm-3.02/LICENSE": b"aviso\r\n",  # Incluye "nasm-3.02/nasm.exe": b"MZtest", "nasm-3.02/LICENSE": b"aviso\r\n" en los datos o argumentos de la expresión iniciada en la línea 79.
        "../../fuera.txt": b"no extraer",  # Incluye "../../fuera.txt": b"no extraer" en los datos o argumentos de la expresión iniciada en la línea 79.
    })  # Cierra la expresión iniciada en la línea 79.
    monkeypatch.setattr(preparador, "SHA256", sha256(archivo.read_bytes()).hexdigest())  # Sustituye temporalmente preparador.'SHA256' por sha256(archivo.read_bytes()).hexdigest() mediante monkeypatch.
    exe, licencia = preparador.preparar_nasm(tmp_path)  # Guarda en (exe, licencia) el resultado de preparador.preparar_nasm(tmp_path).
    assert exe.read_bytes() == b"MZtest"  # Comprueba que bytes leídos de exe sea igual a b'MZtest'.
    assert licencia.read_bytes() == b"aviso\r\n"  # Comprueba que bytes leídos de licencia sea igual a b'aviso\r\n'.
    assert not list(tmp_path.rglob("fuera.txt"))  # Comprueba que no se cumpla list(tmp_path.rglob('fuera.txt')).
    exe.write_bytes(b"alterado")  # Escribe los bytes de prueba b'alterado' en exe.
    preparador.preparar_nasm(tmp_path)  # Invoca preparador.preparar_nasm con tmp_path.
    assert exe.read_bytes() == b"MZtest"  # Comprueba que bytes leídos de exe sea igual a b'MZtest'.


@pytest.mark.parametrize("entradas, mensaje", [  # Parametriza la prueba para ejecutar cada caso de 'entradas, mensaje' con los valores declarados.
    ({"nasm.exe": b"MZ"}, "licencia"),  # Completa la parametrización o requisitos del decorador con ({"nasm.exe": b"MZ"}, "licencia").
    ({"LICENSE": b"aviso"}, "nasm.exe"),  # Completa la parametrización o requisitos del decorador con ({"LICENSE": b"aviso"}, "nasm.exe").
    ({"nasm.exe": b"MZ", "otro/nasm.exe": b"MZ", "LICENSE": b"aviso"}, "nasm.exe"),  # Completa la parametrización o requisitos del decorador con ({"nasm.exe": b"MZ", "otro/nasm.exe": b"MZ", "LICENSE": b"aviso"}, "nasm.exe").
    ({"nasm.exe": b"no PE", "LICENSE": b"aviso"}, "no son válidos"),  # Completa la parametrización o requisitos del decorador con ({"nasm.exe": b"no PE", "LICENSE": b"aviso"}, "no son válidos").
])  # Completa la parametrización o requisitos del decorador con ]).
def prueba_preparacion_rechaza_estructura_invalida(monkeypatch, tmp_path, entradas, mensaje):  # Define el caso de prueba: preparacion rechaza estructura invalida.
    archivo = _archivo_sintetico(tmp_path, entradas)  # Guarda en archivo el resultado de _archivo_sintetico(tmp_path, entradas).
    monkeypatch.setattr(preparador, "SHA256", sha256(archivo.read_bytes()).hexdigest())  # Sustituye temporalmente preparador.'SHA256' por sha256(archivo.read_bytes()).hexdigest() mediante monkeypatch.
    with pytest.raises(RuntimeError, match=mensaje):  # Entra en el contexto pytest.raises(RuntimeError, match=mensaje) para comprobar el comportamiento indicado.
        preparador.preparar_nasm(tmp_path)  # Invoca preparador.preparar_nasm con tmp_path.

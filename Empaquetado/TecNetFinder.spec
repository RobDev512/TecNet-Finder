# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path  # Importa la clase que permite construir rutas absolutas del proyecto.
from runpy import run_path  # Importa la ejecución del script de preparación de NASM desde su ruta.

raiz_proyecto = Path(SPECPATH).resolve().parent  # Resuelve la carpeta raíz usando la ubicación del archivo spec.

# La compilación falla si falta el paquete de NASM verificado.
preparar_nasm = run_path(str(raiz_proyecto / "Empaquetado" / "preparar_nasm.py"))["preparar_nasm"]  # Carga el script auxiliar y recupera su función de preparación.
nasm, licencia_nasm = preparar_nasm(raiz_proyecto)  # Verifica el ZIP de NASM y obtiene el ejecutable y su licencia antes de empaquetar.
destino_nasm = "Dependencias/NASM"  # Define el destino interno que deberá coincidir con el resolvedor de NASM congelado.

# LLD se incluye sin alterar el ejecutable fijado. Sus importaciones se
# comprueban en Windows durante la validación de la candidata.
preparar_lld = run_path(str(raiz_proyecto / "Empaquetado" / "preparar_lld.py"))["preparar_lld"]
lld, avisos_lld = preparar_lld(raiz_proyecto)
destino_lld = "Dependencias/LLD"

preparar_avisos = run_path(
    str(raiz_proyecto / "Empaquetado" / "preparar_avisos.py")
)["preparar_avisos"]

avisos_terceros = preparar_avisos(raiz_proyecto)

datos = [  # Inicializa la colección de archivos de datos para PyInstaller.
    (str(raiz_proyecto / "Recursos"), "Recursos"),  # Incluye los recursos gráficos, idiomas y demás archivos de la aplicación.
    (str(raiz_proyecto / "Ejemplos"), "Ejemplos"),  # Incluye los programas de ejemplo del lenguaje.
    (str(licencia_nasm), destino_nasm),  # Incluye el aviso de licencia junto al ensamblador privado.
    (str(lld), destino_lld),  # Conserva el binario privado byte por byte.
    (str(avisos_lld), destino_lld + "/Avisos"),
    (str(avisos_terceros), "AvisosTerceros"),
]  # Termina la lista de recursos que deberán copiarse al paquete.

analisis = Analysis(  # Inicia el análisis de las dependencias Python y de los archivos declarados.
    [str(raiz_proyecto / "principal.py")],  # Establece principal.py como punto de entrada de TecNet Finder.
    pathex=[str(raiz_proyecto)],  # Añade la raíz del proyecto a las rutas de resolución de importaciones.
    binaries=[(str(nasm), destino_nasm)],  # Incorpora NASM como binario en su carpeta privada dentro de la distribución.
    datas=datos,  # Entrega la colección de recursos y licencias al análisis.
    hiddenimports=[],  # No añade importaciones ocultas manuales en esta configuración.
    hookspath=[],  # No registra carpetas adicionales de hooks personalizados.
    hooksconfig={},  # Mantiene vacías las opciones específicas de hooks.
    runtime_hooks=[],  # No añade scripts extra de inicialización en tiempo de ejecución.
    excludes=[
        "PySide6.QtPdf",
        "PySide6.QtPdfWidgets",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtQuickWidgets",
        "PySide6.QtVirtualKeyboard",
    ],  # No excluye módulos explícitamente del análisis.
    noarchive=False,  # Permite archivar los módulos Python de forma normal.
    optimize=0,  # Conserva el nivel de optimización cero del bytecode de Python.
)  # Finaliza la configuración del análisis de PyInstaller.

# Retirar componentes Qt no utilizados.
def componente_qt_excluido(entrada):
    nombre = entrada[0].replace(chr(92), "/").lower()
    base = nombre.rsplit("/", 1)[-1]

    return (
        base.startswith((
            "qt6pdf", "qt6qml", "qt6quick",
            "qt6virtualkeyboard",
        ))
        or base in (
            "qpdf.dll",
            "qtvirtualkeyboardplugin.dll",
        )
        or nombre.startswith("pyside6/qml/")
    )


analisis.binaries = [
    e for e in analisis.binaries
    if not componente_qt_excluido(e)
]

analisis.datas = [
    e for e in analisis.datas
    if not componente_qt_excluido(e)
]

python_empaquetado = PYZ(analisis.pure)  # Crea el archivo de módulos Python puros a partir del análisis.

ejecutable = EXE(  # Inicia la configuración del ejecutable principal.
    python_empaquetado,  # Incorpora el archivo de módulos Python empaquetados.
    analisis.scripts,  # Incorpora los scripts de arranque detectados por el análisis.
    [],  # Deja vacía la lista adicional de entradas para este ejecutable.
    exclude_binaries=True,  # Delega la copia de binarios a COLLECT para la distribución de una carpeta.
    name="TecNetFinder",  # Establece el nombre del ejecutable principal de la aplicación.
    debug=False,  # No habilita el modo de depuración del bootloader.
    bootloader_ignore_signals=False,  # Permite el tratamiento normal de señales por el bootloader.
    strip=False,  # No elimina símbolos de los binarios durante la construcción.
    upx=False,  # Desactiva la compresión UPX del ejecutable.
    console=False,  # Construye una aplicación gráfica sin consola adicional en Windows.
    disable_windowed_traceback=False,  # No desactiva el mecanismo de reporte de excepciones del modo gráfico.
    argv_emulation=False,  # No habilita la emulación de argumentos de macOS.
    target_arch=None,  # Deja la arquitectura del ejecutable a la configuración de la plataforma de construcción.
    codesign_identity=None,  # No especifica una identidad de firma de código adicional.
    entitlements_file=None,  # No especifica un archivo de permisos de firma de macOS.
    icon=str(raiz_proyecto / "Recursos" / "Marca" / "LogoTNF.ico"),  # Utiliza el icono oficial desde la carpeta de identidad visual.
    version=str(raiz_proyecto / "Empaquetado" / "version_info.txt"),  # Incluye el recurso de versión de Windows definido por el proyecto.
)  # Finaliza la configuración del ejecutable.

distribucion = COLLECT(  # Construye la distribución de una carpeta que reúne el EXE y sus dependencias.
    ejecutable,  # Incluye el ejecutable principal previamente configurado.
    analisis.binaries,  # Copia los binarios del análisis, incluido NASM.
    analisis.datas,  # Copia los recursos de datos, incluida la licencia de NASM.
    strip=False,  # Conserva los símbolos de los binarios en la distribución.
    upx=False,  # Mantiene desactivada la compresión UPX de la colección.
    upx_exclude=[],  # No especifica excepciones a UPX porque está desactivado.
    name="TecNetFinder",  # Define el nombre de la carpeta de salida de la distribución.
)  # Finaliza la recopilación de archivos que utilizará el instalador.
"""Ensamblado mediante NASM; no enlaza ni ejecuta el programa generado."""  # Documenta que el servicio únicamente genera el objeto y no lo enlaza ni ejecuta.
import os  # Importa las operaciones de entorno y detección de sistema operativo.
from pathlib import Path  # Importa la representación de rutas independiente del sistema.
import shutil  # Importa el buscador de ejecutables utilizado en desarrollo.
import subprocess  # Importa la ejecución de procesos externos y las excepciones de timeout.
import sys  # Importa el acceso a los atributos que PyInstaller establece al empaquetar.
from tempfile import TemporaryDirectory  # Importa el directorio temporal que se elimina automáticamente al salir.

from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto, extraer_codigo_maquina  # Importa el modelo de salida y la extracción validada de código máquina.


class ErrorEnsamblado(RuntimeError):  # Define una excepción específica para los fallos técnicos del ensamblador.
    """Error de disponibilidad o generación del objeto."""  # Documenta las situaciones representadas por esta excepción.


class EnsambladorObjeto:  # Agrupa la selección y ejecución de NASM como servicio del compilador.
    def __init__(self, ejecutable: str | Path | None = None):  # Permite configurar un nombre o ruta del ejecutable para desarrollo y pruebas.
        self.ejecutable = ejecutable  # Conserva el ejecutable solicitado para resolverlo cuando haga falta.

    def resolver_ejecutable(self) -> str:  # Determina la ruta absoluta del NASM que se utilizará en la compilación.
        # PyInstaller coloca los binarios internos en sys._MEIPASS.
        # En la distribución nunca se busca otro NASM en el PATH.
        if getattr(sys, "frozen", False):  # Detecta si la aplicación se ejecuta desde un paquete congelado.
            base = getattr(sys, "_MEIPASS", None)  # Recupera el directorio interno de recursos y binarios de PyInstaller.
            if base:  # Comprueba que PyInstaller informó una ubicación de recursos.
                candidato = Path(base) / "Dependencias" / "NASM" / "nasm.exe"  # Construye la ruta privada de NASM que incluye la distribución.
                if candidato.is_absolute() and candidato.is_file():  # Exige una ruta absoluta que apunte a un archivo existente.
                    return str(candidato.resolve())  # Devuelve la ruta absoluta normalizada del NASM interno.
            raise ErrorEnsamblado("NASM no está disponible en la instalación. Reinstala TecNet Finder.")  # Informa una instalación incompleta sin recurrir a otro NASM del sistema.

        nombre = str(self.ejecutable or ("nasm.exe" if os.name == "nt" else "nasm"))  # Selecciona el ejecutable indicado o el nombre adecuado al sistema operativo.
        ruta = Path(nombre)  # Convierte el nombre configurado en una ruta para distinguir su forma.
        if self.ejecutable is not None and (ruta.is_absolute() or ruta.parent != Path(".")):  # Detecta una ruta explícita de desarrollo en lugar de un nombre simple.
            # Una ruta explícita de desarrollo es una elección del llamador.
            ejecutable = shutil.which(str(ruta.resolve()))  # Busca el ejecutable en la ruta explícita normalizada.
            if ejecutable:  # Comprueba si el archivo localizado se puede utilizar como ejecutable.
                return str(Path(ejecutable).resolve())  # Devuelve la ubicación absoluta resuelta del NASM solicitado.
        else:  # Selecciona la búsqueda controlada en PATH para los nombres simples.
            # Se evitan las búsquedas implícitas en el directorio de trabajo,
            # incluso en Python 3.11 para Windows.
            for entrada in os.environ.get("PATH", "").split(os.pathsep):  # Recorre individualmente las carpetas declaradas en la variable PATH.
                carpeta = Path(entrada.strip('"'))  # Elimina las comillas exteriores que pueden rodear una carpeta del PATH.
                if not carpeta.is_absolute():  # Excluye carpetas relativas o entradas vacías para no buscar en el directorio actual.
                    continue  # Continúa con la siguiente entrada segura del PATH.
                ejecutable = shutil.which(str(carpeta / nombre))  # Comprueba la presencia del ejecutable en la carpeta absoluta seleccionada.
                if ejecutable:  # Verifica que el buscador devolvió un ejecutable válido.
                    return str(Path(ejecutable).resolve())  # Devuelve su ubicación absoluta resuelta.
        raise ErrorEnsamblado("NASM no está disponible.")  # Informa que no se localizó NASM en el entorno de desarrollo.

    def ensamblar(self, ensamblador: str) -> ResultadoCodigoObjeto:  # Recibe la fuente NASM y genera el objeto COFF con su listado y código máquina.
        ejecutable = self.resolver_ejecutable()  # Resuelve el ejecutable antes de crear archivos temporales.
        try:  # Protege las operaciones externas y del sistema de archivos.
            with TemporaryDirectory(prefix="TNF-obj-") as temporal:  # Crea un directorio aislado por invocación que se limpiará al terminar.
                carpeta = Path(temporal)  # Convierte la ubicación temporal en una ruta manipulable.
                fuente = carpeta / "programa.asm"  # Define el archivo temporal que contendrá la fuente ensamblador.
                objeto = carpeta / "programa.obj"  # Define el archivo binario de salida que creará NASM.
                listado = carpeta / "programa.lst"  # Define el archivo de listado que mostrará la correspondencia con los bytes.
                fuente.write_text(ensamblador, encoding="ascii")  # Escribe el texto NASM en ASCII, formato usado por el generador.
                proceso = subprocess.run(  # Inicia el proceso externo sin utilizar una shell de comandos.
                    [ejecutable, "-f", "win64", str(fuente), "-o", str(objeto), "-l", str(listado)],  # Pasa a NASM las rutas explícitas, el formato win64 y la generación del listado.
                    cwd=carpeta, capture_output=True, text=True,  # Ejecuta en la carpeta aislada y captura la salida y los errores como texto.
                    encoding="utf-8", errors="replace", timeout=30,  # Decodifica los mensajes con tolerancia y limita la espera de NASM a 30 segundos.
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,  # Evita abrir una consola adicional en Windows durante la compilación.
                )  # Finaliza la invocación y obtiene el resultado del proceso.
                if proceso.returncode != 0:  # Comprueba si NASM informó un error mediante un código distinto de cero.
                    detalle = (proceso.stderr or proceso.stdout or "Sin detalle")[:2000]  # Selecciona y limita el detalle de error que se comunicará a la interfaz.
                    raise ErrorEnsamblado(f"NASM terminó con código {proceso.returncode}: {detalle}")  # Convierte el fallo de NASM en la excepción controlada del ensamblador.
                binario = objeto.read_bytes()  # Lee el archivo objeto binario completo generado por NASM.
                texto = listado.read_text(encoding="utf-8", errors="replace")  # Recupera el listado como texto, tolerando caracteres que no puedan decodificarse.
                maquina = extraer_codigo_maquina(binario)  # Valida el COFF y extrae los bytes ejecutables de su sección .text.
                return ResultadoCodigoObjeto(ensamblador, binario, texto, maquina)  # Entrega conjuntamente la fuente, el objeto, el listado y el código máquina.
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:  # Captura fallos de archivos, datos inválidos o tiempo de espera excedido.
            raise ErrorEnsamblado(f"No se pudo ensamblar: {exc}") from exc  # Los convierte en un error de ensamblado conservando la excepción original como causa.

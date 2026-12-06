"""Procedencia del ensamblador y bytes reales de la sección .text (sin Qt)."""
import re


def origenes_asm(ensamblador, triplos):
    """Asocia las líneas ASM al bloque original; el prólogo y epílogo son globales."""
    origenes = {t.indice: t.origen for t in triplos}
    grupos = {}
    actual = None
    for numero, texto in enumerate(ensamblador.splitlines(), 1):
        marca = re.fullmatch(r"\s*; Triplo (\d+): \w+\s*", texto)
        if marca:
            origen = origenes.get(int(marca[1]))
            actual = (origen.indice_bloque, origen.linea_origen) if origen else None
        elif re.match(r"\s*(?:mov rax,|ret\b|\.error_)", texto):
            actual = None
        grupos[numero] = actual
    return grupos


def filas_listado(listado, maquina):
    """Extrae filas NASM solo si coinciden exactamente con los bytes de .text.

    Si el formato cambia o hay continuaciones, no se inventan direcciones:
    se devuelve None y el visor conserva el binario completo sin filtro.
    """
    filas = []
    posicion = 0
    for linea in listado.splitlines():
        m = re.match(r"^\s*(\d+)\s+([0-9A-Fa-f]{8})\s+([0-9A-Fa-f]+)(?:\s|$)", linea)
        if not m:
            continue
        try:
            datos = bytes.fromhex(m[3])
        except ValueError:
            return None
        direccion = int(m[2], 16)
        if direccion != posicion or maquina[direccion:direccion + len(datos)] != datos:
            return None
        filas.append((int(m[1]), direccion, datos))
        posicion += len(datos)
    return filas if posicion == len(maquina) else None


def texto_maquina(maquina, modo, filas=None):
    """Presenta bytes sin alterar su orden ni sus desplazamientos reales."""
    if filas is None:
        ancho = 8 if modo == "bin" else 16
        filas = [(None, i, maquina[i:i + ancho]) for i in range(0, len(maquina), ancho)]
    lineas = []
    for _, direccion, datos in filas:
        texto = " ".join(f"{b:08b}" if modo == "bin" else f"{b:02X}" for b in datos)
        lineas.append(f"{direccion:08X}  {texto}")
    return "\n".join(lineas)


# Solo palabras reservadas emitidas por nuestro generador x86-64.
_PALABRAS_ASM = re.compile(
    r"(?<![\w.])(?:bits|section|global|mov|test|jz|cmp|jb|lea|jnz|ja|"
    r"bsr|neg|add|ret|dword|rax|eax|rcx|rdx|r8d?|r9d?|r10d?|r11d?)"
    r"(?![\w.:])",
    re.IGNORECASE,
)
_PREFIJO_LISTADO = re.compile(
    r"^(\s*\d+[ \t]+(?:[0-9A-Fa-f]{8}[ \t]+[0-9A-Fa-f]+-?[ \t]+)?)"
)


def formatear_asm(texto, *, listado=False):
    """Mayúsculas solo en la presentación: conserva símbolos, comentarios y bytes."""
    lineas = []
    for linea in texto.splitlines(keepends=True):
        prefijo = ""
        if listado:
            marca = _PREFIJO_LISTADO.match(linea)
            if marca is None:
                lineas.append(linea)
                continue
            prefijo = marca[0]
            linea = linea[marca.end():]
        codigo, separador, comentario = linea.partition(";")
        codigo = _PALABRAS_ASM.sub(lambda m: m[0].upper(), codigo)
        lineas.append(prefijo + codigo + separador + comentario)
    return "".join(lineas)

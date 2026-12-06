"""Procedencia del ensamblador y bytes reales de la sección .text (sin Qt)."""  # Documenta que este módulo obtiene la procedencia y representaciones sin depender de Qt.
import re  # Importa expresiones regulares para reconocer las marcas de triplos y el listado NASM.


def origenes_asm(ensamblador, triplos):  # Relaciona los números de línea de ensamblador con el bloque del DSL al que pertenecen.
    """Asocia las líneas ASM al bloque original; el prólogo y epílogo son globales."""  # Documenta el tratamiento global de las instrucciones de inicio y retorno de la función.
    origenes = {t.indice: t.origen for t in triplos}  # Crea un diccionario de orígenes indexado por número de triplo optimizado.
    grupos = {}  # Inicializa el mapa que relacionará cada línea de ensamblador con su origen.
    actual = None  # Comienza sin bloque asociado para que el prólogo permanezca global.
    for numero, texto in enumerate(ensamblador.splitlines(), 1):  # Recorre las líneas del ensamblador numeradas a partir de uno.
        marca = re.fullmatch(r"\s*; Triplo (\d+): \w+\s*", texto)  # Reconoce el comentario que identifica una instrucción intermedia traducida.
        if marca:  # Comprueba si se encontró una marca de triplo válida.
            origen = origenes.get(int(marca[1]))  # Recupera el origen correspondiente al índice capturado por la expresión regular.
            actual = (origen.indice_bloque, origen.linea_origen) if origen else None  # Asocia la marca con el índice de bloque y la línea original, si se conoce.
        elif re.match(r"\s*(?:mov rax,|ret\b|\.error_)", texto):  # Reconoce las instrucciones y etiquetas que inician o pertenecen al retorno global.
            actual = None  # Elimina el origen de bloque para no atribuir el epílogo a la última red.
        grupos[numero] = actual  # Registra la procedencia de la línea ASM actual, incluso cuando es global.
    return grupos  # Devuelve el mapa de procedencias para filtrar las representaciones.


def filas_listado(listado, maquina):  # Extrae las filas con bytes del listado y verifica su correspondencia con .text.
    """Extrae filas NASM solo si coinciden exactamente con los bytes de .text.

    Si el formato cambia o hay continuaciones, no se inventan direcciones:
    se devuelve None y el visor conserva el binario completo sin filtro.
    """
    filas = []  # Inicializa las filas que podrán utilizarse para mostrar y filtrar los bytes reales.
    posicion = 0  # Inicializa el desplazamiento esperado de la siguiente instrucción en .text.
    for linea in listado.splitlines():  # Examina el listado línea por línea sin modificar su contenido.
        m = re.match(r"^\s*(\d+)\s+([0-9A-Fa-f]{8})\s+([0-9A-Fa-f]+)(?:\s|$)", linea)  # Reconoce el número de línea ASM, la dirección hexadecimal y la codificación de bytes.
        if not m:  # Descarta las líneas que no contienen una fila reconocida de código máquina.
            continue  # Continúa buscando instrucciones que sí tienen dirección y bytes.
        try:  # Protege la conversión del campo hexadecimal a bytes.
            datos = bytes.fromhex(m[3])  # Decodifica el campo de bytes de la instrucción reconocida.
        except ValueError:  # Atiende campos hexadecimales que no representan bytes completos.
            return None  # Invalida el mapeo para evitar mostrar una correspondencia inventada.
        direccion = int(m[2], 16)  # Convierte la dirección hexadecimal en desplazamiento numérico dentro de .text.
        if direccion != posicion or maquina[direccion:direccion + len(datos)] != datos:  # Comprueba continuidad de direcciones y coincidencia exacta con el binario real.
            return None  # Invalida el listado si alguna fila no corresponde a los bytes extraídos.
        filas.append((int(m[1]), direccion, datos))  # Registra la línea ASM, el desplazamiento y los bytes verificados.
        posicion += len(datos)  # Avanza el desplazamiento esperado tantos bytes como contiene la fila.
    return filas if posicion == len(maquina) else None  # Entrega las filas solo si cubren exactamente todo el código máquina.


def texto_maquina(maquina, modo, filas=None):  # Convierte bytes en una representación textual hexadecimal o binaria.
    """Presenta bytes sin alterar su orden ni sus desplazamientos reales."""  # Documenta que los desplazamientos y el orden de bytes no se modifican.
    if filas is None:  # Selecciona la presentación completa cuando no se proporcionan filas filtradas.
        ancho = 8 if modo == "bin" else 16  # Usa ocho bytes por fila en binario y dieciséis en hexadecimal.
        filas = [(None, i, maquina[i:i + ancho]) for i in range(0, len(maquina), ancho)]  # Divide el binario en intervalos consecutivos manteniendo el desplazamiento real de cada uno.
    lineas = []  # Inicializa las líneas de texto que se mostrarán en el visor.
    for _, direccion, datos in filas:  # Recorre los desplazamientos y bytes sin necesitar la procedencia ASM de cada fila.
        texto = " ".join(f"{b:08b}" if modo == "bin" else f"{b:02X}" for b in datos)  # Formatea cada byte con ocho bits o dos dígitos hexadecimales según el modo.
        lineas.append(f"{direccion:08X}  {texto}")  # Antecede los bytes a su dirección relativa, formateada con ocho dígitos hexadecimales.
    return "\n".join(lineas)  # Une las filas con saltos de línea para mostrar o copiar el contenido.


# Solo palabras reservadas emitidas por nuestro generador x86-64.
_PALABRAS_ASM = re.compile(  # Compila el patrón de palabras de ensamblador que podrán convertirse a mayúsculas.
    r"(?<![\w.])(?:bits|section|global|mov|test|jz|cmp|jb|lea|jnz|ja|"  # Reconoce directivas y mnemónicos sin incluir partes de identificadores o etiquetas.
    r"bsr|neg|add|ret|dword|rax|eax|rcx|rdx|r8d?|r9d?|r10d?|r11d?)"  # Completa el patrón con instrucciones, tamaños de operando y registros admitidos.
    r"(?![\w.:])",  # Evita que el patrón coincida con fragmentos de nombres o etiquetas seguidos de dos puntos.
    re.IGNORECASE,  # Permite reconocer las palabras aunque su capitalización original sea distinta.
)  # Finaliza la expresión regular de palabras ASM reservadas.
_PREFIJO_LISTADO = re.compile(  # Compila el patrón que separa los campos numéricos del listado del texto ensamblador.
    r"^(\s*\d+[ \t]+(?:[0-9A-Fa-f]{8}[ \t]+[0-9A-Fa-f]+-?[ \t]+)?)"  # Reconoce la línea y opcionalmente su dirección y bytes, incluida una marca de continuación.
)  # Finaliza la expresión regular del prefijo del listado.


def formatear_asm(texto, *, listado=False):  # Aplica mayúsculas de presentación al ASM o al texto de instrucciones del listado.
    """Mayúsculas solo en la presentación: conserva símbolos, comentarios y bytes."""  # Documenta la conservación de símbolos, comentarios y bytes del listado.
    lineas = []  # Inicializa la colección de líneas con el nuevo formato visual.
    for linea in texto.splitlines(keepends=True):  # Recorre las líneas conservando los terminadores originales de cada una.
        prefijo = ""  # Inicializa el prefijo sin cambios para las líneas que no pertenecen al listado.
        if listado:  # Distingue el listado NASM de la fuente ensamblador sin campos numéricos.
            marca = _PREFIJO_LISTADO.match(linea)  # Intenta reconocer y separar los campos numéricos de la línea del listado.
            if marca is None:  # Comprueba si la línea carece de un prefijo reconocido.
                lineas.append(linea)  # Conserva íntegra una línea que no puede dividirse de forma segura.
                continue  # Continúa con la siguiente línea sin alterar la actual.
            prefijo = marca[0]  # Conserva el prefijo numérico tal como lo escribió NASM.
            linea = linea[marca.end():]  # Aísla el texto posterior al prefijo para formatear solo las instrucciones.
        codigo, separador, comentario = linea.partition(";")  # Divide la instrucción y el comentario NASM en el primer punto y coma.
        codigo = _PALABRAS_ASM.sub(lambda m: m[0].upper(), codigo)  # Convierte a mayúsculas las palabras reservadas reconocidas solo en la parte de código.
        lineas.append(prefijo + codigo + separador + comentario)  # Reconstruye la línea con los campos, separador y comentario originales intactos.
    return "".join(lineas)  # Une todas las líneas conservando sus terminadores originales.

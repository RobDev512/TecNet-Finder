"""Resultado del ensamblado COFF AMD64 y extracción de su sección de código."""  # Documenta el alcance de los modelos y la extracción de la sección ejecutable.
from dataclasses import dataclass  # Importa el decorador para construir el resultado de ensamblado.
from struct import unpack_from  # Importa la lectura de enteros binarios desde posiciones específicas del archivo.


@dataclass(frozen=True)  # Define una estructura de resultado con atributos que no se reasignan.
class ResultadoCodigoObjeto:  # Agrupa las representaciones textuales y binarias producidas por NASM.
    ensamblador: str  # Conserva el texto ensamblador utilizado para generar el objeto.
    objeto: bytes  # Conserva el archivo COFF completo y exportable, incluidos sus metadatos.
    listado: str  # Conserva el listado NASM que relaciona instrucciones con desplazamientos y bytes.
    codigo_maquina: bytes  # Conserva solo los bytes de instrucciones extraídos de la sección .text.

    @property  # Expone el tamaño del archivo completo como propiedad calculada.
    def tamano_objeto(self) -> int:  # Obtiene el número de bytes del archivo COFF exportable.
        return len(self.objeto)  # Cuenta los bytes del objeto completo.

    @property  # Expone el tamaño de código máquina como propiedad calculada.
    def tamano_codigo(self) -> int:  # Obtiene la longitud de la sección ejecutable del objeto.
        return len(self.codigo_maquina)  # Cuenta los bytes extraídos de .text, sin contar la cabecera ni los símbolos.


def extraer_codigo_maquina(objeto: bytes) -> bytes:  # Extrae y valida la sección de código de un objeto COFF AMD64.
    """Lee .text de un objeto COFF ordinario (no PE ni BigObj)."""  # Documenta que no se admiten ejecutables PE ni el formato BigObj.
    if len(objeto) < 20:  # Exige los 20 bytes mínimos de la cabecera COFF ordinaria.
        raise ValueError("Cabecera COFF incompleta.")  # Rechaza un objeto cuya cabecera no se puede leer completamente.
    maquina, secciones, _, _, _, opcional, _ = unpack_from("<HHIIIHH", objeto)  # Interpreta la cabecera little-endian y obtiene máquina, secciones y tamaño opcional.
    if maquina != 0x8664 or opcional != 0 or not secciones:  # Exige la máquina AMD64, cabecera opcional vacía y al menos una sección.
        raise ValueError("Se esperaba un objeto COFF AMD64.")  # Rechaza formatos ajenos al objeto COFF que genera NASM.
    fin_tabla = 20 + 40 * secciones  # Calcula el final de la tabla de secciones, con 40 bytes por entrada.
    if fin_tabla > len(objeto):  # Comprueba que la tabla completa existe dentro del archivo.
        raise ValueError("Tabla de secciones COFF incompleta.")  # Rechaza una tabla truncada antes de leer sus entradas.
    encontrados = []  # Inicializa una colección de las secciones .text encontradas.
    for i in range(secciones):  # Recorre los encabezados de todas las secciones declaradas.
        inicio = 20 + i * 40  # Calcula el desplazamiento del encabezado actual desde el inicio del COFF.
        nombre = objeto[inicio:inicio + 8].rstrip(b"\x00")  # Lee los ocho bytes del nombre y elimina el relleno nulo final.
        if nombre != b".text":  # Comprueba si la sección es distinta de la sección de instrucciones buscada.
            continue  # Continúa con la siguiente sección si el nombre no es .text.
        tamano, desplazamiento = unpack_from("<II", objeto, inicio + 16)  # Lee SizeOfRawData y PointerToRawData desde el encabezado de la sección.
        caracteristicas = unpack_from("<I", objeto, inicio + 36)[0]  # Recupera las banderas de características de la sección.
        if (not tamano or desplazamiento < fin_tabla  # Rechaza una sección vacía o cuyos datos comienzan dentro de las cabeceras.
                or desplazamiento + tamano > len(objeto)  # Rechaza una sección cuyo intervalo de datos sobrepasa el archivo.
                or not caracteristicas & 0x20):  # Exige que esté presente la bandera IMAGE_SCN_CNT_CODE de valor 0x20.
            raise ValueError("Sección .text inválida.")  # Informa que la sección de código no tiene una estructura aceptable.
        encontrados.append(objeto[desplazamiento:desplazamiento + tamano])  # Extrae los bytes del intervalo validado y los agrega a la colección.
    if len(encontrados) != 1:  # Exige que se haya encontrado exactamente una sección .text.
        raise ValueError("Se esperaba una única sección .text.")  # Rechaza los objetos sin sección de código o con secciones .text duplicadas.
    return encontrados[0]  # Devuelve los bytes de la única sección ejecutable aceptada.

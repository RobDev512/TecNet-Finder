"""Resultado del ensamblado COFF AMD64 y extracción de su sección de código."""
from dataclasses import dataclass
from struct import unpack_from


@dataclass(frozen=True)
class ResultadoCodigoObjeto:
    ensamblador: str
    objeto: bytes
    listado: str
    codigo_maquina: bytes

    @property
    def tamano_objeto(self) -> int:
        return len(self.objeto)

    @property
    def tamano_codigo(self) -> int:
        return len(self.codigo_maquina)


def extraer_codigo_maquina(objeto: bytes) -> bytes:
    """Lee .text de un objeto COFF ordinario (no PE ni BigObj)."""
    if len(objeto) < 20:
        raise ValueError("Cabecera COFF incompleta.")
    maquina, secciones, _, _, _, opcional, _ = unpack_from("<HHIIIHH", objeto)
    if maquina != 0x8664 or opcional != 0 or not secciones:
        raise ValueError("Se esperaba un objeto COFF AMD64.")
    fin_tabla = 20 + 40 * secciones
    if fin_tabla > len(objeto):
        raise ValueError("Tabla de secciones COFF incompleta.")
    encontrados = []
    for i in range(secciones):
        inicio = 20 + i * 40
        nombre = objeto[inicio:inicio + 8].rstrip(b"\x00")
        if nombre != b".text":
            continue
        tamano, desplazamiento = unpack_from("<II", objeto, inicio + 16)
        caracteristicas = unpack_from("<I", objeto, inicio + 36)[0]
        if (not tamano or desplazamiento < fin_tabla
                or desplazamiento + tamano > len(objeto)
                or not caracteristicas & 0x20):
            raise ValueError("Sección .text inválida.")
        encontrados.append(objeto[desplazamiento:desplazamiento + tamano])
    if len(encontrados) != 1:
        raise ValueError("Se esperaba una única sección .text.")
    return encontrados[0]

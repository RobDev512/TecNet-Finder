
"""Proceso auxiliar para ejecutar código nativo x86-64."""

import argparse
import ctypes
import json
import platform
import sys

from pathlib import Path

from Motor.compilacion.modelos_ejecucion import (
    CAMPOS_POR_REGISTRO,
    RegistroNativo,
    ResultadoEjecucionNativa,
)


# Limita la memoria que puede reservar el proceso auxiliar.
MAX_REGISTROS_NATIVOS = 1_000_000

# Versión del formato de comunicación entre procesos.
VERSION_PROTOCOLO = 1


def ejecutar_funcion_nativa(
    ruta_dll: Path,
    capacidad: int,
) -> ResultadoEjecucionNativa:
    """Ejecuta la función exportada y recupera su búfer de salida."""

    # Comprobar la compatibilidad del entorno de ejecución.
    if (
        sys.platform != "win32"
        or platform.machine().upper() not in {"AMD64", "X86_64"}
        or ctypes.sizeof(ctypes.c_void_p) != 8
    ):
        raise RuntimeError(
            "La ejecución nativa requiere Windows x64."
        )

    # Validar la capacidad antes de reservar memoria.
    if (
        type(capacidad) is not int
        or not 0 <= capacidad <= MAX_REGISTROS_NATIVOS
    ):
        raise ValueError(
            "Capacidad de ejecución fuera de los límites permitidos."
        )

    ruta_dll = Path(ruta_dll).resolve()

    if not ruta_dll.is_file():
        raise FileNotFoundError(
            "No se encontró la DLL generada."
        )

    # Cargar la biblioteca producida por el enlazador.
    biblioteca = ctypes.WinDLL(str(ruta_dll))

    # Recuperar la función exportada por nuestro compilador.
    funcion = biblioteca.tnf_calcular_vlsm

    # Definir el contrato de entrada y salida de la función.
    funcion.argtypes = (
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_uint64,
    )

    funcion.restype = ctypes.c_int64

    # Reservar al menos un registro físico para admitir
    # ejecuciones cuya capacidad lógica sea cero.
    cantidad_campos = (
        max(1, capacidad) * CAMPOS_POR_REGISTRO
    )

    tipo_buffer = ctypes.c_uint32 * cantidad_campos

    buffer = tipo_buffer()

    # Ejecutar realmente las instrucciones de código máquina.
    retorno = funcion(buffer, capacidad)

    # No interpretar el búfer cuando la rutina informa un error.
    if retorno < 0:
        return ResultadoEjecucionNativa(
            retorno=retorno,
            capacidad=capacidad,
            registros=(),
        )

    # Evitar cualquier lectura fuera de la capacidad declarada.
    if retorno > capacidad:
        raise ValueError(
            "El retorno nativo supera la capacidad del búfer."
        )

    registros = []

    # Recuperar únicamente los registros que informa la función.
    for indice in range(retorno):
        inicio = indice * CAMPOS_POR_REGISTRO
        fin = inicio + CAMPOS_POR_REGISTRO

        registro = RegistroNativo(
            *buffer[inicio:fin]
        )

        registros.append(registro)

    return ResultadoEjecucionNativa(
        retorno=retorno,
        capacidad=capacidad,
        registros=tuple(registros),
    )


def serializar_resultado(
    resultado: ResultadoEjecucionNativa,
) -> dict:
    """Convierte el resultado nativo al protocolo JSON."""

    return {
        "version": VERSION_PROTOCOLO,
        "estado": "resultado",
        "retorno": resultado.retorno,
        "capacidad": resultado.capacidad,
        "registros": [
            list(registro.como_tupla())
            for registro in resultado.registros
        ],
    }


def guardar_respuesta(
    ruta: Path,
    respuesta: dict,
) -> None:
    """Guarda la respuesta sin sobrescribir otro resultado."""

    with Path(ruta).open(
        "x",
        encoding="utf-8",
    ) as archivo:
        json.dump(
            respuesta,
            archivo,
            ensure_ascii=False,
        )


def main(argumentos=None) -> int:
    """Punto de entrada del proceso auxiliar."""

    parser = argparse.ArgumentParser(
        description="Ejecutor nativo interno de TecNet Finder."
    )

    parser.add_argument("dll", type=Path)
    parser.add_argument("capacidad", type=int)
    parser.add_argument("salida", type=Path)

    opciones = parser.parse_args(argumentos)

    try:
        resultado = ejecutar_funcion_nativa(
            opciones.dll,
            opciones.capacidad,
        )

        respuesta = serializar_resultado(resultado)

        guardar_respuesta(
            opciones.salida,
            respuesta,
        )

        return 0

    except (
        OSError,
        AttributeError,
        ValueError,
        RuntimeError,
        MemoryError,
    ) as exc:

        # Informar los errores controlados mediante el protocolo.
        respuesta = {
            "version": VERSION_PROTOCOLO,
            "estado": "error",
            "detalle": str(exc)[:2000],
        }

        try:
            guardar_respuesta(
                opciones.salida,
                respuesta,
            )

        except OSError:
            # El proceso principal detectará que no se generó
            # una respuesta válida.
            return 2

        return 1


if __name__ == "__main__":
    raise SystemExit(main())

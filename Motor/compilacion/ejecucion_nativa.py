
"""Servicio de enlazado y ejecución nativa aislada."""

import json
import os
import subprocess
import sys

from pathlib import Path
from tempfile import TemporaryDirectory

from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto

from Motor.compilacion.enlazador_objeto import EnlazadorObjeto

from Motor.compilacion.ejecutor_nativo import (
    MAX_REGISTROS_NATIVOS,
    VERSION_PROTOCOLO,
)

from Motor.compilacion.modelos_ejecucion import (
    CAMPOS_POR_REGISTRO,
    RegistroNativo,
    ResultadoEjecucionNativa,
)


class ErrorEjecucionNativa(RuntimeError):
    """Error técnico durante la ejecución del código objeto."""

    def __init__(self, codigo: str, detalle: str):
        self.codigo = codigo
        self.detalle = detalle

        super().__init__(f"{codigo}: {detalle}")


class ServicioEjecucionNativa:
    """Gestiona el enlazado y la ejecución mediante un subproceso."""

    def __init__(
        self,
        enlazador: EnlazadorObjeto | None = None,
        *, ejecutar_proceso=None,
    ):
        self._ejecutar_proceso = ejecutar_proceso
        # Permite sustituir el enlazador durante las pruebas.
        self.enlazador = (
            enlazador
            if enlazador is not None
            else EnlazadorObjeto()
        )

    def _construir_comando(
        self,
        dll: Path,
        capacidad: int,
        salida: Path,
    ) -> tuple[list[str], Path]:
        """Prepara el comando según el entorno de ejecución."""

        argumentos = [
            str(dll),
            str(capacidad),
            str(salida),
        ]

        # La aplicación empaquetada utilizará su propio
        # punto de entrada interno, sin iniciar la interfaz.
        if getattr(sys, "frozen", False):
            return (
                [
                    sys.executable,
                    "--ejecucion-nativa",
                    *argumentos,
                ],
                dll.parent,
            )

        # Durante el desarrollo se ejecuta el módulo Python.
        raiz = Path(__file__).resolve().parents[2]

        return (
            [
                sys.executable,
                "-X",
                "faulthandler",
                "-m",
                "Motor.compilacion.ejecutor_nativo",
                *argumentos,
            ],
            raiz,
        )

    def _leer_respuesta(
        self,
        salida: Path,
        capacidad: int,
    ) -> dict:
        """Lee y comprueba la estructura básica del protocolo."""

        # Limitar el tamaño de la respuesta para evitar
        # lecturas excesivas o archivos inesperadamente grandes.
        limite = 4096 + capacidad * 64

        try:
            with salida.open("rb") as archivo:
                contenido = archivo.read(limite + 1)

            if len(contenido) > limite:
                raise ValueError(
                    "La respuesta supera el tamaño permitido."
                )

            respuesta = json.loads(
                contenido.decode("utf-8")
            )

            if not isinstance(respuesta, dict):
                raise ValueError(
                    "La respuesta no es un objeto JSON."
                )

            version = respuesta.get("version")

            if (
                type(version) is not int
                or version != VERSION_PROTOCOLO
            ):
                raise ValueError(
                    "Versión de protocolo incompatible."
                )

            return respuesta

        except (OSError, ValueError) as exc:
            raise ErrorEjecucionNativa(
                "RESPUESTA_INVALIDA",
                str(exc),
            ) from exc

    def _reconstruir_resultado(
        self,
        respuesta: dict,
        capacidad: int,
    ) -> ResultadoEjecucionNativa:
        """Valida y reconstruye los registros enviados."""

        try:
            if respuesta.get("estado") != "resultado":
                raise ValueError(
                    "El subproceso no devolvió un resultado."
                )

            if (
                type(respuesta.get("capacidad")) is not int
                or respuesta["capacidad"] != capacidad
            ):
                raise ValueError(
                    "La capacidad de respuesta no coincide."
                )

            retorno = respuesta.get("retorno")
            datos = respuesta.get("registros")

            if type(retorno) is not int:
                raise ValueError(
                    "Valor de retorno inválido."
                )

            if not isinstance(datos, list):
                raise ValueError(
                    "Lista de registros inválida."
                )

            if retorno > capacidad:
                raise ValueError(
                    "El retorno supera la capacidad."
                )

            if len(datos) != max(0, retorno):
                raise ValueError(
                    "Cantidad de registros inconsistente."
                )

            registros = []

            for registro in datos:
                if (
                    not isinstance(registro, list)
                    or len(registro) != CAMPOS_POR_REGISTRO
                ):
                    raise ValueError(
                        "Estructura de registro inválida."
                    )

                registros.append(
                    RegistroNativo(*registro)
                )

            return ResultadoEjecucionNativa(
                retorno=retorno,
                capacidad=capacidad,
                registros=tuple(registros),
            )

        except ValueError as exc:
            raise ErrorEjecucionNativa(
                "RESPUESTA_INVALIDA",
                str(exc),
            ) from exc

    def ejecutar(
        self,
        objeto: ResultadoCodigoObjeto,
        capacidad: int,
    ) -> ResultadoEjecucionNativa:
        """Enlaza y ejecuta un objeto generado por el compilador."""

        # Validar las entradas antes de iniciar procesos.
        if not isinstance(objeto, ResultadoCodigoObjeto):
            raise ErrorEjecucionNativa(
                "OBJETO_INVALIDO",
                "Se esperaba un resultado de código objeto.",
            )

        if (
            type(capacidad) is not int
            or not 0 <= capacidad <= MAX_REGISTROS_NATIVOS
        ):
            raise ErrorEjecucionNativa(
                "CAPACIDAD_INVALIDA",
                "La capacidad está fuera del límite permitido.",
            )

        try:
            # La carpeta permanece disponible hasta que
            # el subproceso haya finalizado y liberado la DLL.
            with TemporaryDirectory(
                prefix="TNF-ejecucion-"
            ) as temporal:

                carpeta = Path(temporal).resolve()

                # Reutilizar el objeto existente.
                dll = self.enlazador.enlazar(
                    objeto.objeto,
                    carpeta,
                )

                salida = carpeta / "resultado.json"

                comando, directorio = self._construir_comando(
                    dll,
                    capacidad,
                    salida,
                )

                # El proceso principal nunca carga la DLL.
                proceso = (self._ejecutar_proceso or subprocess.run)(
                    comando,
                    cwd=directorio,
                    capture_output=True,
                    timeout=30,
                    creationflags=(
                        subprocess.CREATE_NO_WINDOW
                        if os.name == "nt"
                        else 0
                    ),
                )

                # Recuperar errores controlados del ejecutor.
                if proceso.returncode == 1 and salida.is_file():
                    respuesta = self._leer_respuesta(
                        salida,
                        capacidad,
                    )

                    if respuesta.get("estado") == "error":
                        detalle = respuesta.get("detalle")

                        if isinstance(detalle, str):
                            raise ErrorEjecucionNativa(
                                "ERROR_EJECUTOR",
                                detalle[:2000],
                            )

                # Detectar terminaciones anormales, incluyendo
                # posibles violaciones de acceso de Windows.
                if proceso.returncode != 0:
                    codigo = proceso.returncode & 0xFFFFFFFF

                    detalle = proceso.stderr.decode(
                        "utf-8",
                        errors="replace",
                    )[:2000]

                    raise ErrorEjecucionNativa(
                        "FALLO_SUBPROCESO",
                        (
                            f"Código de salida: "
                            f"0x{codigo:08X}. {detalle}"
                        ),
                    )

                respuesta = self._leer_respuesta(
                    salida,
                    capacidad,
                )

                return self._reconstruir_resultado(
                    respuesta,
                    capacidad,
                )

        except subprocess.TimeoutExpired as exc:
            raise ErrorEjecucionNativa(
                "TIEMPO_AGOTADO",
                "El ejecutor superó el tiempo permitido.",
            ) from exc

        except OSError as exc:
            raise ErrorEjecucionNativa(
                "ERROR_RECURSOS",
                str(exc),
            ) from exc

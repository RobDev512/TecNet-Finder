
"""Modelos de resultados obtenidos mediante ejecución nativa x86-64."""

from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network


MAX_UINT32 = 0xFFFFFFFF
CAMPOS_POR_REGISTRO = 4
BYTES_POR_REGISTRO = 16


@dataclass(frozen=True)
class RegistroNativo:
    """Representa los cuatro valores escritos por el código máquina."""

    red: int
    broadcast: int
    prefijo: int
    hosts: int

    def __post_init__(self):
        # Validar los valores recuperados del búfer uint32.
        for valor in (
            self.red,
            self.broadcast,
            self.prefijo,
            self.hosts,
        ):
            if type(valor) is not int or not 0 <= valor <= MAX_UINT32:
                raise ValueError("Valor nativo uint32 inválido.")

        # El modelo VLSM requiere direcciones de red y broadcast.
        if not 0 <= self.prefijo <= 30:
            raise ValueError("Prefijo nativo inválido.")

        if self.hosts == 0:
            raise ValueError("Cantidad de hosts inválida.")

        # Comprobar alineación y consistencia del registro recibido.
        subred = IPv4Network(
            (self.red, self.prefijo),
            strict=True,
        )

        if int(subred.broadcast_address) != self.broadcast:
            raise ValueError("Broadcast nativo inconsistente.")

        if self.hosts > self.hosts_disponibles:
            raise ValueError("La subred no admite los hosts solicitados.")

    @property
    def direccion_red(self) -> str:
        return str(IPv4Address(self.red))

    @property
    def direccion_broadcast(self) -> str:
        return str(IPv4Address(self.broadcast))

    @property
    def cidr(self) -> str:
        return f"/{self.prefijo}"

    @property
    def mascara(self) -> str:
        return str(
            IPv4Network((self.red, self.prefijo)).netmask
        )

    @property
    def hosts_disponibles(self) -> int:
        return self.broadcast - self.red - 1

    @property
    def primera_ip(self) -> str:
        return str(IPv4Address(self.red + 1))

    @property
    def ultima_ip(self) -> str:
        return str(IPv4Address(self.broadcast - 1))

    def como_tupla(self) -> tuple[int, int, int, int]:
        """Devuelve los cuatro valores nativos sin transformación."""

        return (
            self.red,
            self.broadcast,
            self.prefijo,
            self.hosts,
        )


@dataclass(frozen=True)
class ResultadoEjecucionNativa:
    """Resultado de invocar la función tnf_calcular_vlsm."""

    retorno: int
    capacidad: int
    registros: tuple[RegistroNativo, ...]

    def __post_init__(self):
        if type(self.capacidad) is not int or self.capacidad < 0:
            raise ValueError("Capacidad del búfer inválida.")

        if type(self.retorno) is not int:
            raise ValueError("Valor de retorno inválido.")

        if not isinstance(self.registros, tuple):
            raise ValueError("Se esperaba una tupla de registros.")

        if any(
            not isinstance(registro, RegistroNativo)
            for registro in self.registros
        ):
            raise ValueError("Registro nativo inválido.")

        # Admitir exclusivamente los códigos de error conocidos.
        if self.retorno < 0:
            if self.retorno not in (-1, -2):
                raise ValueError("Código de retorno desconocido.")

            if self.registros:
                raise ValueError(
                    "Una ejecución fallida no admite resultados válidos."
                )

            return

        # Impedir lecturas o resultados fuera del búfer declarado.
        if self.retorno > self.capacidad:
            raise ValueError("El retorno supera la capacidad del búfer.")

        if len(self.registros) != self.retorno:
            raise ValueError("Cantidad de registros inconsistente.")

    @property
    def exitoso(self) -> bool:
        return self.retorno >= 0

    @property
    def cantidad_subredes(self) -> int:
        return len(self.registros)

    @property
    def bytes_capacidad(self) -> int:
        return self.capacidad * BYTES_POR_REGISTRO

    @property
    def bytes_resultados(self) -> int:
        return self.cantidad_subredes * BYTES_POR_REGISTRO

    @property
    def error_nativo(self) -> str | None:
        if self.retorno == -1:
            return "BUFFER_INVALIDO"

        if self.retorno == -2:
            return "ERROR_RED"

        return None

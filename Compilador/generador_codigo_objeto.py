# ============================================================
# Archivo: generador_codigo_objeto.py
# Proyecto: TecNet Finder
# Materia: Lenguajes y Autómatas II
#
# Descripción:
# Traduce el código intermedio optimizado a ensamblador
# x86-64 compatible con NASM y Windows.
# ============================================================

from ipaddress import IPv4Network
from Motor.compilacion.triplos import (
    ReferenciaTriplo,
    ResultadoIntermedio,
)

class GeneradorCodigoObjeto:
    def generar(self, codigo: ResultadoIntermedio) -> str:
        triplos = codigo.triplos

        # Contar las subredes que producirá el programa
        cantidad = sum(
            t.operador == "ASIGNAR_VLSM"
            for t in triplos
        )

        # Encabezado del programa ensamblador
        lineas = [
            "BITS 64",
            "section .text",
            "global tnf_calcular_vlsm",
            "tnf_calcular_vlsm:",
        ]

        # Comprobar la memoria de salida.
        if cantidad:
            lineas.extend([
                "    test rcx, rcx",
                "    jz .error_buffer",
                f"    cmp rdx, {cantidad}",
                "    jb .error_buffer",
            ])

        cursor = None
        i = 0

        while i < len(triplos):
            triplo = triplos[i]

            # Traducir el inicio de una red.
            if triplo.operador == "INICIAR_RED":
                red = IPv4Network(
                    f"{triplo.argumento1}{triplo.argumento2}",
                    strict=True
                )

                if not 8 <= red.prefixlen <= 30:
                    raise ValueError("Prefijo de red fuera del rango admitido (8-30).")

                lineas.extend([
                    f"    ; Triplo {triplo.indice}: INICIAR_RED",
                    f"    mov r8d, 0x{int(red.network_address):08X}",
                    f"    mov r11d, 0x{int(red.broadcast_address):08X}",
                ])

                cursor = triplo.indice
                i += 1
                continue

            # Recuperar una solicitud optimizada completa.
            secuencia = triplos[i: i + 3]

            if cursor is None or tuple (
                t.operador for t in secuencia
            ) != (
                "SOLICITUD",
                "ASIGNAR_VLSM",
                "SIGUIENTE_CURSOR"
            ):
                raise ValueError("Se necesita una secuencia VLSM optimizada")

            solicitud, asignacion, siguiente = secuencia

            hosts = solicitud.argumento1
            tamano = solicitud.argumento2

            # Validar las constantes proporcionadas.
            if (
                type(hosts) is not int
                or not 1 <= hosts <= 16777214
                or type(tamano) is not int
                or tamano != 1 << (hosts + 1).bit_length()
            ):
                raise ValueError("Tamaño de bloque constante invalido.")

            # Comprobar las referencias entre instrucciones.
            if (
                asignacion.argumento1 != ReferenciaTriplo(cursor)
                or asignacion.argumento2 != ReferenciaTriplo(solicitud.indice)
                or siguiente.argumento1 != ReferenciaTriplo(asignacion.indice)
            ):
                raise ValueError("Referencias VLSM incompatibles.")

            # Generar las instrucciones x86-64.
            lineas.extend([
                f"    ; Triplo {solicitud.indice}: SOLICITUD",
                f"    mov r9d, {tamano}",

                f"    ; Triplo {asignacion.indice}: ASIGNAR_VLSM",

                # Comprobar alineacion.
                "    lea rax, [r9 - 1]",
                "    test r8, rax",
                "    jnz .error_red",

                # Calcular broadcast y comprobar capacidad.
                "    lea r10, [r8 + r9 - 1]",
                "    cmp r10, r11",
                "    ja .error_red",

                # Calcular el prefijo CIDR.
                "    bsr eax, r9d",
                "    neg eax",
                "    add eax, 32",

                # Almacenar los resultados.
                "    mov dword [rcx], r8d",
                "    mov dword [rcx + 4], r10d",
                "    mov dword [rcx + 8], eax",
                f"    mov dword [rcx + 12], {hosts}",

                # Avanzar la posicion de memoria.
                "    add rcx, 16",

                f"    ; Triplo {siguiente.indice}: SIGUIENTE_CURSOR",
                "    lea r8, [r10 + 1]",
            ])

            cursor = siguiente.indice
            i += 3

        # Generar el retorno y las etiquetas de error.
        lineas.extend([
            f"    mov rax, {cantidad}",
            "    ret",

            ".error_buffer:",
            "    mov rax, -1",
            "    ret",

            ".error_red:",
            "    mov rax, -2",
            "    ret",
        ])

        return "\n".join(lineas) + "\n"
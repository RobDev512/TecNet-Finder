"""Emite un programa NASM Win64 completo a partir de la función VLSM.

El anfitrión presenta registros calculados por la función, no resultados
precalculados por Python. io64.inc pertenece al entorno SASM.
"""

from Motor.compilacion.triplos import ResultadoIntermedio


_ANFITRION = """; TecNet Finder - programa completo para SASM (NASM x64)
; Generado automaticamente. No requiere pegar un anfitrion externo.
%include "io64.inc"
BITS 64
%define TNF_CAPACIDAD {capacidad}

; Imprimir IPv4 desde una palabra de 32 bits (little-endian).
%macro TNF_IPV4 1
    PRINT_UDEC 1, [rel %1 + 3]
    PRINT_STRING "."
    PRINT_UDEC 1, [rel %1 + 2]
    PRINT_STRING "."
    PRINT_UDEC 1, [rel %1 + 1]
    PRINT_STRING "."
    PRINT_UDEC 1, [rel %1]
%endmacro

section .bss
    alignb 16
    tnf_buffer resb TNF_CAPACIDAD * 16
    tnf_retorno resq 1
    tnf_indice resq 1
    tnf_red resd 1
    tnf_broadcast resd 1
    tnf_prefijo resd 1
    tnf_hosts resd 1
    tnf_disponibles resd 1
    tnf_mascara resd 1
    tnf_primera resd 1
    tnf_ultima resd 1

section .text
global main
main:
    push rbp
    mov rbp, rsp
    sub rsp, 32

    ; ABI Windows x64: RCX = buffer, RDX = capacidad en registros.
    lea rcx, [rel tnf_buffer]
    mov edx, TNF_CAPACIDAD
    call tnf_calcular_vlsm
    mov [rel tnf_retorno], rax

    ; RAX es la cantidad escrita o un codigo de error firmado.
    PRINT_STRING "Retorno: "
    PRINT_DEC 8, [rel tnf_retorno]
    NEWLINE
    mov rax, [rel tnf_retorno]
    cmp rax, -1
    je tnf_host_error_buffer
    cmp rax, -2
    je tnf_host_error_red
    test rax, rax
    js tnf_host_error_inesperado
    cmp rax, TNF_CAPACIDAD
    ja tnf_host_error_inesperado

    PRINT_STRING "Subredes: "
    PRINT_UDEC 8, [rel tnf_retorno]
    NEWLINE
    PRINT_STRING "Bytes de resultados: "
    mov rax, [rel tnf_retorno]
    shl rax, 4
    PRINT_UDEC 8, rax
    NEWLINE
    NEWLINE
    PRINT_STRING "No. | Hosts | Disponibles | Red | CIDR | Mascara | Primera IP | Ultima IP | Broadcast"
    NEWLINE
    mov qword [rel tnf_indice], 0

tnf_host_recorrer:
    mov rax, [rel tnf_indice]
    cmp rax, [rel tnf_retorno]
    jae tnf_host_fin_ok
    shl rax, 4
    lea r10, [rel tnf_buffer]
    add r10, rax

    ; Leer los cuatro campos producidos por el codigo de TecNet Finder.
    mov eax, [r10]
    mov [rel tnf_red], eax
    mov eax, [r10 + 4]
    mov [rel tnf_broadcast], eax
    mov eax, [r10 + 8]
    mov [rel tnf_prefijo], eax
    mov eax, [r10 + 12]
    mov [rel tnf_hosts], eax

    ; Calcular solo los campos derivados para presentacion.
    mov ecx, [rel tnf_prefijo]
    cmp ecx, 8
    jb tnf_host_error_inesperado
    cmp ecx, 30
    ja tnf_host_error_inesperado
    mov ecx, 32
    sub ecx, [rel tnf_prefijo]
    mov eax, 0xffffffff
    shl eax, cl
    mov [rel tnf_mascara], eax
    mov eax, [rel tnf_broadcast]
    sub eax, [rel tnf_red]
    dec eax
    mov [rel tnf_disponibles], eax
    mov eax, [rel tnf_red]
    inc eax
    mov [rel tnf_primera], eax
    mov eax, [rel tnf_broadcast]
    dec eax
    mov [rel tnf_ultima], eax

    ; Mostrar una fila. No se usa un interprete de triplos.
    mov rax, [rel tnf_indice]
    inc rax
    PRINT_UDEC 8, rax
    PRINT_STRING " | "
    PRINT_UDEC 4, [rel tnf_hosts]
    PRINT_STRING " | "
    PRINT_UDEC 4, [rel tnf_disponibles]
    PRINT_STRING " | "
    TNF_IPV4 tnf_red
    PRINT_STRING " | /"
    PRINT_UDEC 4, [rel tnf_prefijo]
    PRINT_STRING " | "
    TNF_IPV4 tnf_mascara
    PRINT_STRING " | "
    TNF_IPV4 tnf_primera
    PRINT_STRING " | "
    TNF_IPV4 tnf_ultima
    PRINT_STRING " | "
    TNF_IPV4 tnf_broadcast
    NEWLINE
    inc qword [rel tnf_indice]
    jmp tnf_host_recorrer

tnf_host_error_buffer:
    PRINT_STRING "Error -1: buffer insuficiente o nulo."
    NEWLINE
    jmp tnf_host_fin_error

tnf_host_error_red:
    PRINT_STRING "Error -2: asignacion de red invalida."
    NEWLINE
    jmp tnf_host_fin_error

tnf_host_error_inesperado:
    PRINT_STRING "Error: resultado fuera del contrato nativo."
    NEWLINE

tnf_host_fin_error:
    mov eax, 1
    jmp tnf_host_fin

tnf_host_fin_ok:
    xor eax, eax

extern _isatty
extern getchar

tnf_host_fin:
    sub rsp, 16
    mov [rsp + 32], eax

    ; Comprobar entrada interactiva
    xor ecx, ecx
    call _isatty
    test eax, eax
    jz tnf_host_cerrar

    ; Comprobar salida interactiva
    mov ecx, 1
    call _isatty
    test eax, eax
    jz tnf_host_cerrar

    NEWLINE
    PRINT_STRING "Presiona ENTER para cerrar..."

tnf_host_esperar_enter:
    call getchar
    cmp eax, -1
    je tnf_host_cerrar
    cmp eax, 10
    jne tnf_host_esperar_enter

tnf_host_cerrar:
    mov eax, [rsp + 32]
    add rsp, 16
    add rsp, 32
    pop rbp
    ret
"""


def generar_programa_sasm(codigo: ResultadoIntermedio, ensamblador: str) -> str:
    """Compone el programa ejecutable sin alterar la función del objeto COFF."""
    cantidad = sum(t.operador == "ASIGNAR_VLSM" for t in codigo.triplos)
    # Un buffer de al menos un registro mantiene válida su dirección aun
    # cuando se utilice el generador de forma independiente con cero subredes.
    capacidad = max(1, cantidad)
    return (
        _ANFITRION.format(capacidad=capacidad)
        + "\n; INICIO DEL CODIGO GENERADO A PARTIR DE TRIPLOS\n"
        + ensamblador
    )

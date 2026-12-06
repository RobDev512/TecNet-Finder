# ============================================================
# Archivo: generador_codigo_objeto.py
# Proyecto: TecNet Finder
# Materia: Lenguajes y Autómatas II
#
# Descripción:
# Traduce el código intermedio optimizado a ensamblador
# x86-64 compatible con NASM y Windows.
# ============================================================

from ipaddress import IPv4Network  # Importa la representación estricta de redes IPv4 para obtener sus límites.
from Motor.compilacion.triplos import (  # Abre la importación de los modelos de la representación intermedia.
    ReferenciaTriplo,  # Permite comparar referencias entre solicitudes, asignaciones y cursores.
    ResultadoIntermedio,  # Proporciona la secuencia de triplos optimizados que recibe el traductor.
)  # Finaliza la importación de los modelos utilizados por el generador.

class GeneradorCodigoObjeto:  # Implementa la traducción de los triplos optimizados a NASM x86-64.
    def generar(self, codigo: ResultadoIntermedio) -> str:  # Recibe la representación intermedia y devuelve el texto ensamblador completo.
        triplos = codigo.triplos  # Obtiene la secuencia ordenada que será traducida sin modificarla.

        # Contar las subredes que producirá el programa
        cantidad = sum(  # Cuenta cuántos registros de salida deberá poder almacenar el llamador.
            t.operador == "ASIGNAR_VLSM"  # Suma uno por cada instrucción que produce una asignación de subred.
            for t in triplos  # Examina todas las operaciones de la representación optimizada.
        )  # Termina el cálculo del número de subredes.

        # Encabezado del programa ensamblador
        lineas = [  # Inicializa las líneas de texto que compondrán el programa NASM.
            "BITS 64",  # Selecciona la codificación de instrucciones en modo de 64 bits.
            "section .text",  # Coloca las instrucciones en la sección ejecutable .text del objeto.
            "global tnf_calcular_vlsm",  # Exporta el símbolo de entrada que podrá resolver un enlazador.
            "tnf_calcular_vlsm:",  # Define la etiqueta inicial de la función generada.
        ]  # Termina el encabezado inicial del ensamblador.

        # Comprobar la memoria de salida.
        if cantidad:  # Emite controles de memoria solo si existen resultados que almacenar.
            lineas.extend([  # Añade las instrucciones iniciales para validar los argumentos de la función.
                "    test rcx, rcx",  # Comprueba si RCX, el puntero al búfer según la ABI Windows x64, es nulo.
                "    jz .error_buffer",  # Salta al retorno de error si el puntero es cero.
                f"    cmp rdx, {cantidad}",  # Compara RDX, capacidad expresada en registros, con el número necesario.
                "    jb .error_buffer",  # Salta al error si la capacidad sin signo es menor que la requerida.
            ])  # Termina las comprobaciones del búfer de salida.

        cursor = None  # Inicializa el índice del último triplo que representa el cursor de red.
        i = 0  # Inicializa el índice de recorrido del código optimizado.

        while i < len(triplos):  # Traduce los triplos hasta consumir toda la secuencia de entrada.
            triplo = triplos[i]  # Recupera la instrucción que inicia la operación actual.

            # Traducir el inicio de una red.
            if triplo.operador == "INICIAR_RED":  # Distingue una nueva red base de una solicitud de subred.
                red = IPv4Network(  # Construye la red IPv4 con los operandos del triplo de inicio.
                    f"{triplo.argumento1}{triplo.argumento2}",  # Concatena la dirección y la máscara CIDR de la red.
                    strict=True  # Exige que la dirección represente exactamente el inicio de la red.
                )  # Finaliza la construcción y validación de la red IPv4.

                if not 8 <= red.prefixlen <= 30:  # Comprueba que el prefijo pertenece al dominio admitido por el DSL.
                    raise ValueError("Prefijo de red fuera del rango admitido (8-30).")  # Interrumpe la traducción si la red no pertenece al rango de prefijos soportado.

                lineas.extend([  # Añade las instrucciones que inicializan los límites de la nueva red.
                    f"    ; Triplo {triplo.indice}: INICIAR_RED",  # Identifica el índice original del triplo optimizado en un comentario NASM.
                    f"    mov r8d, 0x{int(red.network_address):08X}",  # Carga la dirección inicial de red en R8D; la escritura de 32 bits limpia la mitad alta de R8.
                    f"    mov r11d, 0x{int(red.broadcast_address):08X}",  # Carga el broadcast máximo de la red base en R11D.
                ])  # Finaliza las instrucciones de inicialización de esa red.

                cursor = triplo.indice  # Registra el triplo que representa el cursor recién inicializado.
                i += 1  # Consume la instrucción de inicio de red.
                continue  # Reinicia el recorrido para traducir la primera solicitud de esa red.

            # Recuperar una solicitud optimizada completa.
            secuencia = triplos[i: i + 3]  # Extrae las tres operaciones consecutivas que forman una asignación optimizada.

            if cursor is None or tuple (  # Exige un cursor inicializado y contrasta los operadores con el patrón requerido.
                t.operador for t in secuencia  # Obtiene los nombres de operadores de la secuencia candidata.
            ) != (  # Inicia la tupla de operadores que deben aparecer en orden.
                "SOLICITUD",  # Exige una solicitud con tamaño de bloque ya calculado.
                "ASIGNAR_VLSM",  # Exige la asignación que consume la solicitud.
                "SIGUIENTE_CURSOR"  # Exige el avance del cursor después de la asignación.
            ):  # Finaliza la comparación del patrón de tres instrucciones.
                raise ValueError("Se necesita una secuencia VLSM optimizada")  # Rechaza código que no cumple la estructura del resultado optimizado.

            solicitud, asignacion, siguiente = secuencia  # Descompone la secuencia en las tres operaciones esperadas.

            hosts = solicitud.argumento1  # Recupera la cantidad de hosts que quedará en el registro de salida.
            tamano = solicitud.argumento2  # Recupera el tamaño constante del bloque en número de direcciones.

            # Validar las constantes proporcionadas.
            if (  # Inicia las comprobaciones del dominio y coherencia de las constantes.
                type(hosts) is not int  # Exige que los hosts sean un entero exacto, excluyendo valores booleanos.
                or not 1 <= hosts <= 16777214  # Comprueba que la solicitud cabe dentro del máximo rango de hosts admitido.
                or type(tamano) is not int  # Exige que el tamaño precalculado sea un entero literal.
                or tamano != 1 << (hosts + 1).bit_length()  # Verifica con bit_length que sea la menor potencia de dos capaz de incluir hosts más dos.
            ):  # Cierra la condición que detecta constantes incorrectas.
                raise ValueError("Tamaño de bloque constante invalido.")  # Impide generar instrucciones a partir de una solicitud inconsistente.

            # Comprobar las referencias entre instrucciones.
            if (  # Inicia la validación de referencias entre las tres instrucciones.
                asignacion.argumento1 != ReferenciaTriplo(cursor)  # Exige que la asignación utilice el cursor activo de la red.
                or asignacion.argumento2 != ReferenciaTriplo(solicitud.indice)  # Exige que la asignación consuma la solicitud que acaba de recuperarse.
                or siguiente.argumento1 != ReferenciaTriplo(asignacion.indice)  # Exige que el nuevo cursor proceda de esa misma asignación.
            ):  # Termina la comprobación de las dependencias VLSM.
                raise ValueError("Referencias VLSM incompatibles.")  # Rechaza referencias incompatibles antes de emitir ensamblador.

            # Generar las instrucciones x86-64.
            lineas.extend([  # Añade el bloque de instrucciones de una asignación de subred.
                f"    ; Triplo {solicitud.indice}: SOLICITUD",  # Marca en el texto el origen de las instrucciones de solicitud.
                f"    mov r9d, {tamano}",  # Carga el tamaño constante de bloque en R9D, ampliado a R9 con ceros.

                f"    ; Triplo {asignacion.indice}: ASIGNAR_VLSM",  # Marca el inicio de la traducción de ASIGNAR_VLSM.

                # Comprobar alineacion.
                "    lea rax, [r9 - 1]",  # Calcula en RAX la máscara de bits bajos del tamaño de bloque menos uno.
                "    test r8, rax",  # Comprueba que el cursor R8 está alineado al tamaño de la subred.
                "    jnz .error_red",  # Salta al error de red si algún bit de la máscara está activado.

                # Calcular broadcast y comprobar capacidad.
                "    lea r10, [r8 + r9 - 1]",  # Calcula el broadcast en R10 usando aritmética de 64 bits para evitar desbordamientos IPv4.
                "    cmp r10, r11",  # Compara el broadcast calculado con el máximo de la red base.
                "    ja .error_red",  # Salta al error si el broadcast sin signo supera el límite.

                # Calcular el prefijo CIDR.
                "    bsr eax, r9d",  # Encuentra en EAX el índice del bit más significativo del tamaño, equivalente a log2.
                "    neg eax",  # Niega ese exponente para preparar la resta del prefijo.
                "    add eax, 32",  # Calcula 32 menos el exponente, es decir, el prefijo CIDR.

                # Almacenar los resultados.
                "    mov dword [rcx], r8d",  # Escribe la dirección de red como entero sin signo de 32 bits en el desplazamiento cero.
                "    mov dword [rcx + 4], r10d",  # Escribe la dirección de broadcast en el segundo campo de cuatro bytes.
                "    mov dword [rcx + 8], eax",  # Escribe el prefijo CIDR en el tercer campo del registro.
                f"    mov dword [rcx + 12], {hosts}",  # Escribe los hosts solicitados en el cuarto campo del registro.

                # Avanzar la posicion de memoria.
                "    add rcx, 16",  # Avanza el puntero 16 bytes hasta el siguiente registro de salida.

                f"    ; Triplo {siguiente.indice}: SIGUIENTE_CURSOR",  # Marca el triplo responsable de actualizar el cursor.
                "    lea r8, [r10 + 1]",  # Calcula en R8 la dirección siguiente, incluso si vale 2 elevado a 32.
            ])  # Finaliza las instrucciones de la asignación optimizada.

            cursor = siguiente.indice  # Actualiza la referencia de cursor para la próxima solicitud.
            i += 3  # Consume las tres instrucciones que se acaban de traducir.

        # Generar el retorno y las etiquetas de error.
        lineas.extend([  # Añade las instrucciones de retorno normal y los manejadores de error.
            f"    mov rax, {cantidad}",  # Carga en RAX la cantidad de registros escritos como resultado de éxito.
            "    ret",  # Retorna al código llamador con la convención de Windows x64.

            ".error_buffer:",  # Define la etiqueta local para los errores de capacidad o puntero.
            "    mov rax, -1",  # Devuelve -1 como indicador de búfer insuficiente o nulo.
            "    ret",  # Retorna al llamador sin ejecutar las instrucciones siguientes.

            ".error_red:",  # Define la etiqueta local para errores de alineación o límites de red.
            "    mov rax, -2",  # Devuelve -2 para indicar una asignación inválida.
            "    ret",  # Retorna al llamador después de informar el error de red.
        ])  # Finaliza el bloque de retorno y manejadores de error.

        return "\n".join(lineas) + "\n"  # Une las instrucciones con saltos de línea y termina la fuente NASM con otro salto.
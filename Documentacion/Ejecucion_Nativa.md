# TecNet Finder — Ejecución nativa VLSM

**v1.4.1 Native Execution Update · rama de desarrollo**

## Alcance y estado

El compilador conserva las seis fases: léxico, sintáctico, semántico, código intermedio, optimización y generación de código objeto. La ejecución es una funcionalidad complementaria de la última fase, no un séptimo análisis. La salida de compilación es ensamblador NASM y objeto COFF AMD64; la salida de ejecución son los resultados VLSM del programa generado.

Se aprobaron 978 pruebas tras el motor, 1007 tras la interfaz, 1014 en la fase 4 y 1018 en la fase 5. Se verificó la ejecución desde código fuente y el EXE empaquetado, además de la actualización desde v1.4.0 en Windows.

## Uso en la aplicación

1. Escribe y compila el DSL. Espera a que el objeto esté disponible.
2. Abre **Fases posteriores → Código objeto**. A la izquierda están ensamblador, listado NASM, hexadecimal y binario. A la derecha, Salida de ejecución.
3. Pulsa Ejecutar. No se ejecuta automáticamente al compilar. El objeto ya generado se enlaza sin reensamblar; el selector de instrucciones únicamente afecta la visualización.
4. Consulta las pestañas Tabla y Texto. La tabla contiene Red, Hosts solicitados, Hosts disponibles, Dirección de red, CIDR, Máscara, Primera IP, Última IP y Broadcast. El nombre de red procede de los metadatos del bloque (si no existe `NAME`, se utiliza su IP base).
5. Copia la salida o guárdala como TXT. La vista de texto está localizada; el TXT exportado mantiene el formato en español del motor. El reporte completo de compilación sigue siendo una función distinta.
6. Detener solicita la cancelación de la operación activa. Si cambias el código o recompilas, se invalidan los resultados y no se publica una respuesta tardía. Si la entrada tiene errores recuperables, únicamente se ejecutan los bloques aceptados y se indica que la entrada es parcial. Si no hay objeto válido, no se ejecuta nada.

El divisor conserva los mínimos horizontales (referencias de 400 y 760 píxeles lógicos, ampliadas según idioma y fuente); cuando no caben ambos paneles, se apilan. La tabla usa el ancho disponible y conserva desplazamiento cuando las columnas no caben.

## Ejecución fuera del compilador

El menú de terminal ofrece tres alternativas:

| Acción | Contenido y requisitos |
|---|---|
| Copiar script ASM (NASM + LLD + Python x64) | PowerShell autónomo con ensamblador completo y llamador; requiere NASM, LLD y Python x64 en Windows. |
| Copiar script OBJ (LLD + Python x64) | PowerShell autónomo con objeto completo codificado en Base64 y llamador; no requiere NASM. |
| Copiar código visible para uso externo | En la vista Ensamblador copia el programa completo compatible con SASM; las demás representaciones conservan su comportamiento. |

Pega los dos primeros scripts en **PowerShell**, no CMD. En el script se puede configurar `RUTA_TXT` con una ruta absoluta nueva para guardar la salida, o `RUTA_OBJETO` para usar el objeto previamente guardado cuya huella coincida. No se necesita que TecNet Finder esté abierto. El objeto `.obj` no es un EXE, y el ASM interno representa una función Windows x64. La vista Ensamblador genera además un programa completo para SASM. Para ejecutarlo con otra herramienta deben respetarse el formato y el ABI, o enlazarlo con un llamador compatible. EMU8086 es de 16 bits y no es compatible con este destino. Un depurador x64 requiere un ejecutable o llamador enlazado, no solamente pegar el texto.

## Contrato técnico

```text
DSL -> triplos -> OPT001 -> ASM NASM -> COFF AMD64
                                           |
                                      LLD /dll
                                           |
                                    DLL temporal
                                           |
                             subproceso auxiliar ctypes
                                           |
                                buffer uint32 / JSON
                                           |
                          equivalencia -> tabla / texto
```

`tnf_calcular_vlsm` usa el convenio Windows x64: RCX es el puntero al búfer, RDX la capacidad en registros y RAX el retorno entero con signo de 64 bits. Por registro se escriben cuatro valores `uint32` (16 bytes en total), en orden red, broadcast, prefijo y hosts solicitados. La salida positiva es el número de registros; cero indica ausencia de registros; −1 señala búfer inválido o insuficiente y −2 error de red. Un retorno de error no publica resultados parciales de memoria. El límite de capacidad del ejecutor es 1 000 000 registros; se reservan al menos 16 bytes físicamente incluso con capacidad lógica cero.

Los valores de red, broadcast, prefijo y hosts solicitados se recuperan de memoria nativa; máscara, hosts disponibles y rango útil se derivan de esos valores. El nombre y origen son metadatos de compilación. Las referencias del intérprete verifican equivalencia; no sustituyen los resultados nativos. Si existe una discrepancia se rechaza la salida.

| Módulo | Responsabilidad |
|---|---|
| `Motor/compilacion/enlazador_objeto.py` | Validar COFF, localizar LLD y generar DLL temporal, sin entrada propia ni bibliotecas predeterminadas. |
| `Motor/compilacion/ejecutor_nativo.py` | Invocar función mediante ctypes, validar límites y escribir JSON v1. |
| `Motor/compilacion/modelos_ejecucion.py` | Validar registros y retornos; calcular propiedades legibles. |
| `Motor/compilacion/ejecucion_nativa.py` | Supervisar enlazado/subproceso, tiempos máximos, protocolo y limpieza. |
| `Motor/compilacion/integracion_ejecucion_nativa.py` | Contrastar las asignaciones del intérprete y sus orígenes con registros nativos; preparar TXT. |
| `Motor/compilacion/ejecucion_externa.py` | Generar los bloques PowerShell autónomos. |
| `Motor/compilacion/trabajo_ejecucion.py` | Trabajo en hilo Python, cancelación del proceso directo, cola de respuesta. |
| `Interfaz/resultados/visor_codigo_objeto.py` y `visor_ejecucion_nativa.py` | Divisor, vistas, controles y descarte de respuestas obsoletas. |
| `principal.py` | Despacho temprano del argumento interno `--ejecucion-nativa` antes de inicializar Qt. |

El enlazador y el ejecutor tienen tiempos máximos de 30 segundos por proceso. El hilo no manipula widgets; un temporizador Qt recoge su respuesta. La cancelación solicita terminar el proceso directo y recogerlo antes de liberar la carpeta temporal. El aislamiento por subproceso no es un sandbox de seguridad: solo se deben ejecutar objetos de origen confiable. La interfaz no ofrece cargar DLL/OBJ arbitrarios para ejecutarlos.

## Validación final desde código fuente (fase 4)

Ejecutar `python -X faulthandler -m pytest -q -rs` con NASM y LLD en PATH temporal; confirmar salida 0, sin omisiones ni fallos. Las pruebas de ejecución real requieren Windows x64. Las simuladas no reemplazan las pruebas nativas.

### Caso A: siete subredes y límite IPv4

```text
IP 192.168.1.0 MASK /24 HOSTS 50,30,10 NAME Oficina
IP 10.0.0.0 MASK /24 HOSTS 100,50,20 NAME Administracion
IP 255.255.255.252 MASK /30 HOSTS 2 NAME LimiteIPv4
```

Esperado: 7 registros, retorno 7, 112 bytes de resultados, equivalencia correcta. La última subred es 255.255.255.252/30, broadcast 255.255.255.255. Una advertencia no bloqueante no invalida el objeto. Comparar las nueve columnas con la tabla VLSM original y con el TXT exportado.

### Caso B: orden de solicitudes y nombre omitido

```text
IP 192.168.2.0 MASK /24 HOSTS 10,50,10
```

Esperado: 3 registros, 48 bytes; 192.168.2.0/26 para 50 hosts, 192.168.2.64/28 y 192.168.2.80/28 para 10 hosts cada uno. El nombre mostrado es 192.168.2.0. El orden de las solicitudes iguales conserva su procedencia.

### Caso C: entrada parcial

```text
IP 172.16.0.0 MASK /24 HOSTS 25 NAME Laboratorio
IP 10.0.0.0 MASK /30 HOSTS 50 NAME Invalida
IP 255.255.255.252 MASK /30 HOSTS 2 NAME LimiteIPv4
```

Esperado: el bloque intermedio no cabe en la red, se informa el error y se ejecutan solamente los dos bloques válidos (2 registros, 32 bytes). La salida indica entrada parcial; no debe presentarse como compilación completa.

### Caso D: sin bloques válidos

```text
IP 10.0.0.0 MASK /30 HOSTS 50 NAME Invalida
```

Esperado: diagnóstico y ningún resultado ejecutable; no debe conservarse la salida del caso anterior.

### Comprobación manual en una sola sesión

- [ ] Caso A: compilación, ejecución, nueve columnas, texto y TXT; copiar ambos scripts y ejecutarlos desde PowerShell fuera del repositorio.
- [ ] Caso B: recompilar e inspeccionar el resultado y la advertencia de nombre opcional.
- [ ] Caso C y D: recuperación parcial y bloqueo sin objeto, sin resultados obsoletos.
- [ ] Cambiar filtro y representación: copiar código visible respeta la vista y conserva completo el programa SASM; ejecución y scripts siguen siendo del objeto completo.
- [ ] Redimensionar y mover divisor: mínimos, apilado, selectores legibles, tabla centrada y desplazamiento horizontal cuando sea necesario.
- [ ] Revisar al menos tema claro y oscuro, tipografía y los seis idiomas; no debe perderse el resultado al cambiar idioma/tema.
- [ ] Ejecutar repetidamente y editar/recompilar: salida anterior invalidada. Si la ejecución termina antes de pulsar Detener, usar la prueba automatizada de cancelación (no añadir retrasos artificiales).
- [ ] Cerrar la aplicación y verificar que no quede un proceso auxiliar en ejecución. Pruebas del motor comprueban cancelación y tiempos máximos.

No marcar comprobaciones manuales no realizadas. Las evidencias y reportes exportados se guardan fuera del repositorio.

## Cierre de la fase 5

Aplicación empaquetada con NASM 3.02 y LLD 23.1.7 privados. Instalador y actualización verificados en Windows. Se incorporaron avisos de terceros y se preservó su integridad en Git. No se realizó una instalación limpia en otro equipo ni una auditoría legal completa.

Instalador publicado: [2026-12-09](https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.4.1).
SHA-256: `C3441A5B4857DFE2FBA12E196A380413BAAC85201C7067179E8F2CD34E1C4AC6`.

## Revisión SASM — 10 de diciembre de 2026

La vista Ensamblador genera un programa completo para SASM con NASM de 64 bits e io64.inc. No requiere insertar una plantilla manualmente. El objeto COFF conserva su contrato nativo original.

Se aprobaron 1026 pruebas automatizadas en Windows y se verificaron la ejecución directa en SASM, el empaquetado y la reinstalación de v1.4.1. No se ha confirmado la opción Ejecutar en una nueva ventana de SASM.

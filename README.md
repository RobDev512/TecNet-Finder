# TecNet Finder

**TecNet Finder** es una aplicación de escritorio en Python y PySide6 que utiliza un lenguaje específico de dominio (DSL) para analizar instrucciones de redes IPv4 y calcular subredes mediante VLSM.

**Última versión estable:** [v1.4.0 — Compiler Update](https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.4.0). Cierre funcional de las Unidades 3 y 4 de Lenguajes y Autómatas II: optimización local de triplos y generación de código objeto x86-64.

La [v1.3.0 — Intermediate Code Update](https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.3.0) incorporó el código intermedio. La [v1.3.1 — Update & Maintenance](https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.3.1) añadió el sistema de actualizaciones. Ambas versiones se conservan en el historial.

## v1.4.1 — Native Execution Update (en desarrollo)

La rama `feature/v1.4.1-native-execution` incorpora ejecución nativa real del código objeto, sin cambiar el DSL ni sus seis fases. No es todavía una publicación instalable. La versión estable y sus enlaces siguen siendo v1.4.0.

- **Fases posteriores → Código objeto:** panel de código y panel de salida con divisor ajustable; se apilan cuando el ancho no permite ambos paneles.
- Ejecución explícita, asíncrona y cancelable del COFF AMD64 existente, enlazado como DLL temporal mediante LLVM/LLD.
- Resultados VLSM recuperados del búfer nativo y comprobados contra el intérprete de triplos. Tabla y texto, copia, exportación TXT y tres opciones de copia para uso externo.
- Validación de vigencia del objeto, recuperación parcial de bloques válidos, errores controlados y limpieza de temporales.
- Línea base de desarrollo tras la fase 3: **1007 pruebas aprobadas en Windows**, sin fallos ni omisiones (commit `7af1bb2`). Pendientes la validación de la fase 4 y el empaquetado, instalación y actualización de la fase 5.

Consulta [Ejecución nativa: arquitectura, uso y validación](Documentacion/Ejecucion_Nativa.md) para el contrato ABI, los procedimientos y los límites de la funcionalidad.

## Novedades de v1.4.0

- Optimización local `OPT001`: plegado y propagación de constantes, con reconstrucción de referencias y preservación del origen de los triplos.
- Comparación de triplos originales y optimizados, comprobaciones matemáticas y estadísticas de reducción.
- Generación de ensamblador x86-64 y archivo objeto COFF AMD64 mediante NASM 3.02 privado.
- Visores de ensamblador, listado NASM, código máquina hexadecimal y binario, con filtrado por línea, copia y guardado del `.obj` completo.
- Ensamblado diferido para mantener disponible la interfaz, descarte de resultados obsoletos y recuperación ante fallos técnicos.
- Documentación en español del código y **914 pruebas automatizadas aprobadas en Windows**.

El actualizador de v1.3.1 se conserva: no instala sin autorización ni ofrece versiones preliminares o anteriores. La recuperación de un instalador pendiente exige consultar la publicación oficial y verificar el archivo. La versión 1.3.0 requiere instalación manual para incorporar el actualizador.

## Lenguaje fuente

El DSL propio de TecNet Finder utiliza las palabras reservadas `IP`, `MASK`, `HOSTS` y `NAME` (opcional), siempre en mayúsculas.

```text
IP 192.168.1.0 MASK /24 HOSTS 50,30,10 NAME Oficina
```

## Fases del compilador

- [x] Análisis léxico.
- [x] Análisis sintáctico.
- [x] Análisis semántico.
- [x] Generación, interpretación y visualización de código intermedio mediante triplos (publicada en v1.3.0).
- [x] Optimización local de código intermedio.
- [x] Generación de código objeto COFF AMD64.

## Código intermedio de la v1.3.0

El generador trabaja **solo con los bloques aceptados por el análisis semántico**. Para cada instrucción `IP ... MASK ... HOSTS ...`, crea `INICIAR_RED` y procesa las solicitudes `HOSTS` de mayor a menor sin perder su índice de origen. Cada solicitud genera siete operaciones: `+`, `LOG2`, `CEIL`, `^`, `SOLICITUD`, `ASIGNAR_VLSM` y `SIGUIENTE_CURSOR`.

- `Motor/compilacion/triplos.py`: modelos `ReferenciaTriplo`, `OrigenTriplo`, `Triplo` y `ResultadoIntermedio`, con validación de índices, argumentos y referencias.
- `Compilador/generador_triplos.py`: transformación de bloques semánticamente válidos a operaciones consecutivas con metadatos de origen.
- `Motor/compilacion/interprete_triplos.py`: evaluación de cada triplo, resolución de referencias, asignación VLSM y registro de comprobaciones.
- `Motor/compilacion/modelos.py` y `Motor/compilacion/flujo_compilacion.py`: incorporación de `codigo_intermedio` y `ejecucion_intermedia` al resultado y al flujo general, sin sustituir la calculadora VLSM existente.
- `Interfaz/resultados/visor_triplos.py` y `Interfaz/resultados/panel_resultados.py`: visor en **Fases posteriores → Código intermedio**, con columnas `(n)`, `(Op, Arg1, Arg2)` y `Comprobación`, notación matemática, referencias de origen y botón para copiar.
- `Pruebas/motor/prueba_*triplos*.py`, `Pruebas/motor/prueba_integracion_flujo_triplos.py` y `Pruebas/interfaz/prueba_visor_triplos.py`: validaciones del modelo, generador, intérprete, equivalencia con VLSM, integración y presentación.

Ejemplo comprobado:

```text
IP 192.168.2.0 MASK /24 HOSTS 100,50 NAME Oficina
```

Genera **15 triplos**, asigna `192.168.2.0/25` a 100 hosts y `192.168.2.128/26` a 50 hosts. El cursor termina en `192.168.2.192`, dejando 64 direcciones sin asignar dentro de la red base. `NAME` evita la advertencia informativa `ADV-007`; no cambia el cálculo ni los triplos.

La representación intermedia **no es un programa ensamblador ni una pila**: sus referencias `(n)` conectan resultados anteriores y la columna de comprobación muestra los cálculos realizados. La v1.4.0 incorpora las dos etapas posteriores sin sustituir esta representación.

## Optimización local y código objeto

`Compilador/optimizador_local.py` reconoce la secuencia de cálculo del tamaño de bloque de una solicitud `HOSTS` (`+`, `LOG2`, `CEIL`, `^`, `SOLICITUD`). Si las referencias y los orígenes permiten una transformación segura, sustituye las cinco operaciones por una solicitud con tamaño constante. Por ejemplo, `SOLICITUD 50, 64`. Conserva las asignaciones VLSM y el avance del cursor; el flujo comprueba equivalencia con la ejecución original.

Para una red con tres solicitudes (50, 30 y 10 hosts), el código pasa de 22 a 10 triplos: se eliminan 12 instrucciones (54,55 %). No se añaden operaciones artificiales ni se altera el DSL para demostrar otros tipos de optimización.

`Compilador/generador_codigo_objeto.py` traduce los triplos optimizados a ensamblador NASM para Windows x64. La función `tnf_calcular_vlsm` recibe un búfer de salida y su capacidad; cada registro contiene cuatro enteros de 32 bits (red, broadcast, prefijo y hosts solicitados). `Motor/compilacion/ensamblador_objeto.py` genera el objeto COFF y el listado, y `codigo_objeto.py` extrae los bytes reales de `.text`. El `.obj` es un archivo enlazable, no un EXE autónomo. En v1.4.0 la aplicación no ejecutaba el código generado desde la interfaz. En la rama v1.4.1 se enlaza como DLL temporal y se invoca la función exportada en un subproceso; la interfaz no carga directamente la DLL.

El flujo conserva los resultados anteriores si falla una fase técnica posterior. Los visores están en **Fases posteriores → Optimización / Código objeto**. En v1.4.1, la acción **Copiar código visible para uso externo** y el menú contextual permiten copiar la representación visible; Guardar conserva el objeto completo aunque se filtre una línea. Los scripts externos ASM y OBJ utilizan el programa completo. Editar el código invalida las salidas anteriores y solicita cancelar cualquier ejecución en curso.

## Funcionalidad actual

- Validación de instrucciones, diagnósticos léxicos, sintácticos y semánticos, advertencias y recuperación parcial.
- Planificación VLSM, visualización de resultados y exportación; triplos originales y optimizados, ensamblador y código objeto.
- Visor de árbol sintáctico y exportación PNG HD, SVG y PDF.
- Interfaz traducida a español, inglés, portugués, francés, alemán y latín; diez temas claros y oscuros.
- Configuración de fuentes, tamaño, ventana, editor, navegación y asistencia de IA.
- Autocompletado opcional con IA local y completador ligero sin IA para palabras reservadas del DSL.
- Menú contextual del editor traducido y adaptado al tema.
- Centro de estabilidad y mantenimiento con información del proyecto, copia de información técnica y consulta de logs rotativos.
- Actualizaciones integradas desde Configuración, con preferencias persistentes, descarga verificada y confirmación explícita de instalación.
- Restauración, importación y exportación de preferencias con validación y respaldos.
- Reporte local de excepciones inesperadas con opciones de copiar o guardar; no se envía a servidores.

## Ejecutar desde código fuente

Con Python 3.11 x64 en Windows y las dependencias instaladas, NASM 3.02 y LLVM/LLD (se utilizó 23.1.7) disponibles para desarrollo:

```powershell
python -m pip install -r requirements-build.txt
$pathAnterior = $env:PATH
try {
    $nasm = python -c "from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto; print(EnsambladorObjeto().resolver_ejecutable())"
    if ($LASTEXITCODE -ne 0) { throw "NASM no disponible." }
    $lld = python -c "from Motor.compilacion.enlazador_objeto import EnlazadorObjeto; print(EnlazadorObjeto().resolver_ejecutable())"
    if ($LASTEXITCODE -ne 0) { throw "LLD no disponible." }
    $env:PATH = "$(Split-Path -Parent $nasm);$(Split-Path -Parent $lld);$pathAnterior"
    python -X faulthandler -m pytest -q -rs
    if ($LASTEXITCODE -ne 0) { throw "Regresion fallida." }
}
finally { $env:PATH = $pathAnterior }
python principal.py
```

Los modelos de IA y Ollama son **opcionales** para el compilador. NASM genera el objeto; LLD es necesario para la ejecución nativa de v1.4.1. La rama de desarrollo localiza LLD en una ruta explícita, PATH o la instalación habitual de LLVM. La candidata incluye LLD privado y sus avisos; la validación de la distribución y de las licencias adicionales está pendiente. Los scripts externos requieren herramientas propias y Python x64; no dependen de una instancia abierta de TecNet Finder.

## Crear EXE e instalador en Windows

**Construcción de la candidata v1.4.1 (no publicada).** Se conserva v1.4.0 como versión pública hasta validar el EXE, el instalador y la actualización. La preparación de LLD fija la copia local probada; antes de distribuir se debe confirmar su procedencia y los avisos de licencia de terceros.

Requiere **Python 3.11, PyInstaller e Inno Setup 6 o 7**. El empaquetado utiliza los archivos de `Empaquetado/`:

- `TecNetFinder.spec`: configuración de PyInstaller para generar el EXE con sus dependencias.
- `TecNetFinder.iss`: configuración de Inno Setup para crear el instalador.
- `version_info.txt`: metadatos de versión del EXE.
- `preparar_nasm.py`: verifica el paquete oficial de NASM y extrae el ejecutable y su licencia.
- `preparar_lld.py`: fija LLD 23.1.7 por SHA-256 y prepara sus avisos; `--obtener` requiere LLVM instalado y acceso a las fuentes oficiales.

Descarga el [ZIP oficial NASM 3.02 Win64](https://www.nasm.us/pub/nasm/releasebuilds/3.02/win64/nasm-3.02-win64.zip) como `Dependencias/NASM/nasm-3.02-win64.zip` (SHA-256 `161d0bfaff53c2f9e9f3e69fd0672323ebabafd1268976a5cec11be92a19aee7`). El archivo `.spec` exige ese paquete verificado y añade `nasm.exe` y `LICENSE.txt` a `_internal/Dependencias/NASM`. Los binarios locales no se versionan en Git.

Desde la raíz del proyecto, prepara NASM, ejecuta las pruebas y compila fuera de OneDrive:

```powershell
$build = "$HOME\Downloads\TNF-Build-v1.4.1"
python Empaquetado/preparar_nasm.py
if ($LASTEXITCODE -ne 0) { throw "No se pudo preparar NASM." }
python Empaquetado/preparar_lld.py --obtener
if ($LASTEXITCODE -ne 0) { throw "No se pudo preparar LLD." }
# Ejecuta primero la regresión con NASM y LLD en PATH temporal (sección anterior).
python -m PyInstaller --noconfirm --clean --workpath "$build\build" --distpath "$build\dist" ".\Empaquetado\TecNetFinder.spec"
Write-Host "Codigo de salida: $LASTEXITCODE"
```

Comprueba el código de salida de cada comando antes de continuar. Prueba el EXE en `dist\TecNetFinder` dentro de `$build`. Para generar el instalador, localiza `ISCC.exe` de Inno Setup y especifica su ruta real en `$iscc`:

```powershell
& $iscc "/DMyAppFilesDir=$build\dist\TecNetFinder" "/DMyAppOutputDir=$build\Instalador" ".\Empaquetado\TecNetFinder.iss"
Write-Host "Codigo de salida: $LASTEXITCODE"
```

La candidata v1.4.0 (commit `28fde70e0d7cff1b11ea03df5b8ae7368f78ed8d`) se construyó con PyInstaller 6.20.0 e Inno Setup 6.7.3, ambos con salida 0. Conserva el `AppId` y la ruta por usuario. Se validaron 914 pruebas en Windows, ejecución del EXE con PATH restringido sin NASM externo, exportación COFF, Excel y reporte. No se realizó instalación limpia en otro Windows; la actualización real desde v1.3.1 fue verificada después de publicar.

**Instalador de esta edición:** [TecNet.Finder.1.4.0.Setup.exe](https://github.com/RobDev512/TecNet-Finder/releases/download/v1.4.0/TecNet.Finder.1.4.0.Setup.exe) (Windows x64, 57 070 126 bytes). **SHA-256:** `72836DAE6A1BBFD53245A8104B0E4044B0759FBDDDB45CB8713F8871F8DFAA01`.

**Importante:** el ejecutable `TecNetFinder.exe` depende de los archivos de la carpeta `TecNetFinder/_internal`. Para distribuirlo, conserva toda la carpeta o utiliza el instalador; no copies únicamente el EXE.

Para futuras versiones, comprueba manualmente el EXE, prueba el instalador y verifica el SHA-256 del archivo final antes de publicarlo.

## Página web y demostración

La carpeta `site/` contiene la página del proyecto y una vista previa con slideshow y una **demo educativa de VLSM en JavaScript**. La demo no ejecuta el compilador Python, sus diagnósticos completos, ni la IA de escritorio; no envía el texto a servidores.


### Publicación y actualización de la página

La descarga de esta edición se distribuye mediante [GitHub Releases](https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.4.0). El instalador de Windows y su SHA-256 se indican en la sección anterior.

La página de este repositorio utiliza `site/project-config.json`, `ROADMAP.md` y `site/ROADMAP.md`. El Hub de proyectos es un repositorio independiente y mantiene su propio catálogo, historial y roadmap, sincronizados por separado.

Los módulos de código intermedio y fases posteriores incluyen comentarios en español; en esta edición se documentaron 38 archivos conservando su lógica y número de líneas.

Los archivos `site/index.html`, `site/tecnet-showcase.css` y `site/tecnet-showcase.js` aportan la demo visual en la página propia. La página del Hub conserva sus equivalentes en `projects/tecnet-finder/`.

## Licencia y documentación

NASM se redistribuye con su aviso de licencia en `_internal/Dependencias/NASM/LICENSE.txt`. Consulta `ROADMAP.md` para la evolución del producto. La actualización **v1.4.1 — Native Execution Update** está en desarrollo; el motor y la interfaz han sido validados desde código fuente. La fase 5 verificará la redistribución de LLD y sus avisos de licencia antes de publicar. Components & Setup Update se traslada a v1.4.2. Language Lab y Performance Update mantienen las versiones v1.5.0 y v1.5.1. Las evidencias académicas anteriores permanecen separadas de la nueva entrega.

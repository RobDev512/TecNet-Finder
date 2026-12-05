# TecNet Finder

**TecNet Finder** es una aplicación de escritorio en Python y PySide6 que utiliza un lenguaje específico de dominio (DSL) para analizar instrucciones de redes IPv4 y calcular subredes mediante VLSM.

**Versión de esta edición:** [v1.3.1 — Update & Maintenance](https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.3.1). Actualizaciones integradas desde GitHub, descarga verificada, preferencias de actualización y mejoras de estabilidad y mantenimiento, sin modificar el compilador ni el modelo de IA local.

La [v1.3.0 — Código intermedio y triplos](https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.3.0), correspondiente a la Unidad 2 de Lenguajes y Autómatas II, permanece disponible en el historial. La v1.3.1 conserva ese alcance académico y añade mejoras del producto; fue validada localmente con **758 pruebas automatizadas aprobadas en Windows**.

## Novedades de v1.3.1

- Búsqueda automática opcional al iniciar y búsqueda manual desde Configuración → Actualizaciones.
- Descarga del instalador oficial con progreso, cancelación y verificación de tamaño y SHA-256.
- Omisión de versiones, recuperación de instaladores pendientes y confirmación antes de instalar.
- Información técnica, correcciones de estabilidad Qt y pulido de interfaz en seis idiomas.
- 758 pruebas automatizadas aprobadas en Windows y actualización local sobre v1.3.0 validada.

El actualizador no instala sin autorización ni ofrece versiones preliminares o anteriores. La recuperación de un instalador pendiente exige volver a consultar la publicación oficial y verificar el archivo. La versión 1.3.0 requiere instalación manual para incorporar el nuevo actualizador.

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
- [ ] Optimización de código.
- [ ] Generación de código objeto.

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

La representación intermedia **no es un programa ensamblador ni una pila**: sus referencias `(n)` conectan resultados anteriores y la columna de comprobación muestra los cálculos realizados. La optimización y la generación de código objeto siguen pendientes para unidades posteriores.

## Funcionalidad actual

- Validación de instrucciones, diagnósticos léxicos, sintácticos y semánticos, advertencias y recuperación parcial.
- Planificación VLSM, visualización de resultados y exportación; visor de triplos con comprobaciones matemáticas incluido en v1.3.0.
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

Con Python 3.11 y las dependencias instaladas:

```powershell
python -m pip install -r requirements-build.txt
python -m pytest -q
python principal.py
```

Los modelos de IA y Ollama son **opcionales** para las fases básicas del compilador.

## Crear EXE e instalador en Windows

Requiere **Python 3.11, PyInstaller e Inno Setup 6 o 7**. El empaquetado se hace manualmente con los tres archivos permanentes de `Empaquetado/`:

- `TecNetFinder.spec`: configuración de PyInstaller para generar el EXE con sus dependencias.
- `TecNetFinder.iss`: configuración de Inno Setup para crear el instalador.
- `version_info.txt`: metadatos de versión del EXE.

Desde la raíz del proyecto, ejecuta las pruebas y compila fuera de OneDrive:

```powershell
$build = "$HOME\Downloads\TNF-Build-v1.3.1"
python -X faulthandler -m pytest -q
Write-Host "Codigo de salida: $LASTEXITCODE"
python -m PyInstaller --noconfirm --clean --workpath "$build\build" --distpath "$build\dist" ".\Empaquetado\TecNetFinder.spec"
Write-Host "Codigo de salida: $LASTEXITCODE"
```

Comprueba el código de salida de cada comando antes de continuar. Prueba el EXE en `dist\TecNetFinder` dentro de `$build`. Para generar el instalador, localiza `ISCC.exe` de Inno Setup y especifica su ruta real en `$iscc`:

```powershell
& $iscc "/DMyAppFilesDir=$build\dist\TecNetFinder" "/DMyAppOutputDir=$build\Instalador" ".\Empaquetado\TecNetFinder.iss"
Write-Host "Codigo de salida: $LASTEXITCODE"
```

La v1.3.1 fue empaquetada con PyInstaller 6.20.0 e Inno Setup 6.7.3. El instalador conserva el mismo `AppId` y la ruta por usuario de v1.3.0. Se comprobó la actualización local sobre v1.3.0 y la conservación de preferencias. La descarga integrada se verificó con el instalador real y una respuesta HTTP simulada; la actualización completa desde una futura publicación real sigue pendiente.

**Instalador de esta edición:** [TecNet.Finder.1.3.1.Setup.exe](https://github.com/RobDev512/TecNet-Finder/releases/download/v1.3.1/TecNet.Finder.1.3.1.Setup.exe) (Windows, 56 720 781 bytes). **SHA-256:** `A5FB5FF8E26685453750C7DC13E6157E272719F4AA92154ADCC8B4E77330176C`.

**Importante:** el ejecutable `TecNetFinder.exe` depende de los archivos de la carpeta `TecNetFinder/_internal`. Para distribuirlo, conserva toda la carpeta o utiliza el instalador; no copies únicamente el EXE.

Para futuras versiones, comprueba manualmente el EXE, prueba el instalador y verifica el SHA-256 del archivo final antes de publicarlo.

## Página web y demostración

La carpeta `site/` contiene la página del proyecto y una vista previa con slideshow y una **demo educativa de VLSM en JavaScript**. La demo no ejecuta el compilador Python, sus diagnósticos completos, ni la IA de escritorio; no envía el texto a servidores.


### Publicación y actualización de la página

La descarga de esta edición se distribuye mediante [GitHub Releases](https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.3.1). El instalador de Windows y su SHA-256 se indican en la sección anterior.

La página de este repositorio utiliza `site/project-config.json`, `ROADMAP.md` y `site/ROADMAP.md`. El Hub de proyectos es un repositorio independiente y mantiene su propio catálogo, historial y roadmap, sincronizados por separado.

La guía técnica breve para el equipo de la Unidad 2 sigue pendiente: documentará **los archivos creados/modificados, la integración y las pruebas del código**, sin repetir teoría general sobre triplos.

Los archivos `site/index.html`, `site/tecnet-showcase.css` y `site/tecnet-showcase.js` aportan la demo visual en la página propia. La página del Hub conserva sus equivalentes en `projects/tecnet-finder/`.

## Licencia y documentación

Consulta `ROADMAP.md` para la evolución del producto. La v1.3.1 consolida la distribución y el mantenimiento sin incorporar optimización ni código objeto. La siguiente etapa planificada es v1.4.0 — Compiler Update: optimización local pertinente al DSL y generación de código objeto (Unidades 3 y 4), con destino objetivo por definir. Language Lab pasa a v1.5.0 y Performance Update a v1.5.1. Las evidencias académicas anteriores permanecen separadas de la nueva entrega.

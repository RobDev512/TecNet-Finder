# ROADMAP — TecNet Finder

## Estado actual

**Edición de este roadmap:** [v1.4.1](https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.4.1) — Native Execution Update.
**Estado general:** v1.4.1 publicada; 1026 pruebas automatizadas aprobadas en Windows. Ejecución empaquetada y actualización desde v1.4.0 verificadas.
**Siguiente etapa planificada:** v1.4.2 — Components & Setup Update.

> Cada versión debe cubrir una necesidad académica concreta y, además,
> incorporar una mejora visible del producto.

> Nota histórica: el repositorio conserva el hito `lya1-base` como base final
> de Lenguajes y Autómatas I. Para que el roadmap SemVer muestre la evolución
> completa, ese hito se representa aquí como `v1.0.0`, aunque no existió un tag
> o release público con ese número.

---

## v1.0.0 — Base de Lenguajes y Autómatas I

**Estado:** Aplicada
**Hito histórico:** reconstrucción SemVer del tag `lya1-base`

Primera base funcional del proyecto desarrollada en Lenguajes y Autómatas I.

### Compilador

- Análisis léxico.
- Análisis sintáctico.
- Análisis semántico todavía pendiente.

### Producto

- DSL orientado a redes.
- Procesamiento de IPv4, máscaras y requerimientos de hosts.
- Cálculo VLSM.
- Interfaz gráfica en PySide6.

---

## v1.1.0 — Packaged Release

**Estado:** Aplicada

Primera versión empaquetada y distribuible de TecNet Finder.

### Incluido

- Analizador léxico y sintáctico.
- Cálculo VLSM.
- Diagnósticos y advertencias.
- Exportación de resultados.
- Interfaz gráfica de escritorio.
- Integración opcional de asistencia local con IA.
- Instalador para Windows.

---

## v1.2.0 — Semantic Update

**Estado:** Aplicada

Cierre funcional de la Unidad 1 de Lenguajes y Autómatas II mediante la
incorporación del análisis semántico.

### Compilador

- Análisis léxico.
- Análisis sintáctico.
- Análisis semántico.
- Cálculo VLSM.
- Diagnósticos léxicos, sintácticos y semánticos.
- Advertencias.
- Recuperación parcial ante entradas con errores.
- Exportación de resultados.

### Infraestructura y producto

- Ejemplos válidos e inválidos ampliados.
- Pruebas automáticas de ejemplos y diagnósticos.
- Arquitectura interna reorganizada por áreas funcionales.
- Separación de Interfaz, Motor y Asistente IA.
- Suite de pruebas reorganizada por dominio.
- Temas claros y oscuros mejorados.
- Empaquetado e instalación actualizados.
- 164 pruebas automáticas superadas al cierre de la versión.

---

## v1.2.1 — Final Polish & Internationalization

**Estado:** Aplicada

Versión estable anterior y cierre de estabilización posterior a la integración semántica.

### Internacionalización

- Español.
- English.
- Português.
- Français.
- Deutsch.
- Lingua Latina.
- Ejemplos localizados sin modificar palabras reservadas del DSL.
- Diagnósticos, diálogos y configuraciones traducidos.

### Interfaz y editor

- Configuración de tipografía de interfaz y editor.
- Tamaños de fuente configurables.
- Números de línea sincronizados con el tamaño de fuente.
- Correcciones finales de interfaz y estabilidad.

### Árbol sintáctico y exportación

- Visualización del árbol sintáctico mejorada.
- Nodos circulares para terminales cortos.
- Centrado de ramas y nodos corregido.
- Exportación PNG de alta resolución.
- Exportación vectorial SVG.
- Exportación directa a PDF.

### Compilador consolidado

- Análisis léxico.
- Análisis sintáctico.
- Análisis semántico.
- Diagnósticos y advertencias.
- Recuperación parcial ante bloques con errores.
- Cálculo VLSM.
- Asistencia local opcional mediante IA.

---

## v1.2.2 — Stability & Polish

**Estado:** Aplicada

**Cierre local:** 14 de noviembre de 2026. EXE e instalador probados; 318 pruebas superadas.

Versión de estabilidad posterior a la revisión docente. No introduce una unidad nueva ni genera código intermedio.

### Función estrella

Centro de estabilidad y mantenimiento.

### Funciones implementadas

- Sistema de logs rotativos y consulta desde la interfaz.
- Información de la aplicación, sección Acerca de y versión centralizada.
- Restauración de preferencias con confirmación y respaldo.
- Exportación/importación de preferencias en JSON con validación.
- Reportes locales de excepciones inesperadas (copiar y guardar).
- Menús contextuales del editor traducidos y acordes con los temas.
- Completador local sin IA para palabras reservadas del DSL, separado del autocompletado con IA.
- Correcciones visuales: centrado, estilos, barras de desplazamiento y ventanas.
- Slideshow de presentación y demo educativa web de cálculo VLSM, independiente del compilador Python.

### Validación de cierre

- [x] 318 pruebas automatizadas aprobadas en Windows.
- [x] EXE generado con PyInstaller y aplicación comprobada visualmente.
- [x] Instalador generado con Inno Setup 7 e instalación probada.
- [x] ZIP portable, ZIP de código fuente y comprobaciones SHA-256 generados.
- [x] Entrega de release copiada a `Avance 1/Release 1.2.2` conservando las evidencias anteriores.
- [x] Slideshow y demo web VLSM revisados localmente.
- [x] Publicar la release v1.2.2 en GitHub y actualizar su enlace público.

**Nota:** no se afirma haber probado la desinstalación ni todos los escenarios de idiomas y temas.
---

## v1.3.0 — Intermediate Code Update

**Estado:** Aplicada
**Rama estable:** `main` (integración *fast-forward* de `feature/v1.3.0-triplos`).
**Versión anterior:** v1.2.2 — Stability & Polish.
**Commit y tag de publicación:** [`885a2a3`](https://github.com/RobDev512/TecNet-Finder/commit/885a2a3) · [`v1.3.0`](https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.3.0).
**Pruebas automatizadas:** **399 aprobadas** en Windows después de actualizar los metadatos de versión.
**Instalador publicado:** [TecNet.Finder.1.3.0.Setup.exe](https://github.com/RobDev512/TecNet-Finder/releases/download/v1.3.0/TecNet.Finder.1.3.0.Setup.exe) (56 015 714 bytes).
**SHA-256:** `ACC3BC65599A95DC0FFB2EAF107B07F15612A5C13EC152C3E77EA9B27CDE0424`.

### Función estrella

Visor educativo de **código intermedio mediante triplos** con referencias a resultados anteriores, comprobaciones matemáticas y asignaciones reales de subredes IPv4 mediante VLSM.

### Implementación completada

- [x] **Modelos:** `Motor/compilacion/triplos.py` incorpora `ReferenciaTriplo`, `OrigenTriplo`, `Triplo` y `ResultadoIntermedio`. Valida aridad, tipos, secuencia de índices y referencias solo a triplos anteriores.
- [x] **Generación:** `Compilador/generador_triplos.py` produce `INICIAR_RED` por bloque y, por cada solicitud `HOSTS` de mayor a menor, `+`, `LOG2`, `CEIL`, `^`, `SOLICITUD`, `ASIGNAR_VLSM`, `SIGUIENTE_CURSOR`. Preserva la posición original de cada solicitud, incluso cuando se reordena.
- [x] **Ejecución:** `Motor/compilacion/interprete_triplos.py` resuelve referencias `(n)`, conserva resultados por índice, calcula límites de subred y comprueba cada operación; el cursor avanza a la primera dirección disponible después del broadcast.
- [x] **Integración:** `Motor/compilacion/flujo_compilacion.py` y `Motor/compilacion/modelos.py` adjuntan `codigo_intermedio` y `ejecucion_intermedia` al resultado general. Solo se utilizan bloques semánticamente válidos; la calculadora VLSM original, las advertencias y la recuperación parcial se conservan.
- [x] **Errores controlados:** los fallos técnicos de generación o ejecución se transforman en diagnóstico `GEN-002` sin sustituir los resultados anteriores de VLSM.
- [x] **Visor de PySide6:** `Interfaz/resultados/visor_triplos.py`, integrado en `Interfaz/resultados/panel_resultados.py` dentro de «Fases posteriores → Código intermedio». Tres columnas: `(n)`, `(Op, Arg1, Arg2)` y «Comprobación», con representación matemática de `log₂`, potencias y redondeos.
- [x] **Experiencia de usuario:** botón de copiar con icono, ayudas de origen por línea/bloque/host, vaciado al modificar el código y adaptación a temas y seis idiomas.
- [x] **Mantenimiento y versiones:** los seis catálogos muestran **v1.3.0** como versión actual y estable, con las novedades de código intermedio y triplos.
- [x] **Pruebas:** modelos, generación, ejecución, equivalencia VLSM, recuperación parcial, visor, selectores y traducciones. Suite completa final: **399 passed** en Windows.
- [x] **Control de versiones:** los 11 commits de `feature/v1.3.0-triplos` se integraron en `main` mediante *fast-forward*, y se publicó el tag `v1.3.0`.

### Ejemplo comprobado

```text
IP 192.168.2.0 MASK /24 HOSTS 100,50 NAME Oficina
```

- Triplos generados: **15**; el primero inicia la red y se producen siete por solicitud.
- Para 100 hosts: `192.168.2.0/25`, 128 direcciones, broadcast `192.168.2.127`.
- Para 50 hosts: `192.168.2.128/26`, 64 direcciones, broadcast `192.168.2.191`.
- Cursor posterior: `192.168.2.192`; quedan 64 direcciones de la red base sin asignar.
- `NAME` evita la advertencia informativa `ADV-007` por nombre ausente; no cambia los triplos ni el resultado de VLSM.

### Convenciones y alcance

- Representación académica única: `(n): (operador, argumento1, argumento2)`; referencias `(0)`, `(1)` y sucesivas.
- `ReferenciaTriplo` es una referencia tipada, no una sustitución de texto; `OrigenTriplo` conserva la trazabilidad de línea y solicitud.
- Operaciones matemáticas: `+`, `LOG2`, `CEIL`, `^`; operaciones de red: `INICIAR_RED`, `SOLICITUD`, `ASIGNAR_VLSM`, `SIGUIENTE_CURSOR`.
- La tercera columna contiene **comprobaciones**, no una pila de ejecución. El visor presenta notación matemática sin incluir LaTeX en los modelos.
- No se añadieron cuádruplos, Código P, NPI ni instrucciones artificiales `if`/`while`/`for` al DSL principal.
- La optimización de código y la generación de código objeto **no forman parte de v1.3.0**.

### Validación y publicación de v1.3.0

- [x] Publicada como release estable el 22 de noviembre de 2026 (hora de Nayarit), con instalador de Windows validado.
- [x] Probar la generación, interpretación y visualización de triplos desde la aplicación en Windows.
- [x] Confirmar 399 pruebas automatizadas y ausencia de regresiones después de modificar los metadatos finales.
- [x] Corregir traducciones del Centro de mantenimiento y verificar visualmente su presentación.
- [x] Preparar `Empaquetado/TecNetFinder.iss` y `Empaquetado/version_info.txt` para **v1.3.0**; el `.spec` ya funciona y no requiere modificaciones.
- [x] Reconstruir el EXE con PyInstaller después de cambiar los metadatos de versión y probar la aplicación empaquetada.
- [x] Compilar el instalador definitivo con Inno Setup 7, comprobar su instalación y apertura y validar la actualización de la instalación existente.
- [x] Verificar el SHA-256 del **instalador definitivo**: `ACC3BC65599A95DC0FFB2EAF107B07F15612A5C13EC152C3E77EA9B27CDE0424`.
- [x] Confirmar la suite después de modificar los metadatos estables y recompilar EXE e instalador; comprobar que el archivo publicado coincide con su hash.
- [x] Integrar la rama a `main` y publicar el tag y [release oficial v1.3.0](https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.3.0) después de concluir las validaciones.

### Regla de trabajo para esta fase

Mantener las aportaciones del generador y del intérprete con comentarios en español junto a las instrucciones y saltos de línea solo cuando aclaren bloques lógicos. Para cambios amplios de interfaz y empaquetado, entregar archivos completos en ZIP con rutas relativas; validar la suite antes de guardar un commit.

---

## v1.3.1 — Update & Maintenance

**Estado:** Aplicada
**Pruebas automatizadas:** 758 aprobadas en Windows.
**Instalador:** [TecNet.Finder.1.3.1.Setup.exe](https://github.com/RobDev512/TecNet-Finder/releases/download/v1.3.1/TecNet.Finder.1.3.1.Setup.exe) (56 720 781 bytes).
**SHA-256:** `A5FB5FF8E26685453750C7DC13E6157E272719F4AA92154ADCC8B4E77330176C`.

Mejoras de distribución, actualización y mantenimiento sin alterar el compilador ni su lenguaje.

### Función estrella

Sistema integrado de actualizaciones desde GitHub.

### Implementación completada

- [x] Búsqueda automática opcional al iniciar y búsqueda manual desde Configuración → Actualizaciones.
- [x] Descarga del instalador oficial con progreso, cancelación y verificación de tamaño y SHA-256.
- [x] Omisión de versiones, recuperación de instaladores pendientes y confirmación antes de instalar.
- [x] Información técnica, correcciones de estabilidad Qt y pulido de interfaz en seis idiomas.
- [x] Persistencia de preferencias, última búsqueda y recuperación del instalador pendiente con revalidación oficial.
- [x] Restauración de preferencias sin borrar el instalador pendiente; favicon de las páginas del proyecto.
- [x] Conservación del modelo local `qwen2.5-coder:1.5b`, DSL, VLSM y triplos.

### Validación y alcance

- [x] 758 pruebas automatizadas aprobadas en Windows, código de salida 0.
- [x] EXE e instalador generados y probados; instalación local sobre v1.3.0 y preferencias conservadas.
- [x] Consulta real a GitHub, descarga con respuesta HTTP simulada usando el instalador real, y rechazo de una copia alterada.
- [x] Publicación estable en GitHub, descarga pública con SHA-256 coincidente y detector sin novedades (instalada/publicada 1.3.1).
- [ ] Validar una actualización automática completa desde una futura publicación real de GitHub cuando exista una versión posterior.

La v1.3.0 no incluye el nuevo actualizador; el paso a v1.3.1 requiere el instalador manual. No se incorpora optimización ni código objeto en esta versión.

---

## v1.4.0 — Compiler Update

**Estado:** Aplicada
**Pruebas automatizadas:** 914 aprobadas en Windows.
**Candidata empaquetada:** `28fde70e0d7cff1b11ea03df5b8ae7368f78ed8d`.
**Instalador:** [TecNet.Finder.1.4.0.Setup.exe](https://github.com/RobDev512/TecNet-Finder/releases/download/v1.4.0/TecNet.Finder.1.4.0.Setup.exe) (57 070 126 bytes).
**SHA-256:** `72836DAE6A1BBFD53245A8104B0E4044B0759FBDDDB45CB8713F8871F8DFAA01`.

Cierre funcional de las Unidades 3 y 4 de Lenguajes y Autómatas II, con optimización del código intermedio y generación de código objeto para el DSL IPv4/VLSM.

### Función estrella

Visor del proceso completo: triplos originales, optimizados y código objeto resultante, con comparación y trazabilidad.

### Unidad 3 — Optimización de código

- [x] Plegado y propagación de constantes mediante `OPT001`, sobre la secuencia real de cálculo de tamaños de bloque.
- [x] Reconstrucción de referencias, conservación de orígenes y equivalencia con VLSM.
- [x] Triplos originales disponibles, estadísticas de reducción y explicación de las transformaciones.

### Unidad 4 — Generación de código objeto

- [x] Traducción de triplos optimizados a ensamblador NASM para Windows x64 y objeto COFF AMD64.
- [x] Listado NASM, código máquina real en hexadecimal y binario, filtrado por línea y copiado.
- [x] Guardado del archivo `.obj` completo, enlazable; no es un ejecutable autónomo.
- [x] NASM 3.02 incluido con su licencia, sin requerir PATH externo; LLVM solo para desarrollo y pruebas.
- [x] Ensamblado diferido, conservación de resultados previos ante fallos técnicos y descarte de resultados obsoletos.

### Validación y alcance

- [x] 914 pruebas generales aprobadas en Windows, incluida ejecución nativa de objetos enlazados en pruebas.
- [x] Casos límite IPv4, equivalencia matemática independiente, múltiples redes y programas extensos.
- [x] Interfaz en seis idiomas, documentación de código y corrección del ciclo de vida de ventanas en pruebas.
- [x] PyInstaller e Inno Setup con salida 0, EXE con PATH restringido y exportaciones OBJ, Excel y reporte verificados.
- [x] Release publicada el 5 de diciembre de 2026; descarga pública, SHA-256 y actualización real desde v1.3.1 verificados.

No se realizó una instalación limpia en otro sistema Windows. Se conservan la gramática, los análisis previos, los diagnósticos, VLSM y la IA local.

---

## v1.4.1 — Native Execution Update

**Estado:** Aplicada
**Release:** [v1.4.1](https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.4.1)
**Instalador:** [Windows x64](https://github.com/RobDev512/TecNet-Finder/releases/download/v1.4.1/TecNet.Finder.1.4.1.Setup.exe) (71 230 479 bytes).
**SHA-256:** `C3441A5B4857DFE2FBA12E196A380413BAAC85201C7067179E8F2CD34E1C4AC6`
**Pruebas automatizadas:** 1026 aprobadas en Windows.

Complementar la generación de código objeto de v1.4.0 con la ejecución real del código máquina x86-64 y la visualización de sus resultados, conservando las seis fases existentes del compilador.

### Función estrella

Ejecución nativa del código objeto y visualización de su salida junto al ensamblador generado.

### Objetivos

- [x] Reutilizar el objeto COFF AMD64 generado mediante NASM.
- [x] Enlazar una DLL temporal mediante LLD y ejecutar la función `tnf_calcular_vlsm` mediante ctypes.
- [x] Aislar la ejecución en un subproceso, gestionar tiempos máximos, errores y archivos temporales.
- [x] Recuperar los resultados directamente del búfer escrito por el código máquina.
- [x] Comprobar la equivalencia de los resultados nativos con el intérprete de triplos.
- [x] Integrar dos paneles adaptables para código objeto y salida de ejecución, conservando los modos existentes.
- [x] Mostrar resultados en tabla y texto, con opciones de copia y exportación TXT.
- [x] Facilitar la ejecución externa del ensamblador y del archivo objeto generado, sin depender de EMU8086.
- [x] Generar ensamblador completo para SASM sin plantilla manual.
- [x] Unificar la vista Ensamblador y conservar la ejecución nativa.
- [x] Validar la revisión con 1026 pruebas y ejecución directa en SASM.
- [x] Distribuir LLD como dependencia privada con las licencias y avisos correspondientes.
- [x] Validar ejecución desde código fuente (1007 pruebas aprobadas en Windows tras la fase 3).
- [x] Completar la validación integral y documentar los resultados finales.
- [x] Validar la aplicación empaquetada, la instalación y la actualización real desde v1.4.0.
- [x] Conservar los controles y seis idiomas existentes, los diagnósticos y las pruebas de regresión; incorporar cancelación y copia del código visible.
- Validación gráfica de la aplicación empaquetada realizada; no se afirma una comprobación manual exhaustiva de todos los temas e idiomas.

No se modificará la arquitectura objetivo ni se incorporará un segundo generador de código. La versión académica v1.4.0 permanecerá publicada sin modificaciones.

---

## v1.4.2 — Components & Setup Update

**Estado:** Pendiente

Complementar la distribución y administración de componentes sin modificar el DSL.

### Función estrella

Instalación personalizada y administrador de componentes.

### Objetivos

- Instalación básica, completa o personalizada, con el compilador y NASM como base obligatoria.
- Componentes opcionales de IA local (Ollama y Qwen), detección de componentes instalados y conservación de selecciones al actualizar.
- Reparación y administración de componentes desde Configuración; información de versiones, espacio y licencias.
- Evaluar opciones optativas de asistencia mediante Gemini, GPT y Claude por API, además de la IA local existente.
- Consentimiento para uso de Internet, almacenamiento seguro de claves y aviso de costos propios de cada API. No incluir credenciales en el repositorio ni exigir servicios de nube para compilar.
- Renderizado seguro de Markdown en las notas de actualización, con formato y desplazamiento vertical.
- Evaluar la personalización visual del instalador mediante Inno Setup, conservando su motor de instalación.

---

## v1.5.0 — Language Lab

**Estado:** Pendiente

Complementar contenidos de notación infija, prefija y postfija sin alterar
artificialmente el DSL principal.

### Función estrella

Laboratorio independiente de expresiones.

### Objetivos

- Conversión infija/prefija/postfija.
- Árbol de expresión.
- Ejemplos automáticos.
- Generación de ejercicios.
- Copia rápida de resultados.

### Ampliaciones educativas

- Analizadores léxico y sintáctico independientes para expresiones.
- Explicación paso a paso de las conversiones.
- Visualización interactiva del árbol de expresión.
- Evaluación de expresiones numéricas.
- Ejercicios con niveles de dificultad.
- Exportación del árbol y de los resultados.
- Integración con los temas e idiomas de la aplicación.
- Mantener el laboratorio separado del DSL principal y sin dependencia de IA.

---

## v1.5.1 — Performance Update

**Estado:** Pendiente

Consolidar el compilador completo y hacer observables los costos de sus fases, sin ampliar innecesariamente el DSL.

### Función estrella

Perfilador del compilador por fases.

### Objetivos

- Tiempo de lexer.
- Tiempo de parser.
- Tiempo de semántico.
- Tiempo de IR.
- Tiempo de optimizador.
- Tiempo de generación de código objeto.
- Activar/desactivar técnicas de optimización cuando sean independientes y tenga sentido.
- Comparar compilación con y sin optimización, sin comprometer la equivalencia de resultados.

---

## v1.6.0 — Workspace Update

**Estado:** Pendiente

Evolución del producto posterior al compilador completo.

### Función estrella

Sistema de proyectos TecNet Finder.

### Objetivos

- Nuevo/Abrir proyecto.
- Recientes.
- Sesiones guardadas.
- Código, resultados y preferencias por proyecto.
- Historial básico de compilaciones.

---

## v1.6.1 — Recovery Update

**Estado:** Pendiente

Consolidar la estabilidad y recuperación del sistema de proyectos.

### Función estrella

Recuperación del espacio de trabajo.

### Objetivos

- Autoguardado configurable.
- Recuperación de documentos después de cierres inesperados.
- Respaldos locales de proyectos.
- Restauración de versiones recientes.
- Recuperación de pestañas y sesiones abiertas.
- Confirmación antes de sustituir archivos originales.

---

## v1.7.0 — Learning Update

**Estado:** Pendiente

Modo educativo integral para visualizar todo el proceso de compilación.

### Función estrella

Modo aprendizaje paso a paso.

### Flujo

`Lexer → Parser → Semántico → IR → Optimización → Código objeto`

### Objetivos

- Explicación de entrada, transformación y salida en cada fase.
- Proyecto de demostración reproducible.

---

## v1.7.1 — Challenge Update

**Estado:** Pendiente

Complementar el modo de aprendizaje con actividades interactivas.

### Función estrella

Sistema de retos académicos.

### Objetivos

- Ejercicios sobre las fases del compilador.
- Niveles de dificultad.
- Pistas y explicaciones.
- Corrección automática de respuestas.
- Seguimiento local del progreso.
- Retos sobre código intermedio, optimización y código objeto.

---

## v1.8.0 — Network Studio

**Estado:** Pendiente

Ampliar las capacidades de planificación y visualización de redes
sin convertir TecNet Finder en un simulador general de dispositivos.

### Función estrella

Diseñador y visualizador gráfico de redes.

### Objetivos

- Diagramas interactivos de redes y subredes.
- Representación gráfica del espacio de direcciones IPv4.
- Visualización de capacidad utilizada y disponible.
- Detección visual de solapamientos.
- Generación de código DSL desde formularios gráficos.
- Exportación de diagramas y resultados.
- Reutilización de los cálculos VLSM del compilador.

---

## v1.8.1 — Network Toolkit

**Estado:** Pendiente

Incorporar utilidades independientes para el estudio y cálculo de redes.

### Función estrella

Caja de herramientas de redes.

### Objetivos

- Calculadora CIDR.
- Conversor binario y decimal de direcciones IPv4.
- Calculadora de máscaras de subred.
- Identificación de rangos especiales.
- División de redes.
- Agregación de redes compatibles.
- Uso independiente del editor y del compilador.

---

## v1.9.0 — Developer Update

**Estado:** Pendiente

Facilitar la automatización y la integración de TecNet Finder
con otras herramientas y aplicaciones.

### Función estrella

Interfaz de línea de comandos (CLI).

### Objetivos

- Compilación sin interfaz gráfica.
- Procesamiento de archivos por lotes.
- Exportación estructurada de resultados en JSON.
- Códigos de salida para automatizaciones.
- Documentación de una API pública de Python.
- Ejemplos de integración con otros programas.

---

## v1.9.1 — Foundation Update

**Estado:** Pendiente

Preparar la arquitectura para la siguiente generación del lenguaje.

### Función estrella

Consolidación de la plataforma antes de Language Evolution.

### Objetivos

- Reducir deuda técnica.
- Consolidar los módulos existentes.
- Comprobar compatibilidad de proyectos y configuraciones.
- Ampliar las pruebas de regresión.
- Preparar mecanismos de versionado del DSL.
- Diseñar estrategias de compatibilidad y migración.
- Evitar cambios incompatibles en la gramática durante esta versión.

---

## v2.0.0 — Language Evolution

**Estado:** Visión

Evolución futura del DSL después de terminar la materia.

### Función estrella

Nueva sintaxis orientada a redes y subredes.

### Objetivos

- Bloques `NETWORK` / `SUBNET`.
- Nuevas construcciones semánticas.
- Gramática ampliada.
- AST renovado.
- Compatibilidad/migración con el DSL anterior.

---

## Regla de avance

**Alcance académico acordado → implementación y validación → revisión de la maestra → release estable.**

La v1.4.0 reúne las Unidades 3 y 4, implementadas y validadas en conjunto; la revisión docente es independiente de la publicación técnica.

## Convención de versiones

TecNet Finder utiliza una convención propia de numeración inspirada en SemVer.

- `x.0.0`: nueva generación del lenguaje o cambios fundamentales.
- `x.y.0`: nueva etapa funcional importante.
- `x.y.1`: ampliación complementaria de la etapa.
- `x.y.2` y posteriores: ampliaciones complementarias, estabilización y correcciones adicionales.

Esta convención permite organizar las ampliaciones del proyecto,
aunque no corresponde estrictamente al versionado semántico estándar.

## Etapas de evolución

- Hasta v1.4.0: consolidación académica de Lenguajes y Autómatas II.
- v1.4.1: ejecución nativa y ampliación funcional del código objeto.
- Desde v1.4.2 hasta v1.9.1: ampliación del producto y herramientas educativas.
- Desde v2.0.0: evolución del DSL principal.

## Prioridades

- Conservar las publicaciones anteriores y verificar la actualización real desde v1.4.0 hacia v1.4.1.
- Mantener enlazadas las descargas oficiales y sus verificaciones.
- Conservar una función estrella visible por versión.
- Completar primero los contenidos académicos del compilador.
- Mantener separadas las herramientas educativas del DSL principal.
- Conservar la equivalencia del código objeto x86-64 y las pruebas del compilador completo.
- Posponer Language Lab hasta después del cierre académico.
- Reservar v2.0.0 para la evolución de la gramática principal.

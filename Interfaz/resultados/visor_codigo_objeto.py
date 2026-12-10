"""Visor del archivo objeto y panel de ejecución nativa aislada."""
from PySide6.QtCore import QEvent, QIODevice, QSaveFile, QTimer, Qt  # Importa los tipos Qt para escribir archivos atómicamente y configurar widgets.
from PySide6.QtGui import QAction, QFontDatabase  # Importa el catálogo de fuentes para solicitar una fuente de ancho fijo.
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QHBoxLayout,  # Importa los widgets para portapapeles, diálogo de guardado, marco y distribución horizontal.
    QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget, QSplitter)  # Importa etiquetas, campo fuente, avisos, editor de solo lectura, botones y distribución vertical.

from Interfaz.resultados.visor_ejecucion_nativa import VisorEjecucionNativa
from Interfaz.ventanas.selector_niveles_registros import SelectorNivelesRegistros  # Importa el selector personalizado que conserva el diseño de la aplicación.
from Interfaz.resultados.representacion_objeto import (  # Abre la importación de los utilitarios independientes de Qt para representar el objeto.
    origenes_asm, filas_listado, texto_maquina, formatear_asm,  # Importa el mapa de origen, la lectura validada del listado, los formatos de bytes y las mayúsculas.
)  # Finaliza la importación de las funciones de representación.
from Motor.configuracion.catalogo_temas import obtener_tema  # Importa la paleta correspondiente a un tema configurado.
from Motor.configuracion.preferencias_tema import PreferenciasTema  # Importa el lector de las preferencias de tema de TecNet Finder.
from Motor.internacionalizacion.gestor_traducciones import GestorTraducciones  # Importa el servicio de traducciones que adapta las etiquetas al idioma elegido.


class VisorCodigoObjeto(QWidget):  # Define la pestaña responsable de visualizar y exportar el código objeto.
    def __init__(self, padre=None):  # Construye el widget con un padre gráfico opcional.
        super().__init__(padre)  # Inicializa QWidget para que Qt administre los controles hijos.
        self.gestor = GestorTraducciones("es")  # Configura inicialmente las traducciones en español.
        self.resultado = None  # Inicia sin compilación activa ni objeto disponible para guardar.
        self.lineas_fuente = []  # Reserva las líneas del código fuente para mostrar la instrucción de origen.
        self.origenes = {}  # Inicializa el mapa entre líneas ASM y bloques del DSL.
        self.filas = None  # Indica que todavía no existe un listado validado para el filtrado de bytes.
        contenedor = QVBoxLayout(self)
        contenedor.setContentsMargins(0, 0, 0, 0)
        self.divisor = QSplitter(Qt.Orientation.Vertical)
        self.divisor.setChildrenCollapsible(False)
        self._proporciones = {}
        self._limitando_divisor = False
        self.divisor.splitterMoved.connect(self._limitar_divisor)
        self.divisor.splitterMoved.connect(self._programar_geometria)
        self.panel_codigo = QWidget()
        self.divisor.addWidget(self.panel_codigo)
        self.visor_ejecucion = VisorEjecucionNativa()
        self.divisor.addWidget(self.visor_ejecucion)
        self.divisor.setStretchFactor(0, 1)
        self.divisor.setStretchFactor(1, 1)
        contenedor.addWidget(self.divisor)
        diseno = QVBoxLayout(self.panel_codigo)
        diseno.setContentsMargins(4, 4, 4, 4)  # Aplica cuatro píxeles de margen en los cuatro lados.
        diseno.setSpacing(8)  # Separa verticalmente los componentes mediante ocho píxeles.
        superior = QHBoxLayout()  # Crea la fila horizontal que contendrá los dos selectores y botones.
        self.selector_vista, self.marco_vista = self._selector()  # Crea el selector de representación y el marco visual que lo rodea.
        self.selector_instruccion, self.marco_selector = self._selector()  # Crea el selector de instrucción de origen con su propio marco.
        self.campo_fuente = QLineEdit()  # Crea el campo que mostrará el código fuente de la línea seleccionada.
        self.campo_fuente.setReadOnly(True)  # Impide que el usuario modifique el texto de procedencia desde el visor.
        self.campo_fuente.setMinimumWidth(0)  # Reserva un ancho mínimo para mostrar la instrucción fuente.
        self.accion_copiar = QAction(self)
        self.accion_copiar.setEnabled(False)
        self.boton_guardar = self._boton()  # Crea el botón de guardar el archivo binario completo.
        superior.addWidget(self.marco_vista)  # Inserta el marco del selector de representación al comienzo de la fila.
        superior.addWidget(self.marco_selector)  # Inserta el marco del selector de procedencia a continuación.
        superior.addWidget(self.boton_guardar)  # Añade el botón de guardado al final de la fila superior.
        superior.addStretch(1)
        diseno.addLayout(superior)  # Incorpora los controles superiores a la distribución vertical.
        diseno.addWidget(self.campo_fuente)
        self.resumen = QLabel()  # Crea la etiqueta de información de arquitectura, formato y tamaños.
        self.resumen.setTextFormat(Qt.TextFormat.PlainText)  # Configura la etiqueta para mostrar texto plano y no interpretar HTML.
        self.resumen.setWordWrap(True)  # Permite ajustar el resumen a la anchura disponible.
        diseno.addWidget(self.resumen)  # Inserta el resumen antes del visor de código.
        self.texto = QPlainTextEdit()  # Crea el editor de texto plano que mostrará el ASM, listado o bytes.
        self.texto.setReadOnly(True)  # Impide alterar desde la pestaña el código producido por el compilador.
        self.texto.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)  # Desactiva el ajuste de línea para conservar columnas y desplazamientos.
        self.texto.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))  # Solicita a Qt la fuente monoespaciada del sistema para el contenido técnico.
        diseno.addWidget(self.texto, 1)  # Inserta el visor con prioridad para ocupar el espacio vertical restante.
        self.etiqueta_estado = QLabel()  # Crea la etiqueta que comunicará estados vacíos, fallos o filtrado.
        self.etiqueta_estado.setTextFormat(Qt.TextFormat.PlainText)  # Fuerza texto plano en el estado para mostrar literalmente los detalles técnicos.
        self.etiqueta_estado.setWordWrap(True)  # Permite envolver el estado cuando sea más ancho que la ventana.
        diseno.addWidget(self.etiqueta_estado)  # Inserta la etiqueta de estado debajo de la representación de código.
        self.selector_vista.currentIndexChanged.connect(self._cambiar_vista)  # Conecta el cambio de representación con el ajuste del filtro y renderizado.
        self.selector_instruccion.currentIndexChanged.connect(self._renderizar)  # Conecta la selección de origen con el refresco del texto mostrado.
        self.accion_copiar.triggered.connect(self.copiar)
        self.visor_ejecucion.accion_codigo.triggered.connect(self._copiar_codigo_externo)
        self.texto.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.texto.customContextMenuRequested.connect(self._menu_codigo)
        self._temporizador_geometria = QTimer(self)
        self._temporizador_geometria.setSingleShot(True)
        self._temporizador_geometria.timeout.connect(self._actualizar_geometria)
        for widget in (self.divisor, self.selector_vista, self.selector_instruccion):
            widget.installEventFilter(self)
        self.boton_guardar.clicked.connect(self.guardar)  # Conecta el botón de guardar con la apertura del diálogo de archivo.
        self.establecer_idioma("es")  # Inicializa los textos, accesibilidad y selectores en español.
        self._aplicar_estilos()  # Aplica los estilos correspondientes al tema configurado.

    @staticmethod  # Declara que la creación del selector no necesita acceder a la instancia del visor.
    def _selector():  # Construye un selector personalizado junto con su marco exterior.
        selector = SelectorNivelesRegistros()  # Instancia el mismo tipo de selector que usa el centro de mantenimiento.
        selector.setObjectName("MantenimientoNivel")  # Asigna el identificador de estilo compartido por los selectores.
        marco = QFrame()  # Crea el marco que proporcionará el borde y el fondo del selector.
        marco.setObjectName("MarcoSelectorObjeto")  # Identifica el marco para aplicar una regla de estilo específica.
        marco.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)  # Permite que Qt dibuje el fondo definido por la hoja de estilos.
        layout = QHBoxLayout(marco)  # Crea la distribución interna del marco.
        layout.setContentsMargins(1, 1, 1, 1)  # Reserva un píxel de separación para que no se cubra el borde.
        layout.addWidget(selector)  # Inserta el selector dentro de su marco.
        return selector, marco  # Devuelve ambos widgets para configurar contenido y aspecto por separado.

    @staticmethod  # Declara la fábrica de botones como método que no requiere una instancia.
    def _boton():  # Construye un botón cuadrado reutilizable para las acciones del visor.
        boton = QPushButton()  # Instancia el botón que recibirá el icono y las señales correspondientes.
        boton.setObjectName("BotonFlotantePanel")  # Selecciona el estilo de los botones flotantes del panel de resultados.
        boton.setFixedSize(32, 32)  # Fija las dimensiones del botón a 32 por 32 píxeles.
        boton.setCursor(Qt.CursorShape.PointingHandCursor)  # Usa el cursor de mano al pasar sobre el control interactivo.
        boton.setEnabled(False)  # Deshabilita la acción hasta que exista un resultado válido.
        return boton  # Devuelve el botón listo para añadirlo a la interfaz.

    def _t(self, clave, **variables):  # Proporciona un acceso abreviado a las claves de traducción de esta pestaña.
        return self.gestor.traducir("resultados.objeto." + clave, **variables)  # Resuelve la clave localizada y sustituye las variables de formato recibidas.

    def _aplicar_estilos(self):  # Actualiza el estilo de los selectores según el tema activo.
        p = obtener_tema(PreferenciasTema().tema())  # Recupera la paleta de colores correspondiente a las preferencias persistidas.
        for selector, marco in ((self.selector_vista, self.marco_vista),  # Recorre el selector de representación y su marco como primer par.
                                (self.selector_instruccion, self.marco_selector)):  # Incluye el selector de instrucciones y su marco en el mismo recorrido.
            marco.setStyleSheet(f"QFrame#MarcoSelectorObjeto {{ background-color: {p['editor']}; border: 1px solid {p['borde_fuerte']}; border-radius: 8px; }}")  # Aplica al marco los colores del tema, un borde de un píxel y esquinas de ocho píxeles.
            selector.aplicar_tema(p)  # Delega al selector personalizado la aplicación de su propia paleta.

    def showEvent(self, evento):  # Atiende el evento de Qt que indica que la pestaña va a mostrarse.
        super().showEvent(evento)  # Conserva el procesamiento estándar del evento de visualización de QWidget.
        self._ajustar_divisor()
        self._aplicar_estilos()  # Refresca los estilos para reflejar un posible cambio de tema mientras estaba oculta.

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        if hasattr(self, "texto"):
            self._ajustar_divisor()

    def changeEvent(self, evento):
        super().changeEvent(evento)
        if evento.type() == QEvent.Type.FontChange and hasattr(self, "texto"):
            self._fijar_selectores()
            self._ajustar_divisor()

    def eventFilter(self, objeto, evento):
        if objeto is self.divisor and evento.type() == QEvent.Type.Resize:
            self._temporizador_geometria.start(0)
        elif objeto in (self.selector_vista, self.selector_instruccion) and evento.type() in (
            QEvent.Type.FontChange, QEvent.Type.StyleChange,
        ):
            self._temporizador_geometria.start(0)
        return super().eventFilter(objeto, evento)

    def _programar_geometria(self, *_):
        # Revalidar tras el arrastre, cuando Qt termina de distribuir los hijos.
        self._temporizador_geometria.start(0)

    def _actualizar_geometria(self):
        self._fijar_selectores()
        self._ajustar_divisor()

    def _fijar_selectores(self):
        # El ancho depende del idioma y la fuente, nunca del divisor ni del
        # número de instrucciones. Se mide también una etiqueta de origen larga.
        opciones_vista = [self._t(opcion) for opcion in ("asm", "listado", "hex", "bin")]
        opciones_origen = [self.gestor.traducir("resultados.triplos.todas"),
                           self.gestor.traducir("resultados.triplos.origen", linea=999, bloque=999)]
        for selector, marco, opciones, base in (
            (self.selector_vista, self.marco_vista, opciones_vista, 145),
            (self.selector_instruccion, self.marco_selector, opciones_origen, 215),
        ):
            # El estilo reserva padding y una zona de flecha independiente.
            # Medir también todas las etiquetas reales, no solo ejemplos.
            opciones = opciones + [selector.itemText(i) for i in range(selector.count())]
            ancho = max(base, max(selector.fontMetrics().horizontalAdvance(t) for t in opciones) + 80)
            if marco.minimumWidth() != ancho or marco.maximumWidth() != ancho:
                marco.setFixedWidth(ancho)
                selector.setFixedWidth(ancho - 4)

    def _minimos_horizontales(self):
        # Valores lógicos de referencia de las capturas (Windows con DPI 125%).
        # No se imponen como minimumWidth de los hijos: impediría reducir la
        # ventana y pasar al modo vertical cuando ya no caben los dos paneles.
        izquierda = max(400, self.panel_codigo.minimumSizeHint().width(),
                        self.marco_vista.width() + self.marco_selector.width()
                        + self.boton_guardar.width() + 32)
        derecha = max(760, self.visor_ejecucion.minimumSizeHint().width())
        return izquierda, derecha

    def _limitar_divisor(self, *_):
        if self._limitando_divisor or not hasattr(self, "texto"):
            return
        if self.divisor.orientation() != Qt.Orientation.Horizontal:
            return
        tamanos = self.divisor.sizes()
        if len(tamanos) != 2:
            return
        total = sum(tamanos)
        izquierda, derecha = self._minimos_horizontales()
        if total < izquierda + derecha:
            return
        destino = max(izquierda, min(tamanos[0], total - derecha))
        if destino != tamanos[0]:
            self._limitando_divisor = True
            try:
                self.divisor.setSizes([destino, total - destino])
            finally:
                self._limitando_divisor = False

    def _ajustar_divisor(self):
        izquierda, derecha = self._minimos_horizontales()
        umbral = izquierda + derecha + self.divisor.handleWidth()
        anterior = self.divisor.orientation()
        nueva = (Qt.Orientation.Horizontal if self.width() >= umbral
                 else Qt.Orientation.Vertical)
        if anterior != nueva:
            tamanos = self.divisor.sizes()
            if sum(tamanos):
                self._proporciones[anterior] = tamanos
            self.divisor.setOrientation(nueva)
            self.divisor.setSizes(self._proporciones.get(nueva, [1, 1]))
        self._limitar_divisor()

    def _menu_codigo(self, posicion):
        menu = self.texto.createStandardContextMenu()
        try:
            menu.addSeparator()
            menu.addAction(self.accion_copiar)
            menu.exec(self.texto.viewport().mapToGlobal(posicion))
        finally:
            menu.deleteLater()

    def establecer_idioma(self, idioma):  # Cambia las etiquetas y opciones de idioma sin perder la representación seleccionada.
        self.visor_ejecucion.establecer_idioma(idioma)
        self.gestor.establecer_idioma(idioma)  # Configura el gestor para resolver las cadenas del idioma elegido.
        modo = self.selector_vista.currentData() or "asm"  # Guarda el identificador interno de la representación actual, usando ASM como respaldo.
        clave = self.selector_instruccion.currentData()  # Guarda la clave del bloque seleccionado para conservar el filtro.
        self.accion_copiar.setText(self._t("copiar"))
        self.boton_guardar.setToolTip(self._t("guardar"))
        self.boton_guardar.setAccessibleName(self._t("guardar"))
        self.campo_fuente.setPlaceholderText(self.gestor.traducir("resultados.triplos.fuente"))  # Traduce la indicación del campo de procedencia cuando no hay una línea seleccionada.
        anterior = self.selector_vista.blockSignals(True)  # Suspende temporalmente las señales del selector durante la reconstrucción de opciones.
        self.selector_vista.clear()  # Elimina las opciones del idioma anterior.
        for opcion in ("asm", "listado", "hex", "bin"):  # Recorre los cuatro identificadores estables de las representaciones disponibles.
            self.selector_vista.addItem(self._t(opcion), opcion)  # Añade la etiqueta localizada sin cambiar el identificador interno de cada vista.
        self.selector_vista.setCurrentIndex(self.selector_vista.findData(modo))  # Restablece la representación que estaba seleccionada antes de traducir.
        self.selector_vista.blockSignals(anterior)  # Restablece el estado anterior de bloqueo de señales.
        self._actualizar_selector(clave)  # Reconstruye el selector de instrucciones conservando su clave previa.
        self._cambiar_vista()  # Actualiza el estado de los selectores y el contenido en el idioma nuevo.
        self._fijar_selectores()
        self._ajustar_divisor()

    def _actualizar_selector(self, clave=None):  # Reconstruye las opciones de procedencia a partir de los bloques que generaron ASM.
        anterior = self.selector_instruccion.blockSignals(True)  # Bloquea señales para que los cambios intermedios no provoquen renderizados parciales.
        self.selector_instruccion.clear()  # Elimina las opciones pertenecientes al resultado o idioma anterior.
        self.selector_instruccion.addItem(self.gestor.traducir("resultados.triplos.todas"), None)  # Añade la opción general que no filtra por una línea de origen.
        for grupo in dict.fromkeys(g for g in self.origenes.values() if g is not None):  # Recorre los grupos únicos de procedencia en orden de aparición, sin incluir las líneas globales.
            bloque, linea = grupo  # Separa el índice de bloque y el número de línea real del código fuente.
            etiqueta = self.gestor.traducir("resultados.triplos.origen", linea=linea, bloque=bloque + 1)  # Construye la etiqueta traducida y muestra el bloque con numeración desde uno.
            # QVariant conserva listas mejor que tuplas en diferentes versiones de Qt.
            self.selector_instruccion.addItem(etiqueta, f"{bloque}:{linea}")  # Guarda la clave interna del grupo en forma de texto bloque:línea.
        indice = self.selector_instruccion.findData(clave)  # Busca la posición de la clave seleccionada antes de reconstruir el selector.
        self.selector_instruccion.setCurrentIndex(max(0, indice))  # Selecciona la opción anterior o la primera si la clave ya no está disponible.
        self.selector_instruccion.blockSignals(anterior)  # Restaura el bloqueo original de señales una vez completada la reconstrucción.
        self._fijar_selectores()
        self._programar_geometria()

    def mostrar_resultado(self, resultado, texto_fuente=""):  # Recibe los resultados de una compilación nueva y su código fuente correspondiente.
        self.visor_ejecucion.establecer_compilacion(resultado)
        self.resultado = resultado  # Conserva la referencia a la compilación que se está visualizando.
        self.lineas_fuente = texto_fuente.splitlines()  # Separa el texto fuente en líneas para mostrar la procedencia seleccionada.
        asm = resultado.ensamblador or ""  # Recupera el ensamblador generado o una cadena vacía si no existe.
        opt = resultado.optimizacion  # Recupera la optimización que proporciona el origen de cada triplo traducido.
        self.origenes = origenes_asm(asm, opt.codigo.triplos if opt is not None else ())  # Relaciona las marcas ASM con los bloques originales, usando una secuencia vacía si no hay optimización.
        obj = resultado.codigo_objeto  # Recupera el resultado binario del ensamblado si ya está disponible.
        self.filas = filas_listado(obj.listado, obj.codigo_maquina) if obj is not None else None  # Valida el listado contra los bytes reales de .text antes de permitir su filtrado.
        self._actualizar_selector()  # Reconstruye las opciones de procedencia para el nuevo resultado.
        # ASM sigue disponible aunque NASM no haya podido generar el objeto.
        if obj is None and asm:  # Detecta que existe ensamblador pero todavía no se obtuvo el objeto binario.
            self.selector_vista.setCurrentIndex(self.selector_vista.findData("asm"))  # Mantiene visible el programa ensamblador completo.
        self._cambiar_vista()  # Ajusta los controles y muestra el contenido de la compilación nueva.

    def actualizar_ensamblado(self, resultado):  # Recibe el resultado de NASM cuando termina un ensamblado diferido.
        # Solo actualiza esta pestaña y conserva el filtro y la vista actuales.
        if self.resultado is not resultado:  # Comprueba que el resultado tardío pertenezca a la compilación que el visor sigue mostrando.
            return  # Descarta una actualización que ya no corresponde al resultado activo.
        self.visor_ejecucion.actualizar_ensamblado(resultado)
        obj = resultado.codigo_objeto  # Recupera el nuevo objeto, si el trabajador terminó correctamente.
        self.filas = filas_listado(obj.listado, obj.codigo_maquina) if obj is not None else None  # Reconstruye las filas verificadas con el listado y los bytes que entregó NASM.
        self._cambiar_vista()  # Actualiza el visor sin sustituir los selectores de la compilación actual.

    def limpiar(self):  # Invalida los datos visuales cuando se modifica o reinicia la entrada.
        self.visor_ejecucion.invalidar()
        self.resultado = None  # Descarta la referencia al resultado de compilación anterior.
        self.lineas_fuente = []  # Elimina las líneas fuente que pertenecían a la compilación invalidada.
        self.origenes = {}  # Elimina el mapa entre ensamblador y bloques de esa compilación.
        self.filas = None  # Invalida las filas que permitían filtrar el código máquina anterior.
        self._actualizar_selector()  # Restablece el selector de procedencia a su estado sin resultados.
        self._cambiar_vista()  # Refresca la vista y deshabilita las acciones que ya no tienen datos válidos.

    def _cambiar_vista(self, _indice=0):  # Ajusta la disponibilidad del filtro al cambiar el tipo de representación.
        modo = self.selector_vista.currentData()  # Obtiene el identificador interno del modo seleccionado.
        # Si el listado no puede verificarse byte a byte, no se filtra el binario.
        filtrable = modo == "asm" or self.filas is not None  # En ASM el origen permite navegar; los bytes solo se filtran con listado verificado.
        if not filtrable:  # Detecta que no se puede establecer una correspondencia confiable por línea.
            anterior = self.selector_instruccion.blockSignals(True)  # Suspende señales mientras se elimina una selección de filtro no aplicable.
            self.selector_instruccion.setCurrentIndex(0)  # Restablece el filtro a todas las instrucciones para conservar el binario completo.
            self.selector_instruccion.blockSignals(anterior)  # Restaura el estado anterior de señales tras modificar la selección.
        self.selector_instruccion.setEnabled(filtrable and self.selector_instruccion.count() > 1)  # Habilita el selector únicamente si puede filtrar y existe al menos un bloque específico.
        self._renderizar()  # Vuelve a mostrar el contenido según la representación y el filtro aplicables.

    def _renderizar(self, _indice=0):  # Construye el contenido visible y actualiza todos los estados de los controles.
        r = self.resultado  # Recupera la compilación que está asociada actualmente al visor.
        obj = r.codigo_objeto if r is not None else None  # Obtiene el objeto binario cuando existe una compilación activa.
        asm = (r.ensamblador or "") if r is not None else ""  # Obtiene el texto ASM de la compilación o una cadena vacía.
        modo = self.selector_vista.currentData() or "asm"  # Identifica la representación actual y utiliza ASM si todavía no hay selección.
        clave = self.selector_instruccion.currentData()  # Recupera la clave interna del grupo de procedencia elegido.
        grupo = tuple(map(int, clave.split(":"))) if clave else None  # Convierte la clave bloque:línea en una pareja de enteros, o None para vista general.
        def incluir(n):  # Define un predicado local que decide si una línea ASM pertenece al filtro activo.
            return grupo is None or self.origenes.get(n) == grupo  # Incluye todas las líneas en vista general o solo aquellas del grupo seleccionado.
        fuente = self.lineas_fuente[grupo[1]-1] if grupo and 0 < grupo[1] <= len(self.lineas_fuente) else ""  # Recupera la instrucción original usando el número real de línea y comprueba sus límites.
        self.campo_fuente.setText(fuente)  # Muestra la instrucción del DSL asociada con el filtro.
        self.campo_fuente.setToolTip(fuente)  # Añade esa misma instrucción como texto emergente para consultar su contenido completo.
        self.campo_fuente.setCursorPosition(0)  # Coloca el cursor al comienzo del campo para mostrar el inicio de la instrucción.
        contenido = ""  # Inicializa el contenido sin texto para las vistas que todavía no estén disponibles.
        desplazamiento_asm = None
        if modo == "asm":
            # Mostrar siempre el programa completo para SASM. El origen sirve
            # para navegar, no para extraer fragmentos que no puedan ejecutarse.
            completo = (r.ensamblador_sasm or "") if r is not None else ""
            contenido = completo
            if asm and completo.endswith(asm):
                prefijo = completo[:-len(asm)]
                contenido = prefijo + formatear_asm(asm)
                if grupo is not None:
                    primera = next((n for n, g in self.origenes.items() if g == grupo), None)
                    if primera is not None:
                        desplazamiento_asm = prefijo.count("\n") + primera - 1
        elif obj is not None and modo == "listado":  # Selecciona el listado de NASM únicamente cuando ya existe un objeto.
            if grupo is None:  # Comprueba si el usuario eligió la vista sin filtro.
                contenido = obj.listado  # Recupera el listado completo tal como fue producido por NASM.
            else:  # Selecciona la presentación del listado restringida al grupo elegido.
                contenido = "\n".join(l for l in obj.listado.splitlines()  # Recorre las líneas del listado para construir un texto filtrado.
                    if l.split() and l.split()[0].isdigit() and incluir(int(l.split()[0])))  # Conserva filas con número inicial válido que corresponden a líneas ASM del grupo seleccionado.
        elif obj is not None:  # Selecciona la representación hexadecimal o binaria cuando ya existe un objeto.
            filas = None if grupo is None else [f for f in self.filas or [] if incluir(f[0])]  # Usa el binario completo o las filas verificadas que corresponden al filtro activo.
            contenido = texto_maquina(obj.codigo_maquina, modo, filas)  # Convierte los bytes reales al formato solicitado sin modificar su contenido.
        if modo == "listado":
            contenido = formatear_asm(contenido, listado=True)
        self.texto.setPlainText(contenido)  # Sustituye el contenido del visor con texto plano de la representación seleccionada.
        if desplazamiento_asm is not None:
            bloque = self.texto.document().findBlockByNumber(desplazamiento_asm)
            if bloque.isValid():
                cursor = self.texto.textCursor()
                cursor.setPosition(bloque.position())
                self.texto.setTextCursor(cursor)
                self.texto.centerCursor()
        self.accion_copiar.setEnabled(bool(contenido))  # Habilita el copiado solo cuando existe texto visible.
        self.visor_ejecucion.accion_codigo.setEnabled(bool(contenido))
        self.selector_instruccion.setToolTip(self.selector_instruccion.currentText())
        self.boton_guardar.setEnabled(obj is not None and bool(obj.objeto))  # Habilita el guardado solo cuando hay bytes del objeto completo disponibles.
        self.selector_vista.setEnabled(bool(asm or obj))  # Habilita el selector de representación si hay ensamblador o un objeto generado.
        self.resumen.setText(self._t("resumen", objeto=obj.tamano_objeto, maquina=obj.tamano_codigo)  # Construye el resumen localizado con los tamaños reales del COFF y de .text.
                            if obj is not None else "x86-64 · NASM · COFF AMD64" if asm else "")  # Muestra la arquitectura y formato previstos mientras existe ASM pero todavía no el objeto.
        if modo == "asm" and contenido:
            self.resumen.setText(self._t("resumen_sasm") + (
                "\n" + self.resumen.text() if obj is not None else ""))
        estado = ""  # Inicializa sin aviso adicional para la vista que ya tiene resultados completos.
        if r is None:  # Comprueba si todavía no se ha realizado una compilación válida para el visor.
            estado = self._t("vacio")  # Selecciona el mensaje localizado de estado vacío.
        elif r.fallo_etapa_posterior is not None:  # Comprueba si ocurrió un fallo técnico en las fases posteriores.
            estado = self._t("fallo", detalle=r.fallo_etapa_posterior.detalle)  # Selecciona el mensaje de fallo con el detalle que conservó el motor.
        elif r.ensamblado_pendiente:  # Detecta que NASM está trabajando en segundo plano.
            estado = self._t("ensamblando")  # Selecciona el aviso de ensamblado pendiente de finalizar.
        elif obj is None:  # Detecta que no se generó un archivo objeto exportable.
            estado = self._t("no_disponible")  # Selecciona el mensaje que explica que el objeto no está disponible.
        elif modo == "asm" and grupo is not None:
            estado = self._t("origen_asm")
        elif grupo is not None:  # Detecta si se aplica un filtro de procedencia a los bytes o al listado.
            estado = self._t("filtro")  # Selecciona el aviso que aclara que guardar conserva el archivo completo.
        self.etiqueta_estado.setText(estado)  # Actualiza la etiqueta con el estado que corresponde a esta compilación y vista.
        self.etiqueta_estado.setVisible(bool(estado))  # Oculta el indicador si no existe ningún mensaje que deba mostrarse.

    def copiar(self):  # Implementa la acción de copiar la representación actualmente visible.
        if self.accion_copiar.isEnabled():  # Comprueba que la acción está habilitada y existe contenido que copiar.
            QApplication.clipboard().setText(self.texto.toPlainText())  # Envía el texto visible al portapapeles de Qt sin alterar los bytes del objeto.

    def _copiar_codigo_externo(self, *_):
        """Copia la vista actual, sin añadir un script ni alterar su filtro."""
        if self.accion_copiar.isEnabled() and self.visor_ejecucion.disponible():
            self.copiar()
            self.visor_ejecucion.notificar_codigo_copiado()

    def guardar(self):  # Abre el diálogo para guardar el archivo objeto completo en una ruta elegida.
        resultado = self.resultado  # Conserva la referencia al resultado actual antes de abrir el diálogo modal.
        obj = resultado.codigo_objeto if resultado is not None else None  # Obtiene el objeto asociado con esa compilación.
        if obj is None or not obj.objeto:  # Comprueba que existe un archivo binario válido para guardar.
            return  # Cancela la acción si todavía no hay datos exportables.
        dialogo = QFileDialog(self, self._t("guardar"), "tecnet_vlsm.obj", self._t("archivo"))  # Crea el diálogo con título localizado, nombre sugerido y filtro de archivo objeto.
        dialogo.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)  # Configura el diálogo para aceptar una operación de guardado.
        dialogo.setFileMode(QFileDialog.FileMode.AnyFile)  # Permite introducir una ruta de archivo nueva o existente.
        dialogo.setDefaultSuffix("obj")  # Establece obj como extensión predeterminada si no se indicó otra.
        try:  # Protege la selección de la ruta y la operación de escritura.
            if not dialogo.exec() or self.resultado is not resultado:  # Comprueba que se aceptó el diálogo y que la compilación no cambió mientras estaba abierto.
                return  # Cancela si el usuario rechazó el diálogo o si el resultado quedó obsoleto.
            rutas = dialogo.selectedFiles()  # Obtiene las rutas que el usuario seleccionó mediante el diálogo.
            if not rutas:  # Comprueba que se seleccionó realmente una ruta.
                return  # Evita escribir archivos cuando no existe un destino indicado.
            self.guardar_objeto(rutas[0])  # Guarda todos los bytes del objeto en la primera ruta seleccionada.
        except OSError as error:  # Captura los errores de apertura, escritura o confirmación del archivo.
            QMessageBox.warning(self, self._t("guardar"), self._t("error_guardar", detalle=str(error)))  # Muestra una advertencia localizada con el detalle del error de guardado.
        finally:  # Garantiza la liberación del diálogo tanto al aceptar como al cancelar o fallar.
            dialogo.deleteLater()  # Solicita a Qt que destruya el diálogo en un ciclo seguro de eventos.

    def guardar_objeto(self, ruta):  # Escribe el objeto completo mediante el mecanismo de guardado seguro de Qt.
        """Guarda todos los bytes COFF, nunca el texto ni una vista filtrada."""  # Documenta que no se exporta una representación textual ni un subconjunto filtrado.
        obj = self.resultado.codigo_objeto if self.resultado is not None else None  # Recupera los bytes de la compilación que permanece activa.
        if obj is None or not obj.objeto:  # Comprueba que el resultado todavía contiene un objeto no vacío.
            raise OSError(self._t("no_disponible"))  # Informa que no hay datos exportables si el objeto dejó de estar disponible.
        archivo = QSaveFile(str(ruta))  # Crea un QSaveFile que prepara una escritura temporal antes de confirmar el destino.
        if not archivo.open(QIODevice.OpenModeFlag.WriteOnly):  # Intenta abrir el archivo de guardado en modo de escritura.
            raise OSError(archivo.errorString())  # Propaga el error de Qt si la ruta no puede abrirse.
        if archivo.write(obj.objeto) != len(obj.objeto):  # Comprueba que el número de bytes escritos coincide con el objeto completo.
            archivo.cancelWriting()  # Cancela la escritura incompleta para no sustituir el destino con datos parciales.
            raise OSError(archivo.errorString())  # Informa el error ocurrido durante la escritura del binario.
        if not archivo.commit():  # Confirma la operación para reemplazar de forma segura el archivo de destino.
            raise OSError(archivo.errorString())  # Propaga el detalle de Qt si no pudo completarse la confirmación del guardado.

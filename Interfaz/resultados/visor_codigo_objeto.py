"""Visor y guardado del archivo objeto real. No ejecuta código nativo."""
from PySide6.QtCore import QIODevice, QSaveFile, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from Interfaz.ventanas.selector_niveles_registros import SelectorNivelesRegistros
from Interfaz.resultados.representacion_objeto import (
    origenes_asm, filas_listado, texto_maquina, formatear_asm,
)
from Motor.configuracion.catalogo_temas import obtener_tema
from Motor.configuracion.preferencias_tema import PreferenciasTema
from Motor.internacionalizacion.gestor_traducciones import GestorTraducciones


class VisorCodigoObjeto(QWidget):
    def __init__(self, padre=None):
        super().__init__(padre)
        self.gestor = GestorTraducciones("es")
        self.resultado = None
        self.lineas_fuente = []
        self.origenes = {}
        self.filas = None
        diseno = QVBoxLayout(self)
        diseno.setContentsMargins(4, 4, 4, 4)
        diseno.setSpacing(8)
        superior = QHBoxLayout()
        self.selector_vista, self.marco_vista = self._selector()
        self.selector_vista.setMinimumWidth(125)
        self.selector_vista.setMaximumWidth(205)
        self.selector_instruccion, self.marco_selector = self._selector()
        self.selector_instruccion.setMinimumWidth(185)
        self.selector_instruccion.setMaximumWidth(285)
        self.campo_fuente = QLineEdit()
        self.campo_fuente.setReadOnly(True)
        self.campo_fuente.setMinimumWidth(170)
        self.boton_copiar = self._boton()
        self.boton_guardar = self._boton()
        superior.addWidget(self.marco_vista)
        superior.addWidget(self.marco_selector)
        superior.addWidget(self.campo_fuente, 1)
        superior.addWidget(self.boton_copiar)
        superior.addWidget(self.boton_guardar)
        diseno.addLayout(superior)
        self.resumen = QLabel()
        self.resumen.setTextFormat(Qt.TextFormat.PlainText)
        self.resumen.setWordWrap(True)
        diseno.addWidget(self.resumen)
        self.texto = QPlainTextEdit()
        self.texto.setReadOnly(True)
        self.texto.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.texto.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        diseno.addWidget(self.texto, 1)
        self.etiqueta_estado = QLabel()
        self.etiqueta_estado.setTextFormat(Qt.TextFormat.PlainText)
        self.etiqueta_estado.setWordWrap(True)
        diseno.addWidget(self.etiqueta_estado)
        self.selector_vista.currentIndexChanged.connect(self._cambiar_vista)
        self.selector_instruccion.currentIndexChanged.connect(self._renderizar)
        self.boton_copiar.clicked.connect(self.copiar)
        self.boton_guardar.clicked.connect(self.guardar)
        self.establecer_idioma("es")
        self._aplicar_estilos()

    @staticmethod
    def _selector():
        selector = SelectorNivelesRegistros()
        selector.setObjectName("MantenimientoNivel")
        marco = QFrame()
        marco.setObjectName("MarcoSelectorObjeto")
        marco.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QHBoxLayout(marco)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.addWidget(selector)
        return selector, marco

    @staticmethod
    def _boton():
        boton = QPushButton()
        boton.setObjectName("BotonFlotantePanel")
        boton.setFixedSize(32, 32)
        boton.setCursor(Qt.CursorShape.PointingHandCursor)
        boton.setEnabled(False)
        return boton

    def _t(self, clave, **variables):
        return self.gestor.traducir("resultados.objeto." + clave, **variables)

    def _aplicar_estilos(self):
        p = obtener_tema(PreferenciasTema().tema())
        for selector, marco in ((self.selector_vista, self.marco_vista),
                                (self.selector_instruccion, self.marco_selector)):
            marco.setStyleSheet(f"QFrame#MarcoSelectorObjeto {{ background-color: {p['editor']}; border: 1px solid {p['borde_fuerte']}; border-radius: 8px; }}")
            selector.aplicar_tema(p)

    def showEvent(self, evento):
        super().showEvent(evento)
        self._aplicar_estilos()

    def establecer_idioma(self, idioma):
        self.gestor.establecer_idioma(idioma)
        modo = self.selector_vista.currentData() or "asm"
        clave = self.selector_instruccion.currentData()
        for boton, texto in ((self.boton_copiar, self._t("copiar")), (self.boton_guardar, self._t("guardar"))):
            boton.setToolTip(texto)
            boton.setAccessibleName(texto)
        self.campo_fuente.setPlaceholderText(self.gestor.traducir("resultados.triplos.fuente"))
        anterior = self.selector_vista.blockSignals(True)
        self.selector_vista.clear()
        for opcion in ("asm", "listado", "hex", "bin"):
            self.selector_vista.addItem(self._t(opcion), opcion)
        self.selector_vista.setCurrentIndex(self.selector_vista.findData(modo))
        self.selector_vista.blockSignals(anterior)
        self._actualizar_selector(clave)
        self._cambiar_vista()

    def _actualizar_selector(self, clave=None):
        anterior = self.selector_instruccion.blockSignals(True)
        self.selector_instruccion.clear()
        self.selector_instruccion.addItem(self.gestor.traducir("resultados.triplos.todas"), None)
        for grupo in dict.fromkeys(g for g in self.origenes.values() if g is not None):
            bloque, linea = grupo
            etiqueta = self.gestor.traducir("resultados.triplos.origen", linea=linea, bloque=bloque + 1)
            # QVariant conserva listas mejor que tuplas en diferentes versiones de Qt.
            self.selector_instruccion.addItem(etiqueta, f"{bloque}:{linea}")
        indice = self.selector_instruccion.findData(clave)
        self.selector_instruccion.setCurrentIndex(max(0, indice))
        self.selector_instruccion.blockSignals(anterior)

    def mostrar_resultado(self, resultado, texto_fuente=""):
        self.resultado = resultado
        self.lineas_fuente = texto_fuente.splitlines()
        asm = resultado.ensamblador or ""
        opt = resultado.optimizacion
        self.origenes = origenes_asm(asm, opt.codigo.triplos if opt is not None else ())
        obj = resultado.codigo_objeto
        self.filas = filas_listado(obj.listado, obj.codigo_maquina) if obj is not None else None
        self._actualizar_selector()
        # ASM sigue disponible aunque NASM no haya podido generar el objeto.
        if obj is None and asm:
            self.selector_vista.setCurrentIndex(self.selector_vista.findData("asm"))
        self._cambiar_vista()

    def actualizar_ensamblado(self, resultado):
        # Solo actualiza esta pestaña y conserva el filtro y la vista actuales.
        if self.resultado is not resultado:
            return
        obj = resultado.codigo_objeto
        self.filas = filas_listado(obj.listado, obj.codigo_maquina) if obj is not None else None
        self._cambiar_vista()

    def limpiar(self):
        self.resultado = None
        self.lineas_fuente = []
        self.origenes = {}
        self.filas = None
        self._actualizar_selector()
        self._cambiar_vista()

    def _cambiar_vista(self, _indice=0):
        modo = self.selector_vista.currentData()
        # Si el listado no puede verificarse byte a byte, no se filtra el binario.
        filtrable = modo == "asm" or self.filas is not None
        if not filtrable:
            anterior = self.selector_instruccion.blockSignals(True)
            self.selector_instruccion.setCurrentIndex(0)
            self.selector_instruccion.blockSignals(anterior)
        self.selector_instruccion.setEnabled(filtrable and self.selector_instruccion.count() > 1)
        self._renderizar()

    def _renderizar(self, _indice=0):
        r = self.resultado
        obj = r.codigo_objeto if r is not None else None
        asm = (r.ensamblador or "") if r is not None else ""
        modo = self.selector_vista.currentData() or "asm"
        clave = self.selector_instruccion.currentData()
        grupo = tuple(map(int, clave.split(":"))) if clave else None
        def incluir(n):
            return grupo is None or self.origenes.get(n) == grupo
        fuente = self.lineas_fuente[grupo[1]-1] if grupo and 0 < grupo[1] <= len(self.lineas_fuente) else ""
        self.campo_fuente.setText(fuente)
        self.campo_fuente.setToolTip(fuente)
        self.campo_fuente.setCursorPosition(0)
        contenido = ""
        if modo == "asm":
            contenido = asm if grupo is None else "\n".join(
                l for n, l in enumerate(asm.splitlines(), 1) if incluir(n))
        elif obj is not None and modo == "listado":
            if grupo is None:
                contenido = obj.listado
            else:
                contenido = "\n".join(l for l in obj.listado.splitlines()
                    if l.split() and l.split()[0].isdigit() and incluir(int(l.split()[0])))
        elif obj is not None:
            filas = None if grupo is None else [f for f in self.filas or [] if incluir(f[0])]
            contenido = texto_maquina(obj.codigo_maquina, modo, filas)
        if modo in ("asm", "listado"):
            contenido = formatear_asm(contenido, listado=modo == "listado")
        self.texto.setPlainText(contenido)
        self.boton_copiar.setEnabled(bool(contenido))
        self.boton_guardar.setEnabled(obj is not None and bool(obj.objeto))
        self.selector_vista.setEnabled(bool(asm or obj))
        self.resumen.setText(self._t("resumen", objeto=obj.tamano_objeto, maquina=obj.tamano_codigo)
                            if obj is not None else "x86-64 · NASM · COFF AMD64" if asm else "")
        estado = ""
        if r is None:
            estado = self._t("vacio")
        elif r.fallo_etapa_posterior is not None:
            estado = self._t("fallo", detalle=r.fallo_etapa_posterior.detalle)
        elif r.ensamblado_pendiente:
            estado = self._t("ensamblando")
        elif obj is None:
            estado = self._t("no_disponible")
        elif grupo is not None:
            estado = self._t("filtro")
        self.etiqueta_estado.setText(estado)
        self.etiqueta_estado.setVisible(bool(estado))

    def copiar(self):
        if self.boton_copiar.isEnabled():
            QApplication.clipboard().setText(self.texto.toPlainText())

    def guardar(self):
        resultado = self.resultado
        obj = resultado.codigo_objeto if resultado is not None else None
        if obj is None or not obj.objeto:
            return
        dialogo = QFileDialog(self, self._t("guardar"), "tecnet_vlsm.obj", self._t("archivo"))
        dialogo.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialogo.setFileMode(QFileDialog.FileMode.AnyFile)
        dialogo.setDefaultSuffix("obj")
        try:
            if not dialogo.exec() or self.resultado is not resultado:
                return
            rutas = dialogo.selectedFiles()
            if not rutas:
                return
            self.guardar_objeto(rutas[0])
        except OSError as error:
            QMessageBox.warning(self, self._t("guardar"), self._t("error_guardar", detalle=str(error)))
        finally:
            dialogo.deleteLater()

    def guardar_objeto(self, ruta):
        """Guarda todos los bytes COFF, nunca el texto ni una vista filtrada."""
        obj = self.resultado.codigo_objeto if self.resultado is not None else None
        if obj is None or not obj.objeto:
            raise OSError(self._t("no_disponible"))
        archivo = QSaveFile(str(ruta))
        if not archivo.open(QIODevice.OpenModeFlag.WriteOnly):
            raise OSError(archivo.errorString())
        if archivo.write(obj.objeto) != len(obj.objeto):
            archivo.cancelWriting()
            raise OSError(archivo.errorString())
        if not archivo.commit():
            raise OSError(archivo.errorString())

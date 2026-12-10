"""Panel de ejecución explícita del objeto vigente, sin bloquear Qt."""
from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFontDatabase, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QHeaderView,
    QLabel, QPlainTextEdit, QPushButton, QTabWidget, QStyle, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget, QAbstractItemView, QMenu, QToolButton)

from Motor.configuracion.catalogo_temas import obtener_tema
from Motor.configuracion.preferencias_tema import PreferenciasTema

from Motor.compilacion.trabajo_ejecucion import TrabajoEjecucionNativa
from Motor.compilacion.ejecucion_externa import generar_script_powershell
from Motor.compilacion.integracion_ejecucion_nativa import exportar_ejecucion_txt
from Motor.internacionalizacion.gestor_traducciones import GestorTraducciones


class VisorEjecucionNativa(QWidget):
    """Conserva resultados únicamente mientras pertenece a la compilación activa."""
    def __init__(self, padre=None, *, fabrica_trabajo=TrabajoEjecucionNativa):
        super().__init__(padre)
        self.gestor = GestorTraducciones('es')
        self.fabrica_trabajo = fabrica_trabajo
        self.compilacion = None
        self.salida = None
        self.trabajo = None
        self._generacion = 0
        self._generacion_trabajo = None
        self._cancelando = False
        self._estado = 'vacio'
        self._detalle = ''
        self.temporizador = QTimer(self)
        self.temporizador.setInterval(40)
        self.temporizador.timeout.connect(self.recoger)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)
        superior = QHBoxLayout()
        self.titulo = QLabel()
        self.titulo.setWordWrap(True)
        superior.addWidget(self.titulo, 1)
        self.boton_ejecutar = self._boton(QStyle.StandardPixmap.SP_MediaPlay)
        self.boton_cancelar = self._boton(QStyle.StandardPixmap.SP_MediaStop)
        superior.addWidget(self.boton_ejecutar)
        superior.addWidget(self.boton_cancelar)
        layout.addLayout(superior)
        # Fila propia: el corner widget de QTabWidget puede quedar recortado
        # cuando el estilo de pestañas tiene menor altura que los botones.
        self.barra_acciones = QWidget()
        acciones = QHBoxLayout(self.barra_acciones)
        acciones.setContentsMargins(0, 2, 2, 2)
        self.barra_acciones.setMinimumHeight(36)
        acciones.setSpacing(5)
        self.boton_copiar = self._boton(QStyle.StandardPixmap.SP_FileIcon)
        self.boton_guardar = self._boton(QStyle.StandardPixmap.SP_DialogSaveButton)
        acciones.addWidget(self.boton_copiar)
        acciones.addWidget(self.boton_guardar)
        self.boton_externo = QToolButton()
        self.boton_externo.setFixedSize(32, 32)
        self.boton_externo.setObjectName('BotonScriptNativo')
        self.boton_externo.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.boton_externo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.boton_externo.setIconSize(QSize(18, 18))
        self.boton_externo.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu_externo = QMenu(self.boton_externo)
        self.accion_asm = self.menu_externo.addAction('')
        self.accion_obj = self.menu_externo.addAction('')
        self.menu_externo.addSeparator()
        self.accion_codigo = self.menu_externo.addAction('')
        self.accion_codigo.setEnabled(False)
        self.boton_externo.setMenu(self.menu_externo)
        acciones.addWidget(self.boton_externo)
        self.resumen = QLabel()
        self.resumen.setWordWrap(True)
        fila_resumen = QHBoxLayout()
        fila_resumen.addWidget(self.resumen, 1)
        fila_resumen.addWidget(self.barra_acciones, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(fila_resumen)
        self.vistas = QTabWidget()
        self.vistas.setDocumentMode(False)
        self.tabla = QTableWidget(0, 9)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSortingEnabled(False)
        self.tabla.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tabla.verticalHeader().setVisible(False)
        self.texto = QPlainTextEdit()
        self.texto.setReadOnly(True)
        self.texto.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.texto.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.vistas.addTab(self.tabla, "")
        self.vistas.addTab(self.texto, "")
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self._anchos_base = []
        self._medir_pendiente = True
        self._temporizador_columnas = QTimer(self)
        self._temporizador_columnas.setSingleShot(True)
        self._temporizador_columnas.timeout.connect(self._ajustar_columnas)
        self._viewport_tabla = self.tabla.viewport()
        self._viewport_tabla.installEventFilter(self)
        self.tabla.installEventFilter(self)
        self.vistas.currentChanged.connect(lambda _: self._programar_columnas())
        self.vistas.setMinimumSize(0, 70)
        layout.addWidget(self.vistas, 1)
        self.estado = QLabel()
        self.estado.setTextFormat(Qt.TextFormat.PlainText)
        self.estado.setWordWrap(True)
        layout.addWidget(self.estado)
        self.detalles = QPlainTextEdit()
        self.detalles.setReadOnly(True)
        self.detalles.setMaximumHeight(100)
        self.detalles.hide()
        self.boton_detalles = QPushButton()
        self.boton_detalles.setCheckable(True)
        self.boton_detalles.hide()
        self.boton_detalles.toggled.connect(self.detalles.setVisible)
        layout.addWidget(self.boton_detalles)
        layout.addWidget(self.detalles)
        self.boton_ejecutar.clicked.connect(self.ejecutar)
        self.boton_cancelar.clicked.connect(self.cancelar)
        self.boton_copiar.clicked.connect(self.copiar)
        self.boton_guardar.clicked.connect(self.guardar)
        self.accion_asm.triggered.connect(lambda: self.copiar_externo(False))
        self.accion_obj.triggered.connect(lambda: self.copiar_externo(True))
        self.establecer_idioma('es')
        self.aplicar_tema(obtener_tema(PreferenciasTema().tema()))

    def _boton(self, icono):
        boton = QPushButton()
        boton.setObjectName('BotonFlotantePanel')
        boton.setFixedSize(32, 32)
        boton.setIcon(self.style().standardIcon(icono))
        boton.setCursor(Qt.CursorShape.PointingHandCursor)
        boton.setIconSize(QSize(18, 18))
        return boton

    @staticmethod
    def _icono_accion(tipo, color, deshabilitado):
        # Dibujar iconos explícitos: los símbolos nativos de Qt pueden resultar
        # negros sobre fondos oscuros. Incluir variantes para pantallas HiDPI.
        icono = QIcon()
        for modo, tono in ((QIcon.Mode.Normal, color),
                           (QIcon.Mode.Disabled, deshabilitado)):
            for escala in (1, 2):
                pixmap = QPixmap(20 * escala, 20 * escala)
                pixmap.setDevicePixelRatio(escala)
                pixmap.fill(Qt.GlobalColor.transparent)
                pintor = QPainter(pixmap)
                pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
                pintor.setPen(Qt.PenStyle.NoPen)
                pintor.setBrush(QColor(tono))
                if tipo == 'play':
                    pintor.drawPolygon(QPolygonF([QPointF(5, 3), QPointF(16, 10), QPointF(5, 17)]))
                elif tipo == 'stop':
                    pintor.drawRoundedRect(QRectF(4, 4, 12, 12), 2, 2)
                else:
                    pluma = QPen(QColor(tono), 2)
                    pluma.setCapStyle(Qt.PenCapStyle.RoundCap)
                    pintor.setPen(pluma)
                    pintor.drawLine(QPointF(3, 5), QPointF(8, 10))
                    pintor.drawLine(QPointF(8, 10), QPointF(3, 15))
                    pintor.drawLine(QPointF(10, 15), QPointF(17, 15))
                pintor.end()
                icono.addPixmap(pixmap, modo)
        return icono

    def aplicar_tema(self, p):
        for boton, tipo, color in (
            (self.boton_ejecutar, 'play', p['acento']),
            (self.boton_cancelar, 'stop', p['error']),
            (self.boton_externo, 'terminal', p['texto']),
        ):
            boton.setIcon(self._icono_accion(tipo, color, p['texto_deshabilitado']))
        # Se conserva la paleta y los estados de los botones oficiales.
        self.boton_externo.setStyleSheet(f"""
            QToolButton#BotonScriptNativo {{ background-color: {p['panel']};
                color: {p['texto']}; border: 1px solid {p['borde']}; border-radius: 7px; }}
            QToolButton#BotonScriptNativo:hover {{ background-color: {p['superficie']};
                border-color: {p['acento']}; }}
            QToolButton#BotonScriptNativo:pressed {{ background-color: {p['superficie_hover']}; }}
            QToolButton#BotonScriptNativo:disabled {{ color: {p['texto_deshabilitado']}; }}
            QToolButton#BotonScriptNativo::menu-indicator {{ image: none; width: 0px; }}
        """)
        self._programar_columnas(medir=True)

    def eventFilter(self, objeto, evento):
        if objeto is self._viewport_tabla and evento.type() == QEvent.Type.Resize:
            self._programar_columnas()
        elif objeto is self.tabla and evento.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._programar_columnas(medir=True)
        return super().eventFilter(objeto, evento)

    def _programar_columnas(self, medir=False):
        if medir:
            self._medir_pendiente = True
        self._temporizador_columnas.start(0)

    def _ajustar_columnas(self):
        # Medir una vez por contenido/idioma/fuente, no por píxel de arrastre.
        # Con espacio extra, distribuirlo; si falta, preservar los mínimos y scroll.
        if self._medir_pendiente:
            self.tabla.resizeColumnsToContents()
            self._anchos_base = [self.tabla.columnWidth(i) for i in range(9)]
            self._medir_pendiente = False
        if not self._anchos_base:
            return
        anchos = self._anchos_base.copy()
        extra = max(0, self.tabla.viewport().width() - sum(anchos))
        flexibles = [i for i in range(9) if i != 4]
        total = sum(anchos[i] for i in flexibles)
        if total:
            restante = extra
            for i in flexibles[:-1]:
                incremento = extra * anchos[i] // total
                anchos[i] += incremento
                restante -= incremento
            anchos[flexibles[-1]] += restante
        for i, ancho in enumerate(anchos):
            if self.tabla.columnWidth(i) != ancho:
                self.tabla.setColumnWidth(i, ancho)

    def _t(self, clave, **variables):
        return self.gestor.traducir('resultados.nativo.' + clave, **variables)

    def encabezados(self):
        claves = ('red', 'hosts_solicitados', 'hosts_disponibles', 'direccion_red',
                  None, 'mascara', 'primera_ip', 'ultima_ip', None)
        return [self.gestor.traducir('principal.vlsm.' + c) if c else
                ('CIDR' if i == 4 else 'Broadcast') for i, c in enumerate(claves)]

    def establecer_idioma(self, idioma):
        self.gestor.establecer_idioma(idioma)
        self.titulo.setText(self._t('titulo'))
        for boton, clave in ((self.boton_ejecutar,'ejecutar'),(self.boton_cancelar,'cancelar'),
                             (self.boton_copiar,'copiar'),(self.boton_guardar,'guardar'),
                             (self.boton_externo,'externo')):
            boton.setToolTip(self._t(clave))
            boton.setAccessibleName(self._t(clave))
        self.accion_asm.setText(self._t('asm'))
        self.accion_obj.setText(self._t('obj'))
        self.accion_codigo.setText(self._t('codigo_visible'))
        self.boton_detalles.setText(self._t('detalles'))
        self.vistas.setTabText(0, self._t('tabla'))
        self.vistas.setTabText(1, self._t('texto'))
        self.tabla.setHorizontalHeaderLabels(self.encabezados())
        self._programar_columnas(medir=True)
        self._refrescar()
        if self.salida is not None:
            self.texto.setPlainText(self.texto_salida())
            for i, fila in enumerate(self.salida.filas):
                for j in range(9):
                    self.tabla.item(i, j).setToolTip(self._t('origen', linea=fila.linea_origen))
            self._programar_columnas(medir=True)

    def disponible(self):
        r = self.compilacion
        return (r is not None and r.codigo_objeto is not None
                and not r.ensamblado_pendiente and r.fallo_etapa_posterior is None
                and not r.diagnosticos_generales)

    def establecer_compilacion(self, compilacion):
        self.invalidar()
        self.compilacion = compilacion
        self._estado = 'listo' if self.disponible() else 'vacio'
        self._refrescar()

    def actualizar_ensamblado(self, compilacion):
        if self.compilacion is compilacion:
            self._estado = 'listo' if self.disponible() else 'vacio'
            self._refrescar()

    def _vaciar_salida(self):
        self.salida = None
        self.tabla.setRowCount(0)
        self._programar_columnas(medir=True)
        self.texto.clear()
        self._detalle = ''
        self.boton_detalles.setChecked(False)

    def invalidar(self):
        self._generacion += 1
        self.compilacion = None
        self._vaciar_salida()
        if self.trabajo is not None:
            self.trabajo.cancelar()
            self._cancelando = True
        self._estado = 'vacio'
        self._refrescar()

    def ejecutar(self):
        if not self.disponible() or self.trabajo is not None:
            return
        self._vaciar_salida()
        try:
            trabajo = self.fabrica_trabajo(self.compilacion)
        except Exception as error:
            self._error(str(error))
            return
        self.trabajo = trabajo
        self._generacion_trabajo = self._generacion
        self._cancelando = False
        self.destroyed.connect(trabajo.cancelar)
        self._estado = 'ejecutando'
        self.temporizador.start()
        self._refrescar()

    def cancelar(self):
        if self.trabajo is not None:
            self.trabajo.cancelar()
            self._cancelando = True
            self._estado = 'cancelando'
            self._refrescar()

    def recoger(self):
        if self.trabajo is None:
            return
        respuesta = self.trabajo.consultar()
        if respuesta is None:
            return
        self.temporizador.stop()
        self.destroyed.disconnect(self.trabajo.cancelar)
        self.trabajo = None
        vigente = self._generacion_trabajo == self._generacion
        cancelado = self._cancelando or respuesta.cancelado
        self._cancelando = False
        if not vigente:
            self._refrescar()
            return
        if cancelado:
            self._estado = 'cancelado'
        elif respuesta.error is not None:
            self._error(respuesta.error)
            return
        elif respuesta.salida is not None:
            self.salida = respuesta.salida
            self._estado = 'correcto'
            self.tabla.setRowCount(len(self.salida.filas))
            for i, fila in enumerate(self.salida.filas):
                for j, dato in enumerate(fila.columnas()):
                    item = QTableWidgetItem(dato)
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    item.setToolTip(self._t('origen', linea=fila.linea_origen))
                    self.tabla.setItem(i, j, item)
            self._programar_columnas(medir=True)
            self.texto.setPlainText(self.texto_salida())
        else:
            self._error('RESPUESTA_INVALIDA')
            return
        self._refrescar()

    def texto_salida(self):
        if self.salida is None:
            return ''
        lineas = [self._t('titulo'), self._metricas(), self._alcance(), '',
                  ' | '.join(self.encabezados())]
        lineas.extend(' | '.join(f.columnas()) for f in self.salida.filas)
        return '\n'.join(lineas) + '\n'

    def _metricas(self):
        r = self.salida.resultado
        return self._t('metricas', cantidad=r.cantidad_subredes, retorno=r.retorno,
                       bytes=r.bytes_resultados)

    def _alcance(self):
        return self._t('parcial' if self.salida.parcial else 'correcto')

    def _error(self, detalle):
        self._estado = 'error'
        self._detalle = detalle[:2000]
        self._refrescar()

    def _refrescar(self):
        ocupado = self.trabajo is not None
        self.boton_ejecutar.setEnabled(self.disponible() and not ocupado)
        self.boton_cancelar.setEnabled(ocupado and not self._cancelando)
        self.boton_externo.setEnabled(self.disponible() and not ocupado)
        self.boton_copiar.setEnabled(self.salida is not None)
        self.boton_guardar.setEnabled(self.salida is not None)
        self.resumen.setText(self._metricas() if self.salida else '')
        self.estado.setText(self._alcance() if self.salida and self._estado != 'error'
                            else self._t(self._estado))
        self.detalles.setPlainText(self._detalle)
        self.boton_detalles.setVisible(bool(self._detalle))
        self.detalles.setVisible(bool(self._detalle) and self.boton_detalles.isChecked())

    def copiar(self):
        if self.salida is not None:
            QApplication.clipboard().setText(self.texto_salida())

    def guardar(self):
        if self.salida is None:
            return
        salida = self.salida
        ruta, _ = QFileDialog.getSaveFileName(self, self._t('guardar'),
                                              'TecNetFinder_Ejecucion.txt', 'TXT (*.txt)')
        if ruta and self.salida is salida:
            try:
                # El TXT de evidencia conserva el formato estable del motor.
                exportar_ejecucion_txt(salida, ruta)
            except OSError as error:
                self._error(str(error))

    def notificar_codigo_copiado(self):
        self.estado.setText(self._t('codigo_copiado') +
                            (' · ' + self._alcance() if self.salida else ''))

    def copiar_externo(self, usar_objeto=False):
        if not self.disponible() or self.trabajo is not None:
            return
        try:
            texto = generar_script_powershell(self.compilacion, usar_objeto=usar_objeto)
            QApplication.clipboard().setText(texto)
            self._detalle = ''
            self._estado = 'correcto' if self.salida else 'listo'
            self._refrescar()
            self.estado.setText(self._t('externo_copiado') +
                                (' · ' + self._alcance() if self.salida else ''))
        except Exception as error:
            self._error(str(error))

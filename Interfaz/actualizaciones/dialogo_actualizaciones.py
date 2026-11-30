# Apariencia compartida por los tres diálogos de actualizaciones.
from PySide6.QtCore import QTimer, Slot
from PySide6.QtWidgets import QDialog


class DialogoActualizaciones(QDialog):
    def _estilo_actualizacion(self, reglas):
        # No concatenar estilos repetidamente en cada apertura.
        if not hasattr(self, '_estilo_marco'):
            self._estilo_marco = self.styleSheet()
        self.setStyleSheet(self._estilo_marco + reglas)

    def showEvent(self, evento):
        super().showEvent(evento)
        QTimer.singleShot(0, self, self._finalizar_apertura)

    @Slot()
    def _finalizar_apertura(self):
        if not self.isVisible():
            return
        self._aplicar_estilos()
        self.layout().activate()
        if not getattr(self, '_centrado_inicial', False):
            self._centrado_inicial = True
            padre = self.parentWidget()
            pantalla = padre.screen() if padre is not None else self.screen()
            if pantalla is not None:
                area = pantalla.availableGeometry()
                self.move(area.center() - self.rect().center())
        self.update()


def estilos_botones_actualizaciones(c, principal):
    # Misma geometría, peso y estados que los botones generales de estilos.py / estilos_temas.py.
    prefijo = 'QWidget#CuerpoDialogoTecNet QPushButton'
    return f'''
        {prefijo} {{ background-color: {c['superficie']}; color: {c['texto']}; border: 1px solid {c['borde_fuerte']}; border-radius: 7px; padding: 8px 14px; font-weight: bold; }}
        {prefijo}:hover {{ background-color: {c['superficie_hover']}; border-color: {c['acento']}; }}
        {prefijo}:pressed {{ background-color: {c['superficie_presionada']}; }}
        {prefijo}#{principal} {{ background-color: {c['acento']}; color: {c['texto_inverso']}; border-color: {c['acento']}; }}
        {prefijo}#{principal}:hover {{ background-color: {c['acento_hover']}; border-color: {c['acento_hover']}; }}
        {prefijo}:disabled, {prefijo}#{principal}:disabled {{ background-color: {c['fondo_deshabilitado']}; color: {c['texto_deshabilitado']}; border-color: {c['borde_deshabilitado']}; }}
    '''

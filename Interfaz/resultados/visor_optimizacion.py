"""Visor de optimización: reutiliza la tabla, selector y copia de triplos."""
from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from Interfaz.resultados.visor_triplos import VisorTriplos
from Motor.internacionalizacion.gestor_traducciones import GestorTraducciones


class VisorOptimizacion(VisorTriplos):
    def __init__(self, padre=None):
        super().__init__(padre)
        self.gestor = GestorTraducciones("es")
        self.resultado = None
        self.resumen = QLabel()
        self.resumen.setTextFormat(Qt.TextFormat.PlainText)
        self.resumen.setWordWrap(True)
        self.layout().insertWidget(1, self.resumen)
        self.etiqueta_estado.setTextFormat(Qt.TextFormat.PlainText)
        self.establecer_idioma("es")

    def _t(self, clave, **variables):
        return self.gestor.traducir("resultados.optimizacion." + clave, **variables)

    def _comprobaciones(self):
        r = self.resultado
        if r is None or r.optimizacion is None or r.ejecucion_optimizada is None:
            return {}
        comprobaciones = dict(r.ejecucion_optimizada.comprobaciones)
        for cambio in r.optimizacion.cambios:
            indices = ", ".join(f"({n})" for n in cambio.indices_originales)
            texto = self._t("cambio", codigo=cambio.codigo, indices=indices,
                            nuevo=cambio.indice_optimizado, hosts=cambio.hosts,
                            bloque=cambio.tamano_bloque)
            comprobaciones[cambio.indice_optimizado] = (
                comprobaciones.get(cambio.indice_optimizado, "") + "\n" + texto
            ).strip()
        return comprobaciones

    def _actualizar_resumen(self):
        r = self.resultado
        opt = r.optimizacion if r is not None else None
        if opt is None or not opt.cantidad_original:
            self.resumen.clear()
            self.resumen.hide()
        else:
            reduccion = 100 * opt.instrucciones_eliminadas / opt.cantidad_original
            self.resumen.setText(self._t("resumen", original=opt.cantidad_original,
                optimizado=opt.cantidad_optimizada, eliminados=opt.instrucciones_eliminadas,
                reduccion=f"{reduccion:.2f}", cambios=len(opt.cambios)))
            self.resumen.show()
        if r is not None and r.fallo_etapa_posterior is not None and r.fallo_etapa_posterior.etapa == "optimizacion":
            self.etiqueta_estado.setText(self._t("fallo", detalle=r.fallo_etapa_posterior.detalle))
            self.etiqueta_estado.show()

    def mostrar_resultado(self, resultado, texto_fuente=""):
        self.resultado = resultado
        opt = resultado.optimizacion
        ejecucion = resultado.ejecucion_optimizada
        # Usar una copia de la estructura; jamás sustituir los triplos originales.
        if ejecucion is not None:
            ejecucion = replace(ejecucion, comprobaciones=self._comprobaciones())
        vista = replace(resultado, codigo_intermedio=opt.codigo if opt is not None else None,
                        ejecucion_intermedia=ejecucion)
        super().mostrar_resultado(vista, texto_fuente)
        self._actualizar_resumen()

    def establecer_idioma(self, idioma):
        self.gestor.establecer_idioma(idioma)
        t = lambda clave: self.gestor.traducir("resultados.triplos." + clave)
        self.comprobaciones = self._comprobaciones()
        super().establecer_textos(
            encabezado=t("comprobacion"), copiar=t("copiar"), vacio=self._t("vacio"),
            sin_bloques=t("sin_bloques"), no_disponible=self._t("no_disponible"),
            contador=t("contador"), origen=t("origen"), host=t("host"),
            todas=t("todas"), linea=t("linea"), fuente=t("fuente"),
            contador_filtrado=t("contador_filtrado"), grupo=t("grupo"),
            ayudas={op: t("ayuda." + op.lower()) for op in (
                "INICIAR_RED", "SOLICITUD", "ASIGNAR_VLSM", "SIGUIENTE_CURSOR")},
        )
        self._actualizar_resumen()

    def limpiar(self):
        self.resultado = None
        super().limpiar()
        self._actualizar_resumen()

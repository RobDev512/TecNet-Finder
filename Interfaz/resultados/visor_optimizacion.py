"""Visor de optimización: reutiliza la tabla, selector y copia de triplos."""  # Documenta que el visor reutiliza los componentes visuales del código intermedio.
from dataclasses import replace  # Importa replace para crear copias de dataclasses sin mutar los resultados originales.

from PySide6.QtCore import Qt  # Importa los enumeradores de Qt para configurar el formato de texto.
from PySide6.QtWidgets import QLabel  # Importa la etiqueta que presentará las estadísticas de optimización.

from Interfaz.resultados.visor_triplos import VisorTriplos  # Importa el visor base de triplos, que aporta selector, tabla y copiado.
from Motor.internacionalizacion.gestor_traducciones import GestorTraducciones  # Importa el gestor que resuelve las cadenas de interfaz para cada idioma.


class VisorOptimizacion(VisorTriplos):  # Extiende el visor de triplos con estadísticas y trazabilidad de optimización.
    def __init__(self, padre=None):  # Construye el visor con su propietario gráfico opcional.
        super().__init__(padre)  # Inicializa la tabla, selector y controles heredados de código intermedio.
        self.gestor = GestorTraducciones("es")  # Crea el traductor inicial en español para las cadenas específicas del visor.
        self.resultado = None  # Inicia sin resultados de compilación para evitar mostrar datos obsoletos.
        self.resumen = QLabel()  # Crea la etiqueta que mostrará el resumen de instrucciones y transformaciones.
        self.resumen.setTextFormat(Qt.TextFormat.PlainText)  # Fuerza texto plano para que los mensajes no se interpreten como HTML.
        self.resumen.setWordWrap(True)  # Permite que el resumen ocupe más de una línea si falta espacio horizontal.
        self.layout().insertWidget(1, self.resumen)  # Inserta el resumen entre los controles superiores y la tabla de resultados.
        self.etiqueta_estado.setTextFormat(Qt.TextFormat.PlainText)  # Fuerza también texto plano en el indicador de estado heredado.
        self.establecer_idioma("es")  # Inicializa los textos y ayudas del visor en español.

    def _t(self, clave, **variables):  # Proporciona un acceso abreviado a las traducciones específicas de optimización.
        return self.gestor.traducir("resultados.optimizacion." + clave, **variables)  # Resuelve la clave de optimización y aplica las variables de sustitución recibidas.

    def _comprobaciones(self):  # Prepara las comprobaciones de los triplos enriquecidas con las transformaciones.
        r = self.resultado  # Recupera el resultado de compilación mostrado actualmente.
        if r is None or r.optimizacion is None or r.ejecucion_optimizada is None:  # Comprueba que existan resultados tanto de optimización como de ejecución.
            return {}  # Devuelve un diccionario vacío si aún no hay una optimización comprobable.
        comprobaciones = dict(r.ejecucion_optimizada.comprobaciones)  # Copia las comprobaciones originales para añadirles texto sin mutar el resultado del motor.
        for cambio in r.optimizacion.cambios:  # Recorre las transformaciones registradas por el optimizador.
            indices = ", ".join(f"({n})" for n in cambio.indices_originales)  # Formatea los índices de las instrucciones originales como referencias entre paréntesis.
            texto = self._t("cambio", codigo=cambio.codigo, indices=indices,  # Construye el mensaje localizado con el código de regla y los índices originales.
                            nuevo=cambio.indice_optimizado, hosts=cambio.hosts,  # Incluye el nuevo índice y los hosts asociados con la transformación.
                            bloque=cambio.tamano_bloque)  # Incluye también el tamaño de bloque constante obtenido.
            comprobaciones[cambio.indice_optimizado] = (  # Asocia la descripción a la comprobación del triplo optimizado correspondiente.
                comprobaciones.get(cambio.indice_optimizado, "") + "\n" + texto  # Conserva el texto previo y añade la explicación en una línea separada.
            ).strip()  # Elimina espacios externos o un salto inicial si no existía comprobación previa.
        return comprobaciones  # Devuelve el nuevo diccionario preparado exclusivamente para mostrarlo.

    def _actualizar_resumen(self):  # Actualiza las estadísticas y los mensajes de error propios de la optimización.
        r = self.resultado  # Recupera el resultado de compilación actual del visor.
        opt = r.optimizacion if r is not None else None  # Obtiene la optimización si hay una compilación disponible.
        if opt is None or not opt.cantidad_original:  # Comprueba si no existe una representación original sobre la cual calcular estadísticas.
            self.resumen.clear()  # Borra el resumen anterior para evitar mostrar datos de otra compilación.
            self.resumen.hide()  # Oculta la etiqueta cuando no hay estadísticas que mostrar.
        else:  # Selecciona el caso en que existe código original y una optimización.
            reduccion = 100 * opt.instrucciones_eliminadas / opt.cantidad_original  # Calcula el porcentaje de instrucciones eliminadas respecto al total original.
            self.resumen.setText(self._t("resumen", original=opt.cantidad_original,  # Construye el resumen localizado e incorpora el conteo original.
                optimizado=opt.cantidad_optimizada, eliminados=opt.instrucciones_eliminadas,  # Incluye los conteos optimizado y eliminado.
                reduccion=f"{reduccion:.2f}", cambios=len(opt.cambios)))  # Formatea el porcentaje con dos decimales y agrega el total de transformaciones.
            self.resumen.show()  # Muestra la etiqueta con las estadísticas calculadas.
        if r is not None and r.fallo_etapa_posterior is not None and r.fallo_etapa_posterior.etapa == "optimizacion":  # Detecta si la compilación terminó con un fallo específicamente de optimización.
            self.etiqueta_estado.setText(self._t("fallo", detalle=r.fallo_etapa_posterior.detalle))  # Muestra un mensaje localizado con el detalle técnico de ese fallo.
            self.etiqueta_estado.show()  # Hace visible el indicador de estado para explicar la ausencia de resultados.

    def mostrar_resultado(self, resultado, texto_fuente=""):  # Recibe la compilación y el texto fuente que se mostrarán en la tabla.
        self.resultado = resultado  # Conserva la referencia al resultado completo para estadísticas y traducciones.
        opt = resultado.optimizacion  # Recupera la representación optimizada del motor.
        ejecucion = resultado.ejecucion_optimizada  # Recupera los valores y comprobaciones de su ejecución.
        # Usar una copia de la estructura; jamás sustituir los triplos originales.
        if ejecucion is not None:  # Comprueba si existe una ejecución optimizada antes de crear una copia.
            ejecucion = replace(ejecucion, comprobaciones=self._comprobaciones())  # Crea una nueva estructura de ejecución con las explicaciones enriquecidas del visor.
        vista = replace(resultado, codigo_intermedio=opt.codigo if opt is not None else None,  # Construye una copia del resultado que presenta los triplos optimizados como código de la vista.
                        ejecucion_intermedia=ejecucion)  # Asocia a esa copia la ejecución preparada sin sustituir la representación original del motor.
        super().mostrar_resultado(vista, texto_fuente)  # Delega al visor base la creación de la tabla y su selector de procedencia.
        self._actualizar_resumen()  # Actualiza las estadísticas correspondientes al nuevo resultado.

    def establecer_idioma(self, idioma):  # Cambia el idioma sin volver a ejecutar las etapas del compilador.
        self.gestor.establecer_idioma(idioma)  # Configura el gestor de traducciones con el nuevo idioma.
        t = lambda clave: self.gestor.traducir("resultados.triplos." + clave)  # Define un acceso corto a las traducciones compartidas con el visor de triplos.
        self.comprobaciones = self._comprobaciones()  # Reconstruye las comprobaciones para traducir las explicaciones OPT001.
        super().establecer_textos(  # Actualiza los textos y ayudas del visor base con las claves correspondientes.
            encabezado=t("comprobacion"), copiar=t("copiar"), vacio=self._t("vacio"),  # Traduce la columna de comprobación, el botón copiar y el estado vacío de optimización.
            sin_bloques=t("sin_bloques"), no_disponible=self._t("no_disponible"),  # Traduce los estados sin bloques y de optimización no disponible.
            contador=t("contador"), origen=t("origen"), host=t("host"),  # Traduce el contador y las referencias al origen y a los hosts.
            todas=t("todas"), linea=t("linea"), fuente=t("fuente"),  # Traduce la opción de todas las instrucciones, la línea y el campo fuente.
            contador_filtrado=t("contador_filtrado"), grupo=t("grupo"),  # Traduce el contador filtrado y la identificación de los grupos de red.
            ayudas={op: t("ayuda." + op.lower()) for op in (  # Construye el diccionario de ayuda para las operaciones que conserva la optimización.
                "INICIAR_RED", "SOLICITUD", "ASIGNAR_VLSM", "SIGUIENTE_CURSOR")},  # Enumera las cuatro operaciones presentes en la representación optimizada VLSM.
        )  # Termina la actualización de los textos del visor heredado.
        self._actualizar_resumen()  # Actualiza las estadísticas y el posible fallo en el idioma seleccionado.

    def limpiar(self):  # Elimina todos los resultados visuales al invalidarse la compilación.
        self.resultado = None  # Descarta la referencia al resultado anterior.
        super().limpiar()  # Limpia tabla, selector y controles mediante el método heredado.
        self._actualizar_resumen()  # Borra u oculta el resumen de optimización al no existir un resultado activo.

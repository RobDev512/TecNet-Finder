# ============================================================
# Archivo: flujo_compilacion.py
# Proyecto: TecNet Finder
# Materia: Lenguajes y Autómatas II
#
# Descripción:
# Este archivo coordina las diferentes partes de TecNet Finder
# sin implementar directamente ninguna fase del compilador.
#
# Actualmente ejecuta análisis léxico, análisis sintáctico,
# análisis semántico, advertencias no bloqueantes y cálculo VLSM.
#
# También controla fallos técnicos producidos durante VLSM,
# conserva los bloques válidos y reúne todo en un único
# ResultadoCompilacion utilizado posteriormente por la interfaz.
#
# También optimiza, traduce a ensamblador x86-64 y genera
# código objeto COFF, sin ejecutar instrucciones nativas.
# ============================================================

from Compilador.analizador_lexico import AnalizadorLexico  # Proporciona la primera fase encargada de convertir el código fuente en tokens.
from Compilador.analizador_semantico import AnalizadorSemantico  # Proporciona la fase que valida el significado de los bloques sintácticamente correctos.
from Compilador.analizador_sintactico import AnalizadorSintactico  # Proporciona la fase que comprueba el orden gramatical de los tokens reconocidos.
from Compilador.generador_codigo_objeto import GeneradorCodigoObjeto  # Importa el traductor de triplos optimizados a ensamblador x86-64.
from Compilador.generador_programa_sasm import generar_programa_sasm
from Compilador.optimizador_local import OptimizadorLocal  # Importa la fase que simplifica localmente la representación intermedia.
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto, ErrorEnsamblado  # Importa el servicio NASM y la excepción controlada de ensamblado.
from Compilador.generador_triplos import GeneradorTriplos  # Traduce cada bloque válido a operaciones intermedias numeradas.
from Motor.compilacion.advertencias import generar_advertencias  # Genera recomendaciones no bloqueantes independientes de las fases formales.
from Motor.compilacion.diagnosticos import crear_diagnostico  # Permite construir diagnósticos generales cuando ocurre un fallo técnico controlado.
from Motor.compilacion.interprete_triplos import InterpreteTriplos  # Ejecuta triplos y registra sus comprobaciones para el visor.
from Motor.compilacion.modelos import BloqueRed, FalloEtapaPosterior, ResultadoCompilacion, Token  # Proporciona los modelos utilizados para reunir resultados y localizar elementos originales.
from Redes.calculadora_vlsm import ErrorCalculoVLSM, calcular_vlsm  # Proporciona el cálculo VLSM y su excepción técnica controlada.


class FlujoCompilacion:  # Coordina en orden todas las etapas actualmente conectadas dentro de TecNet Finder.
    def __init__(self, ensamblador_objeto: EnsambladorObjeto | None = None):  # Admite un ensamblador inyectado para seleccionar una ruta o facilitar las pruebas.
        # Permite proporcionar una ruta de NASM o un servicio de prueba.
        self.ensamblador_objeto = (  # Almacena el servicio que se empleará cuando la traducción termine.
            ensamblador_objeto if ensamblador_objeto is not None else EnsambladorObjeto()  # Utiliza el servicio recibido o crea el ensamblador por defecto.
        )  # Finaliza la selección del servicio de ensamblado.

    def analizar(self, codigo_fuente: str, *, ensamblar: bool = True) -> ResultadoCompilacion:  # Ejecuta una compilación completa sobre el código recibido desde el editor.
        analizador_lexico = AnalizadorLexico()  # Crea un lexer independiente para la compilación actual.
        resultado_lexico = analizador_lexico.analizar(codigo_fuente)  # Obtiene todos los tokens válidos y diagnósticos léxicos encontrados.

        analizador_sintactico = AnalizadorSintactico(resultado_lexico.tokens)  # Construye el parser utilizando exclusivamente los tokens reconocidos.
        resultado_sintactico = analizador_sintactico.analizar()  # Obtiene bloques válidos, errores sintácticos, árboles, producciones y derivación.

        analizador_semantico = AnalizadorSemantico(  # Construye el analizador que verifica la validez de los bloques sintácticos.
            bloques=resultado_sintactico.bloques,  # Entrega solamente estructuras que ya superaron correctamente el análisis sintáctico.
            tokens=resultado_lexico.tokens,  # Conserva los tokens originales para ubicar con precisión los errores semánticos.
        )  # Prepara la fase encargada de comprobar significado, capacidad y coherencia de las redes.
        resultado_semantico = analizador_semantico.analizar()  # Obtiene únicamente los bloques que superan todas las reglas SEM disponibles.

        advertencias = generar_advertencias(  # Inicia la generación de advertencias no bloqueantes.
            codigo_fuente=codigo_fuente,  # Permite detectar recomendaciones relacionadas directamente con la escritura original.
            resultado_lexico=resultado_lexico,  # Proporciona tokens y errores léxicos para ubicar advertencias.
            resultado_sintactico=resultado_sintactico,  # Proporciona los bloques estructuralmente válidos.
            resultado_semantico=resultado_semantico,  # Proporciona las redes cuyo significado ya fue validado.
        )  # Genera las recomendaciones no bloqueantes utilizando el estado real de las fases formales.
        advertencias = [diagnostico for diagnostico in advertencias if diagnostico.codigo != "ADV-001"]  # Retira temporalmente ADV-001 para recalcularla después de conocer también el resultado VLSM.

        subredes_vlsm = []  # Reúne todas las subredes calculadas a partir de los bloques semánticamente válidos.
        diagnosticos_generales = []  # Conserva fallos técnicos controlados que no pertenecen directamente a una fase formal.

        for bloque in resultado_semantico.bloques_validos:  # Procesa individualmente cada red que logró superar las tres fases formales.
            try:  # Intenta calcular VLSM sin permitir que un fallo técnico detenga toda la compilación.
                resultados_bloque = calcular_vlsm(  # Llama a la calculadora VLSM independiente para cada red aceptada.
                    direccion_ip=bloque.direccion_ip,  # Utiliza la dirección de red validada semánticamente.
                    mascara_subred=bloque.mascara_subred,  # Utiliza la máscara que ya superó las reglas de rango y capacidad.
                    cantidades_hosts=bloque.cantidades_hosts,  # Entrega las solicitudes HOSTS pertenecientes al bloque actual.
                    nombre_red=bloque.nombre,  # Conserva el identificador opcional para relacionar posteriormente las subredes.
                )  # Calcula exclusivamente resultados que provienen de una instrucción completamente válida.
            except ErrorCalculoVLSM as error:  # Atiende una imposibilidad técnica de representación detectada por la calculadora.
                token_host = self._localizar_token_host(  # Busca el token asociado con la solicitud cuyo cálculo falló.
                    tokens=resultado_lexico.tokens,  # Utiliza los tokens originales producidos por el lexer.
                    bloque=bloque,  # Indica cuál de las instrucciones válidas produjo el fallo.
                    indice_host=error.indice_host_original,  # Identifica la cantidad concreta dentro de la lista HOSTS.
                )  # Intenta recuperar el NUMBER exacto para mostrar una ubicación útil en el diagnóstico.

                diagnosticos_generales.append(  # Añade un diagnóstico general para explicar el fallo de cálculo.
                    crear_diagnostico(  # Construye la estructura del diagnóstico utilizando la información recuperada.
                        codigo="GEN-001",  # Utiliza el respaldo general porque el problema no pertenece directamente a LEX, SIN o SEM.
                        mensaje=f"No fue posible calcular VLSM porque la cantidad de HOSTS {error.hosts_solicitados} produce un resultado que no puede representarse dentro del espacio IPv4 disponible.",  # Explica cuál solicitud provocó el fallo técnico.
                        linea=token_host.linea if token_host is not None else None,  # Usa la línea exacta cuando pudo reconstruirse la correspondencia.
                        columna=token_host.columna if token_host is not None else None,  # Usa la columna del NUMBER cuando se encuentra disponible.
                        longitud=len(token_host.valor) if token_host is not None else 1,  # Resalta el número completo o al menos un carácter como respaldo.
                        fragmento=token_host.valor if token_host is not None else str(error.hosts_solicitados),  # Conserva la cantidad relacionada aun si no pudo encontrarse su token.
                    )  # Termina la creación del diagnóstico de cálculo VLSM.
                )  # Registra el fallo técnico sin cancelar los demás bloques independientes.
                continue  # Continúa con la siguiente red semánticamente válida cuando exista alguna.

            subredes_vlsm.extend(resultados_bloque)  # Incorpora al resultado global todas las subredes calculadas correctamente para este bloque.

        codigo_intermedio = None  # Reserva la salida de triplos sin modificar el resultado VLSM existente.
        ejecucion_intermedia = None  # Reserva las comprobaciones que producirá el intérprete.
        try:  # Aísla los fallos previstos de la nueva representación intermedia.
            generador_triplos = GeneradorTriplos()  # Prepara la fase que construye las operaciones del código intermedio.
            interprete_triplos = InterpreteTriplos()  # Prepara la evaluación de operaciones y referencias entre triplos.
            codigo_intermedio = generador_triplos.generar(resultado_semantico.bloques_validos)  # Utiliza únicamente los bloques aprobados por el semántico.
            ejecucion_intermedia = interprete_triplos.ejecutar(codigo_intermedio)  # Calcula resultados y comprobaciones en el orden de los triplos.
        except (ValueError, TypeError, OverflowError) as error:  # Captura fallos controlados sin borrar las subredes existentes.
            codigo_intermedio = None  # Evita exponer una secuencia parcial si la generación o ejecución falla.
            ejecucion_intermedia = None  # Descarta comprobaciones que no representan una ejecución terminada.
            diagnosticos_generales.append(  # Incorpora el problema al mecanismo de diagnósticos ya existente.
                crear_diagnostico(  # Construye un diagnóstico general sin inventar un error léxico o semántico.
                    codigo="GEN-002",  # Identifica los fallos de generación o ejecución del código intermedio.
                    mensaje="No fue posible generar o ejecutar el código intermedio: " f"{error}",  # Explica qué impidió completar la nueva fase.
                )  # Termina la creación del diagnóstico de código intermedio.
            )  # Finaliza la incorporación del diagnóstico general al resultado.

        existen_errores = resultado_lexico.tiene_errores or resultado_sintactico.tiene_errores or resultado_semantico.tiene_errores or bool(diagnosticos_generales)  # Reúne el estado de error de las tres fases y de las protecciones técnicas.

        if existen_errores and subredes_vlsm:  # Comprueba si la entrada contiene problemas pero todavía produjo al menos una salida aprovechable.
            advertencias.append(  # Añade una advertencia de procesamiento parcial.
                crear_diagnostico(  # Construye el diagnóstico de advertencia con la severidad indicada.
                    codigo="ADV-001",  # Clasifica la situación final como procesamiento parcial.
                    mensaje="La entrada contiene errores, pero se procesarán únicamente los bloques que superaron las fases disponibles correctamente.",  # Aclara que los resultados mostrados proceden solamente de bloques válidos.
                    severidad="advertencia",  # Mantiene ADV-001 como información no bloqueante adicional.
                )  # Termina de construir la advertencia de procesamiento parcial.
            )  # Agrega ADV-001 únicamente cuando realmente existe una combinación de errores y resultados VLSM.

        resultado = ResultadoCompilacion(  # Construye el resultado unificado con las salidas de las fases completadas.
            resultado_lexico=resultado_lexico,  # Conserva íntegramente los tokens y errores producidos por el lexer.
            resultado_sintactico=resultado_sintactico,  # Conserva bloques, errores y representaciones producidas por el parser.
            resultado_semantico=resultado_semantico,  # Conserva los bloques definitivamente aceptados por las reglas actuales.
            subredes_vlsm=subredes_vlsm,  # Incluye todas las subredes que pudieron calcularse correctamente.
            advertencias=advertencias,  # Incluye las recomendaciones que acompañan la compilación.
            diagnosticos_generales=diagnosticos_generales,  # Incluye cualquier protección técnica que haya sido necesaria.
            codigo_intermedio=codigo_intermedio,  # Expone el código intermedio sin cambiar los argumentos anteriores.
            ejecucion_intermedia=ejecucion_intermedia,  # Entrega sus comprobaciones al resultado final de compilación.
        )  # Reúne las salidas de las etapas anteriores.

        # No producir un objeto si hubo fallos técnicos en las etapas previas.
        # Los errores del DSL sí permiten procesar los bloques válidos restantes.
        if codigo_intermedio is not None and not diagnosticos_generales:  # Solo continúa si existe código intermedio y ninguna fase previa sufrió un fallo técnico.
            self._generar_etapas_posteriores(resultado, ensamblar=ensamblar)  # Optimiza y traduce los triplos; ensambla inmediatamente o difiere NASM según el parámetro.
        return resultado  # Entrega el resultado completo o parcial conservando las salidas ya obtenidas.

    def _generar_etapas_posteriores(self, resultado: ResultadoCompilacion, *, ensamblar: bool = True) -> None:  # Coordina optimización, comprobación de equivalencia, traducción y ensamblado.
        """Conserva cada etapa terminada aunque la siguiente no esté disponible."""  # Documenta que un fallo posterior no elimina una etapa ya completada.
        try:  # Protege la generación y verificación de la representación optimizada.
            optimizacion = OptimizadorLocal().optimizar(resultado.codigo_intermedio)  # Ejecuta el optimizador sin sustituir la representación original.
            ejecucion = InterpreteTriplos().ejecutar(optimizacion.codigo)  # Interpreta los triplos nuevos para comprobar sus valores reales.
            # Comprobar los valores retenidos y su procedencia antes de traducir.
            originales = resultado.codigo_intermedio.triplos  # Recupera los triplos sin optimizar como referencia de equivalencia.
            optimizados = optimizacion.codigo.triplos  # Recupera la secuencia optimizada para comparar sus procedencias.
            correspondencia = optimizacion.correspondencia  # Obtiene el mapa entre los índices originales que se retuvieron y sus reemplazos.
            if (len(correspondencia) != len(optimizados)  # Exige que el mapa tenga tantos elementos como instrucciones optimizadas.
                    or set(correspondencia.values()) != set(ejecucion.valores)):  # Exige también que todos los índices de resultados nuevos estén representados.
                raise ValueError("Correspondencia de triplos optimizados incompleta.")  # Rechaza una optimización cuya trazabilidad no permite verificar todos sus resultados.
            for anterior, nuevo in correspondencia.items():  # Recorre cada par de índices conservados para realizar la comparación.
                if (resultado.ejecucion_intermedia.valores[anterior] != ejecucion.valores[nuevo]  # Comprueba que el valor calculado antes y después sea equivalente.
                        or originales[anterior].origen != optimizados[nuevo].origen):  # Comprueba además que la procedencia de la instrucción no haya cambiado.
                    raise ValueError("La optimización alteró un resultado o su procedencia.")  # Interrumpe la fase si se detecta una diferencia en valor u origen.
        except (ValueError, TypeError, OverflowError, KeyError, IndexError) as error:  # Captura errores de validación, operaciones y referencias durante la optimización.
            resultado.fallo_etapa_posterior = FalloEtapaPosterior("optimizacion", str(error))  # Registra un fallo técnico de optimización sin contaminar los diagnósticos del DSL.
            return  # Detiene las etapas posteriores y conserva los triplos originales.

        resultado.optimizacion = optimizacion  # Publica la optimización únicamente después de verificar la equivalencia.
        resultado.ejecucion_optimizada = ejecucion  # Publica las comprobaciones de la ejecución optimizada para la interfaz.
        # Una entrada sin bloques válidos no produce un objeto exportable.
        if not optimizacion.codigo.triplos:  # Comprueba si el código optimizado carece de instrucciones exportables.
            return  # Evita traducir y ensamblar una entrada que no produjo triplos válidos.

        try:  # Protege la generación de ensamblador ante una representación incompatible.
            resultado.ensamblador = GeneradorCodigoObjeto().generar(optimizacion.codigo)  # Traduce exclusivamente la representación optimizada que superó las comprobaciones.
            resultado.ensamblador_sasm = generar_programa_sasm(optimizacion.codigo, resultado.ensamblador)
        except (ValueError, TypeError, OverflowError) as error:  # Captura los fallos controlados que impiden traducir los triplos.
            resultado.fallo_etapa_posterior = FalloEtapaPosterior("traduccion", str(error))  # Registra el fallo de traducción y conserva la optimización ya validada.
            return  # Evita invocar NASM cuando no existe texto ensamblador válido.

        # La interfaz puede diferir únicamente la llamada externa a NASM.
        if not ensamblar:  # Distingue la compilación síncrona de la modalidad diferida que usa la ventana.
            resultado.ensamblado_pendiente = True  # Marca que existe ensamblador listo pero todavía no un objeto completo.
            return  # Devuelve el control al llamador para iniciar NASM fuera del hilo gráfico.

        try:  # Protege la invocación síncrona de NASM y la lectura del objeto generado.
            resultado.codigo_objeto = self.ensamblador_objeto.ensamblar(resultado.ensamblador)  # Ejecuta el servicio configurado y conserva el resultado binario validado.
        except (ErrorEnsamblado, OSError) as error:  # Captura fallos de NASM y del sistema de archivos.
            resultado.fallo_etapa_posterior = FalloEtapaPosterior("ensamblado", str(error))  # Registra un fallo de ensamblado sin descartar el texto NASM disponible.


    def _localizar_token_host(self, tokens: list[Token], bloque: BloqueRed, indice_host: int) -> Token | None:  # Reconstruye el bloque original para localizar una cantidad HOSTS concreta.
        for indice_inicio, token_inicio in enumerate(tokens):  # Busca posibles comienzos de instrucciones dentro de la secuencia léxica completa.
            if token_inicio.tipo != "IP" or token_inicio.linea != bloque.linea_origen:  # Comprueba que el token pueda corresponder al inicio del bloque recibido.
                continue  # Descarta cualquier IP ubicada en otra línea o cualquier elemento de otro tipo.

            posicion = indice_inicio + 1  # Avanza hacia el token que debería contener la dirección IPv4.

            if posicion >= len(tokens) or tokens[posicion].tipo != "IP_ADDRESS":  # Comprueba que después de IP exista realmente una dirección reconocida.
                continue  # Descarta la secuencia si no corresponde con la estructura de un bloque válido.

            if tokens[posicion].valor != bloque.direccion_ip:  # Comprueba que la dirección coincida exactamente con la almacenada en el bloque.
                continue  # Evita relacionar accidentalmente la solicitud con otra instrucción diferente.

            posicion += 1  # Avanza desde la dirección IPv4 hacia la palabra reservada MASK.

            if posicion >= len(tokens) or tokens[posicion].tipo != "MASK":  # Comprueba la siguiente parte obligatoria de la instrucción.
                continue  # Descarta la secuencia si no reproduce correctamente el bloque buscado.

            posicion += 1  # Avanza desde MASK hacia la máscara CIDR.

            if posicion >= len(tokens) or tokens[posicion].tipo != "SUBNET_MASK":  # Comprueba que exista un token de máscara reconocido.
                continue  # Descarta secuencias que no contienen la estructura requerida.

            if tokens[posicion].valor != bloque.mascara_subred:  # Comprueba que la máscara pertenezca realmente al bloque recibido.
                continue  # Evita confundir dos instrucciones que compartan dirección pero utilicen otra máscara.

            posicion += 1  # Avanza desde la máscara hacia la palabra reservada HOSTS.

            if posicion >= len(tokens) or tokens[posicion].tipo != "HOSTS":  # Comprueba que la siguiente sección corresponda con la lista de solicitudes.
                continue  # Descarta cualquier secuencia que no represente correctamente el bloque.

            posicion += 1  # Avanza hacia la primera cantidad escrita después de HOSTS.
            tokens_hosts: list[Token] = []  # Reunirá únicamente los NUMBER pertenecientes a la lista actual.

            while posicion < len(tokens):  # Recorre los tokens posteriores mientras todavía formen parte de la lista HOSTS.
                token_actual = tokens[posicion]  # Recupera el elemento que se encuentra actualmente bajo revisión.

                if token_actual.tipo == "NUMBER":  # Comprueba si el elemento corresponde con una cantidad solicitada.
                    tokens_hosts.append(token_actual)  # Conserva el NUMBER junto con su ubicación original.
                    posicion += 1  # Avanza hacia la posible coma o hacia el siguiente elemento de la instrucción.
                    continue  # Continúa reconstruyendo la lista HOSTS.

                if token_actual.tipo == "COMMA":  # Comprueba si el elemento actual solamente separa dos cantidades.
                    posicion += 1  # Omite la coma porque no representa una solicitud individual.
                    continue  # Continúa buscando otro NUMBER después del separador.

                break  # Finaliza la lista al alcanzar NAME, otra instrucción o cualquier elemento diferente.

            cantidades_candidatas = [int(token.valor) for token in tokens_hosts]  # Convierte los NUMBER encontrados para compararlos con la información almacenada en el bloque.

            if cantidades_candidatas != bloque.cantidades_hosts:  # Comprueba que la lista reconstruida pertenezca exactamente a la instrucción buscada.
                continue  # Descarta la secuencia cuando sus solicitudes son diferentes.

            nombre_candidato = None  # Considera inicialmente que el bloque no posee la sección opcional NAME.

            if posicion < len(tokens) and tokens[posicion].tipo == "NAME":  # Comprueba si después de HOSTS aparece la sección opcional de nombre.
                posicion += 1  # Avanza desde NAME hacia el posible identificador.

                if posicion < len(tokens) and tokens[posicion].tipo == "IDENTIFIER":  # Comprueba que exista un nombre reconocido correctamente.
                    nombre_candidato = tokens[posicion].valor  # Conserva el identificador para distinguir bloques con datos semejantes.

            if nombre_candidato != bloque.nombre:  # Compara también el nombre reconstruido con el almacenado originalmente.
                continue  # Descarta otra instrucción que coincida en red y hosts pero posea un nombre diferente.

            if 0 <= indice_host < len(tokens_hosts):  # Comprueba que el índice proporcionado por VLSM corresponda con una cantidad realmente localizada.
                return tokens_hosts[indice_host]  # Devuelve exactamente el NUMBER original que produjo el fallo técnico.

        return None  # Evita inventar una ubicación cuando no puede reconstruirse una correspondencia completamente segura.

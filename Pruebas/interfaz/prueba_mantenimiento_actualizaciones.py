# Contratos de la fase 5: sin acceso a GitHub ni ejecución real.
from dataclasses import replace
from types import SimpleNamespace

from Interfaz.actualizaciones.control_actualizaciones import EstadoActualizaciones as Estado
from Interfaz.actualizaciones.trabajadores_actualizaciones import ErrorOperacion
from Interfaz.actualizaciones.ventana_instalacion import VentanaInstalacion
from Motor.actualizaciones.modelos import EstadoBusqueda
from Motor.actualizaciones.registro_instalador import RegistroInstalador
from Pruebas.actualizaciones.prueba_descargador_instalador import _resultado, _descargador
from Pruebas.interfaz.prueba_control_actualizaciones import crear_control, _esperar
from Pruebas.interfaz.prueba_coordinador_actualizaciones import crear


def prueba_preferencias_mantenimiento(crear_control):
    control = crear_control()
    cambios = []
    control.mantenimiento_cambiado.connect(lambda: cambios.append(True))
    assert control.establecer_busqueda_automatica(False)
    control.preferencias.omitir_version('1.3.1')
    assert control.quitar_omision()
    assert not control.preferencias.leer().buscar_al_iniciar
    assert control.preferencias.leer().version_omitida is None
    assert len(cambios) == 2
    assert control.buscar(manual=True)
    assert not control.establecer_busqueda_automatica(True)
    _esperar(lambda: control.estado is Estado.DISPONIBLE)


def prueba_control_recupera_descarga(crear_control, tmp_path):
    registro = RegistroInstalador(tmp_path / 'descargas')
    control = crear_control(registro=registro)
    assert control.buscar(manual=True)
    _esperar(lambda: control.estado is Estado.DISPONIBLE)
    assert control.descargar()
    _esperar(lambda: control.estado is Estado.VERIFICADO)
    ruta = control.ruta_verificada
    assert control.instalador_pendiente() is not None
    nuevo = crear_control(registro=RegistroInstalador(registro.directorio))
    recuperadas = []
    nuevo.instalador_recuperado.connect(recuperadas.append)
    assert nuevo.recuperar_instalador()
    assert not nuevo.buscar(manual=True)
    _esperar(lambda: nuevo.estado is Estado.VERIFICADO)
    assert recuperadas == [ruta] and nuevo.ruta_verificada == ruta
    assert nuevo.olvidar_instalador() and ruta.exists()


def prueba_error_recuperacion_no_autoriza(crear_control, tmp_path):
    registro = RegistroInstalador(tmp_path / 'descargas')
    resultado = _resultado()
    ruta = _descargador(registro.directorio).descargar(resultado)
    registro.guardar(resultado, ruta)
    control = crear_control(registro=registro, detector=SimpleNamespace(buscar=lambda: replace(resultado, estado=EstadoBusqueda.ERROR_CONEXION, release=None)))
    errores = []
    control.error.connect(errores.append)
    assert control.recuperar_instalador()
    _esperar(lambda: control.estado is Estado.REPOSO)
    assert errores == [ErrorOperacion('recuperacion', 'error_conexion')]
    assert control.ruta_verificada is None and control.resultado_disponible is None


def prueba_coordinador_recupera_solo_confirmacion(crear, tmp_path):
    _, c, llamadas = crear()
    registro = RegistroInstalador(tmp_path / 'descargas')
    resultado = _resultado()
    ruta = _descargador(registro.directorio).descargar(resultado)
    registro.guardar(resultado, ruta)
    c.control.registro = registro
    assert c.recuperar_instalador()
    _esperar(lambda: isinstance(c._dialogo, VentanaInstalacion))
    assert not llamadas.descargas and not llamadas.instalaciones
    c._dialogo.boton_despues.click()
    assert c._dialogo is None and not llamadas.instalaciones
    assert registro.leer() is not None

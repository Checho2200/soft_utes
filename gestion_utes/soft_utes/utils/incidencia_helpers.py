"""
Utilidades para gestión de Incidencias en UTES
Funciones auxiliares para auto-asignación de tipos de equipo
"""

import logging

logger = logging.getLogger(__name__)


def asignar_tipo_automatico(incidencia):
    """
    Asigna automáticamente un tipo de equipo a una incidencia basándose
    en palabras clave en su descripción.
    
    Args:
        incidencia: Instancia de modelo Incidencia
        
    Returns:
        TipoEquipo: Tipo asignado o None si no se pudo determinar
        
    Ejemplo:
        >>> inc = Incidencia(descripcionIncidencia="PC no enciende")
        >>> tipo = asignar_tipo_automatico(inc)
        >>> inc.idTipoEquipo = tipo
        >>> inc.save()
    """
    from ..models import TipoEquipo
    
    if not incidencia or not incidencia.descripcionIncidencia:
        return None
    
    desc_lower = incidencia.descripcionIncidencia.lower()
    
    # Reglas de asignación por palabras clave (orden de prioridad)
    reglas = {
        'PC': ['pc', 'cpu', 'computador', 'windows', 'disco duro', 'memoria ram', 
               'procesador', 'mother', 'virus', 'sistema operativo', 'formatear'],
        'MONITOR': ['monitor', 'pantalla', 'display'],
        'IMPRESORA': ['impresora', 'imprimir', 'toner', 'tinta', 'escáner', 'scan'],
        'TECLADO-MOUSE': ['teclado', 'mouse', 'ratón'],
        'ESTABILIZADOR': ['estabilizador'],
        'UPS': ['ups', 'batería de respaldo'],
    }
    
    # Buscar coincidencia con las reglas
    for tipo_nombre, keywords in reglas.items():
        if any(keyword in desc_lower for keyword in keywords):
            try:
                tipo = TipoEquipo.objects.get(nombre=tipo_nombre)
                logger.info(f'Tipo "{tipo_nombre}" asignado automáticamente a: {incidencia.descripcionIncidencia[:50]}')
                return tipo
            except TipoEquipo.DoesNotExist:
                logger.warning(f'Tipo de equipo "{tipo_nombre}" no existe en BD')
                continue
    
    # Si no coincide con ninguna regla, asignar a OTROS
    try:
        tipo_otros = TipoEquipo.objects.get(nombre='OTROS')
        logger.info(f'Tipo "OTROS" asignado por defecto a: {incidencia.descripcionIncidencia[:50]}')
        return tipo_otros
    except TipoEquipo.DoesNotExist:
        logger.error('Tipo de equipo "OTROS" no existe en BD')
        return None


def procesar_incidencias_sin_tipo():
    """
    Procesa todas las incidencias existentes sin tipo asignado
    y les asigna uno automáticamente.
    
    Returns:
        int: Cantidad de incidencias actualizadas
        
    Útil para migración o importación masiva de datos.
    """
    from ..models import Incidencia
    
    incidencias_sin_tipo = Incidencia.objects.filter(idTipoEquipo__isnull=True)
    contador = 0
    
    for inc in incidencias_sin_tipo:
        tipo = asignar_tipo_automatico(inc)
        if tipo:
            inc.idTipoEquipo = tipo
            inc.save(update_fields=['idTipoEquipo'])
            contador += 1
    
    logger.info(f'Procesadas {contador} incidencias sin tipo asignado')
    return contador

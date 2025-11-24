"""
Utilidades para gestión de Órdenes de Servicio en UTES
Funciones auxiliares para preparar y enriquecer datos de órdenes

Funciones:
- preparar_tratamientos_incidencia(): Enriquece orden con incidencias de recepción
"""

from collections import defaultdict
import logging

logger = logging.getLogger(__name__)


def preparar_tratamientos_incidencia(orden):
    """
    Adjunta incidencias relacionadas a cada detalle de la orden de servicio
    
    Este helper prepara los datos para que las plantillas puedan mostrar:
    - Incidencias reportadas por equipo
    - Tratamientos aplicados (diagnóstico, solución, recomendación)
    
    Args:
        orden: Instancia de OrdenServicio
        
    Returns:
        OrdenServicio: Misma instancia con atributos enriquecidos:
            - detalles_enriquecidos: Lista de DetalleOrdenServicio
            - Cada detalle tiene: incidencias_reportadas (list)
    
    Side Effects:
        - Modifica orden._prefetched_objects_cache
        - Agrega atributo detalles_enriquecidos a orden
        - Agrega lista incidencias_reportadas a cada detalle
        - Puede crear RecepcionEquipoDetalle si no existe
    
    Ejemplo:
        >>> orden = OrdenServicio.objects.get(pk=1)
        >>> preparar_tratamientos_incidencia(orden)
        >>> for detalle in orden.detalles_enriquecidos:
        >>>     print(detalle.incidencias_reportadas)
    """
    from ..models import RecepcionEquipoDetalle, DetalleOrdenServicio
    
    if not orden or not getattr(orden, 'idRecepcionEquipo', None):
        return orden
    
    recepcion = orden.idRecepcionEquipo
    
    # Obtener detalles de la orden con relaciones optimizadas
    detalles_orden = list(
        DetalleOrdenServicio.objects.filter(
            idOrdenServicio=orden
        ).select_related(
            'idEquipoInformatico__idTipoEquipo',
            'idEquipoInformatico__idModelo__idMarca',
            'idEstadoDeServicio'
        )
    )
    
    # Obtener IDs de equipos en esta orden
    equipos_en_orden = {
        detalle.idEquipoInformatico_id 
        for detalle in detalles_orden
    }
    
    # Filtrar detalles de recepción solo para equipos de esta orden
    detalles_recepcion = list(
        recepcion.detalles.filter(
            idEquipoInformatico_id__in=equipos_en_orden
        ).select_related(
            'idIncidencia__idCategoria',
            'idEquipoInformatico'
        )
    )
    
    # Agrupar incidencias por equipo
    incidencias_por_equipo = defaultdict(list)
    for detalle_recepcion in detalles_recepcion:
        incidencias_por_equipo[detalle_recepcion.idEquipoInformatico_id].append(
            detalle_recepcion
        )
    
    # Enriquecer cada detalle con sus incidencias
    for detalle in detalles_orden:
        detalle.incidencias_reportadas = []
        incidencias_asociadas = incidencias_por_equipo.get(
            detalle.idEquipoInformatico_id, 
            []
        )
        
        # Si no hay incidencias, intentar crear una con la incidencia por defecto
        if not incidencias_asociadas:
            incidencia_por_defecto = getattr(recepcion, 'idIncidencia_id', None)
            equipo_id = detalle.idEquipoInformatico_id
            
            if incidencia_por_defecto and equipo_id:
                try:
                    detalle_fallback, creado = RecepcionEquipoDetalle.objects.get_or_create(
                        idRecepcionEquipo=recepcion,
                        idEquipoInformatico_id=equipo_id,
                        defaults={'idIncidencia_id': incidencia_por_defecto}
                    )
                    
                    if creado:
                        # Recargar con relaciones
                        detalle_fallback = RecepcionEquipoDetalle.objects.select_related(
                            'idIncidencia__idCategoria',
                            'idEquipoInformatico'
                        ).get(pk=detalle_fallback.pk)
                    
                    incidencias_por_equipo[equipo_id].append(detalle_fallback)
                    incidencias_asociadas = incidencias_por_equipo[equipo_id]
                    
                except Exception as exc:
                    logger.warning(
                        f'No se pudo crear incidencia fallback para equipo {equipo_id}: {exc}'
                    )
        
        # Formatear incidencias para la plantilla
        for detalle_recepcion in incidencias_asociadas:
            incidencia = getattr(detalle_recepcion, 'idIncidencia', None)
            categoria = getattr(
                getattr(incidencia, 'idCategoria', None), 
                'nombreCategoria', 
                ''
            )
            descripcion = getattr(incidencia, 'descripcionIncidencia', '')
            incidencia_id = getattr(incidencia, 'idIncidencia', None)
            
            detalle.incidencias_reportadas.append({
                'descripcion': descripcion,
                'categoria': categoria,
                'incidencia_id': incidencia_id
            })
    
    # Cachear los detalles enriquecidos para reutilización en plantillas
    if not hasattr(orden, '_prefetched_objects_cache'):
        orden._prefetched_objects_cache = {}
    
    orden._prefetched_objects_cache['detalles'] = detalles_orden
    orden.detalles_enriquecidos = detalles_orden
    
    return orden

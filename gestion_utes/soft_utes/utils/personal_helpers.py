"""
Utilidades y helpers para gestión de Personal en UTES
Funciones auxiliares para validación, filtros y obtención de personal

Funciones:
- correo_valido(): Valida que un Personal tenga email válido
- obtener_personal_actor(): Obtiene Personal asociado al usuario actual
- jefe_cargo_filter(): Filtro Q para cargos de jefe
- especialista_cargo_filter(): Filtro Q para cargos de especialista OGI
"""

from django.db.models import Q
import logging

logger = logging.getLogger(__name__)

# Conjuntos de cargos para filtros
ESPECIALISTA_CARGOS = {
    'soporte',
    'soporte ti',
    'soporte tecnico',
    'soporte técnico',
    'encargado del área de soporte y tecnologia',
    'encargado del área de soporte y tecnología',
    'encargado de ogi',
    'director de oficina de gestión y la informacion',
    'director de oficina de gestion y la información',
    'director ogi',
    'asistente t.i.',
    'asistente ti',
    'asistente ti.',
    'asistente tecnologico',
    'asistente tecnológico',
    'especialista ti',
    'especialista tecnológico',
    'asistente soporte técnico',
}

JEFE_CARGOS = {
    'jefe de establecimiento',
}


def correo_valido(persona):
    """
    Valida que un objeto Personal tenga un correo válido
    
    Args:
        persona: Instancia de modelo Personal
        
    Returns:
        str: Email válido o None si no existe/es inválido
    
    Ejemplo:
        >>> email = correo_valido(personal_obj)
        >>> if email:
        >>>     send_mail(..., [email], ...)
    """
    if not persona:
        return None
    
    correo = getattr(persona, 'Correo', '') or ''
    correo = correo.strip()
    
    return correo if correo else None


def obtener_personal_actor(request, recepcion=None):
    """
    Obtiene el registro de Personal asociado al usuario actual
    o un reemplazo válido basado en la recepción
    
    Args:
        request: HttpRequest con usuario autenticado
        recepcion: (Opcional) RecepcionEquipo para obtener personal alternativo
        
    Returns:
        Personal: Instancia de Personal o None
        
    Estrategia de búsqueda:
    1. Personal asociado al usuario del request
    2. Si falla, intenta Personal de la recepción:
       - idPersonalReceptor
       - idPersonalEnvia
       - idPersonalJefe
    """
    try:
        from ..models import Personal
        
        # Intentar obtener personal del usuario
        personal = Personal.objects.filter(
            user=getattr(request, 'user', None)
        ).first()
        
        if personal:
            return personal
        
        # Fallback: buscar en la recepción
        if recepcion:
            for candidato in (
                getattr(recepcion, 'idPersonalReceptor', None),
                getattr(recepcion, 'idPersonalEnvia', None),
                getattr(recepcion, 'idPersonalJefe', None),
            ):
                if candidato:
                    return candidato
                    
    except Exception as exc:
        logger.warning(f'No se pudo obtener personal actor: {exc}')
    
    return None


def jefe_cargo_filter():
    """
    Genera filtro Q para Personal con cargo de Jefe de Establecimiento
    
    Returns:
        Q: Filtro Django ORM para query de Personal
        
    Ejemplo:
        >>> jefes = Personal.objects.filter(jefe_cargo_filter(), estado='ACTIVO')
    """
    filtro = Q()
    for cargo in JEFE_CARGOS:
        filtro |= Q(idCargo__Descripcion__iexact=cargo)
    return filtro


def especialista_cargo_filter():
    """
    Genera filtro Q para Personal con cargo de Especialista OGI/Soporte Técnico
    Solo incluye los cargos definidos en ESPECIALISTA_CARGOS
    y excluye explícitamente practicantes.
    """
    filtro = Q()
    for cargo in ESPECIALISTA_CARGOS:
        filtro |= Q(idCargo__Descripcion__iexact=cargo)
    filtro &= ~Q(idCargo__Descripcion__icontains='practicante')
    return filtro

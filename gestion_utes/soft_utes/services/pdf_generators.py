"""
Generadores de PDFs para UTES
Módulo dedicado a la generación de documentos PDF con integración a Cloudinary

Funciones:
- generar_pdf_orden_servicio(): Genera PDF de orden de servicio
- generar_pdf_acta_entrega(): Genera PDF de acta de entrega  
- generar_pdf_nota_recepcion(): Genera PDF de nota de recepción
"""

from django.conf import settings
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
import logging

from collections import Counter

from ..pdf_utils import generar_pdf_con_cloudinary
from ..utils.orden_helpers import preparar_tratamientos_incidencia
from ..models import DetalleOrdenServicio, Personal

logger = logging.getLogger(__name__)


def _preparar_tratamientos_incidencia(detalles):
    """Agrega una lista formateada de tratamientos por detalle."""
    for detalle in detalles:
        detalle.tratamientos_formatted = []
        if detalle.diagnostico:
            detalle.tratamientos_formatted.append({
                'label': 'Diagnóstico',
                'text': detalle.diagnostico
            })
        if detalle.solucion:
            detalle.tratamientos_formatted.append({
                'label': 'Solución',
                'text': detalle.solucion
            })
        if detalle.recomendacion:
            detalle.tratamientos_formatted.append({
                'label': 'Recomendaciones',
                'text': detalle.recomendacion
            })


def _resumen_estados_detalles(detalles):
    """Construye estadísticas rápidas de estados por equipo."""
    estados = Counter()
    generados = 0
    actas = 0

    for detalle in detalles:
        if detalle.idEstadoDeServicio:
            estados[detalle.idEstadoDeServicio.nombreEstadoDeServicio] += 1
        else:
            estados['sin_estado'] += 1

        if detalle.url_pdf_orden:
            generados += 1
        if detalle.url_pdf_acta:
            actas += 1

    total = len(detalles)
    orden_estados = [
        ('devuelto', 'Devueltos'),
        ('solucionado', 'Solucionados'),
        ('revisando', 'En revisión'),
        ('en garantia', 'En garantía'),
        ('nuevo', 'Nuevos'),
        ('sin_estado', 'Sin estado'),
    ]

    resumen = [{
        'slug': slug,
        'label': label,
        'value': estados.get(slug, 0)
    } for slug, label in orden_estados if total]

    return {
        'total': total,
        'resumen': resumen,
        'pdf_generados': generados,
        'actas_generadas': actas,
    }


def _datos_usuario_actual(request):
    """
    Retorna datos legibles del usuario autenticado para mostrarlos en PDFs.
    Si el usuario está vinculado con un registro de Personal, se prioriza esa información.
    """
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        return None

    datos = {
        'nombre_completo': (user.get_full_name() or user.username or '').strip(),
        'dni': getattr(user, 'dni', '') or '',
        'cargo': '',
        'nombre_corto': '',
    }

    personal = Personal.objects.filter(user=user).select_related('idCargo').first()
    if personal:
        primer_nombre = (personal.Nombres or '').strip().split(' ')[0] if personal.Nombres else ''
        ap_paterno = (personal.ApellidoPaterno or '').strip()
        ap_materno = (personal.ApellidoMaterno or '').strip()
        datos['nombre_completo'] = personal.nombres_completos or datos['nombre_completo']
        datos['nombre_corto'] = " ".join(filter(None, [primer_nombre, ap_paterno, ap_materno])).strip()
        datos['dni'] = personal.dni or datos['dni']
        datos['cargo'] = getattr(personal.idCargo, 'Descripcion', '') or 'Personal que recibe (OGI)'
    else:
        partes = datos['nombre_completo'].split()
        if partes:
            primer_nombre = partes[0]
            ap_paterno = partes[1] if len(partes) > 1 else ''
            ap_materno = partes[2] if len(partes) > 2 else ''
            datos['nombre_corto'] = " ".join(filter(None, [primer_nombre, ap_paterno, ap_materno])).strip()

    return datos


def _obtener_detalles_orden(orden):
    """Obtiene los detalles de la orden asegurando accesos queryset."""
    detalles_cache = getattr(orden, 'detalles_enriquecidos', None)
    if detalles_cache:
        return detalles_cache

    return list(
        DetalleOrdenServicio.objects.filter(
            idOrdenServicio=orden
        ).select_related(
            'idEquipoInformatico__idModelo__idMarca',
            'idEquipoInformatico__idTipoEquipo',
            'idEstadoDeServicio'
        )
    )


def generar_pdf_orden_servicio(request, orden):
    """
    Genera PDF de Orden de Servicio y lo sube a Cloudinary
    
    Args:
        request: Request HTTP
        orden: Instancia de OrdenServicio
        
    Returns:
        tuple: (HttpResponse con PDF, URL pública de Cloudinary o None)
    """
    try:
        preparar_tratamientos_incidencia(orden)
        incidencias_cache = {
            detalle.idDetalleOrden: getattr(detalle, 'incidencias_reportadas', [])
            for detalle in getattr(orden, 'detalles_enriquecidos', [])
        }

        detalles = _obtener_detalles_orden(orden)
        for detalle in detalles:
            detalle.incidencias_reportadas = incidencias_cache.get(detalle.idDetalleOrden, [])

        _preparar_tratamientos_incidencia(detalles)
        resumen_estados = _resumen_estados_detalles(detalles)
        
        # Logo URL
        logo_url = request.build_absolute_uri(f"{settings.MEDIA_URL.rstrip('/')}/Logo/LogoRedSalud.jpeg")
        
        # Contexto
        contexto = {
            'orden': orden,
            'recepcion': orden.idRecepcionEquipo,
            'detalles': detalles,
            'fecha_actual': timezone.now(),
            'logo_url': logo_url,
            'resumen_estados': resumen_estados,
            'usuario_actual': _datos_usuario_actual(request),
        }
        
        # Nombre del archivo
        nombre_archivo = f"Orden_Servicio_{orden.codigoOrden}.pdf"
        nombre_cloudinary = f"orden_servicio_{orden.codigoOrden}.pdf"
        
        # Generar PDF y subir a Cloudinary
        response, url_publica = generar_pdf_con_cloudinary(
            'pdf_orden_servicio.html',
            contexto,
            nombre_archivo,
            inline=True,
            carpeta_cloudinary='ordenes_servicio',
            nombre_cloudinary=nombre_cloudinary
        )
        
        return response, url_publica
        
    except Exception as e:
        logger.error(f"Error generando PDF de orden {orden.codigoOrden}: {str(e)}")
        raise


def generar_pdf_acta_entrega(request, orden):
    """
    Genera PDF de Acta de Entrega y lo sube a Cloudinary
    
    Args:
        request: Request HTTP
        orden: Instancia de OrdenServicio (debe estar en estado 'devuelto')
        
    Returns:
        tuple: (HttpResponse con PDF, URL pública de Cloudinary o None)
    """
    try:
        preparar_tratamientos_incidencia(orden)
        incidencias_cache = {
            detalle.idDetalleOrden: getattr(detalle, 'incidencias_reportadas', [])
            for detalle in getattr(orden, 'detalles_enriquecidos', [])
        }

        detalles = _obtener_detalles_orden(orden)
        for detalle in detalles:
            detalle.incidencias_reportadas = incidencias_cache.get(detalle.idDetalleOrden, [])
        _preparar_tratamientos_incidencia(detalles)
        resumen_estados = _resumen_estados_detalles(detalles)
        # Logo URL
        logo_url = request.build_absolute_uri(f"{settings.MEDIA_URL.rstrip('/')}/Logo/LogoRedSalud.jpeg")
        
        # Contexto
        contexto = {
            'orden': orden,
            'recepcion': orden.idRecepcionEquipo,
            'detalles': detalles,
            'resumen_estados': resumen_estados,
            'fecha_actual': timezone.now(),
            'logo_url': logo_url,
            'usuario_actual': _datos_usuario_actual(request),
        }
        
        # Nombre del archivo
        nombre_archivo = f"Acta_Entrega_{orden.codigoOrden}.pdf"
        nombre_cloudinary = f"acta_entrega_{orden.codigoOrden}.pdf"
        
        # Generar PDF y subir a Cloudinary
        response, url_publica = generar_pdf_con_cloudinary(
            'pdf_acta_entrega.html',
            contexto,
            nombre_archivo,
            inline=True,
            carpeta_cloudinary='actas_entrega',
            nombre_cloudinary=nombre_cloudinary
        )
        
        return response, url_publica
        
    except Exception as e:
        logger.error(f"Error generando PDF de acta {orden.codigoOrden}: {str(e)}")
        raise


def generar_pdf_nota_recepcion(request, recepcion):
    """
    Genera PDF de Nota de Recepción y lo sube a Cloudinary
    
    Args:
        request: Request HTTP
        recepcion: Instancia de RecepcionEquipo
        
    Returns:
        tuple: (HttpResponse con PDF, URL pública de Cloudinary o None)
    """
    try:
        from collections import defaultdict
        
        # Agrupar detalles por equipo
        equipos_agrupados = defaultdict(list)
        for detalle in recepcion.detalles.all():
            equipos_agrupados[detalle.idEquipoInformatico].append(detalle)
        
        equipos_dict = dict(equipos_agrupados)

        # Personal que retira: siempre el que envió la recepción (PersonalRetorno solo aplica en acta de entrega)
        personal_entrega = recepcion.idPersonalEnvia
        personal_entrega_es_mismo = True
        
        # Logo URL
        logo_url = request.build_absolute_uri(f"{settings.MEDIA_URL.rstrip('/')}/Logo/LogoRedSalud.jpeg")
        
        # Contexto
        contexto = {
            'recepcion': recepcion,
            'equipos_agrupados': equipos_dict,
            'fecha_actual': timezone.now(),
            'total_incidencias': recepcion.detalles.count(),
            'total_equipos': len(equipos_dict),
            'logo_url': logo_url,
            'usuario_actual': _datos_usuario_actual(request),
            'usuario_registro': _datos_usuario_actual(request),
            'personal_entrega_final': personal_entrega,
            'personal_entrega_es_mismo': personal_entrega_es_mismo,
        }
        
        # Nombre del archivo
        nombre_archivo = f"Nota_Recepcion_{recepcion.CodigoRecepcion}.pdf"
        nombre_cloudinary = f"nota_recepcion_{recepcion.CodigoRecepcion}.pdf"
        
        # Generar PDF y subir a Cloudinary
        response, url_publica = generar_pdf_con_cloudinary(
            'pdf_nota_recepcion.html',
            contexto,
            nombre_archivo,
            inline=True,
            carpeta_cloudinary='notas_recepcion',
            nombre_cloudinary=nombre_cloudinary
        )
        
        return response, url_publica
        
    except Exception as e:
        logger.error(f"Error generando PDF de recepción {recepcion.CodigoRecepcion}: {str(e)}")
        raise

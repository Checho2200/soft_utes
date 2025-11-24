"""
Vistas especializadas en generación de PDFs
Contiene todas las vistas que generan documentos PDF

Funciones:
- generar_acta_pdf(): PDF de acta de salida (incompleto en original)
- generar_nota_recepcion_pdf(): PDF de nota de recepción con Cloudinary
- generar_orden_servicio_pdf(): PDF de orden de servicio con Cloudinary
- generar_pdf_orden_cloudinary(): Wrapper que usa servicio
- generar_pdf_acta_cloudinary(): Wrapper que usa servicio  
- generar_pdf_recepcion_cloudinary(): Wrapper que usa servicio
- analisis_inteligente_orden(): Análisis IA (wrapper)
"""

from django.shortcuts import get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from django.templatetags.static import static
from collections import defaultdict
from datetime import datetime
import logging
import traceback

from types import SimpleNamespace
from ..models import RecepcionEquipo, OrdenServicio, ActaSalida, AsignacionEquipo, Personal
from ..pdf_utils import generar_pdf_con_cloudinary, generar_email_corporativo
from ..services.pdf_generators import (
    generar_pdf_orden_servicio, 
    generar_pdf_acta_entrega, 
    generar_pdf_nota_recepcion,
    _datos_usuario_actual,
)
from ..services.notifications import (
    enviar_email_pdf_orden, 
    enviar_email_pdf_acta, 
    enviar_email_pdf_recepcion
)
from ..services.ai_services import analizar_incidencia_orden
from ..utils.orden_helpers import preparar_tratamientos_incidencia

logger = logging.getLogger(__name__)


def generar_acta_pdf(request, id_acta):
    """
    Genera PDF de Acta de Salida
    NOTA: Función incompleta en el original - requiere implementación
    """
    acta = ActaSalida.objects.select_related('idFormato').get(idActa=id_acta)
    equipos_asignados = AsignacionEquipo.objects.filter(idActa=acta).select_related(
        'idEquipoInformatico__idModelo__idMarca',
        'idEquipoInformatico__idTipoEquipo'
    )
    
    # TODO: Implementar generación de PDF
    # Por ahora retorna mensaje de no implementado
    messages.warning(request, 'Generación de PDF de Acta de Salida pendiente de implementación')
    return redirect('listar_actasalida')


@login_required
def generar_nota_recepcion_pdf(request, id_recepcion):
    """
    Genera PDF de Nota de Recepción y lo sube a Cloudinary
    Envía email con link público al personal que envía y al jefe
    """
    try:
        recepcion = get_object_or_404(
            RecepcionEquipo.objects.select_related(
                'idDocumento__idTipoDocumento',
                'idPersonalEnvia__idCargo',
                'idPersonalEnvia__idArea',
                'idPersonalJefe__idCargo',
                'idPersonalJefe__idArea',
                'idPersonalReceptor__idCargo',
                'idPersonalReceptor__idArea',
                'idEstablecimiento__idMicroRed'
            ).prefetch_related(
                'detalles__idEquipoInformatico__idTipoEquipo',
                'detalles__idEquipoInformatico__idModelo__idMarca',
                'detalles__idIncidencia__idCategoria'
            ),
            pk=id_recepcion
        )
        
        # Agrupar detalles por equipo
        equipos_agrupados = defaultdict(list)
        for detalle in recepcion.detalles.all():
            equipos_agrupados[detalle.idEquipoInformatico].append(detalle)

        equipos_dict = dict(equipos_agrupados)
        # Logo empaquetado en static para evitar depender de MEDIA en producción
        logo_url = request.build_absolute_uri(static('img/LogoRedSalud.jpeg'))

        contexto = {
            'recepcion': recepcion,
            'equipos_agrupados': equipos_dict,
            'fecha_actual': datetime.now(),
            'total_incidencias': recepcion.detalles.count(),
            'total_equipos': len(equipos_dict),
            'logo_url': logo_url,
            'usuario_actual': _datos_usuario_actual(request),
        }

        # Generar PDF y subir a Cloudinary
        nombre_archivo = f"Nota_Recepcion_{recepcion.CodigoRecepcion}.pdf"
        nombre_cloudinary = f"nota_recepcion_{recepcion.CodigoRecepcion}.pdf"
        
        response, url_publica = generar_pdf_con_cloudinary(
            'pdf_nota_recepcion.html', 
            contexto, 
            nombre_archivo, 
            inline=True,
            carpeta_cloudinary='notas_recepcion',
            nombre_cloudinary=nombre_cloudinary
        )
        
        # Guardar URL en la base de datos
        if url_publica:
            recepcion.url_pdf_recepcion = url_publica
            recepcion.save(update_fields=['url_pdf_recepcion'])
            url_completa = request.build_absolute_uri(url_publica)
            messages.success(
                request, 
                f'📄 Nota de recepción generada. Link público: {url_completa}', 
                extra_tags='cloudinary'
            )
            
            # Enviar email corporativo
            try:
                emails_destino = []
                nombres_destinatarios = []
                
                # Personal que envía
                if recepcion.idPersonalEnvia:
                    personal = recepcion.idPersonalEnvia
                    if personal.Correo and '@' in personal.Correo:
                        emails_destino.append(personal.Correo)
                        nombres_destinatarios.append(personal.nombres_completos)
                
                # Jefe de establecimiento
                if recepcion.idPersonalJefe:
                    jefe = recepcion.idPersonalJefe
                    if jefe.Correo and '@' in jefe.Correo and jefe.Correo not in emails_destino:
                        emails_destino.append(jefe.Correo)
                        nombres_destinatarios.append(jefe.nombres_completos)
                
                # Correo de emergencia
                if recepcion.correoEmergencia and '@' in recepcion.correoEmergencia:
                    correo_emergencia = recepcion.correoEmergencia.strip()
                    if correo_emergencia not in emails_destino:
                        emails_destino.append(correo_emergencia)
                        nombres_destinatarios.append('Contacto de emergencia')
                
                if emails_destino:
                    datos_documento = {
                        'destinatario': nombres_destinatarios[0] if nombres_destinatarios else 'Usuario',
                        'codigo': recepcion.CodigoRecepcion,
                        'establecimiento': recepcion.idEstablecimiento.NombreEstablecimiento if recepcion.idEstablecimiento else 'N/A',
                        'fecha': recepcion.fechaDeRecepcion.strftime('%d/%m/%Y') if recepcion.fechaDeRecepcion else 'N/A'
                    }
                    
                    html_message = generar_email_corporativo('nota_recepcion', datos_documento, url_completa)
                    asunto = f'📝 Nota de Recepción {recepcion.CodigoRecepcion} - Red de Salud Trujillo'
                    
                    send_mail(
                        asunto,
                        '',
                        settings.DEFAULT_FROM_EMAIL,
                        emails_destino,
                        fail_silently=True,
                        html_message=html_message,
                    )
                    
                    logger.info(f"Email de recepción enviado a: {', '.join(emails_destino)}")
                else:
                    logger.warning("No se envió email: No hay correos válidos")
                
            except Exception as e:
                logger.error(f"Error al enviar email de recepción: {e}")
        
        return response
        
    except Exception as e:
        logger.error(f"Error al generar PDF de recepción: {str(e)}\n{traceback.format_exc()}")
        messages.error(request, f'❌ Error al generar PDF: {str(e)}')
        return redirect('detalle_recepcion', id_recepcion=id_recepcion)


@login_required
def generar_orden_servicio_pdf(request, id_orden):
    """
    Genera PDF de Orden de Servicio o Acta de Entrega (según estado)
    Si estado es 'devuelto', genera Acta de Entrega
    Para otros estados, genera PDF de Orden de Servicio
    """
    try:
        orden = get_object_or_404(
            OrdenServicio.objects.select_related(
                'idRecepcionEquipo__idEstablecimiento__idMicroRed',
                'idRecepcionEquipo__idPersonalEnvia__idCargo',
                'idRecepcionEquipo__idPersonalJefe__idCargo',
                'idRecepcionEquipo__idEquipoInformatico__idTipoEquipo',
                'idRecepcionEquipo__idEquipoInformatico__idModelo__idMarca',
                'idRecepcionEquipo__idIncidencia__idCategoria',
                'idEstadoDeServicio'
            ).prefetch_related(
                'detalles__idEquipoInformatico__idTipoEquipo',
                'detalles__idEquipoInformatico__idModelo__idMarca',
                'historial_estados__idEstadoAnterior',
                'historial_estados__idEstadoNuevo',
                'historial_estados__idPersonal'
            ),
            pk=id_orden
        )
        
        estado_actual = orden.idEstadoDeServicio.nombreEstadoDeServicio.strip().lower() if orden.idEstadoDeServicio else ''
        logger.debug(f"Generando PDF para Orden: {orden.codigoOrden}, Estado: {estado_actual}")
        
        preparar_tratamientos_incidencia(orden)
        logo_url = request.build_absolute_uri(f"{settings.MEDIA_URL.rstrip('/')}/Logo/LogoRedSalud.jpeg")
        
        # Si está DEVUELTO, generar ACTA DE ENTREGA (case-insensitive)
        if estado_actual == 'devuelto':
            logger.info(f"Generando ACTA DE ENTREGA para orden {orden.codigoOrden}")
            
            contexto = {
                'orden': orden,
                'recepcion': orden.idRecepcionEquipo,
                'fecha_actual': timezone.now(),
                'logo_url': logo_url,
            }
            
            nombre_archivo = f"Acta_Entrega_{orden.codigoOrden}.pdf"
            nombre_cloudinary = f"acta_entrega_{orden.codigoOrden}.pdf"
            
            response, url_publica = generar_pdf_con_cloudinary(
                'pdf_acta_entrega.html', 
                contexto, 
                nombre_archivo, 
                inline=True,
                carpeta_cloudinary='actas_entrega',
                nombre_cloudinary=nombre_cloudinary
            )
            
            if url_publica:
                import time
                timestamp = int(time.time())
                url_con_version = f"{url_publica}?v={timestamp}"
                orden.url_pdf_acta = url_con_version
                orden.save(update_fields=['url_pdf_acta'])
                url_completa = request.build_absolute_uri(url_con_version)
                messages.success(
                    request, 
                    f'📄 Acta de entrega actualizada. Link público: {url_completa}', 
                    extra_tags='cloudinary'
                )
                
                # Enviar email de acta
                try:
                    email_destino = None
                    nombre_destinatario = "Usuario"
                    
                    if orden.idRecepcionEquipo and orden.idRecepcionEquipo.idPersonalEnvia:
                        personal = orden.idRecepcionEquipo.idPersonalEnvia
                        if personal.Correo and '@' in personal.Correo:
                            email_destino = personal.Correo
                            nombre_destinatario = personal.nombres_completos
                    
                    if email_destino:
                        datos_documento = {
                            'destinatario': nombre_destinatario,
                            'codigo': orden.codigoOrden,
                            'establecimiento': orden.idRecepcionEquipo.idEstablecimiento.NombreEstablecimiento if orden.idRecepcionEquipo.idEstablecimiento else 'N/A',
                            'fecha': orden.fechaCreacion.strftime('%d/%m/%Y %H:%M')
                        }
                        
                        html_message = generar_email_corporativo('acta_entrega', datos_documento, url_completa)
                        asunto = f'📋 Acta de Entrega {orden.codigoOrden} - Red de Salud Trujillo'
                        
                        send_mail(
                            asunto,
                            '',
                            settings.DEFAULT_FROM_EMAIL,
                            [email_destino],
                            fail_silently=True,
                            html_message=html_message,
                        )
                        
                        logger.info(f"Email de acta enviado a: {email_destino}")
                    
                except Exception as e:
                    logger.error(f"Error al enviar email de acta: {e}")
            
            return response
        
        # Para otros estados, generar PDF de ORDEN DE SERVICIO
        logger.info(f"Generando PDF de ORDEN DE SERVICIO para {orden.codigoOrden}")
        
        ultimo_historial = orden.historial_estados.order_by('-fechaCambio').first()
        
        contexto = {
            'orden': orden,
            'recepcion': orden.idRecepcionEquipo,
            'fecha_actual': timezone.now(),
            'logo_url': logo_url,
            'ultimo_historial': ultimo_historial,
        }
        
        nombre_archivo = f"Orden_Servicio_{orden.codigoOrden}.pdf"
        nombre_cloudinary = f"orden_servicio_{orden.codigoOrden}.pdf"
        
        response, url_publica = generar_pdf_con_cloudinary(
            'pdf_orden_servicio.html', 
            contexto, 
            nombre_archivo, 
            inline=True,
            carpeta_cloudinary='ordenes_servicio',
            nombre_cloudinary=nombre_cloudinary
        )
        
        if url_publica:
            import time
            timestamp = int(time.time())
            url_con_version = f"{url_publica}?v={timestamp}"
            orden.url_pdf_orden = url_con_version
            orden.save(update_fields=['url_pdf_orden'])
            url_completa = request.build_absolute_uri(url_con_version)
            messages.success(
                request, 
                f'📄 PDF de orden actualizado. Link público: {url_completa}', 
                extra_tags='cloudinary'
            )
            
            # Enviar email de orden
            try:
                email_destino = None
                nombre_destinatario = "Usuario"
                
                if orden.idRecepcionEquipo and orden.idRecepcionEquipo.idPersonalEnvia:
                    personal = orden.idRecepcionEquipo.idPersonalEnvia
                    if personal.Correo and '@' in personal.Correo:
                        email_destino = personal.Correo
                        nombre_destinatario = personal.nombres_completos
                
                if email_destino:
                    datos_documento = {
                        'destinatario': nombre_destinatario,
                        'codigo': orden.codigoOrden,
                        'establecimiento': orden.idRecepcionEquipo.idEstablecimiento.NombreEstablecimiento if orden.idRecepcionEquipo.idEstablecimiento else 'N/A',
                        'estado': orden.idEstadoDeServicio.nombreEstadoDeServicio.upper() if orden.idEstadoDeServicio else 'N/A',
                        'fecha': orden.fechaCreacion.strftime('%d/%m/%Y %H:%M')
                    }
                    
                    html_message = generar_email_corporativo('orden_servicio', datos_documento, url_completa)
                    asunto = f'📄 Orden de Servicio {orden.codigoOrden} - Red de Salud Trujillo'
                    
                    send_mail(
                        asunto,
                        '',
                        settings.DEFAULT_FROM_EMAIL,
                        [email_destino],
                        fail_silently=True,
                        html_message=html_message,
                    )
                    
                    logger.info(f"Email de orden enviado a: {email_destino}")
                
            except Exception as e:
                logger.error(f"Error al enviar email: {e}")
        
        return response
        
    except Exception as e:
        logger.error(f"Error al generar PDF de orden: {str(e)}\n{traceback.format_exc()}")
        messages.error(request, f'❌ Error al generar PDF: {str(e)}')
        return redirect('detalle_orden_servicio', id_orden=id_orden)


# ==================== WRAPPERS PARA SERVICIOS ====================

@login_required
def generar_pdf_orden_cloudinary(request, id_orden):
    """
    Genera PDF de Orden de Servicio usando servicio
    Wrapper limpio que delega a services/pdf_generators.py
    """
    try:
        orden = get_object_or_404(OrdenServicio, pk=id_orden)
        response, url_publica = generar_pdf_orden_servicio(request, orden)
        
        if url_publica:
            enviar_email_pdf_orden(request, orden, url_publica)
        
        return response
        
    except OrdenServicio.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Orden de servicio no encontrada'
        }, status=404)
    except Exception as e:
        logger.error(f"Error generando PDF orden {id_orden}: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
def generar_pdf_acta_cloudinary(request, id_orden):
    """
    Genera PDF de Acta de Entrega usando servicio
    Wrapper limpio que delega a services/pdf_generators.py
    """
    try:
        orden = get_object_or_404(
            OrdenServicio.objects.select_related('idEstadoDeServicio'), 
            pk=id_orden
        )
        
        # Verificar estado DEVUELTO (case-insensitive)
        estado_actual = orden.idEstadoDeServicio.nombreEstadoDeServicio.strip().lower() if orden.idEstadoDeServicio else ''
        if estado_actual != 'devuelto':
            return JsonResponse({
                'success': False,
                'error': 'El acta de entrega solo se genera para órdenes en estado DEVUELTO'
            }, status=400)
        
        response, url_publica = generar_pdf_acta_entrega(request, orden)
        
        if url_publica:
            enviar_email_pdf_acta(request, orden, url_publica)
        
        return response
        
    except Exception as e:
        logger.error(f"Error generando Acta orden {id_orden}: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
def generar_pdf_recepcion_cloudinary(request, id_recepcion):
    """
    Genera PDF de Nota de Recepción usando servicio
    Wrapper limpio que delega a services/pdf_generators.py
    """
    try:
        recepcion = get_object_or_404(RecepcionEquipo, pk=id_recepcion)
        response, url_publica = generar_pdf_nota_recepcion(request, recepcion)
        
        if url_publica:
            enviar_email_pdf_recepcion(request, recepcion, url_publica)
        
        return response
        
    except Exception as e:
        logger.error(f"Error generando PDF Recepción {id_recepcion}: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
def analisis_inteligente_orden(request, id_detalle):
    """
    Análisis de incidencia con IA usando servicio
    Wrapper limpio que delega a services/ai_services.py
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Método no permitido'}, status=405)
    
    resultado = analizar_incidencia_orden(id_detalle)
    
    if resultado['success']:
        return JsonResponse(resultado)
    else:
        return JsonResponse(resultado, status=500)


# ==================== PDFs POR EQUIPO INDIVIDUAL ====================

@login_required
def generar_pdf_equipo(request, id_detalle):
    """
    Genera PDF de Orden de Servicio para UN equipo específico (DetalleOrdenServicio)
    Sube a Cloudinary y guarda URL en detalle.url_pdf_orden
    """
    from ..models import DetalleOrdenServicio, RecepcionEquipoDetalle
    
    detalle = None
    orden_id = None
    
    try:
        detalle = get_object_or_404(
            DetalleOrdenServicio.objects.select_related(
                'idOrdenServicio__idRecepcionEquipo__idEstablecimiento',
                'idOrdenServicio__idRecepcionEquipo__idPersonalEnvia',
                'idOrdenServicio__idRecepcionEquipo__idPersonalJefe',
                'idOrdenServicio__idRecepcionEquipo__idPersonalReceptor',
                'idEquipoInformatico__idTipoEquipo',
                'idEquipoInformatico__idModelo__idMarca',
                'idEstadoDeServicio'
            ),
            pk=id_detalle
        )
        
        # Cargar incidencias manualmente para este detalle
        detalle.incidencias_reportadas = []
        if detalle.idOrdenServicio.idRecepcionEquipo:
            try:
                incidencias = RecepcionEquipoDetalle.objects.filter(
                    idRecepcionEquipo=detalle.idOrdenServicio.idRecepcionEquipo,
                    idEquipoInformatico=detalle.idEquipoInformatico
                ).select_related('idIncidencia__idCategoria')
                
                for inc in incidencias:
                    if inc.idIncidencia:
                        detalle.incidencias_reportadas.append({
                            'categoria': inc.idIncidencia.idCategoria.nombreCategoria if inc.idIncidencia.idCategoria else 'General',
                            'descripcion': inc.idIncidencia.descripcionIncidencia or 'Sin descripción'
                        })
            except Exception as e:
                logger.warning(f'Error cargando incidencias para detalle {id_detalle}: {str(e)}')
                detalle.incidencias_reportadas = []
        
        orden = detalle.idOrdenServicio
        orden_id = orden.idOrdenServicio
        recepcion = orden.idRecepcionEquipo
        recepcion = orden.idRecepcionEquipo
        
        # Logo URL
        logo_url = request.build_absolute_uri(f"{settings.MEDIA_URL.rstrip('/')}/Logo/LogoRedSalud.jpeg")
        
        # Contexto para el PDF (solo este equipo)
        contexto = {
            'orden': orden,
            'recepcion': recepcion,
            'detalle': detalle,
            'equipo': detalle.idEquipoInformatico,
            'estado': detalle.idEstadoDeServicio,
            'fecha_actual': timezone.now(),
            'logo_url': logo_url,
        }
        
        # Nombre del archivo
        equipo_nombre = detalle.idEquipoInformatico.nombreEquipoInformatico.replace(' ', '_')[:30]
        nombre_archivo = f"Orden_{orden.codigoOrden}_{equipo_nombre}.pdf"
        nombre_cloudinary = f"orden_{orden.codigoOrden}_{detalle.idDetalleOrden}.pdf"
        
        # Generar PDF y subir a Cloudinary (overwrite para siempre tener versión actualizada)
        response, url_publica = generar_pdf_con_cloudinary(
            'pdf_orden_equipo.html',  # Nuevo template para equipo individual
            contexto,
            nombre_archivo,
            inline=True,
            carpeta_cloudinary='ordenes_servicio',
            nombre_cloudinary=nombre_cloudinary
        )
        
        # Guardar URL en el detalle con timestamp para evitar caché
        if url_publica:
            import time
            timestamp = int(time.time())
            url_con_version = f"{url_publica}?v={timestamp}"
            detalle.url_pdf_orden = url_con_version
            detalle.save(update_fields=['url_pdf_orden'])
            
            messages.success(
                request,
                f'📄 PDF de orden actualizado para {detalle.idEquipoInformatico.nombreEquipoInformatico}',
                extra_tags='cloudinary'
            )
        
        return response
        
    except Exception as e:
        logger.error(f"Error generando PDF equipo {id_detalle}: {str(e)}")
        messages.error(request, f'Error al generar PDF: {str(e)}')
        if orden_id:
            return redirect('detalle_orden_servicio', id_orden=orden_id)
        else:
            return redirect('listar_ordenes_servicio')


@login_required
def generar_acta_equipo(request, id_detalle):
    """
    Genera PDF de Acta de Entrega para UN equipo específico (DetalleOrdenServicio)
    Solo si el equipo está en estado 'devuelto'
    Sube a Cloudinary y guarda URL en detalle.url_pdf_acta
    """
    from ..models import DetalleOrdenServicio, RecepcionEquipoDetalle
    detalle = None
    orden_id = None
    
    try:
        detalle = get_object_or_404(
            DetalleOrdenServicio.objects.select_related(
                'idOrdenServicio__idRecepcionEquipo__idEstablecimiento',
                'idOrdenServicio__idRecepcionEquipo__idPersonalEnvia__idCargo',
                'idOrdenServicio__idRecepcionEquipo__idPersonalEnvia__idArea',
                'idOrdenServicio__idRecepcionEquipo__idPersonalJefe__idCargo',
                'idOrdenServicio__idRecepcionEquipo__idPersonalReceptor__idCargo',
                'idEquipoInformatico__idTipoEquipo',
                'idEquipoInformatico__idModelo__idMarca',
                'idEstadoDeServicio'
            ),
            pk=id_detalle
        )
        
        # Cargar incidencias manualmente para este detalle
        detalle.incidencias_reportadas = []
        if detalle.idOrdenServicio.idRecepcionEquipo:
            try:
                incidencias = RecepcionEquipoDetalle.objects.filter(
                    idRecepcionEquipo=detalle.idOrdenServicio.idRecepcionEquipo,
                    idEquipoInformatico=detalle.idEquipoInformatico
                ).select_related('idIncidencia__idCategoria')
                
                for inc in incidencias:
                    if inc.idIncidencia:
                        detalle.incidencias_reportadas.append({
                            'categoria': inc.idIncidencia.idCategoria.nombreCategoria if inc.idIncidencia.idCategoria else 'General',
                            'descripcion': inc.idIncidencia.descripcionIncidencia or 'Sin descripción'
                        })
            except Exception as e:
                logger.warning(f'Error cargando incidencias para detalle {id_detalle}: {str(e)}')
                detalle.incidencias_reportadas = []
        
        orden = detalle.idOrdenServicio
        orden_id = orden.idOrdenServicio
        
        # Verificar estado DEVUELTO (case-insensitive)
        estado_actual = detalle.idEstadoDeServicio.nombreEstadoDeServicio.strip().lower() if detalle.idEstadoDeServicio else ''
        if not detalle.idEstadoDeServicio or estado_actual != 'devuelto':
            messages.error(
                request,
                f'⚠️ El acta solo se genera para equipos en estado DEVUELTO. Estado actual: {detalle.idEstadoDeServicio.nombreEstadoDeServicio if detalle.idEstadoDeServicio else "Sin estado"}'
            )
            return redirect('detalle_orden_servicio', id_orden=orden_id)
        
        # Logo URL
        logo_url = request.build_absolute_uri(f"{settings.MEDIA_URL.rstrip('/')}/Logo/LogoRedSalud.jpeg")

        # Usuario autenticado (para firma de entrega)
        usuario_actual = _datos_usuario_actual(request)

        # Personal que entrega: si el usuario autenticado está vinculado a Personal, usarlo; sino, receptor de la recepción
        personal_entrega = None
        personal_entrega_origen = 'usuario'
        if getattr(request, 'user', None) and request.user.is_authenticated:
            personal_model = Personal.objects.filter(user=request.user).select_related('idArea', 'idCargo').first()
            if personal_model:
                personal_entrega = personal_model
            elif usuario_actual:
                personal_entrega = SimpleNamespace(
                    nombres_completos=usuario_actual.get('nombre_completo') or usuario_actual.get('nombre_corto') or '',
                    dni=usuario_actual.get('dni') or '',
                    idArea=None,
                    idCargo=None,
                    Telefono='',
                )
        if not personal_entrega:
            personal_entrega_origen = 'receptor'
            personal_entrega = recepcion.idPersonalReceptor if recepcion else None

        # Personal que recibe el equipo devuelto: si se marcó diferente, usar idPersonalRetorno
        if detalle.idPersonalRetorno and not detalle.mismo_personal_retorno:
            personal_retorno = detalle.idPersonalRetorno
        else:
            personal_retorno = recepcion.idPersonalEnvia if recepcion else None
        
        # Contexto para el PDF (solo este equipo)
        contexto = {
            'orden': orden,
            'recepcion': orden.idRecepcionEquipo,
            'detalle': detalle,
            'equipo': detalle.idEquipoInformatico,
            'fecha_actual': timezone.now(),
            'logo_url': logo_url,
            'personal_entrega': personal_entrega,
            'personal_retorno': personal_retorno,
            'personal_entrega_origen': personal_entrega_origen,
        }
        
        # Nombre del archivo
        equipo_nombre = detalle.idEquipoInformatico.nombreEquipoInformatico.replace(' ', '_')[:30]
        nombre_archivo = f"Acta_{orden.codigoOrden}_{equipo_nombre}.pdf"
        nombre_cloudinary = f"acta_{orden.codigoOrden}_{detalle.idDetalleOrden}.pdf"
        
        # Generar PDF y subir a Cloudinary (FORZAR regeneración sin caché)
        import time
        timestamp = int(time.time())
        nombre_cloudinary_unico = f"acta_{orden.codigoOrden}_{detalle.idDetalleOrden}_{timestamp}.pdf"
        
        response, url_publica = generar_pdf_con_cloudinary(
            'pdf_acta_entrega_equipo.html',
            contexto,
            nombre_archivo,
            inline=True,
            carpeta_cloudinary='actas_entrega',
            nombre_cloudinary=nombre_cloudinary_unico
        )
        
        # Guardar URL directamente (ya tiene timestamp en el nombre)
        if url_publica:
            detalle.url_pdf_acta = url_publica
            detalle.save(update_fields=['url_pdf_acta'])
            
            messages.success(
                request,
                f'📄 Acta de entrega actualizada para {detalle.idEquipoInformatico.nombreEquipoInformatico}',
                extra_tags='cloudinary'
            )
        
        return response
        
    except Exception as e:
        logger.error(f"Error generando Acta equipo {id_detalle}: {str(e)}")
        messages.error(request, f'Error al generar Acta: {str(e)}')
        if orden_id:
            return redirect('detalle_orden_servicio', id_orden=orden_id)
        else:
            return redirect('listar_ordenes_servicio')


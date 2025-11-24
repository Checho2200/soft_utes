"""
Sistema de Notificaciones para UTES
Módulo dedicado al envío de emails y notificaciones

Funciones:
- notificar_cambio_estado_orden(): Envía email cuando cambia estado de orden + regenera PDF
- enviar_email_pdf_orden(): Envía email con link de PDF de orden
- enviar_email_pdf_acta(): Envía email con link de PDF de acta
- enviar_email_pdf_recepcion(): Envía email con link de PDF de recepción
"""

from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import timezone
import logging

from ..pdf_utils import generar_email_corporativo, generar_pdf_con_cloudinary

logger = logging.getLogger(__name__)


def _correo_valido(personal):
    """
    Verifica si el personal tiene un correo válido
    
    Args:
        personal: Instancia de Personal
        
    Returns:
        str: Email válido o None
    """
    if not personal:
        return None
    
    correo = getattr(personal, 'Correo', None)
    if correo and '@' in correo:
        return correo.strip()
    
    return None


def notificar_cambio_estado_orden(request, orden, estado_anterior, estado_nuevo, observaciones, actor=None):
    """
    Envía un correo al personal asociado cuando cambia el estado de la orden
    AHORA CON REGENERACIÓN AUTOMÁTICA DEL PDF EN CLOUDINARY
    
    Args:
        request: Request HTTP
        orden: Instancia de OrdenServicio
        estado_anterior: EstadoDeServicio anterior
        estado_nuevo: EstadoDeServicio nuevo
        observaciones: str con observaciones del cambio
        actor: Personal que realizó el cambio
    """
    try:
        if not orden or not estado_nuevo:
            return

        recepcion = getattr(orden, 'idRecepcionEquipo', None)
        if not recepcion:
            return

        # Obtener estado actual para toda la función
        estado_actual = estado_nuevo.nombreEstadoDeServicio if estado_nuevo else ''

        # ============= 1. REGENERAR PDF CON ESTADO ACTUALIZADO =============
        url_publica = None
        try:
            # IMPORTANTE: Recargar la orden completa desde BD con todas las relaciones
            # para evitar el error "'list' object has no attribute 'select_related'"
            from ..models import OrdenServicio
            
            orden_completa = OrdenServicio.objects.select_related(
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
            ).get(pk=orden.pk)
            
            # Preparar tratamientos
            from ..utils.orden_helpers import preparar_tratamientos_incidencia
            preparar_tratamientos_incidencia(orden_completa)
            
            logo_url = request.build_absolute_uri(f"{settings.MEDIA_URL.rstrip('/')}/Logo/LogoRedSalud.jpeg")
            
            logger.info(f"🔄 Regenerando PDF para orden {orden_completa.codigoOrden} con estado: {estado_actual}")
            
            # Decidir qué PDF generar según el estado (case-insensitive)
            estado_normalizado = estado_actual.strip().lower() if estado_actual else ''
            if estado_normalizado == 'devuelto':
                # Generar ACTA DE ENTREGA
                contexto = {
                    'orden': orden_completa,
                    'recepcion': orden_completa.idRecepcionEquipo,
                    'fecha_actual': timezone.now(),
                    'logo_url': logo_url,
                }
                
                nombre_archivo = f"Acta_Entrega_{orden_completa.codigoOrden}.pdf"
                # Cloudinary sobrescribe automáticamente con overwrite=True
                nombre_cloudinary = f"acta_entrega_{orden_completa.codigoOrden}.pdf"
                template = 'pdf_acta_entrega.html'
                carpeta = 'actas_entrega'
                
                _, url_publica = generar_pdf_con_cloudinary(
                    template, 
                    contexto, 
                    nombre_archivo, 
                    inline=True,
                    carpeta_cloudinary=carpeta,
                    nombre_cloudinary=nombre_cloudinary
                )
                
                if url_publica:
                    # Agregar parámetro de versión para evitar caché del navegador
                    import time
                    version = int(time.time())
                    url_con_version = f"{url_publica}?v={version}"
                    
                    orden.url_pdf_acta = url_con_version
                    orden.save(update_fields=['url_pdf_acta'])
                    logger.info(f"✅ Acta de entrega regenerada en Cloudinary: {url_con_version}")
                else:
                    logger.warning(f"⚠️ No se pudo subir acta a Cloudinary")
            else:
                # Generar ORDEN DE SERVICIO actualizada
                ultimo_historial = orden_completa.historial_estados.order_by('-fechaCambio').first()
                
                contexto = {
                    'orden': orden_completa,
                    'recepcion': orden_completa.idRecepcionEquipo,
                    'fecha_actual': timezone.now(),
                    'logo_url': logo_url,
                    'ultimo_historial': ultimo_historial,
                }
                
                nombre_archivo = f"Orden_Servicio_{orden_completa.codigoOrden}.pdf"
                # Cloudinary sobrescribe automáticamente con overwrite=True
                nombre_cloudinary = f"orden_servicio_{orden_completa.codigoOrden}.pdf"
                template = 'pdf_orden_servicio.html'
                carpeta = 'ordenes_servicio'
                
                _, url_publica = generar_pdf_con_cloudinary(
                    template, 
                    contexto, 
                    nombre_archivo, 
                    inline=True,
                    carpeta_cloudinary=carpeta,
                    nombre_cloudinary=nombre_cloudinary
                )
                
                if url_publica:
                    # Agregar parámetro de versión para evitar caché del navegador
                    import time
                    version = int(time.time())
                    url_con_version = f"{url_publica}?v={version}"
                    
                    orden.url_pdf_orden = url_con_version
                    orden.save(update_fields=['url_pdf_orden'])
                    logger.info(f"✅ PDF orden regenerado en Cloudinary: {url_con_version}")
                else:
                    logger.warning(f"⚠️ No se pudo subir PDF a Cloudinary")
                    
        except Exception as e:
            logger.error(f"❌ Error regenerando PDF: {e}")
            import traceback
            logger.error(traceback.format_exc())
            url_publica = None

        # ============= 2. ENVIAR EMAIL CON LINK DEL PDF =============
        destinos = []
        
        # Correo del personal que envía
        if hasattr(recepcion, 'idPersonalEnvia') and recepcion.idPersonalEnvia:
            correo = _correo_valido(recepcion.idPersonalEnvia)
            if correo and correo not in destinos:
                destinos.append(correo)
        
        # Correo del jefe de establecimiento
        if hasattr(recepcion, 'idPersonalJefe') and recepcion.idPersonalJefe:
            correo = _correo_valido(recepcion.idPersonalJefe)
            if correo and correo not in destinos:
                destinos.append(correo)
        
        # Correo de emergencia
        if hasattr(recepcion, 'correoEmergencia') and recepcion.correoEmergencia:
            correo_emergencia = recepcion.correoEmergencia.strip()
            if correo_emergencia and correo_emergencia not in destinos:
                destinos.append(correo_emergencia)

        if not destinos:
            logger.info(f"No hay destinatarios para notificar cambio de estado en orden {orden.codigoOrden}")
            return

        estado_nuevo_display = estado_nuevo.get_nombreEstadoDeServicio_display()
        estado_anterior_display = estado_anterior.get_nombreEstadoDeServicio_display() if estado_anterior else 'Sin estado previo'

        actor_nombre = getattr(actor, 'nombres_completos', None)
        actor_texto = actor_nombre or 'Sistema UTES 06'

        detalles_url = ''
        try:
            detalles_url = request.build_absolute_uri(
                reverse('detalle_orden_servicio', args=[orden.idOrdenServicio])
            ) if request else ''
        except Exception:
            detalles_url = ''

        # Información del equipo y establecimiento
        equipo_info = ''
        establecimiento_info = ''
        if recepcion.idEquipoInformatico:
            equipo_info = f'{recepcion.idEquipoInformatico.nombreEquipoInformatico}'
            if recepcion.idEquipoInformatico.codigoPatrimonial:
                equipo_info += f' (Cód. Patrimonial: {recepcion.idEquipoInformatico.codigoPatrimonial})'
        
        if recepcion.idEstablecimiento:
            establecimiento_info = recepcion.idEstablecimiento.NombreEstablecimiento
        
        # Construir mensaje HTML corporativo
        datos_documento = {
            'destinatario': destinos[0].split('@')[0].title() if destinos else 'Usuario',
            'codigo': orden.codigoOrden,
            'estado_anterior': estado_anterior_display,
            'estado_nuevo': estado_nuevo_display,
            'establecimiento': establecimiento_info or 'N/A',
            'equipo': equipo_info or 'N/A',
            'observaciones': observaciones or 'Sin observaciones',
            'actor': actor_texto
        }
        
        # Determinar URL del PDF a enviar (prioridad: recién generado > guardado en BD > detalle orden)
        url_pdf_completa = detalles_url  # Fallback por defecto
        
        if url_publica:
            # Si se regeneró el PDF ahora, usar esa URL
            url_pdf_completa = url_publica
            logger.info(f"📎 Usando PDF recién generado: {url_publica}")
        elif estado_actual.strip().lower() == 'devuelto' and orden.url_pdf_acta:
            # Si es DEVUELTO, buscar acta guardada
            url_pdf_completa = orden.url_pdf_acta
            logger.info(f"📎 Usando Acta guardada en BD: {orden.url_pdf_acta}")
        elif orden.url_pdf_orden:
            # Para otros estados, usar orden guardada
            url_pdf_completa = orden.url_pdf_orden
            logger.info(f"📎 Usando Orden guardada en BD: {orden.url_pdf_orden}")
        else:
            logger.warning(f"⚠️ No hay PDF en Cloudinary, usando URL de detalle: {detalles_url}")
        
        # Generar email HTML corporativo
        html_message = generar_email_corporativo('cambio_estado_orden', datos_documento, url_pdf_completa)
        
        asunto = f'🔔 Cambio de Estado: {orden.codigoOrden} → {estado_nuevo_display}'

        # Enviar email HTML
        send_mail(
            asunto,
            f'La orden {orden.codigoOrden} cambió a {estado_nuevo_display}. Ver PDF: {url_pdf_completa}',  # Fallback texto plano
            settings.DEFAULT_FROM_EMAIL,
            destinos,
            fail_silently=True,
            html_message=html_message
        )

        logger.info(f"📧 Notificación enviada a {len(destinos)} destinatario(s) para orden {orden.codigoOrden} con PDF: {url_pdf_completa}")
        
    except Exception as e:
        logger.error(f"Error enviando notificación de cambio de estado: {str(e)}")



def enviar_email_pdf_orden(request, orden, url_publica):
    """
    Envía email con link del PDF de orden de servicio
    
    Args:
        request: Request HTTP
        orden: Instancia de OrdenServicio
        url_publica: URL del PDF en Cloudinary
    """
    try:
        if not url_publica:
            return
        
        # Obtener email del personal que envió el equipo
        email_destino = None
        nombre_destinatario = "Usuario"
        
        if orden.idRecepcionEquipo and orden.idRecepcionEquipo.idPersonalEnvia:
            personal = orden.idRecepcionEquipo.idPersonalEnvia
            if personal.Correo and '@' in personal.Correo:
                email_destino = personal.Correo
                nombre_destinatario = personal.nombres_completos
        
        # Solo enviar si hay un email válido
        if email_destino:
            url_completa = request.build_absolute_uri(url_publica)
            
            # Preparar datos del documento
            datos_documento = {
                'destinatario': nombre_destinatario,
                'codigo': orden.codigoOrden,
                'establecimiento': orden.idRecepcionEquipo.idEstablecimiento.NombreEstablecimiento if orden.idRecepcionEquipo.idEstablecimiento else 'N/A',
                'estado': orden.idEstadoDeServicio.nombreEstadoDeServicio.upper() if orden.idEstadoDeServicio else 'N/A',
                'fecha': orden.fechaCreacion.strftime('%d/%m/%Y %H:%M')
            }
            
            # Generar HTML corporativo
            html_message = generar_email_corporativo('orden_servicio', datos_documento, url_completa)
            
            asunto = f'📄 Orden de Servicio {orden.codigoOrden} - Red de Salud Trujillo'
            
            send_mail(
                asunto,
                '',  # Mensaje en texto plano vacío
                settings.DEFAULT_FROM_EMAIL,
                [email_destino],
                fail_silently=True,
                html_message=html_message,
            )
            
            logger.info(f"Email corporativo de orden enviado a: {email_destino} ({nombre_destinatario})")
        else:
            logger.warning(f"No se envió email para orden {orden.codigoOrden}: Personal sin correo válido")
            
    except Exception as e:
        logger.error(f"Error enviando email de orden: {str(e)}")


def enviar_email_pdf_acta(request, orden, url_publica):
    """
    Envía email con link del PDF de acta de entrega
    
    Args:
        request: Request HTTP
        orden: Instancia de OrdenServicio
        url_publica: URL del PDF en Cloudinary
    """
    try:
        if not url_publica:
            return
        
        # Obtener email del personal que envió el equipo
        email_destino = None
        nombre_destinatario = "Usuario"
        
        if orden.idRecepcionEquipo and orden.idRecepcionEquipo.idPersonalEnvia:
            personal = orden.idRecepcionEquipo.idPersonalEnvia
            if personal.Correo and '@' in personal.Correo:
                email_destino = personal.Correo
                nombre_destinatario = personal.nombres_completos
        
        # Solo enviar si hay un email válido
        if email_destino:
            url_completa = request.build_absolute_uri(url_publica)
            
            # Preparar datos del documento
            datos_documento = {
                'destinatario': nombre_destinatario,
                'codigo': orden.codigoOrden,
                'establecimiento': orden.idRecepcionEquipo.idEstablecimiento.NombreEstablecimiento if orden.idRecepcionEquipo.idEstablecimiento else 'N/A',
                'estado': 'DEVUELTO',
                'fecha': orden.fechaCreacion.strftime('%d/%m/%Y %H:%M')
            }
            
            # Generar HTML corporativo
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
            
            logger.info(f"Email corporativo de acta enviado a: {email_destino} ({nombre_destinatario})")
        else:
            logger.warning(f"No se envió email para acta {orden.codigoOrden}: Personal sin correo válido")
            
    except Exception as e:
        logger.error(f"Error enviando email de acta: {str(e)}")


def enviar_email_pdf_recepcion(request, recepcion, url_publica):
    """
    Envía email con link del PDF de nota de recepción
    
    Args:
        request: Request HTTP
        recepcion: Instancia de RecepcionEquipo
        url_publica: URL del PDF en Cloudinary
    """
    try:
        if not url_publica:
            return
        
        # Obtener emails del personal que envió y del jefe de establecimiento
        emails_destino = []
        nombres_destinatarios = []
        
        # 1. Personal que envía el equipo
        if recepcion.idPersonalEnvia:
            personal = recepcion.idPersonalEnvia
            if personal.Correo and '@' in personal.Correo:
                emails_destino.append(personal.Correo)
                nombres_destinatarios.append(personal.nombres_completos)
        
        # 2. Jefe de establecimiento que autoriza
        if recepcion.idPersonalJefe:
            jefe = recepcion.idPersonalJefe
            if jefe.Correo and '@' in jefe.Correo and jefe.Correo not in emails_destino:
                emails_destino.append(jefe.Correo)
                nombres_destinatarios.append(jefe.nombres_completos)
        
        # Solo enviar si hay al menos un email válido
        if emails_destino:
            url_completa = request.build_absolute_uri(url_publica)
            
            # Preparar datos del documento
            datos_documento = {
                'destinatario': nombres_destinatarios[0] if nombres_destinatarios else 'Usuario',
                'codigo': recepcion.CodigoRecepcion,
                'establecimiento': recepcion.idEstablecimiento.NombreEstablecimiento if recepcion.idEstablecimiento else 'N/A',
                'fecha': recepcion.fechaDeRecepcion.strftime('%d/%m/%Y') if recepcion.fechaDeRecepcion else 'N/A'
            }
            
            # Generar HTML corporativo
            html_message = generar_email_corporativo('nota_recepcion', datos_documento, url_completa)
            
            asunto = f'📝 Nota de Recepción {recepcion.CodigoRecepcion} - Red de Salud Trujillo'
            
            send_mail(
                asunto,
                '',
                settings.DEFAULT_FROM_EMAIL,
                emails_destino,  # Enviar a todos los emails válidos
                fail_silently=True,
                html_message=html_message,
            )
            
            destinatarios_str = ', '.join([f"{email} ({nombre})" for email, nombre in zip(emails_destino, nombres_destinatarios)])
            logger.info(f"Email corporativo de recepción enviado a: {destinatarios_str}")
        else:
            logger.warning(f"No se envió email para recepción {recepcion.CodigoRecepcion}: No hay correos válidos (Personal Envía o Jefe)")
            
    except Exception as e:
        logger.error(f"Error enviando email de recepción: {str(e)}")

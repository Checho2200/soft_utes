"""
Helper functions for email notifications
Centralizes email sending logic for orders and receptions
"""

from django.conf import settings
from django.core.mail import send_mail
import logging

from ..pdf_utils import generar_email_corporativo

logger = logging.getLogger(__name__)


def enviar_emails_orden_actualizada(request, orden):
    """
    Envía emails a jefe, personal que envía y correo emergencia
    cuando se actualiza una orden de servicio.
    Envía un email POR EQUIPO con su PDF específico.
    
    Args:
        request: Request HTTP
        orden: Instancia de OrdenServicio
    """
    try:
        from ..models import DetalleOrdenServicio
        
        recepcion = orden.idRecepcionEquipo
        if not recepcion:
            return
        
        emails_destino = []
        
        # Personal que envía
        if recepcion.idPersonalEnvia and recepcion.idPersonalEnvia.Correo and '@' in recepcion.idPersonalEnvia.Correo:
            emails_destino.append(recepcion.idPersonalEnvia.Correo)
        
        # Jefe de establecimiento
        if recepcion.idPersonalJefe and recepcion.idPersonalJefe.Correo and '@' in recepcion.idPersonalJefe.Correo:
            if recepcion.idPersonalJefe.Correo not in emails_destino:
                emails_destino.append(recepcion.idPersonalJefe.Correo)
        
        # Correo de emergencia
        if recepcion.correoEmergencia and '@' in recepcion.correoEmergencia:
            correo_emergencia = recepcion.correoEmergencia.strip()
            if correo_emergencia not in emails_destino:
                emails_destino.append(correo_emergencia)
        
        if not emails_destino:
            logger.warning(f"No hay correos válidos para orden {orden.codigoOrden}")
            return
        
        # Obtener detalles frescos de la base de datos
        detalles = DetalleOrdenServicio.objects.filter(
            idOrdenServicio=orden
        ).select_related(
            'idEquipoInformatico',
            'idEstadoDeServicio'
        )
        
        # Enviar un email por cada equipo que tenga PDF
        emails_enviados = 0
        for detalle in detalles:
            # Determinar qué PDF enviar
            pdf_url = None
            tipo_doc = None
            
            if detalle.idEstadoDeServicio and detalle.idEstadoDeServicio.nombreEstadoDeServicio.lower() == 'devuelto':
                if detalle.url_pdf_acta:
                    pdf_url = detalle.url_pdf_acta
                    tipo_doc = 'Acta de Entrega'
            
            if not pdf_url and detalle.url_pdf_orden:
                pdf_url = detalle.url_pdf_orden
                tipo_doc = 'PDF de Orden de Servicio'
            
            if not pdf_url:
                continue
            
            # Construir URL completa del PDF
            url_pdf_completa = request.build_absolute_uri(pdf_url) if not pdf_url.startswith('http') else pdf_url
            
            equipo_nombre = detalle.idEquipoInformatico.nombreEquipoInformatico
            equipo_serie = detalle.idEquipoInformatico.numeroSerie or 'Sin serie'
            estado_actual = detalle.idEstadoDeServicio.get_nombreEstadoDeServicio_display() if detalle.idEstadoDeServicio else 'Sin estado'
            
            datos_documento = {
                'destinatario': recepcion.idPersonalEnvia.nombres_completos if recepcion.idPersonalEnvia else 'Usuario',
                'codigo': orden.codigoOrden,
                'establecimiento': recepcion.idEstablecimiento.NombreEstablecimiento if recepcion.idEstablecimiento else 'N/A',
                'fecha': orden.fechaActualizacion.strftime('%d/%m/%Y %H:%M'),
                'equipo': equipo_nombre,
                'serie': equipo_serie,
                'estado': estado_actual,
            }
            
            html_message = generar_email_corporativo('orden_servicio', datos_documento, url_pdf_completa)
            asunto = f'📄 {tipo_doc} - {orden.codigoOrden} - {equipo_nombre} ({equipo_serie}) - Red de Salud Trujillo'
            
            send_mail(
                asunto,
                '',
                settings.DEFAULT_FROM_EMAIL,
                emails_destino,
                fail_silently=True,
                html_message=html_message,
            )
            
            emails_enviados += 1
        
        if emails_enviados > 0:
            logger.info(f"✉️ {emails_enviados} email(s) enviado(s) a {len(emails_destino)} destinatario(s) para orden {orden.codigoOrden}")
        
    except Exception as e:
        logger.error(f"Error enviando emails para orden {orden.codigoOrden}: {str(e)}")

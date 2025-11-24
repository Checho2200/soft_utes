# pdf_utils.py
import os
import logging
from io import BytesIO
from django.conf import settings
from django.http import HttpResponse
from django.template.loader import get_template
from xhtml2pdf import pisa
from PIL import Image

logger = logging.getLogger(__name__)


def link_callback(uri, rel):
    """
    Convierte URIs de archivos estáticos/media a rutas del sistema de archivos.
    Convierte imágenes AVIF a PNG temporalmente si es necesario.
    """
    # Soporte para archivos en MEDIA y STATIC
    if uri.startswith(settings.MEDIA_URL):
        path = os.path.join(settings.MEDIA_ROOT, uri.replace(settings.MEDIA_URL, ""))
    elif uri.startswith(settings.STATIC_URL):
        path = os.path.join(settings.STATIC_ROOT, uri.replace(settings.STATIC_URL, ""))
    elif uri.startswith('file://'):
        path = uri.replace('file://', '')
    else:
        return uri

    # Normalizar la ruta
    path = os.path.normpath(path)
    
    if not os.path.isfile(path):
        return uri
    
    # Si es AVIF, convertir a PNG temporalmente
    if path.lower().endswith('.avif'):
        try:
            png_path = path.rsplit('.', 1)[0] + '_temp.png'
            if not os.path.exists(png_path):
                img = Image.open(path)
                img = img.convert('RGB')
                img.save(png_path, 'PNG')
            return png_path
        except Exception as e:
            print(f"Error convirtiendo AVIF a PNG: {e}")
            return uri
    
    return path


def generar_pdf(nombre_template, contexto=None, nombre_archivo="documento.pdf", inline=False):
    contexto = contexto or {}
    template = get_template(nombre_template)
    html = template.render(contexto)
    result = BytesIO()

    # Convertir HTML a PDF
    pdf = pisa.pisaDocument(
        BytesIO(html.encode("UTF-8")), dest=result, link_callback=link_callback
    )

    if not pdf.err:
        response = HttpResponse(result.getvalue(), content_type='application/pdf')
        disposition_type = 'inline' if inline else 'attachment'
        response['Content-Disposition'] = f'{disposition_type}; filename="{nombre_archivo}"'
        return response
    return HttpResponse('Error al generar el PDF', status=500)


def generar_email_corporativo(tipo_documento, datos_documento, url_pdf):
    """
    Genera el HTML corporativo para emails de notificación.
    
    Args:
        tipo_documento: 'orden_servicio', 'acta_entrega', 'nota_recepcion' o 'cambio_estado_orden'
        datos_documento: dict con información del documento
        url_pdf: URL pública del PDF en Cloudinary
    
    Returns:
        str: HTML del email formateado
    """
    # Mapeo de iconos y títulos
    configs = {
        'orden_servicio': {
            'titulo': 'Orden de Servicio',
            'icono': '📄',
            'color': '#0066CC'
        },
        'acta_entrega': {
            'titulo': 'Acta de Entrega',
            'icono': '📋',
            'color': '#28A745'
        },
        'nota_recepcion': {
            'titulo': 'Nota de Recepción',
            'icono': '📝',
            'color': '#DC3545'
        },
        'cambio_estado_orden': {
            'titulo': 'Cambio de Estado',
            'icono': '🔔',
            'color': '#FF6B00'
        }
    }
    
    config = configs.get(tipo_documento, configs['orden_servicio'])
    
    html = f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{config['titulo']}</title>
    </head>
    <body style="margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f4f4;">
        <table width="100%" cellpadding="0" cellspacing="0" style="background-color: #f4f4f4; padding: 20px;">
            <tr>
                <td align="center">
                    <table width="600" cellpadding="0" cellspacing="0" style="background-color: #ffffff; border-radius: 8px; overflow: hidden; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                        <!-- Header -->
                        <tr>
                            <td style="background: linear-gradient(135deg, {config['color']} 0%, {config['color']}dd 100%); padding: 30px 40px; text-align: center;">
                                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 600;">
                                    {config['icono']} {config['titulo']}
                                </h1>
                                <p style="color: #ffffff; margin: 10px 0 0 0; font-size: 14px; opacity: 0.9;">
                                    Red de Salud Trujillo - UTES
                                </p>
                            </td>
                        </tr>
                        
                        <!-- Body -->
                        <tr>
                            <td style="padding: 40px;">
                                <p style="color: #333333; font-size: 16px; line-height: 1.6; margin: 0 0 20px 0;">
                                    Estimado/a <strong>{datos_documento.get('destinatario', 'Usuario')}</strong>,
                                </p>
                                
                                {f'''<p style="color: #555555; font-size: 14px; line-height: 1.6; margin: 0 0 25px 0;">
                                    La <strong>Orden de Servicio {datos_documento.get('codigo', '')}</strong> ha cambiado de estado. El PDF actualizado está disponible para consulta.
                                </p>''' if tipo_documento == 'cambio_estado_orden' else f'''<p style="color: #555555; font-size: 14px; line-height: 1.6; margin: 0 0 25px 0;">
                                    Se ha generado su <strong>{config['titulo']}</strong> y está disponible para consulta en línea.
                                </p>'''}
                                
                                <!-- Info Box -->
                                <table width="100%" cellpadding="0" cellspacing="0" style="background-color: #f8f9fa; border-left: 4px solid {config['color']}; border-radius: 4px; margin-bottom: 25px;">
                                    <tr>
                                        <td style="padding: 20px;">
                                            <table width="100%" cellpadding="5" cellspacing="0">
                                                <tr>
                                                    <td style="color: #666666; font-size: 13px; font-weight: 600; width: 140px;">Código:</td>
                                                    <td style="color: #333333; font-size: 13px;"><strong>{datos_documento.get('codigo', 'N/A')}</strong></td>
                                                </tr>
                                                {f'''<tr>
                                                    <td style="color: #666666; font-size: 13px; font-weight: 600;">Estado Anterior:</td>
                                                    <td style="color: #333333; font-size: 13px;">{datos_documento.get('estado_anterior', 'N/A')}</td>
                                                </tr>''' if tipo_documento == 'cambio_estado_orden' and datos_documento.get('estado_anterior') else ''}
                                                {f'''<tr>
                                                    <td style="color: #666666; font-size: 13px; font-weight: 600;">Estado Nuevo:</td>
                                                    <td style="color: #333333; font-size: 13px;"><span style="background-color: {config['color']}20; color: {config['color']}; padding: 2px 8px; border-radius: 3px; font-weight: 600;">{datos_documento.get('estado_nuevo', 'N/A')}</span></td>
                                                </tr>''' if tipo_documento == 'cambio_estado_orden' else ''}
                                                {f'''<tr>
                                                    <td style="color: #666666; font-size: 13px; font-weight: 600;">Establecimiento:</td>
                                                    <td style="color: #333333; font-size: 13px;">{datos_documento.get('establecimiento', 'N/A')}</td>
                                                </tr>''' if datos_documento.get('establecimiento') else ''}
                                                {f'''<tr>
                                                    <td style="color: #666666; font-size: 13px; font-weight: 600;">Equipo:</td>
                                                    <td style="color: #333333; font-size: 13px;">{datos_documento.get('equipo', 'N/A')}</td>
                                                </tr>''' if tipo_documento == 'cambio_estado_orden' and datos_documento.get('equipo') else ''}
                                                {f'''<tr>
                                                    <td style="color: #666666; font-size: 13px; font-weight: 600;">Estado:</td>
                                                    <td style="color: #333333; font-size: 13px;"><span style="background-color: {config['color']}20; color: {config['color']}; padding: 2px 8px; border-radius: 3px; font-weight: 600;">{datos_documento.get('estado', 'N/A')}</span></td>
                                                </tr>''' if tipo_documento != 'cambio_estado_orden' and datos_documento.get('estado') else ''}
                                                {f'''<tr>
                                                    <td style="color: #666666; font-size: 13px; font-weight: 600;">Observaciones:</td>
                                                    <td style="color: #333333; font-size: 13px;">{datos_documento.get('observaciones', 'Sin observaciones')}</td>
                                                </tr>''' if tipo_documento == 'cambio_estado_orden' else ''}
                                                {f'''<tr>
                                                    <td style="color: #666666; font-size: 13px; font-weight: 600;">Registrado por:</td>
                                                    <td style="color: #333333; font-size: 13px;">{datos_documento.get('actor', 'Sistema')}</td>
                                                </tr>''' if tipo_documento == 'cambio_estado_orden' else f'''<tr>
                                                    <td style="color: #666666; font-size: 13px; font-weight: 600;">Fecha:</td>
                                                    <td style="color: #333333; font-size: 13px;">{datos_documento.get('fecha', 'N/A')}</td>
                                                </tr>'''}
                                            </table>
                                        </td>
                                    </tr>
                                </table>
                                
                                <!-- CTA Button -->
                                <table width="100%" cellpadding="0" cellspacing="0" style="margin: 30px 0;">
                                    <tr>
                                        <td align="center">
                                            <a href="{url_pdf}" style="display: inline-block; background-color: {config['color']}; color: #ffffff; text-decoration: none; padding: 14px 40px; border-radius: 6px; font-size: 16px; font-weight: 600; box-shadow: 0 2px 4px rgba(0,0,0,0.2);">
                                                {f'Ver PDF Actualizado' if tipo_documento == 'cambio_estado_orden' else 'Ver Documento PDF'}
                                            </a>
                                        </td>
                                    </tr>
                                </table>
                                
                                <p style="color: #999999; font-size: 12px; line-height: 1.5; margin: 25px 0 0 0; padding-top: 20px; border-top: 1px solid #eeeeee;">
                                    <strong>Nota:</strong> Este enlace es válido y puede ser compartido con las personas autorizadas. El documento permanecerá disponible en nuestros servidores.
                                </p>
                            </td>
                        </tr>
                        
                        <!-- Footer -->
                        <tr>
                            <td style="background-color: #f8f9fa; padding: 25px 40px; text-align: center; border-top: 1px solid #eeeeee;">
                                <p style="color: #666666; font-size: 12px; margin: 0 0 8px 0;">
                                    <strong>Unidad de Tecnologías de la Información</strong>
                                </p>
                                <p style="color: #999999; font-size: 11px; margin: 0;">
                                    Red de Salud Trujillo<br>
                                    Este es un correo automático, por favor no responder.
                                </p>
                            </td>
                        </tr>
                    </table>
                </td>
            </tr>
        </table>
    </body>
    </html>
    """
    
    return html


def generar_pdf_con_cloudinary(nombre_template, contexto=None, nombre_archivo="documento.pdf", inline=False, carpeta_cloudinary=None, nombre_cloudinary=None):
    """
    Genera un PDF y lo sube automáticamente a Cloudinary.
    Retorna: (HttpResponse, url_publica_cloudinary)
    """
    import tempfile
    subir_pdf = None
    try:
        from .services.cloudinary_service import subir_pdf as subir_pdf_func
        subir_pdf = subir_pdf_func
    except ModuleNotFoundError:
        logger.error("Cloudinary no está instalado; se generará el PDF sin subirlo.")
        subir_pdf = None
    
    contexto = contexto or {}
    template = get_template(nombre_template)
    html = template.render(contexto)
    
    # Crear archivo temporal para el PDF
    with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf', mode='wb') as tmp_file:
        pdf_result = BytesIO()
        
        # Convertir HTML a PDF
        pdf = pisa.pisaDocument(
            BytesIO(html.encode("UTF-8")), dest=pdf_result, link_callback=link_callback
        )
        
        if pdf.err:
            return HttpResponse('Error al generar el PDF', status=500), None
        
        # Guardar en archivo temporal
        pdf_bytes = pdf_result.getvalue()
        tmp_file.write(pdf_bytes)
        tmp_path = tmp_file.name
    
    # Subir a Cloudinary
    url_publica = None
    if carpeta_cloudinary and nombre_cloudinary and subir_pdf:
        try:
            url_publica = subir_pdf(tmp_path, nombre_cloudinary, carpeta_cloudinary)
            print(f"✅ PDF subido a Cloudinary: {url_publica}\n")
        except Exception as e:
            print(f"⚠️ Error al subir a Cloudinary: {e}\n")
    
    # Eliminar archivo temporal
    try:
        import os
        os.unlink(tmp_path)
    except:
        pass
    
    # Retornar respuesta HTTP
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    disposition_type = 'inline' if inline else 'attachment'
    response['Content-Disposition'] = f'{disposition_type}; filename="{nombre_archivo}"'
    
    return response, url_publica


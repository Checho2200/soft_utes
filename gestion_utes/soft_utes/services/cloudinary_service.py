"""
Servicio de almacenamiento en Cloudinary para UTES
Módulo especializado en gestión de archivos PDF en la nube

Funciones principales:
- subir_pdf(): Sube PDF y retorna URL pública
- eliminar_pdf(): Elimina archivo de Cloudinary
- obtener_url(): Genera URL de archivo existente
"""

import cloudinary
import cloudinary.uploader
import cloudinary.api
from django.conf import settings
import os
import logging

logger = logging.getLogger(__name__)


def _inicializar_cloudinary():
    """
    Inicializa configuración de Cloudinary (uso interno)
    
    Returns:
        bool: True si configuración exitosa
    """
    try:
        if not hasattr(settings, 'CLOUDINARY_CLOUD_NAME'):
            logger.error("Faltan credenciales de Cloudinary en settings.py")
            return False
        
        cloudinary.config(
            cloud_name=settings.CLOUDINARY_CLOUD_NAME,
            api_key=settings.CLOUDINARY_API_KEY,
            api_secret=settings.CLOUDINARY_API_SECRET,
            secure=True
        )
        
        return True
        
    except Exception as e:
        logger.error(f"Error inicializando Cloudinary: {e}")
        return False


def subir_pdf(pdf_path, nombre_archivo, carpeta='utes_documentos'):
    """
    Sube archivo PDF a Cloudinary
    
    Args:
        pdf_path (str): Ruta local del PDF
        nombre_archivo (str): Nombre destino (con o sin .pdf)
        carpeta (str): Carpeta en Cloudinary
    
    Returns:
        str: URL pública HTTPS o None si falla
    
    Ejemplo:
        >>> url = subir_pdf('/tmp/orden.pdf', 'orden_OS-001', 'ordenes')
        >>> # https://res.cloudinary.com/.../ordenes/orden_OS-001.pdf
    """
    try:
        # Inicializar si es necesario
        if not cloudinary.config().cloud_name:
            if not _inicializar_cloudinary():
                return None
        
        # Verificar archivo existe
        if not os.path.exists(pdf_path):
            logger.error(f"Archivo no existe: {pdf_path}")
            return None
        
        # Construir public_id (sin extensión .pdf)
        nombre_limpio = nombre_archivo.replace('.pdf', '')
        public_id = f"{carpeta}/{nombre_limpio}"
        
        # Subir a Cloudinary
        resultado = cloudinary.uploader.upload(
            pdf_path,
            resource_type='raw',  # Para PDFs
            public_id=public_id,
            overwrite=True,
            folder=carpeta,
            format='pdf'
        )
        
        url_publica = resultado.get('secure_url')
        
        logger.info(
            f"PDF subido: {nombre_archivo} → {carpeta} "
            f"({resultado.get('bytes', 0) / 1024:.1f}KB)"
        )
        
        return url_publica
        
    except Exception as e:
        logger.error(f"Error subiendo PDF {nombre_archivo}: {e}")
        return None


def eliminar_pdf(nombre_archivo, carpeta='utes_documentos'):
    """
    Elimina PDF de Cloudinary
    
    Args:
        nombre_archivo (str): Nombre del archivo (con o sin .pdf)
        carpeta (str): Carpeta donde está ubicado
    
    Returns:
        bool: True si eliminación exitosa
    """
    try:
        if not cloudinary.config().cloud_name:
            if not _inicializar_cloudinary():
                return False
        
        nombre_limpio = nombre_archivo.replace('.pdf', '')
        public_id = f"{carpeta}/{nombre_limpio}"
        
        resultado = cloudinary.uploader.destroy(
            public_id,
            resource_type='raw'
        )
        
        if resultado.get('result') == 'ok':
            logger.info(f"PDF eliminado: {public_id}")
            return True
        else:
            logger.warning(f"No se pudo eliminar: {resultado}")
            return False
            
    except Exception as e:
        logger.error(f"Error eliminando PDF {nombre_archivo}: {e}")
        return False


def obtener_url(nombre_archivo, carpeta='utes_documentos'):
    """
    Genera URL pública de PDF existente en Cloudinary
    No requiere subir el archivo nuevamente
    
    Args:
        nombre_archivo (str): Nombre del archivo
        carpeta (str): Carpeta donde está
    
    Returns:
        str: URL pública HTTPS
    """
    try:
        if not cloudinary.config().cloud_name:
            if not _inicializar_cloudinary():
                return None
        
        nombre_limpio = nombre_archivo.replace('.pdf', '')
        public_id = f"{carpeta}/{nombre_limpio}"
        
        url = cloudinary.CloudinaryImage(public_id).build_url(
            resource_type='raw',
            format='pdf',
            secure=True
        )
        
        return url
        
    except Exception as e:
        logger.error(f"Error generando URL {nombre_archivo}: {e}")
        return None


def listar_archivos(carpeta='utes_documentos', max_resultados=100):
    """
    Lista archivos PDF en carpeta de Cloudinary
    
    Args:
        carpeta (str): Carpeta a listar
        max_resultados (int): Máximo de archivos a retornar
    
    Returns:
        list: Lista de diccionarios con info de archivos
    """
    try:
        if not cloudinary.config().cloud_name:
            if not _inicializar_cloudinary():
                return []
        
        resultado = cloudinary.api.resources(
            type='upload',
            resource_type='raw',
            prefix=f"{carpeta}/",
            max_results=max_resultados
        )
        
        archivos = resultado.get('resources', [])
        
        return [
            {
                'public_id': archivo['public_id'],
                'url': archivo['secure_url'],
                'tamaño_kb': archivo['bytes'] / 1024,
                'fecha': archivo['created_at']
            }
            for archivo in archivos
        ]
        
    except Exception as e:
        logger.error(f"Error listando archivos en {carpeta}: {e}")
        return []


def verificar_configuracion():
    """
    Verifica estado de configuración de Cloudinary
    Útil para debugging y diagnóstico
    
    Returns:
        dict: Estado de la configuración
    """
    try:
        if not cloudinary.config().cloud_name:
            _inicializar_cloudinary()
        
        config = cloudinary.config()
        
        return {
            'configurado': bool(config.cloud_name and config.api_key and config.api_secret),
            'cloud_name': config.cloud_name or 'NO CONFIGURADO',
            'api_key': config.api_key[:10] + '...' if config.api_key else 'NO CONFIGURADO',
            'api_secret': '***' if config.api_secret else 'NO CONFIGURADO'
        }
        
    except Exception as e:
        return {
            'configurado': False,
            'error': str(e)
        }

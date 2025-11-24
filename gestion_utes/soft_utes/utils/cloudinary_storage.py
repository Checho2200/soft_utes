"""
Utilidades para subir archivos PDF a Cloudinary
Sistema UTES - Red de Salud Trujillo

Cloudinary: Servicio de almacenamiento en la nube GRATIS
- 25 GB de almacenamiento/mes
- Sin necesidad de tarjeta de crédito
- URLs públicas permanentes
"""

import cloudinary
import cloudinary.uploader
import cloudinary.api
from django.conf import settings
import os


def inicializar_cloudinary():
    """
    Inicializa la configuración de Cloudinary
    Solo se ejecuta una vez durante la vida de la aplicación
    
    Returns:
        bool: True si se inicializó correctamente, False si hay error
    """
    try:
        # Verificar que existan las credenciales en settings
        if not hasattr(settings, 'CLOUDINARY_CLOUD_NAME'):
            print("⚠️  ADVERTENCIA: Falta CLOUDINARY_CLOUD_NAME en settings.py")
            print("📋 Configura Cloudinary en settings.py:")
            print("   CLOUDINARY_CLOUD_NAME = 'tu-cloud-name'")
            print("   CLOUDINARY_API_KEY = 'tu-api-key'")
            print("   CLOUDINARY_API_SECRET = 'tu-api-secret'")
            return False
        
        # Configurar Cloudinary
        cloudinary.config(
            cloud_name=settings.CLOUDINARY_CLOUD_NAME,
            api_key=settings.CLOUDINARY_API_KEY,
            api_secret=settings.CLOUDINARY_API_SECRET,
            secure=True  # Usar HTTPS
        )
        
        print("✅ Cloudinary configurado correctamente")
        print(f"📁 Cloud Name: {settings.CLOUDINARY_CLOUD_NAME}")
        return True
        
    except Exception as e:
        print(f"❌ Error inicializando Cloudinary: {e}")
        return False


def subir_pdf_cloudinary(pdf_path, nombre_archivo, carpeta='utes_documentos'):
    """
    Sube un archivo PDF a Cloudinary y retorna la URL pública
    
    Args:
        pdf_path (str): Ruta local del archivo PDF a subir
        nombre_archivo (str): Nombre con el que se guardará en Cloudinary
        carpeta (str): Carpeta dentro de Cloudinary (ej: 'ordenes', 'actas', 'recepciones')
    
    Returns:
        str: URL pública del archivo subido, o None si hubo error
    
    Ejemplo:
        >>> url = subir_pdf_cloudinary('/tmp/orden.pdf', 'orden_OS-001', 'ordenes_servicio')
        >>> print(url)
        'https://res.cloudinary.com/tu-cloud/raw/upload/v1234567890/ordenes_servicio/orden_OS-001.pdf'
    """
    try:
        # Inicializar Cloudinary si no está configurado
        if not cloudinary.config().cloud_name:
            if not inicializar_cloudinary():
                return None
        
        # Verificar que el archivo existe
        if not os.path.exists(pdf_path):
            print(f"❌ Error: El archivo {pdf_path} no existe")
            return None
        
        # Construir public_id (identificador único en Cloudinary)
        # Formato: carpeta/nombre_archivo (sin extensión .pdf)
        public_id = f"{carpeta}/{nombre_archivo.replace('.pdf', '')}"
        
        # Subir archivo a Cloudinary
        # resource_type='raw' es para archivos que no son imágenes/videos
        resultado = cloudinary.uploader.upload(
            pdf_path,
            resource_type='raw',  # Para PDFs y otros archivos
            public_id=public_id,
            overwrite=True,  # Sobrescribir si ya existe
            folder=carpeta,
            format='pdf'
        )
        
        # Obtener URL segura (HTTPS)
        url_publica = resultado.get('secure_url')
        
        print(f"✅ PDF subido exitosamente a Cloudinary")
        print(f"📁 Carpeta: {carpeta}")
        print(f"📄 Archivo: {nombre_archivo}")
        print(f"🔗 URL: {url_publica}")
        print(f"📊 Tamaño: {resultado.get('bytes', 0) / 1024:.2f} KB")
        
        return url_publica
        
    except Exception as e:
        print(f"❌ Error subiendo PDF a Cloudinary: {e}")
        print(f"   Archivo: {pdf_path}")
        print(f"   Destino: {carpeta}/{nombre_archivo}")
        return None


def eliminar_pdf_cloudinary(nombre_archivo, carpeta='utes_documentos'):
    """
    Elimina un archivo PDF de Cloudinary
    
    Args:
        nombre_archivo (str): Nombre del archivo a eliminar (sin extensión)
        carpeta (str): Carpeta donde está ubicado el archivo
    
    Returns:
        bool: True si se eliminó correctamente, False si hubo error
    
    Ejemplo:
        >>> eliminar_pdf_cloudinary('orden_OS-001', 'ordenes_servicio')
        True
    """
    try:
        if not cloudinary.config().cloud_name:
            if not inicializar_cloudinary():
                return False
        
        # Construir public_id
        public_id = f"{carpeta}/{nombre_archivo.replace('.pdf', '')}"
        
        # Eliminar archivo (resource_type='raw' para PDFs)
        resultado = cloudinary.uploader.destroy(
            public_id,
            resource_type='raw'
        )
        
        if resultado.get('result') == 'ok':
            print(f"✅ PDF eliminado: {public_id}")
            return True
        else:
            print(f"⚠️  No se pudo eliminar: {resultado}")
            return False
            
    except Exception as e:
        print(f"❌ Error eliminando PDF: {e}")
        return False


def listar_pdfs_cloudinary(carpeta='utes_documentos'):
    """
    Lista todos los archivos en una carpeta específica de Cloudinary
    
    Args:
        carpeta (str): Nombre de la carpeta a listar
    
    Returns:
        list: Lista de diccionarios con información de archivos
    """
    try:
        if not cloudinary.config().cloud_name:
            if not inicializar_cloudinary():
                return []
        
        # Obtener recursos de tipo 'raw' (PDFs)
        resultado = cloudinary.api.resources(
            type='upload',
            resource_type='raw',
            prefix=f"{carpeta}/",
            max_results=100
        )
        
        archivos = resultado.get('resources', [])
        print(f"📁 Archivos en '{carpeta}': {len(archivos)}")
        
        # Retornar información útil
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
        print(f"❌ Error listando archivos: {e}")
        return []


def obtener_url_cloudinary(nombre_archivo, carpeta='utes_documentos'):
    """
    Obtiene la URL pública de un PDF ya subido a Cloudinary
    Sin necesidad de volver a subirlo
    
    Args:
        nombre_archivo (str): Nombre del archivo (sin extensión)
        carpeta (str): Carpeta donde está el archivo
    
    Returns:
        str: URL pública del archivo
    
    Ejemplo:
        >>> url = obtener_url_cloudinary('orden_OS-001', 'ordenes_servicio')
        >>> print(url)
        'https://res.cloudinary.com/.../ordenes_servicio/orden_OS-001.pdf'
    """
    try:
        if not cloudinary.config().cloud_name:
            if not inicializar_cloudinary():
                return None
        
        # Construir public_id
        public_id = f"{carpeta}/{nombre_archivo.replace('.pdf', '')}"
        
        # Generar URL (no requiere petición a la API)
        url = cloudinary.CloudinaryImage(public_id).build_url(
            resource_type='raw',
            format='pdf',
            secure=True
        )
        
        return url
        
    except Exception as e:
        print(f"❌ Error generando URL: {e}")
        return None


def verificar_configuracion():
    """
    Verifica que Cloudinary esté correctamente configurado
    Útil para debugging
    
    Returns:
        dict: Diccionario con el estado de la configuración
    """
    try:
        if not cloudinary.config().cloud_name:
            inicializar_cloudinary()
        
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


# Ejemplo de uso al importar el módulo
if __name__ == '__main__':
    # Verificar configuración
    estado = verificar_configuracion()
    print("\n" + "="*60)
    print("ESTADO DE CONFIGURACIÓN CLOUDINARY")
    print("="*60)
    for key, value in estado.items():
        print(f"{key}: {value}")
    print("="*60 + "\n")

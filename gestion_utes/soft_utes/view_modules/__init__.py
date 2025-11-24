"""
Package view_modules - Vistas organizadas por funcionalidad
Separa views.py monolítico en módulos especializados
"""

from .pdf_views import (
    generar_acta_pdf,
    generar_nota_recepcion_pdf,
    generar_orden_servicio_pdf,
    generar_pdf_orden_cloudinary,
    generar_pdf_acta_cloudinary,
    generar_pdf_recepcion_cloudinary,
    analisis_inteligente_orden
)

__all__ = [
    'generar_acta_pdf',
    'generar_nota_recepcion_pdf',
    'generar_orden_servicio_pdf',
    'generar_pdf_orden_cloudinary',
    'generar_pdf_acta_cloudinary',
    'generar_pdf_recepcion_cloudinary',
    'analisis_inteligente_orden',
]


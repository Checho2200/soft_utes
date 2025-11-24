"""
ya no se usa xd


Servicios de Inteligencia Artificial para UTES
Módulo dedicado a funcionalidades con IA (OpenAI)

Funciones:
- analizar_incidencia_orden(): Analiza incidencia y genera diagnóstico, solución y recomendaciones usando IA
"""

from django.conf import settings
from django.shortcuts import get_object_or_404
from django.http import JsonResponse
import logging

logger = logging.getLogger(__name__)


def analizar_incidencia_orden(id_detalle):
    """
    Analiza una incidencia usando OpenAI para generar diagnóstico, solución y recomendaciones
    
    Args:
        id_detalle: ID del DetalleOrdenServicio
        
    Returns:
        dict: {
            'success': bool,
            'diagnostico': str,
            'solucion': str,
            'recomendacion': str,
            'error': str (opcional)
        }
    """
    try:
        from ..models import DetalleOrdenServicio, RecepcionEquipoDetalle
        from openai import OpenAI
        
        detalle = get_object_or_404(
            DetalleOrdenServicio.objects.select_related(
                'idOrdenServicio__idRecepcionEquipo__idDocumento',
                'idEquipoInformatico__idTipoEquipo',
                'idEquipoInformatico__idModelo__idMarca'
            ),
            pk=id_detalle
        )
        
        orden = detalle.idOrdenServicio
        equipo = detalle.idEquipoInformatico
        recepcion = orden.idRecepcionEquipo
        
        # Información del equipo
        tipo_equipo = equipo.idTipoEquipo.nombre if equipo.idTipoEquipo else 'No especificado'
        marca = equipo.idModelo.idMarca.nombreMarca if (equipo.idModelo and equipo.idModelo.idMarca) else 'No especificada'
        modelo = equipo.idModelo.nombreModelo if equipo.idModelo else 'No especificado'
        nombre_equipo = equipo.nombreEquipoInformatico or 'Sin nombre'
        serie = equipo.numeroSerie or 'Sin serie'
        patrimonio = equipo.codigoPatrimonial or 'No asignado'
        
        # Recopilar incidencias
        incidencias_texto = []
        if recepcion:
            detalles_recepcion = RecepcionEquipoDetalle.objects.filter(
                idRecepcionEquipo=recepcion, idEquipoInformatico=equipo
            ).select_related('idIncidencia__idCategoria')
            
            for det_rec in detalles_recepcion:
                if det_rec.idIncidencia:
                    inc = det_rec.idIncidencia
                    categoria = inc.idCategoria.nombreCategoria if inc.idCategoria else "General"
                    descripcion = inc.descripcionIncidencia or "Sin descripción detallada"
                    incidencias_texto.append(f"• {categoria}: {descripcion}")
        
        asunto_documento = recepcion.idDocumento.asuntoDocumento if (recepcion and recepcion.idDocumento) else ""
        observaciones_orden = orden.observaciones or ""
        
        # Construir contexto
        contexto_equipo = f"""INFORMACIÓN DEL EQUIPO:
Tipo: {tipo_equipo}
Marca: {marca}
Modelo: {modelo}
Nombre: {nombre_equipo}
Número de Serie: {serie}
Código Patrimonial: {patrimonio}

INCIDENCIAS REPORTADAS:
{chr(10).join(incidencias_texto) if incidencias_texto else '• No se reportaron incidencias específicas'}

ASUNTO DEL DOCUMENTO:
{asunto_documento if asunto_documento else 'Sin asunto especificado'}

OBSERVACIONES TÉCNICAS:
{observaciones_orden if observaciones_orden else 'Sin observaciones adicionales'}
"""
        
        # Llamar a OpenAI
        client = OpenAI(api_key=settings.OPENAI_API_KEY)
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": """Eres técnico de soporte técnico. Analiza la incidencia y responde en 3 párrafos breves:

DIAGNÓSTICO: Causa raíz identificada. 1-2 oraciones técnicas.
SOLUCIÓN: Acción ejecutada para resolver. 1-2 oraciones directas.
RECOMENDACIÓN: Medida preventiva específica. 1 oración.

Ejemplo para "CPU no enciende":
DIAGNÓSTICO:
Se realizó descarte con otra fuente de poder, logrando encender con normalidad.

SOLUCIÓN:
Se cambió la fuente de poder y se asignó pila nueva de 3V.

RECOMENDACIÓN:
Usar UPS o estabilizador de corriente de 400W mínimo.

Reglas: Directo, sin viñetas, sin asteriscos, sin explicaciones largas."""
                },
                {
                    "role": "user",
                    "content": f"Analiza:\n\n{contexto_equipo}"
                }
            ],
            temperature=0.4,
            max_tokens=250
        )
        
        analisis_completo = response.choices[0].message.content.strip()
        
        # Parsear respuesta
        diagnostico = ""
        solucion = ""
        recomendaciones = ""
        
        lineas = analisis_completo.split('\n')
        seccion_actual = None
        buffer_lineas = []
        
        for linea in lineas:
            linea_limpia = linea.strip()
            linea_lower = linea_limpia.lower()
            
            if any(palabra in linea_lower for palabra in ['diagnóstico', 'diagnostico']):
                if buffer_lineas and seccion_actual:
                    texto = ' '.join(buffer_lineas).strip()
                    if seccion_actual == 'diagnostico': diagnostico = texto
                    elif seccion_actual == 'solucion': solucion = texto
                    elif seccion_actual == 'recomendaciones': recomendaciones = texto
                seccion_actual = 'diagnostico'
                buffer_lineas = []
                continue
                
            elif 'solución' in linea_lower or 'solucion' in linea_lower:
                if buffer_lineas and seccion_actual:
                    texto = ' '.join(buffer_lineas).strip()
                    if seccion_actual == 'diagnostico': diagnostico = texto
                    elif seccion_actual == 'solucion': solucion = texto
                    elif seccion_actual == 'recomendaciones': recomendaciones = texto
                seccion_actual = 'solucion'
                buffer_lineas = []
                continue
                
            elif 'recomendación' in linea_lower or 'recomendacion' in linea_lower or 'recomendaciones' in linea_lower:
                if buffer_lineas and seccion_actual:
                    texto = ' '.join(buffer_lineas).strip()
                    if seccion_actual == 'diagnostico': diagnostico = texto
                    elif seccion_actual == 'solucion': solucion = texto
                    elif seccion_actual == 'recomendaciones': recomendaciones = texto
                seccion_actual = 'recomendaciones'
                buffer_lineas = []
                continue
            
            if linea_limpia and seccion_actual:
                buffer_lineas.append(linea_limpia)
        
        # Última sección
        if buffer_lineas and seccion_actual:
            texto = ' '.join(buffer_lineas).strip()
            if seccion_actual == 'diagnostico': diagnostico = texto
            elif seccion_actual == 'solucion': solucion = texto
            elif seccion_actual == 'recomendaciones': recomendaciones = texto
        
        # Fallback: dividir por párrafos
        if not diagnostico or not solucion or not recomendaciones:
            parrafos = [p.strip() for p in analisis_completo.split('\n\n') if p.strip()]
            if len(parrafos) >= 3:
                diagnostico = diagnostico or parrafos[0]
                solucion = solucion or parrafos[1]
                recomendaciones = recomendaciones or parrafos[2]
        
        # Limpiar etiquetas redundantes
        def limpiar_texto(texto):
            if not texto:
                return ""
            import re
            texto = re.sub(r'^(DIAGNÓSTICO|Diagnóstico|DIAGNOSTICO|Diagnostico)\s*:?\s*', '', texto, flags=re.IGNORECASE)
            texto = re.sub(r'^(SOLUCIÓN|Solución|SOLUCION|Solucion)\s*:?\s*', '', texto, flags=re.IGNORECASE)
            texto = re.sub(r'^(RECOMENDACIÓN|Recomendación|RECOMENDACION|Recomendacion|RECOMENDACIONES|Recomendaciones)\s*:?\s*', '', texto, flags=re.IGNORECASE)
            return texto.strip()
        
        diagnostico = limpiar_texto(diagnostico)
        solucion = limpiar_texto(solucion)
        recomendaciones = limpiar_texto(recomendaciones)
        
        # Valores por defecto
        diagnostico = diagnostico if diagnostico else "Problema técnico detectado en el equipo."
        solucion = solucion if solucion else "Se realizaron las correcciones necesarias."
        recomendaciones = recomendaciones if recomendaciones else "Realizar mantenimiento preventivo periódico."
        
        return {
            'success': True,
            'diagnostico': diagnostico,
            'solucion': solucion,
            'recomendacion': recomendaciones
        }
        
    except Exception as e:
        logger.error(f"Error en análisis inteligente: {str(e)}")
        return {
            'success': False,
            'error': f'No se pudo generar el análisis automático. Error: {str(e)}'
        }

import json
import logging
import os
import re
import time
from collections import defaultdict
from types import SimpleNamespace
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Subquery
from .pdf_utils import generar_pdf, generar_pdf_con_cloudinary
from .services.pdf_generators import generar_pdf_orden_servicio, generar_pdf_acta_entrega, generar_pdf_nota_recepcion, _datos_usuario_actual
from .services.notifications import notificar_cambio_estado_orden as notificar_estado, enviar_email_pdf_orden, enviar_email_pdf_acta, enviar_email_pdf_recepcion
from .services.email_helpers import enviar_emails_orden_actualizada
from .utils.personal_helpers import correo_valido, obtener_personal_actor, jefe_cargo_filter, especialista_cargo_filter
from .utils.orden_helpers import preparar_tratamientos_incidencia
from .view_modules.pdf_views import (
    generar_acta_pdf,
    generar_nota_recepcion_pdf,
    generar_orden_servicio_pdf,
    generar_pdf_orden_cloudinary,
    generar_pdf_acta_cloudinary,
    generar_pdf_recepcion_cloudinary,
    analisis_inteligente_orden,
    generar_pdf_equipo,
    generar_acta_equipo,
)
from django.db.models import Q, Count
from django.db import models
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from django.db import IntegrityError
from django.db import transaction
from django.conf import settings
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from .models import (
    ActaSalida, Area, AsignacionEquipo, Cargo, Establecimiento, Formato, Lote, MicroRed, Personal, SubArea, TipoEquipo, Marca, Modelo, EquiposInformatico,
    Componentes, Caracteristicas, ComponenteCaracteristica, TipoComponente,
    TipoDocumento, Documento, Incidencia, Categorias, RecepcionEquipo, RecepcionEquipoDetalle
    , DiagnosticoCatalogo, SolucionCatalogo, RecomendacionCatalogo
)
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse, HttpResponseNotAllowed
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.core.mail import send_mail
from datetime import datetime
from django.utils import timezone
import requests
import requests
from django.db import IntegrityError
from django.views.decorators.http import require_POST, require_GET
from django.views.decorators.cache import never_cache
from django.shortcuts import render


logger = logging.getLogger(__name__)


def _json_no_cache(payload, status=200):
    """
    Helper to send JSON responses with cache disabled so browser always refetches.
    """
    response = JsonResponse(payload, status=status)
    response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response['Pragma'] = 'no-cache'
    response['Expires'] = '0'
    return response


@login_required
def listar_diagnosticos_catalogo(request):
    padres = Incidencia.objects.filter(estado='ACTIVO').select_related('idCategoria')
    buscar = request.GET.get('buscar', '').strip()
    estado = (request.GET.get('estado') or '').strip().upper()
    padre_id = request.GET.get('padre')
    per_page_raw = request.GET.get('per_page', '10')
    page_number = request.GET.get('page')

    try:
        per_page = max(5, min(100, int(per_page_raw)))
    except ValueError:
        per_page = 10

    if request.method == 'POST':
        if 'nombre' in request.POST:
            nombre = request.POST.get('nombre', '').strip()
            incidencia_id = request.POST.get('padre_id')
            if nombre and incidencia_id:
                DiagnosticoCatalogo.objects.create(nombre=nombre, incidencia_id=incidencia_id)
                messages.success(request, 'Diagnóstico creado')
        if request.POST.get('toggle_id'):
            obj = DiagnosticoCatalogo.objects.filter(pk=request.POST.get('toggle_id')).first()
            if obj:
                obj.estado = 'INACTIVO' if obj.estado == 'ACTIVO' else 'ACTIVO'
                obj.save(update_fields=['estado'])
        if request.POST.get('delete_id'):
            DiagnosticoCatalogo.objects.filter(pk=request.POST.get('delete_id')).delete()
        return redirect('listar_diagnosticos_catalogo')

    qs = DiagnosticoCatalogo.objects.select_related('incidencia').order_by('-idDiagnosticoCatalogo')
    if buscar:
        qs = qs.filter(nombre__icontains=buscar)
    if estado in {'ACTIVO', 'INACTIVO'}:
        qs = qs.filter(estado=estado)
    if padre_id:
        qs = qs.filter(incidencia_id=padre_id)

    paginator = Paginator(qs, per_page)
    page_obj = paginator.get_page(page_number)

    items = [
        {
            'id': d.idDiagnosticoCatalogo,
            'nombre': d.nombre,
            'estado': d.estado,
            'padre_nombre': d.incidencia.descripcionIncidencia if d.incidencia else ''
        }
        for d in page_obj
    ]

    query_params = request.GET.copy()
    query_params.pop('page', None)

    return render(request, 'tratamiento_catalogo_list.html', {
        'titulo': 'Catálogo de Diagnósticos',
        'descripcion': 'Diagnósticos predefinidos asociados a incidencias.',
        'padre_label': 'Incidencia',
        'padres': [{'id': p.idIncidencia, 'nombre': p.descripcionIncidencia} for p in padres],
        'padre_seleccionado': padre_id or '',
        'items': items,
        'page_obj': page_obj,
        'paginator': paginator,
        'per_page': per_page,
        'filtros': {
            'buscar': buscar,
            'estado': estado,
            'padre': padre_id or '',
        },
        'query_string': query_params.urlencode(),
    })


@login_required
def listar_soluciones_catalogo(request):
    padres = DiagnosticoCatalogo.objects.filter(estado='ACTIVO')
    buscar = request.GET.get('buscar', '').strip()
    estado = (request.GET.get('estado') or '').strip().upper()
    padre_id = request.GET.get('padre')
    per_page_raw = request.GET.get('per_page', '10')
    page_number = request.GET.get('page')

    try:
        per_page = max(5, min(100, int(per_page_raw)))
    except ValueError:
        per_page = 10

    if request.method == 'POST':
        if 'nombre' in request.POST:
            nombre = request.POST.get('nombre', '').strip()
            diag_id = request.POST.get('padre_id')
            if nombre and diag_id:
                SolucionCatalogo.objects.create(nombre=nombre, diagnostico_id=diag_id)
                messages.success(request, 'Solución creada')
        if request.POST.get('toggle_id'):
            obj = SolucionCatalogo.objects.filter(pk=request.POST.get('toggle_id')).first()
            if obj:
                obj.estado = 'INACTIVO' if obj.estado == 'ACTIVO' else 'ACTIVO'
                obj.save(update_fields=['estado'])
        if request.POST.get('delete_id'):
            SolucionCatalogo.objects.filter(pk=request.POST.get('delete_id')).delete()
        return redirect('listar_soluciones_catalogo')

    qs = SolucionCatalogo.objects.select_related('diagnostico').order_by('-idSolucionCatalogo')
    if buscar:
        qs = qs.filter(nombre__icontains=buscar)
    if estado in {'ACTIVO', 'INACTIVO'}:
        qs = qs.filter(estado=estado)
    if padre_id:
        qs = qs.filter(diagnostico_id=padre_id)

    paginator = Paginator(qs, per_page)
    page_obj = paginator.get_page(page_number)

    items = [
        {
            'id': s.idSolucionCatalogo,
            'nombre': s.nombre,
            'estado': s.estado,
            'padre_nombre': s.diagnostico.nombre if s.diagnostico else ''
        }
        for s in page_obj
    ]

    query_params = request.GET.copy()
    query_params.pop('page', None)

    return render(request, 'tratamiento_catalogo_list.html', {
        'titulo': 'Catálogo de Soluciones',
        'descripcion': 'Soluciones sugeridas para cada diagnóstico.',
        'padre_label': 'Diagnóstico',
        'padres': [{'id': d.idDiagnosticoCatalogo, 'nombre': d.nombre} for d in padres],
        'padre_seleccionado': padre_id or '',
        'items': items,
        'page_obj': page_obj,
        'paginator': paginator,
        'per_page': per_page,
        'filtros': {
            'buscar': buscar,
            'estado': estado,
            'padre': padre_id or '',
        },
        'query_string': query_params.urlencode(),
    })


@login_required
def listar_recomendaciones_catalogo(request):
    padres = SolucionCatalogo.objects.filter(estado='ACTIVO')
    buscar = request.GET.get('buscar', '').strip()
    estado = (request.GET.get('estado') or '').strip().upper()
    padre_id = request.GET.get('padre')
    per_page_raw = request.GET.get('per_page', '10')
    page_number = request.GET.get('page')

    try:
        per_page = max(5, min(100, int(per_page_raw)))
    except ValueError:
        per_page = 10

    if request.method == 'POST':
        if 'nombre' in request.POST:
            nombre = request.POST.get('nombre', '').strip()
            sol_id = request.POST.get('padre_id')
            if nombre and sol_id:
                RecomendacionCatalogo.objects.create(nombre=nombre, solucion_id=sol_id)
                messages.success(request, 'Recomendación creada')
        if request.POST.get('toggle_id'):
            obj = RecomendacionCatalogo.objects.filter(pk=request.POST.get('toggle_id')).first()
            if obj:
                obj.estado = 'INACTIVO' if obj.estado == 'ACTIVO' else 'ACTIVO'
                obj.save(update_fields=['estado'])
        if request.POST.get('delete_id'):
            RecomendacionCatalogo.objects.filter(pk=request.POST.get('delete_id')).delete()
        return redirect('listar_recomendaciones_catalogo')

    qs = RecomendacionCatalogo.objects.select_related('solucion').order_by('-idRecomendacionCatalogo')
    if buscar:
        qs = qs.filter(nombre__icontains=buscar)
    if estado in {'ACTIVO', 'INACTIVO'}:
        qs = qs.filter(estado=estado)
    if padre_id:
        qs = qs.filter(solucion_id=padre_id)

    paginator = Paginator(qs, per_page)
    page_obj = paginator.get_page(page_number)

    items = [
        {
            'id': r.idRecomendacionCatalogo,
            'nombre': r.nombre,
            'estado': r.estado,
            'padre_nombre': r.solucion.nombre if r.solucion else ''
        }
        for r in page_obj
    ]

    query_params = request.GET.copy()
    query_params.pop('page', None)

    return render(request, 'tratamiento_catalogo_list.html', {
        'titulo': 'Catálogo de Recomendaciones',
        'descripcion': 'Recomendaciones preventivas asociadas a cada solución.',
        'padre_label': 'Solución',
        'padres': [{'id': s.idSolucionCatalogo, 'nombre': s.nombre} for s in padres],
        'padre_seleccionado': padre_id or '',
        'items': items,
        'page_obj': page_obj,
        'paginator': paginator,
        'per_page': per_page,
        'filtros': {
            'buscar': buscar,
            'estado': estado,
            'padre': padre_id or '',
        },
        'query_string': query_params.urlencode(),
    })


def _personal_to_dict(persona):
    """Serializa objeto Personal a dict reutilizable."""
    if not persona:
        return {}
    cargo = persona.idCargo.Descripcion if getattr(persona, 'idCargo', None) else ''
    area = persona.idArea.areaNombre if getattr(persona, 'idArea', None) else ''
    return {
        'id': persona.idPersonal,
        'dni': persona.dni,
        'nombres': persona.Nombres,
        'apellidoPaterno': persona.ApellidoPaterno,
        'apellidoMaterno': persona.ApellidoMaterno,
        'cargo': cargo,
        'area': area,
        'telefono': persona.Telefono or '',
        'correo': persona.Correo or '',
        'estado': persona.estado,
        'idCargo': persona.idCargo_id,
        'idArea': persona.idArea_id,
    }


def _extraer_equipos_desde_post(post_data):
    """
    Lee los campos del repeater de equipos enviados en el formulario y
    devuelve (equipos_validos, errores)
    """
    equipos_rows = {}
    row_order = []

    for key in post_data.keys():
        match = re.match(r'equipos\[(?P<row>[^\]]+)\]\[(?P<field>[^\]]+)\](?:\[[^\]]+\])?', key)
        if not match:
            continue

        row_key = match.group('row')
        field = match.group('field')

        if row_key not in equipos_rows:
            equipos_rows[row_key] = {'incidencias': []}
            row_order.append(row_key)

        value = post_data.get(key, '').strip()
        if not value:
            continue

        if field == 'id':
            equipos_rows[row_key]['equipo_id'] = value
        elif field == 'sticker':
            equipos_rows[row_key]['sticker'] = value
        elif field == 'incidencias':
            equipos_rows[row_key]['incidencias'].append(value)

    equipos_validos = []
    errores = []

    if not row_order:
        errores.append('Debe agregar por lo menos un equipo con incidencias.')
        return [], errores

    for idx, row_key in enumerate(row_order, start=1):
        data = equipos_rows.get(row_key, {})
        equipo_id = (data.get('equipo_id') or '').strip()
        sticker = (data.get('sticker') or '').strip()
        incidencias_ids = [inc for inc in data.get('incidencias', []) if inc]

        if not equipo_id:
            errores.append(f'Equipo {idx}: debe seleccionar un equipo informático.')
        if not sticker:
            errores.append(f'Equipo {idx}: debe ingresar el ID del sticker.')
        if not incidencias_ids:
            errores.append(f'Equipo {idx}: debe registrar al menos una incidencia.')

        if equipo_id and sticker and incidencias_ids:
            equipos_validos.append({
                'equipo_id': equipo_id,
                'sticker': sticker,
                'incidencias': incidencias_ids,
            })

    if not equipos_validos and not errores:
        errores.append('Debe completar correctamente los datos de los equipos.')

    ids = [item['equipo_id'] for item in equipos_validos]
    if ids and len(ids) != len(set(ids)):
        errores.append('No puede registrar el mismo equipo informático más de una vez en la recepción.')

    # Validar stickers duplicados dentro de la misma solicitud
    stickers = [item['sticker'] for item in equipos_validos if item.get('sticker')]
    if stickers and len(stickers) != len(set(stickers)):
        errores.append('El ID de sticker no puede repetirse entre los equipos de la recepción.')

    return equipos_validos, errores


@login_required
def logout_view(request):
    logout(request)
    messages.success(request, "Sesión cerrada correctamente.")
    return redirect('login')


def login_view(request):
    error_login = None  # Inicializa la variable de error

    if request.method == 'POST':
        identificador = request.POST.get('usuario', '').strip()
        password = request.POST.get('password', '').strip()

        if not identificador or not password:
            error_login = 'Todos los campos son obligatorios.'
        else:
            user_obj = User.objects.filter(
                Q(username__iexact=identificador) | Q(email__iexact=identificador)
            ).first()

            if not user_obj:
                error_login = 'No existe un usuario con ese identificador.'
            else:
                user = authenticate(request, username=user_obj.username, password=password)

                if user is not None:
                    login(request, user)
                    return redirect('dashboard_admin')
                else:
                    error_login = 'Contraseña incorrecta.'

    return render(request, 'login.html', {'error_login': error_login})

def restablecer_contrasena(request):
    if request.method == 'POST':
        identificador = request.POST.get('usuario')
        nueva = request.POST.get('nueva_contrasena')
        confirmar = request.POST.get('confirmar_contrasena')

        if nueva != confirmar:
            messages.error(request, "Las contraseñas no coinciden.")
            return redirect('login')  

        user = User.objects.filter(username=identificador).first()
        if not user:
            user = User.objects.filter(email=identificador).first()

        if user:
            user.set_password(nueva)
            user.save()
            messages.success(request, "Contraseña actualizada correctamente.")
        else:
            messages.error(request, "No se encontró un usuario con ese identificador.")
        
        return redirect('login')  
    else:
        return redirect('login')

@login_required
def dashboard_admin(request):
    # Configuración de paginación
    items_per_page = 10
    
    # Procesamiento de equipos
    equipos_list = EquiposInformatico.objects.all().order_by('-idEquipoInformatico')
    equipos_page = request.GET.get('equipos_page')
    equipos_paginator = Paginator(equipos_list, items_per_page)
    
    # Procesamiento de componentes
    componentes_list = Componentes.objects.all().order_by('-idComponente')
    componentes_page = request.GET.get('componentes_page')
    componentes_paginator = Paginator(componentes_list, items_per_page)
    
    # Procesamiento de asignaciones
    asignaciones_list = AsignacionEquipo.objects.select_related(
        'idEquipoInformatico', 'idActaSalida'
    ).order_by('-fechaAsignacion')
    asignaciones_page = request.GET.get('asignaciones_page')
    asignaciones_paginator = Paginator(asignaciones_list, items_per_page)
    
    try:
        equipos = equipos_paginator.page(equipos_page) if equipos_page else equipos_paginator.page(1)
    except (PageNotAnInteger, EmptyPage):
        equipos = equipos_paginator.page(1)
    
    try:
        componentes = componentes_paginator.page(componentes_page) if componentes_page else componentes_paginator.page(1)
    except (PageNotAnInteger, EmptyPage):
        componentes = componentes_paginator.page(1)
    
    try:
        asignaciones = asignaciones_paginator.page(asignaciones_page) if asignaciones_page else asignaciones_paginator.page(1)
    except (PageNotAnInteger, EmptyPage):
        asignaciones = asignaciones_paginator.page(1)
    
    context = {
        'equipos_count': equipos_list.count(),
        'componentes_count': componentes_list.count(),
        'asignaciones_count': asignaciones_list.count(),
        'equipos_page': equipos,
        'componentes_page': componentes,
        'asignaciones_page': asignaciones,
    }
    
    return render(request, 'admin_dashboard.html', context)

@login_required
def dashboard_gestor(request):
    # Configuración de paginación
    items_per_page = 10
    
    # Procesamiento de equipos
    equipos_list = EquiposInformatico.objects.all().order_by('-idEquipoInformatico')
    equipos_page = request.GET.get('equipos_page')
    equipos_paginator = Paginator(equipos_list, items_per_page)
    
    # Procesamiento de componentes
    componentes_list = Componentes.objects.all().order_by('-idComponente')
    componentes_page = request.GET.get('componentes_page')
    componentes_paginator = Paginator(componentes_list, items_per_page)
    
    # Procesamiento de asignaciones
    asignaciones_list = AsignacionEquipo.objects.select_related(
        'idEquipoInformatico', 'idActaSalida'
    ).order_by('-fechaAsignacion')
    asignaciones_page = request.GET.get('asignaciones_page')
    asignaciones_paginator = Paginator(asignaciones_list, items_per_page)
    
    try:
        equipos = equipos_paginator.page(equipos_page) if equipos_page else equipos_paginator.page(1)
    except (PageNotAnInteger, EmptyPage):
        equipos = equipos_paginator.page(1)
    
    try:
        componentes = componentes_paginator.page(componentes_page) if componentes_page else componentes_paginator.page(1)
    except (PageNotAnInteger, EmptyPage):
        componentes = componentes_paginator.page(1)
    
    try:
        asignaciones = asignaciones_paginator.page(asignaciones_page) if asignaciones_page else asignaciones_paginator.page(1)
    except (PageNotAnInteger, EmptyPage):
        asignaciones = asignaciones_paginator.page(1)
    
    context = {
        'equipos_count': equipos_list.count(),
        'componentes_count': componentes_list.count(),
        'asignaciones_count': asignaciones_list.count(),
        'equipos_page': equipos,
        'componentes_page': componentes,
        'asignaciones_page': asignaciones,
    }
    return render(request, 'gestor_dashboard.html', context)

# ---------------------- TIPO EQUIPO ----------------------
def tipoequipo_list(request):
    tipos = TipoEquipo.objects.all()
    return render(request, 'tipoequipo_list.html', {'tipos': tipos})

def tipoequipo_create(request):
    if request.method == 'POST':
        nombre = request.POST['nombre']
        estado = request.POST.get('estado', 'ACTIVO')
        TipoEquipo.objects.create(nombre=nombre, estado=estado)
        return redirect('tipoequipo_list')
    return render(request, 'tipoequipo_list.html')

def tipoequipo_update(request, idTipoEquipo):
    tipo = get_object_or_404(TipoEquipo, idTipoEquipo=idTipoEquipo)
    if request.method == 'POST':
        tipo.nombre = request.POST['nombre']
        tipo.estado = request.POST.get('estado', 'ACTIVO')
        tipo.save()
        return redirect('tipoequipo_list')
    return render(request, 'tipoequipo_list.html', {'tipo': tipo})

def tipoequipo_delete(request, idTipoEquipo):
    tipo = get_object_or_404(TipoEquipo, idTipoEquipo=idTipoEquipo)
    tipo.estado = "INACTIVO"
    tipo.save()
    return redirect('tipoequipo_list')

def reactivar_tipoequipo(request, idTipoEquipo):
    tipo = get_object_or_404(TipoEquipo, idTipoEquipo=idTipoEquipo)
    tipo.estado = "ACTIVO"
    tipo.save()
    return redirect('tipoequipo_list')

# ---------------------- MARCA ----------------------
def marca_list(request):
    marcas = Marca.objects.all()
    return render(request, 'marca_list.html', {'marcas': marcas})

def marca_create(request):
    if request.method == 'POST':
        nombre = request.POST['nombreMarca']
        Marca.objects.create(nombreMarca=nombre)
        return redirect('marca_list')
    return render(request, 'marca_list.html')

def marca_update(request, idMarca):
    marca = get_object_or_404(Marca, idMarca=idMarca)
    if request.method == 'POST':
        marca.nombreMarca = request.POST['nombreMarca']
        marca.save()
        return redirect('marca_list')
    return render(request, 'marca_list.html', {'marca': marca})

def marca_delete(request, idMarca):
    marca = get_object_or_404(Marca, idMarca=idMarca)
    marca.estado = "INACTIVO"
    marca.save()
    return redirect('marca_list')

def reactivar_marca(request, id):
    marca = get_object_or_404(Marca, idMarca=id)
    marca.estado = "ACTIVO"
    marca.save()
    return redirect('marca_list')

# ---------------------- MODELO ----------------------
def modelo_list(request):
    modelos = Modelo.objects.select_related('idMarca').all()
    marcas = Marca.objects.filter(estado="ACTIVO")
    return render(request, 'modelo_list.html', {
        'modelos': modelos,
        'marcas': marcas
    })

def modelo_create(request):
    if request.method == 'POST':
        marca = get_object_or_404(Marca, idMarca=request.POST['idMarca'])
        modelo = Modelo(
            idMarca=marca,
            nombreModelo=request.POST['nombreModelo'],
            descripcionModelo=request.POST.get('descripcionModelo', '')
        )
        if 'Imagen' in request.FILES:
            modelo.Imagen = request.FILES['Imagen']
        modelo.save()
        return redirect('modelo_list')
    
    marcas = Marca.objects.all()
    return render(request, 'modelo_list.html', {'marcas': marcas})

def modelo_update(request, idModelo):
    modelo = get_object_or_404(Modelo, idModelo=idModelo)
    if request.method == 'POST':
        modelo.idMarca = get_object_or_404(Marca, idMarca=request.POST['idMarca'])
        modelo.nombreModelo = request.POST['nombreModelo']
        modelo.descripcionModelo = request.POST.get('descripcionModelo', '')
        if 'Imagen' in request.FILES:
            modelo.Imagen = request.FILES['Imagen']
        modelo.save()
        return redirect('modelo_list')
    
    marcas = Marca.objects.all()
    return render(request, 'modelo_list.html', {
        'modelo': modelo,
        'marcas': marcas
    })

def modelo_delete(request, idModelo):
    modelo = get_object_or_404(Modelo, idModelo=idModelo)
    modelo.estado = "INACTIVO"
    modelo.save()
    return redirect('modelo_list')

def reactivar_modelo(request, id):
    modelo = get_object_or_404(Modelo, idModelo=id)
    modelo.estado = "ACTIVO"
    modelo.save()
    return redirect('modelo_list')

# ---------------------- EQUIPOS INFORMATICOS ----------------------
def equipo_list(request):
    equipos = EquiposInformatico.objects.select_related('idTipoEquipo', 'idModelo').all()
    tipos = TipoEquipo.objects.all()
    modelos = Modelo.objects.all()
    return render(request, 'equipo_list.html', {
        'equipos': equipos,
        'tipos': tipos,
        'modelos': modelos
    })

def equipo_detalle(request, idEquipoInformatico):
    equipo = get_object_or_404(EquiposInformatico, idEquipoInformatico=idEquipoInformatico)
    componentes = Componentes.objects.filter(idEquipoInformatico=equipo)
    return render(request, 'detalle_equipo.html', {
        'equipo': equipo,
        'componentes': componentes
    })
def asignar_componentes(request, idEquipoInformatico):
    equipo = get_object_or_404(EquiposInformatico, idEquipoInformatico=idEquipoInformatico)

    if request.method == 'POST':
        componente_id = request.POST.get('componente_id')
        accion = request.POST.get('accion')

        if componente_id and accion:
            componente = get_object_or_404(Componentes, idComponente=componente_id)

            if accion == 'asignar':
                componente.idEquipoInformatico = equipo
                componente.estado = 'ASIGNADO'
            elif accion == 'quitar':
                componente.idEquipoInformatico = None
                componente.estado = 'ACTIVO'

            componente.save()

    buscar_asignados = request.GET.get('buscar_asignados', '')
    buscar_disponibles = request.GET.get('buscar_disponibles', '')

    q_asignados = Q(numeroSerie__icontains=buscar_asignados) | Q(descripcionComponente__icontains=buscar_asignados) | Q(idModelo__nombreModelo__icontains=buscar_asignados) | Q(idModelo__idMarca__nombreMarca__icontains=buscar_asignados)
    q_disponibles = Q(numeroSerie__icontains=buscar_disponibles) | Q(idTipoComponente__nombre__icontains=buscar_disponibles) | Q(descripcionComponente__icontains=buscar_disponibles) | Q(idModelo__nombreModelo__icontains=buscar_disponibles) | Q(idModelo__idMarca__nombreMarca__icontains=buscar_disponibles)

    componentes_asignados = Componentes.objects.filter(
        idEquipoInformatico=equipo,
        estado='ASIGNADO'
    ).filter(q_asignados)

    componentes_disponibles = Componentes.objects.filter(
        estado='ACTIVO'
    ).filter(q_disponibles)

    paginator_asignados = Paginator(componentes_asignados, 10)
    paginator_disponibles = Paginator(componentes_disponibles, 10)

    pagina_asignados = request.GET.get('pagina_asignados')
    pagina_disponibles = request.GET.get('pagina_disponibles')

    componentes_asignados = paginator_asignados.get_page(pagina_asignados)
    componentes_disponibles = paginator_disponibles.get_page(pagina_disponibles)

    return render(request, 'asignacion_componentes.html', {
        'equipo': equipo,
        'componentes_disponibles': componentes_disponibles,
        'componentes_asignados': componentes_asignados,
        'buscar_asignados': buscar_asignados,
        'buscar_disponibles': buscar_disponibles
    })

def equipo_create(request):
    if request.method == 'POST':
        try:
            tipo_id = request.POST.get('idTipoEquipo')
            if not tipo_id:
                return JsonResponse({"error": "Debe seleccionar un tipo de equipo."}, status=400)

            tipo = get_object_or_404(TipoEquipo, idTipoEquipo=tipo_id)
            modelo = get_object_or_404(Modelo, idModelo=request.POST['idModelo']) if request.POST.get('idModelo') else None
            lote = get_object_or_404(Lote, idLote=request.POST['idLote']) if request.POST.get('idLote') else None

            equipo = EquiposInformatico(
                nombreEquipoInformatico=request.POST['nombreEquipoInformatico'],
                idTipoEquipo=tipo,
                idModelo=modelo,
                idLote=lote,
                codigoPatrimonial=request.POST.get('codigoPatrimonial'),
                numeroSerie=request.POST.get('numeroSerie'),
                observacionEquipo=request.POST.get('observacionEquipo', ''),
                descripcionEquipo=request.POST.get('descripcionEquipo'),
                añoGarantia=request.POST.get('añoGarantia') or None,
                estado='ACTIVO'
            )
            equipo.save()

            return JsonResponse({"mensaje": "Equipo creado correctamente", "idEquipo": equipo.idEquipoInformatico})

        except IntegrityError:
            return JsonResponse({"error": "Código patrimonial o número de serie duplicado."}, status=400)
        except Exception as e:
            return JsonResponse({"error": f"Error al crear equipo: {str(e)}"}, status=500)

    tipos = TipoEquipo.objects.all()
    modelos = Modelo.objects.all()
    return render(request, 'equipo_list.html', {
        'tipos': tipos,
        'modelos': modelos,
        'descripciones': EquiposInformatico.Tipo_descripcion
    })

def equipo_update(request, idEquipoInformatico):
    equipo = get_object_or_404(EquiposInformatico, pk=idEquipoInformatico)  # usa pk o asegúrate del nombre exacto

    if request.method == 'POST':
        try:
            codigoPatrimonial = request.POST.get('codigoPatrimonial')
            numeroSerie = request.POST.get('numeroSerie')

            duplicado = EquiposInformatico.objects.filter(
                Q(codigoPatrimonial=codigoPatrimonial) | Q(numeroSerie=numeroSerie)
            ).exclude(pk=idEquipoInformatico).exists()

            if duplicado:
                messages.error(request, '⚠️ Ya existe un equipo con el mismo número de serie o código patrimonial.')
                raise ValueError("Duplicado detectado")

            nombre = request.POST.get('nombreEquipoInformatico')
            tipo = request.POST.get('idTipoEquipo')

            if not nombre or not tipo:
                messages.error(request, '❌ Faltan datos obligatorios.')
                return HttpResponseBadRequest("Faltan campos requeridos.")

            equipo.nombreEquipoInformatico = nombre
            equipo.idTipoEquipo = get_object_or_404(TipoEquipo, pk=tipo)

            modelo_id = request.POST.get('idModelo')
            equipo.idModelo = get_object_or_404(Modelo, pk=modelo_id) if modelo_id else None

            lote_id = request.POST.get('idLote')
            equipo.idLote = get_object_or_404(Lote, pk=lote_id) if lote_id else None

            equipo.codigoPatrimonial = codigoPatrimonial
            equipo.numeroSerie = numeroSerie
            equipo.observacionEquipo = request.POST.get('observacionEquipo', '')
            equipo.descripcionEquipo = request.POST.get('descripcionEquipo', '')
            equipo.añoGarantia = request.POST.get('añoGarantia') or None

            estado = request.POST.get('estado')
            if estado:
                equipo.estado = estado

            equipo.save()
            messages.success(request, '✅ Equipo actualizado exitosamente')
            return redirect('equipo_list')

        except Exception as e:
            print("❌ Error:", e)
            return HttpResponseBadRequest(f"Error: {e}")


def equipo_delete(request, idEquipoInformatico):
    equipo = get_object_or_404(EquiposInformatico, idEquipoInformatico=idEquipoInformatico)
    equipo.estado = 'INACTIVO'
    equipo.save()
    return redirect('equipo_list')

def reactivar_equipo(request, idEquipoInformatico):
    equipo = get_object_or_404(EquiposInformatico, idEquipoInformatico=idEquipoInformatico)
    equipo.estado = 'ACTIVO'
    equipo.save()
    return redirect('equipo_list')

# ---------------------- TIPO COMPONENTE ----------------------
def tipocomponente_list(request):
    tipos = TipoComponente.objects.all()
    return render(request, 'tipocomponente_list.html', {'tipos': tipos})

def tipocomponente_create(request):
    if request.method == 'POST':
        nombre = request.POST['nombre']
        estado = request.POST.get('estado', 'ACTIVO')
        TipoComponente.objects.create(nombre=nombre, estado=estado)
        return redirect('tipocomponente_list')
    return render(request, 'tipocomponente_list.html')

def tipocomponente_update(request, idTipoComponente):
    tipo = get_object_or_404(TipoComponente, idTipoComponente=idTipoComponente)
    if request.method == 'POST':
        tipo.nombre = request.POST['nombre']
        tipo.estado = request.POST.get('estado', 'ACTIVO')
        tipo.save()
        return redirect('tipocomponente_list')
    return render(request, 'tipocomponente_list.html', {'tipo': tipo})

def tipocomponente_delete(request, idTipoComponente):
    tipo = get_object_or_404(TipoComponente, idTipoComponente=idTipoComponente)
    tipo.estado = "INACTIVO"
    tipo.save()
    return redirect('tipocomponente_list')

def reactivar_tipocomponente(request, idTipoComponente):
    tipo = get_object_or_404(TipoComponente, idTipoComponente=idTipoComponente)
    tipo.estado = "ACTIVO"
    tipo.save()
    return redirect('tipocomponente_list')

# ---------------------- CARACTERISTICAS ----------------------
def caracteristica_list(request):
    caracteristicas = Caracteristicas.objects.select_related('idTipoComponente').all()
    tipos = TipoComponente.objects.all()
    return render(request, 'caracteristica_list.html', {
        'caracteristicas': caracteristicas,
        'tipos': tipos
    })

def caracteristica_create(request):
    if request.method == 'POST':
        try:
            tipo = get_object_or_404(TipoComponente, idTipoComponente=request.POST['idTipoComponente'])
            Caracteristicas.objects.create(
                descripcionCaracteristica=request.POST['descripcionCaracteristica'],
                idTipoComponente=tipo
            )
            messages.success(request, 'Característica creada exitosamente')
            return redirect('caracteristica_list')
        except Exception as e:
            messages.error(request, f'Error al crear característica: {str(e)}')
    
    tipos = TipoComponente.objects.all()
    return render(request, 'caracteristica_list.html', {'tipos': tipos})

def caracteristica_update(request, idCaracteristica):
    caracteristica = get_object_or_404(Caracteristicas, idCaracteristica=idCaracteristica)
    if request.method == 'POST':
        try:
            tipo = get_object_or_404(TipoComponente, idTipoComponente=request.POST['idTipoComponente'])
            caracteristica.descripcionCaracteristica = request.POST['descripcionCaracteristica']
            caracteristica.idTipoComponente = tipo
            caracteristica.save()
            messages.success(request, 'Característica actualizada exitosamente')
            return redirect('caracteristica_list')
        except Exception as e:
            messages.error(request, f'Error al actualizar característica: {str(e)}')
    
    tipos = TipoComponente.objects.all()
    return render(request, 'caracteristica_list.html', {
        'caracteristica': caracteristica,
        'tipos': tipos
    })

def caracteristica_delete(request, idCaracteristica):
    caracteristica = get_object_or_404(Caracteristicas, idCaracteristica=idCaracteristica)
    caracteristica.estado = 'INACTIVO'
    caracteristica.save()
    messages.success(request, 'Característica eliminada exitosamente')
    return redirect('caracteristica_list')

def reactivar_caracteristica(request, idCaracteristica):
    caracteristica = get_object_or_404(Caracteristicas, idCaracteristica=idCaracteristica)
    caracteristica.estado = 'ACTIVO'
    caracteristica.save()
    messages.success(request, 'Característica eliminada exitosamente')
    return redirect('caracteristica_list')

# ---------------------- COMPONENTES ----------------------
def componente_list(request):
    tipos = TipoComponente.objects.filter(estado='ACTIVO')
    modelos = Modelo.objects.filter(estado='ACTIVO')

    id_tipo = request.GET.get('idTipoComponente')
    
    componentes = Componentes.objects.select_related('idModelo', 'idTipoComponente')

    if id_tipo:
        componentes = componentes.filter(idTipoComponente_id=id_tipo)

    # Agregar características como JSON a cada componente
    for comp in componentes:
        caracteristicas = ComponenteCaracteristica.objects.filter(idComponente=comp)
        comp.caracteristicas_json = json.dumps({
            f"caracteristica_{c.idCaracteristica.idCaracteristica}": c.valor for c in caracteristicas
        })

    return render(request, 'componente_list.html', {
        'componentes': componentes,
        'modelos': modelos,
        'tipos': tipos,
        'filtro_tipo': id_tipo,
        'descripciones': Componentes.Tipo_descripcion
    })

def componente_create(request):
    if request.method == 'POST':
        try:
            if not request.POST.get('idModelo'):
                raise ValueError("El campo modelo es requerido")
            if not request.POST.get('idTipoComponente'):
                raise ValueError("El tipo de componente es requerido")

            modelo = get_object_or_404(Modelo, idModelo=request.POST['idModelo'])
            tipo = get_object_or_404(TipoComponente, idTipoComponente=request.POST['idTipoComponente'])

            # Buscar o crear lote si viene desde formulario múltiple
            lote = None
            cantidad = request.POST.get('cantidad')
            fecha_adq = request.POST.get('fechaAdquisicion')

            if cantidad and fecha_adq:
                # Reutilizar lote si ya existe uno con mismo modelo, fecha y cantidad
                lote, creado = Lote.objects.get_or_create(
                    cantidad=int(cantidad),
                    idModelo=modelo,
                    fechaAdquisicion=fecha_adq
                )

            componente = Componentes(
                idModelo=modelo,
                idTipoComponente=tipo,
                numeroSerie=request.POST.get('numeroSerie', '').strip(),
                descripcionComponente=request.POST.get('descripcionComponente', 'De Marca'),
                estado='ACTIVO'
            )

            if lote:
                componente.idLote = lote  # solo si tienes este campo en tu modelo

            componente.save()

            # Características comunes
            for key, value in request.POST.items():
                if key.startswith('caracteristica_'):
                    try:
                        carac_id = key.split('_')[1]
                        caracteristica = get_object_or_404(Caracteristicas, idCaracteristica=carac_id)
                        ComponenteCaracteristica.objects.update_or_create(
                            idComponente=componente,
                            idCaracteristica=caracteristica,
                            defaults={'valor': value.strip()}
                        )
                    except Exception as e:
                        print(f"Error al procesar característica {key}: {str(e)}")

            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'ok': "ACTIVO"})

            messages.success(request, 'Componente creado exitosamente')
            return redirect('componente_list')

        except Exception as e:
            mensaje = f'Error al crear componente: {str(e)}'
            print("❌", mensaje)
            print("📤 Datos recibidos:", request.POST)

            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'error': mensaje}, status=500)

            messages.error(request, mensaje)

    modelos = Modelo.objects.all().select_related('idMarca')
    tipos = TipoComponente.objects.all()
    return render(request, 'componente_list.html', {
        'modelos': modelos,
        'tipos': tipos,
        'descripciones': Componentes.Tipo_descripcion
    })

def componente_update(request, idComponente):
    componente = get_object_or_404(Componentes, idComponente=idComponente)

    if request.method == 'POST':
        try:
            modelo = get_object_or_404(Modelo, idModelo=request.POST['idModelo'])
            tipo = get_object_or_404(TipoComponente, idTipoComponente=request.POST['idTipoComponente'])
            
            componente.idModelo = modelo
            componente.idTipoComponente = tipo
            componente.numeroSerie = request.POST.get('numeroSerie', '')
            componente.descripcionComponente = request.POST.get('descripcionComponente', 'De Marca')
         
            componente.save()

            # Actualizar o crear características
            for key, value in request.POST.items():
                if key.startswith('caracteristica_'):
                    carac_id = key.split('_')[1]
                    caracteristica = get_object_or_404(Caracteristicas, idCaracteristica=carac_id)
                    ComponenteCaracteristica.objects.update_or_create(
                        idComponente=componente,
                        idCaracteristica=caracteristica,
                        defaults={'valor': value}
                    )

            messages.success(request, 'Componente actualizado exitosamente')
            return redirect('componente_list')

        except Exception as e:
            messages.error(request, f'Error al actualizar componente: {str(e)}')

    modelos = Modelo.objects.all()
    tipos = TipoComponente.objects.all()

    return render(request, 'componente_list.html', {
        'modelos': modelos,
        'tipos': tipos,
        'descripciones': Componentes.Tipo_descripcion,
        'editando': "ACTIVO",
        'componente': componente,
    })

def componente_delete(request, idComponente):
    componente = get_object_or_404(Componentes, idComponente=idComponente)
    componente.estado = 'INACTIVO'
    componente.save()
    messages.success(request, 'Componente dado de baja exitosamente')
    return redirect('componente_list')

def reactivar_componente(request, idComponente):
    componente = get_object_or_404(Componentes, idComponente=idComponente)
    componente.estado = 'ACTIVO'
    componente.save()
    return redirect('componente_list')

# ---------------------- COMPONENTE-CARACTERISTICA ----------------------
def comp_carac_list(request):
    relaciones = ComponenteCaracteristica.objects.select_related(
        'idComponente', 'idCaracteristica'
    ).all()
    return render(request, 'compcarac_list.html', {'relaciones': relaciones})

def comp_carac_create(request):
    if request.method == 'POST':
        try:
            componente = get_object_or_404(Componentes, idComponente=request.POST.get('idComponente'))
            caracteristica = get_object_or_404(Caracteristicas, idCaracteristica=request.POST.get('idCaracteristica'))
            
            ComponenteCaracteristica.objects.create(
                idComponente=componente,
                idCaracteristica=caracteristica,
                valor=request.POST.get('valor', '')
            )
            messages.success(request, 'Relación componente-característica creada exitosamente')
            return redirect('comp_carac_list')
        except Exception as e:
            messages.error(request, f'Error al crear la relación: {str(e)}')
    
    componentes = Componentes.objects.all()
    caracteristicas = Caracteristicas.objects.all()
    return render(request, 'compcarac_list.html', {
        'componentes': componentes,
        'caracteristicas': caracteristicas
    })

def comp_carac_update(request, idComponenteCaracteristica):
    relacion = get_object_or_404(ComponenteCaracteristica, idComponenteCaracteristica=idComponenteCaracteristica)
    if request.method == 'POST':
        relacion.valor = request.POST['valor']
        relacion.save()
        messages.success(request, 'Valor actualizado exitosamente')
        return redirect('comp_carac_list')
    
    return render(request, 'compcarac_list.html', {'relacion': relacion})

def comp_carac_delete(request, idComponenteCaracteristica):
    relacion = get_object_or_404(ComponenteCaracteristica, idComponenteCaracteristica=idComponenteCaracteristica)
    relacion.delete()
    messages.success(request, 'Relación eliminada exitosamente')
    return redirect('comp_carac_list')

def componente_detalle(request, idComponente):
    componente = get_object_or_404(Componentes, pk=idComponente)
    caracteristicas = ComponenteCaracteristica.objects.filter(idComponente=componente)
    context = {
        'componente': componente,
        'caracteristicas': caracteristicas,
    }
    return render(request, 'detalle_componente.html', context)
# ---------------------- AJAX ----------------------
def caracteristicas_por_tipo(request, tipo_id):
    caracteristicas = Caracteristicas.objects.filter(
        idTipoComponente=tipo_id,
        estado='ACTIVO'
    ).values('idCaracteristica', 'descripcionCaracteristica')
    return JsonResponse(list(caracteristicas), safe=False)


# ---------------------- MICROREDES ----------------------
def listar_microredes(request):
    microredes = MicroRed.objects.all()
    return render(request, 'microred_list.html', {
        'microredes': microredes,
    })


def crear_microred(request):
    if request.method != 'POST':
        return redirect('listar_microredes')

    nombre = (request.POST.get('nombre') or '').strip()
    estado = (request.POST.get('estado') or 'ACTIVO').strip().upper()

    if not nombre:
        messages.error(request, 'Debe ingresar el nombre de la microred.')
        return redirect('listar_microredes')

    if MicroRed.objects.filter(nombreMicroRed__iexact=nombre).exists():
        messages.warning(request, 'Ya existe una microred con el mismo nombre.')
        return redirect('listar_microredes')

    if estado not in {'ACTIVO', 'INACTIVO'}:
        estado = 'ACTIVO'

    MicroRed.objects.create(nombreMicroRed=nombre, estado=estado)
    messages.success(request, 'Microred registrada correctamente.')
    return redirect('listar_microredes')


def editar_microred(request, idMicroRed):
    microred = get_object_or_404(MicroRed, idMicroRed=idMicroRed)

    if request.method != 'POST':
        return redirect('listar_microredes')

    nombre = (request.POST.get('nombre') or '').strip()
    estado = (request.POST.get('estado') or microred.estado).strip().upper()

    if not nombre:
        messages.error(request, 'El nombre de la microred no puede estar vacío.')
        return redirect('listar_microredes')

    if MicroRed.objects.exclude(idMicroRed=microred.idMicroRed).filter(nombreMicroRed__iexact=nombre).exists():
        messages.warning(request, 'Ya existe otra microred con el mismo nombre.')
        return redirect('listar_microredes')

    if estado not in {'ACTIVO', 'INACTIVO'}:
        estado = microred.estado

    microred.nombreMicroRed = nombre
    microred.estado = estado
    microred.save()

    messages.success(request, 'Microred actualizada correctamente.')
    return redirect('listar_microredes')


def eliminar_microred(request, idMicroRed):
    microred = get_object_or_404(MicroRed, idMicroRed=idMicroRed)
    microred.estado = 'INACTIVO'
    microred.save()
    messages.success(request, 'Microred dada de baja correctamente.')
    return redirect('listar_microredes')


def reactivar_microred(request, idMicroRed):
    microred = get_object_or_404(MicroRed, idMicroRed=idMicroRed)
    microred.estado = 'ACTIVO'
    microred.save()
    messages.success(request, 'Microred reactivada correctamente.')
    return redirect('listar_microredes')


# ---------------------- ESTABLECIMIENTO ----------------------
def listar_establecimientos(request):
    establecimientos = Establecimiento.objects.select_related('idMicroRed').all()
    microredes_activas = MicroRed.objects.filter(estado='ACTIVO')
    return render(request, 'establecimiento_list.html', {
        'establecimientos': establecimientos,
        'microredes': microredes_activas,
    })


def crear_establecimiento(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Método no permitido'}, status=405)

    nombre = (request.POST.get('nombre') or '').strip()
    microred_id = (request.POST.get('idMicroRed') or '').strip()
    estado = (request.POST.get('estado') or 'ACTIVO').strip().upper()

    if not nombre:
        return JsonResponse({'error': 'Debe ingresar el nombre del establecimiento'}, status=400)

    if Establecimiento.objects.filter(NombreEstablecimiento__iexact=nombre).exists():
        return JsonResponse({'error': 'Ya existe un establecimiento con el mismo nombre'}, status=400)

    microred = None
    if microred_id:
        try:
            microred = MicroRed.objects.get(idMicroRed=microred_id)
        except MicroRed.DoesNotExist:
            return JsonResponse({'error': 'La microred seleccionada no existe'}, status=400)

    if estado not in {'ACTIVO', 'INACTIVO'}:
        estado = 'ACTIVO'

    establecimiento = Establecimiento.objects.create(
        NombreEstablecimiento=nombre,
        idMicroRed=microred,
        estado=estado
    )
    
    return JsonResponse({
        'success': True,
        'id': establecimiento.idEstablecimiento,
        'nombre': establecimiento.NombreEstablecimiento,
        'microred': microred.nombreMicroRed if microred else 'N/A',
        'estado': establecimiento.estado
    })


def editar_establecimiento(request, id):
    establecimiento = get_object_or_404(Establecimiento, idEstablecimiento=id)

    if request.method != 'POST':
        return redirect('listar_establecimientos')

    nombre = (request.POST.get('nombre') or '').strip()
    microred_id = (request.POST.get('idMicroRed') or '').strip()
    estado = (request.POST.get('estado') or establecimiento.estado).strip().upper()

    if not nombre:
        messages.error(request, 'El nombre del establecimiento no puede estar vacío.')
        return redirect('listar_establecimientos')

    if Establecimiento.objects.exclude(idEstablecimiento=establecimiento.idEstablecimiento).filter(NombreEstablecimiento__iexact=nombre).exists():
        messages.warning(request, 'Ya existe otro establecimiento con el mismo nombre.')
        return redirect('listar_establecimientos')

    microred = None
    if microred_id:
        try:
            microred = MicroRed.objects.get(idMicroRed=microred_id)
        except MicroRed.DoesNotExist:
            messages.error(request, 'La microred seleccionada no existe.')
            return redirect('listar_establecimientos')

    if estado not in {'ACTIVO', 'INACTIVO'}:
        estado = establecimiento.estado

    establecimiento.NombreEstablecimiento = nombre
    establecimiento.idMicroRed = microred
    establecimiento.estado = estado
    establecimiento.save()

    messages.success(request, 'Establecimiento actualizado correctamente.')
    return redirect('listar_establecimientos')


def eliminar_establecimiento(request, id):
    establecimiento = get_object_or_404(Establecimiento, idEstablecimiento=id)
    establecimiento.estado = 'INACTIVO'
    establecimiento.save()
    messages.success(request, 'Establecimiento dado de baja correctamente.')
    return redirect('listar_establecimientos')


def reactivar_establecimiento(request, id):
    establecimiento = get_object_or_404(Establecimiento, idEstablecimiento=id)
    establecimiento.estado = 'ACTIVO'
    establecimiento.save()
    messages.success(request, 'Establecimiento reactivado correctamente.')
    return redirect('listar_establecimientos')

# ---------------------- AREA ----------------------

# CREATE
def crear_area(request):
    if request.method == 'POST':
        nombre = (request.POST.get('nombre') or '').strip()

        if not nombre:
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'error': 'El nombre del área es obligatorio.'}, status=400)
            messages.error(request, 'El nombre del área es obligatorio.')
            return redirect('listar_areas')

        area = Area.objects.create(areaNombre=nombre)
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'id': area.idArea, 'nombre': area.areaNombre, 'estado': area.estado})

        messages.success(request, 'Área creada correctamente.')
        return redirect('listar_areas')

    return redirect('listar_areas')


# READ
def listar_areas(request):
    areas = Area.objects.all()
    return render(request, 'area_list.html', {'areas': areas})

# UPDATE
def editar_area(request, id):
    area = get_object_or_404(Area, idArea=id)
    if request.method == 'POST':
        nuevo_nombre = (request.POST.get('nombre') or '').strip()
        if not nuevo_nombre:
            messages.error(request, 'El nombre del área es obligatorio.')
            return redirect('listar_areas')

        area.areaNombre = nuevo_nombre
        area.save()
        messages.success(request, 'Área actualizada correctamente.')
        return redirect('listar_areas')
    return redirect('listar_areas')

# DELETE 
def eliminar_area(request, id):
    area = get_object_or_404(Area, idArea=id)
    area.estado = "INACTIVO"
    area.save()
    return redirect('listar_areas')

def reactivar_area(request, id):
    area = get_object_or_404(Area, idArea=id)
    area.estado = "ACTIVO"
    area.save()
    return redirect('listar_areas')

# ---------------------- SUB-AREA ----------------------

# CREATE
def crear_subarea(request):
    if request.method == 'POST':
        nombre = request.POST.get('nombre')
        id_area = request.POST.get('area')
        SubArea.objects.create(subareaNombre=nombre, idArea_id=id_area)
        return redirect('listar_subareas')
    areas = Area.objects.filter(estado="ACTIVO")
    return render(request, 'subarea_list.html', {'areas': areas})

# READ
def listar_subareas(request):
    subareas = SubArea.objects.all()
    areas = Area.objects.filter(estado="ACTIVO")
    return render(request, 'subarea_list.html', {
        'subareas': subareas,
        'areas': areas
    })

# UPDATE
def editar_subarea(request, id):
    subarea = get_object_or_404(SubArea, idSubarea=id)
    if request.method == 'POST':
        subarea.subareaNombre = request.POST.get('nombre')
        subarea.idArea_id = request.POST.get('area')
        subarea.save()
        return redirect('listar_subareas')
    areas = Area.objects.filter(estado="ACTIVO")
    return render(request, 'subarea_list.html', {'subarea': subarea, 'areas': areas})

# DELETE
def eliminar_subarea(request, id):
    subarea = get_object_or_404(SubArea, idSubarea=id)
    subarea.estado = "INACTIVO"
    subarea.save()
    return redirect('listar_subareas')

def reactivar_subarea(request, id):
    subarea = get_object_or_404(SubArea, idSubarea=id)
    subarea.estado = "ACTIVO"
    subarea.save()
    return redirect('listar_subareas')

# ---------------------- CARGO ----------------------
# CREATE
def crear_cargo(request):
    if request.method == 'POST':
        descripcion = request.POST.get('descripcion')
        Cargo.objects.create(Descripcion=descripcion)
        return redirect('listar_cargos')
    return render(request, 'cargo_list.html')

# READ
def listar_cargos(request):
    cargos = Cargo.objects.all()
    return render(request, 'cargo_list.html', {'cargos': cargos})

# UPDATE
def editar_cargo(request, id):
    cargo = get_object_or_404(Cargo, idCargo=id)
    if request.method == 'POST':
        cargo.Descripcion = request.POST.get('descripcion')
        cargo.save()
        return redirect('listar_cargos')
    return render(request, 'cargo_list.html', {'cargo': cargo})

# DELETE 
def eliminar_cargo(request, id):
    cargo = get_object_or_404(Cargo, idCargo=id)
    cargo.estado = "INACTIVO"
    cargo.save()
    return redirect('listar_cargos')

def reactivar_cargo(request, id):
    cargo = get_object_or_404(Cargo, idCargo=id)
    cargo.estado = "ACTIVO"
    cargo.save()
    return redirect('listar_cargos')

# ---------------------- PERSONAL ----------------------

def crear_personal(request):
    if request.method == 'POST':
        dni = request.POST.get('dni', '').strip()
        id_cargo = request.POST.get('cargo')
        id_area = request.POST.get('area')
        apellido_paterno = request.POST.get('apellido_paterno', '').strip()
        apellido_materno = request.POST.get('apellido_materno', '').strip()
        nombres = request.POST.get('nombres', '').strip()
        telefono = request.POST.get('telefono', '').strip()
        correo = request.POST.get('correo', '').strip()

        password = request.POST.get('password')
        username = request.POST.get('username')

        # Validaciones mejoradas con mensajes descriptivos
        if not dni:
            return JsonResponse({'error': 'El DNI es obligatorio', 'field': 'dni'}, status=400)
        
        if not dni.isdigit():
            return JsonResponse({'error': 'El DNI solo debe contener números', 'field': 'dni'}, status=400)
        
        if len(dni) < 8:
            return JsonResponse({'error': f'El DNI debe tener 8 dígitos (tiene {len(dni)})', 'field': 'dni'}, status=400)
        
        if len(dni) > 8:
            return JsonResponse({'error': f'El DNI no debe pasar de 8 dígitos (tiene {len(dni)})', 'field': 'dni'}, status=400)
        
        if not all([apellido_paterno, apellido_materno, nombres, id_cargo, id_area]):
            return JsonResponse({'error': 'Complete todos los campos requeridos (*)'}, status=400)
        
        # Validar unicidad de DNI
        if Personal.objects.filter(dni=dni).exists():
            return JsonResponse({'error': f'Ya existe un personal registrado con el DNI {dni}', 'field': 'dni'}, status=400)
        
        # Validar unicidad de correo (si se proporciona)
        if correo and Personal.objects.filter(Correo__iexact=correo).exists():
            return JsonResponse({'error': f'El correo electrónico {correo} ya está registrado', 'field': 'correo'}, status=400)
        
        # Validar unicidad de teléfono (si se proporciona)
        if telefono and Personal.objects.filter(Telefono=telefono).exists():
            return JsonResponse({'error': f'El teléfono {telefono} ya está registrado', 'field': 'telefono'}, status=400)
        
        # Validar formato de teléfono (9 dígitos)
        if telefono and (not telefono.isdigit() or len(telefono) != 9):
            return JsonResponse({'error': 'El teléfono debe tener exactamente 9 dígitos', 'field': 'telefono'}, status=400)

        user = None
        if username and password:
            if User.objects.filter(username=username).exists():
                return JsonResponse({'error': 'Ya existe un usuario con ese nombre de usuario', 'field': 'username'}, status=400)
            apellidos_completos = f"{apellido_paterno} {apellido_materno}".strip()
            user = User.objects.create(
                username=username,
                first_name=nombres,
                last_name=apellidos_completos,
                email=correo or '',
                is_superuser=False,
                is_staff=False,
                is_active=True,
            )
            user.set_password(password)
            user.save()

        personal = Personal.objects.create(
            dni=dni,
            idCargo_id=id_cargo,
            idArea_id=id_area,
            ApellidoPaterno=apellido_paterno,
            ApellidoMaterno=apellido_materno,
            Nombres=nombres,
            Telefono=telefono if telefono else None,
            Correo=correo if correo else None,
            user=user
        )
        
        # Obtener nombres de cargo y área para la respuesta
        cargo_obj = Cargo.objects.get(idCargo=id_cargo)
        area_obj = Area.objects.get(idArea=id_area)

        # SIEMPRE devolver JSON (tanto AJAX como formulario normal)
        return JsonResponse({
            'success': True,
            'message': f'Personal {personal.Nombres} {personal.ApellidoPaterno} creado exitosamente',
            'id': personal.idPersonal,
            'dni': personal.dni,
            'nombres': personal.Nombres,
            'apellidoPaterno': personal.ApellidoPaterno,
            'apellidoMaterno': personal.ApellidoMaterno,
            'cargo': cargo_obj.Descripcion,
            'idCargo': cargo_obj.idCargo,
            'area': area_obj.areaNombre,
            'telefono': personal.Telefono or '',
            'correo': personal.Correo or ''
        })

    cargos = Cargo.objects.all()
    establecimientos = Establecimiento.objects.filter(estado="ACTIVO")
    return render(request, 'personal_list.html', {'cargos': cargos, 'establecimientos': establecimientos})

def validar_dni_unico(request, dni):
    """Valida si un DNI ya está registrado (para validación en tiempo real)"""
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        exclude_id = request.GET.get('exclude_id', None)
        query = Personal.objects.filter(dni=dni)
        if exclude_id:
            query = query.exclude(idPersonal=exclude_id)
        existe = query.exists()
        return JsonResponse({'existe': existe, 'dni': dni})
    return JsonResponse({'error': 'Solicitud inválida'}, status=400)

def validar_correo_unico(request):
    """Valida si un correo ya está registrado (para validación en tiempo real)"""
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        correo = request.GET.get('correo', '').strip()
        exclude_id = request.GET.get('exclude_id', None)
        if not correo:
            return JsonResponse({'error': 'Correo no proporcionado'}, status=400)
        query = Personal.objects.filter(Correo__iexact=correo)
        if exclude_id:
            query = query.exclude(idPersonal=exclude_id)
        existe = query.exists()
        return JsonResponse({'existe': existe, 'correo': correo})
    return JsonResponse({'error': 'Solicitud inválida'}, status=400)

def validar_telefono_unico(request):
    """Valida si un teléfono ya está registrado (para validación en tiempo real)"""
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        telefono = request.GET.get('telefono', '').strip()
        exclude_id = request.GET.get('exclude_id', None)
        if not telefono:
            return JsonResponse({'error': 'Teléfono no proporcionado'}, status=400)
        query = Personal.objects.filter(Telefono=telefono)
        if exclude_id:
            query = query.exclude(idPersonal=exclude_id)
        existe = query.exists()
        return JsonResponse({'existe': existe, 'telefono': telefono})
    return JsonResponse({'error': 'Solicitud inválida'}, status=400)

def asignar_usuario(request):
    if request.method == 'POST':
        id_personal = request.POST.get('idPersonal')
        username = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''
        modo = (request.POST.get('modo') or 'crear').strip()

        if not id_personal:
            messages.error(request, 'No se pudo identificar al personal.')
            return redirect('listar_personal')

        personal = get_object_or_404(Personal, idPersonal=id_personal)

        if not username or not password:
            messages.error(request, 'Usuario y contraseña son obligatorios.')
            return redirect('listar_personal')

        # Validar username único
        qs_username = User.objects.filter(username=username)
        if personal.user:
            qs_username = qs_username.exclude(id=personal.user_id)
        if qs_username.exists():
            messages.error(request, 'El nombre de usuario ya está en uso.')
            return redirect('listar_usuarios')

        apellidos = f"{personal.ApellidoPaterno} {personal.ApellidoMaterno}".strip()
        if personal.user:
            user = personal.user
            user.username = username
            user.first_name = personal.Nombres
            user.last_name = apellidos
            user.email = personal.Correo or ''
            user.set_password(password)
            user.is_active = True
            user.save()
            messages.success(request, 'Usuario actualizado correctamente.')
        else:
            user = User.objects.create(
                username=username,
                first_name=personal.Nombres,
                last_name=apellidos,
                email=personal.Correo or '',
                is_active=True
            )
            user.set_password(password)
            user.save()
            personal.user = user
            personal.save(update_fields=['user'])
            messages.success(request, 'Usuario asignado correctamente.')

        return redirect('listar_usuarios')

# READ
def listar_personal(request):
    personal = Personal.objects.select_related('idArea', 'idCargo').order_by('-idPersonal')
    cargos = Cargo.objects.all()
    areas = Area.objects.filter(estado="ACTIVO")
    return render(request, 'personal_list.html', {
        'personal': personal,
        'cargos': cargos,
        'areas': areas
    })


# UPDATE
def editar_personal(request, id):
    persona = get_object_or_404(Personal, idPersonal=id)

    if request.method == 'POST':
        try:
            # Obtener datos del formulario (con nombres alternativos)
            dni = request.POST.get('dni')
            id_cargo = request.POST.get('cargo') or request.POST.get('idCargo')
            id_area = request.POST.get('area') or request.POST.get('idArea')
            apellido_paterno = request.POST.get('apellido_paterno') or request.POST.get('ApellidoPaterno')
            apellido_materno = request.POST.get('apellido_materno') or request.POST.get('ApellidoMaterno')
            nombres = request.POST.get('nombres') or request.POST.get('Nombres')
            telefono = request.POST.get('telefono') or request.POST.get('Telefono') or ''
            correo = request.POST.get('correo') or request.POST.get('Correo') or ''

            # Validaciones
            if not all([dni, id_cargo, id_area, apellido_paterno, apellido_materno, nombres]):
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'error': 'Todos los campos obligatorios deben estar completos'}, status=400)
                messages.error(request, 'Todos los campos obligatorios deben estar completos')
                return redirect('listar_personal')

            # Validar que DNI sea único (excepto para el mismo personal)
            if Personal.objects.filter(dni=dni).exclude(idPersonal=id).exists():
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'error': 'El DNI ya está registrado para otro personal', 'field': 'dni'}, status=400)
                messages.error(request, 'El DNI ya está registrado para otro personal')
                return redirect('listar_personal')

            # Validar que correo sea único si está presente
            if correo and Personal.objects.filter(Correo=correo).exclude(idPersonal=id).exists():
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'error': 'El correo ya está registrado para otro personal', 'field': 'correo'}, status=400)
                messages.error(request, 'El correo ya está registrado para otro personal')
                return redirect('listar_personal')

            # Validar que teléfono sea único si está presente
            if telefono and Personal.objects.filter(Telefono=telefono).exclude(idPersonal=id).exists():
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'error': 'El teléfono ya está registrado para otro personal', 'field': 'telefono'}, status=400)
                messages.error(request, 'El teléfono ya está registrado para otro personal')
                return redirect('listar_personal')

            # Actualizar datos
            persona.dni = dni
            persona.idCargo_id = id_cargo
            persona.idArea_id = id_area
            persona.ApellidoPaterno = apellido_paterno
            persona.ApellidoMaterno = apellido_materno
            persona.Nombres = nombres
            persona.Telefono = telefono if telefono else None
            persona.Correo = correo if correo else None
            persona.save()

            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'message': 'Personal actualizado exitosamente',
                    'persona': {
                        'id': persona.idPersonal,
                        'dni': persona.dni,
                        'nombres': persona.Nombres,
                        'apellidoPaterno': persona.ApellidoPaterno,
                        'apellidoMaterno': persona.ApellidoMaterno,
                        'cargo': persona.idCargo.Descripcion if persona.idCargo else '',
                        'area': persona.idArea.areaNombre if persona.idArea else '',
                        'idCargo': persona.idCargo.idCargo if persona.idCargo else None,
                        'idArea': persona.idArea.idArea if persona.idArea else None,
                        'telefono': persona.Telefono or '',
                        'correo': persona.Correo or '',
                        'estado': persona.estado
                    }
                })
            
            messages.success(request, 'Personal actualizado exitosamente')
            return redirect('listar_personal')

        except Exception as e:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'error': str(e)}, status=500)
            messages.error(request, f'Error al actualizar personal: {str(e)}')
            return redirect('listar_personal')

    cargos = Cargo.objects.all()
    establecimientos = Establecimiento.objects.filter(estado="ACTIVO")

    return render(request, 'personal_list.html', {
        'persona': persona,
        'cargos': cargos,
        'establecimientos': establecimientos
    })

# DELETE 
def eliminar_personal(request, id):
    persona = get_object_or_404(Personal, idPersonal=id)
    user = persona.user 
    persona.estado = "INACTIVO"
    persona.save()
    return redirect('listar_personal')

def reactivar_personal(request, id):
    persona = get_object_or_404(Personal, idPersonal=id)
    persona.estado = "ACTIVO"
    persona.save()
    return redirect('listar_personal')

# ---------------------- FORMATO ----------------------

# CREATE
def crear_formato(request):
    if request.method == 'POST':
        codigo = request.POST.get('codigoFormato')
        version = request.POST.get('versionFormato')
        fecha_str = request.POST.get('fechaFormato') 
        fecha = datetime.strptime(fecha_str, '%Y-%m-%dT%H:%M')
        estado = "ACTIVO"
        Formato.objects.create(
            codigoFormato=codigo,
            versionFormato=version,
            fechaFormato=fecha,
            estadoFormato=estado
        )
        return redirect('listar_formatos')
    return render(request, 'formato_list.html')

# READ
def listar_formatos(request):
    formatos = Formato.objects.all()
    return render(request, 'formato_list.html', {'formatos': formatos})

# UPDATE
def editar_formato(request, id):
    formato = get_object_or_404(Formato, idFormato=id)
    if request.method == 'POST':
        formato.codigoFormato = request.POST.get('codigoFormato')
        formato.versionFormato = request.POST.get('versionFormato')
        fecha_str = request.POST.get('fechaFormato')
        formato.fechaFormato = datetime.strptime(fecha_str, '%Y-%m-%dT%H:%M')
        formato.save()
        return redirect('listar_formatos')
    return render(request, 'formato_list.html', {'formato': formato})


def eliminar_formato(request, id):
    formato = get_object_or_404(Formato, idFormato=id)
    formato.estadoFormato = 'INACTIVO'
    formato.save()
    return redirect('listar_formatos')

def reactivar_formato(request, id):
    formato = get_object_or_404(Formato, idFormato=id)
    formato.estadoFormato = 'ACTIVO'
    formato.save()
    return redirect('listar_formatos')

# ---------------------- ACTAS SALIDAS ----------------------

def crear_actasalida(request):
    if request.method == 'POST':
        codreq = request.POST.get('codReq')
        formato_id = request.POST.get('idFormato')
        establecimiento_id = request.POST.get('idEstablecimiento')
        personal_id = request.POST.get('idPersonal')

        ActaSalida.objects.create(
            codReq=codreq,
            idFormato_id=formato_id,
            idEstablecimiento_id=establecimiento_id,
            idPersonal_id=personal_id
        )
        return redirect('listar_actasalida')

    formatos = Formato.objects.filter(estadoFormato='ACTIVO').first()
    establecimientos = Establecimiento.objects.filter(estado="ACTIVO")
    personal = Personal.objects.all()

    context = {
        'formatos': formatos,
        'establecimientos': establecimientos,
        'personal': personal,
    }
    return render(request, 'acta_list.html', context)

# READ
def listar_actasalida(request):
    actas = ActaSalida.objects.all()
    formatos = Formato.objects.filter(estadoFormato='ACTIVO').first()
    establecimientos = Establecimiento.objects.filter(estado="ACTIVO")
    personal = Personal.objects.all()
    equipos = EquiposInformatico.objects.all()
    return render(request, 'acta_list.html', {'actas': actas, 'formatos': formatos,
        'establecimientos': establecimientos,
        'personal': personal,
        'equipos': equipos })

# UPDATE
def editar_actasalida(request, id):
    acta = get_object_or_404(ActaSalida, idActaSalida=id)
    if request.method == 'POST':
        acta.codReq = request.POST.get('codReq')
        acta.idFormato_id = request.POST.get('idFormato')
        acta.idEstablecimiento_id = request.POST.get('idEstablecimiento')
        acta.idPersonal_id = request.POST.get('idPersonal')
        acta.idEquipoInformatico_id = request.POST.get('idEquipoInformatico')
        acta.save()
        return redirect('listar_actasalida')
    formatos = Formato.objects.filter(estadoFormato__iexact='activo')
    establecimientos = Establecimiento.objects.filter(estado="ACTIVO")
    personal = Personal.objects.all()
    equipos = EquiposInformatico.objects.all()
    context = {
        'acta': acta,
        'formatos': formatos,
        'establecimientos': establecimientos,
        'personal': personal,
        'equipos': equipos
    }
    return render(request, 'acta_list.html', context)

# DELETE
def eliminar_actasalida(request, id):
    acta = get_object_or_404(ActaSalida, idActaSalida=id)
    acta.estado = "INACTIVO"
    acta.save()
    return redirect('listar_actasalida')

def reactivar_actasalida(request, id):
    acta = get_object_or_404(ActaSalida, idActaSalida=id)
    acta.estado = "ACTIVO"
    acta.save()
    return redirect('listar_actasalida')

def asignar_equipos(request, id):
    acta = get_object_or_404(ActaSalida, idActaSalida=id)

    if request.method == 'POST':
        equipo_id = request.POST.get('idEquipoInformatico')

        if not equipo_id:
            messages.error(request, "Debe seleccionar un equipo.")
            return redirect('asignar_equipo_acta', id=acta.idActaSalida)

        equipo = get_object_or_404(EquiposInformatico, pk=equipo_id)

        if AsignacionEquipo.objects.filter(idEquipoInformatico=equipo).exists():
            messages.error(request, "Este equipo ya está asignado.")
            return redirect('asignar_equipo_acta', id=acta.idActaSalida)

        AsignacionEquipo.objects.create(idActaSalida=acta, idEquipoInformatico=equipo)
        equipo.estado = 'ASIGNADO'
        equipo.save()

        messages.success(request, "✅ Equipo asignado correctamente.")
        return redirect('asignar_equipo_acta', id=acta.idActaSalida)

    buscar_disponibles = request.GET.get('buscar_disponibles', '').strip()
    buscar_asignados = request.GET.get('buscar_asignados', '').strip()

    equipos_qs = EquiposInformatico.objects.filter(estado='ACTIVO')
    if buscar_disponibles:
        equipos_qs = equipos_qs.filter(
            Q(idTipoEquipo__nombre__icontains=buscar_disponibles) |
            Q(numeroSerie__icontains=buscar_disponibles) |
            Q(descripcionEquipo__icontains=buscar_disponibles) |
            Q(idModelo__nombreModelo__icontains=buscar_disponibles) |
            Q(codigoPatrimonial__icontains=buscar_disponibles) |
            Q(idModelo__idMarca__nombreMarca__icontains=buscar_disponibles)
        )

    asignados_qs = AsignacionEquipo.objects.filter(idActaSalida=acta)
    if buscar_asignados:
        asignados_qs = asignados_qs.filter(
            Q(idEquipoInformatico__idTipoEquipo__nombre__icontains=buscar_asignados) |
            Q(idEquipoInformatico__numeroSerie__icontains=buscar_asignados) |
            Q(idEquipoInformatico__descripcionEquipo__icontains=buscar_asignados) |
            Q(idEquipoInformatico__idModelo__idMarca__nombreMarca__icontains=buscar_asignados) |
            Q(idEquipoInformatico__idModelo__nombreModelo__icontains=buscar_asignados)
        )

    # Paginación
    paginador_disponibles = Paginator(equipos_qs, 10)
    paginador_asignados = Paginator(asignados_qs, 10)

    pagina_disponibles = request.GET.get('pagina_disponibles')
    pagina_asignados = request.GET.get('pagina_asignados')

    equipos = paginador_disponibles.get_page(pagina_disponibles)
    equipos_asignados = paginador_asignados.get_page(pagina_asignados)

    context = {
        'acta': acta,
        'equipos': equipos,
        'equipos_asignados': equipos_asignados,
        'buscar_disponibles': buscar_disponibles,
        'buscar_asignados': buscar_asignados,
    }
    return render(request, 'asignacion_equipos.html', context)


def liberar_equipo_acta(request, id_acta, id_asignacion):
    asignacion = get_object_or_404(AsignacionEquipo, pk=id_asignacion, idActaSalida__idActaSalida=id_acta)
    equipo = asignacion.idEquipoInformatico

    if request.method == 'POST':
        equipo.estado = "ACTIVO"
        equipo.save()

        asignacion.delete()

        messages.success(request, "✅ Equipo liberado y marcado como DISPONIBLE.")

    return redirect('asignar_equipo_acta', id=id_acta)

def detalle_acta_salida(request, id):
    acta = get_object_or_404(ActaSalida, pk=id)
    equipos_asignados = AsignacionEquipo.objects.filter(idActaSalida=acta)
    personal = Personal.objects.all()
    establecimiento = Establecimiento.objects.all()

    contexto = {
        'acta': acta,
        'personales': personal,
        'establecimientos': establecimiento,  
        'equipos_asignados': equipos_asignados,
    }
    return render(request, 'acta_reporte.html', contexto)
# ---------------------- LOTE ----------------------
# CREATE
def crear_lote(request):
    if request.method == 'POST':
        cantidad = request.POST.get('cantidad')
        modelo_id = request.POST.get('idModelo')
        fecha_adq = request.POST.get('fechaAdquisicion')

        lote = Lote.objects.create(
            cantidad=cantidad,
            idModelo_id=modelo_id,
            fechaAdquisicion=fecha_adq
        )

        return JsonResponse({'idLote': lote.idLote})

    modelos = Modelo.objects.all()
    return render(request, 'equipo_list.html', {'modelos': modelos})

# READ
def listar_lotes(request):
    lotes = Lote.objects.all()
    return render(request, 'equipo_list.html', {'lotes': lotes})

# UPDATE
def editar_lote(request, id):
    lote = get_object_or_404(Lote, idLote=id)
    if request.method == 'POST':
        lote.cantidad = request.POST.get('cantidad')
        lote.idModelo_id = request.POST.get('idModelo')
        lote.fechaAdquisicion = request.POST.get('fechaAdquisicion')
        lote.save()
        return redirect('listar_lotes')

    modelos = Modelo.objects.all()
    return render(request, 'equipo_list.html', {'lote': lote, 'modelos': modelos})

# DELETE
def eliminar_lote(request, id):
    lote = get_object_or_404(Lote, idLote=id)
    lote.estado = "INACTIVO"
    lote.save()
    return redirect('listar_lotes')

def reactivar_lote(request, id):
    lote = get_object_or_404(Lote, idLote=id)
    lote.estado = "ACTIVO"
    lote.save()
    return redirect('listar_lotes')

# ---------------------- USUARIOS ----------------------

def listar_usuarios(request):
    personal = Personal.objects.select_related('user', 'idArea', 'idCargo') \
        .filter(idArea__areaNombre="OGI") \
        .order_by('Nombres')

    return render(request, 'usuario_list.html', {'personal': personal})


def historial_equipos(request):
    estado = request.GET.get('estado', '').upper()
    tipo = request.GET.get('tipo', '')
    buscar = request.GET.get('buscar', '')

    equipos = EquiposInformatico.objects.select_related('idTipoEquipo', 'idModelo', 'idModelo__idMarca')

    # Filtro por estado
    if estado in ["ACTIVO", "INACTIVO", "MANTENIMIENTO", "BAJA"]:
        equipos = equipos.filter(estado=estado)

    # Filtro por tipo
    if tipo:
        equipos = equipos.filter(idTipoEquipo__nombre__iexact=tipo)

    # Búsqueda general
    if buscar:
        equipos = equipos.filter(
            Q(nombreEquipoInformatico__icontains=buscar) |
            Q(codigoPatrimonial__icontains=buscar) |
            Q(numeroSerie__icontains=buscar) |
            Q(idModelo__nombreModelo__icontains=buscar) |
            Q(idModelo__idMarca__nombreMarca__icontains=buscar) |
            Q(idTipoEquipo__nombre__icontains=buscar) |
            Q(observacionEquipo__icontains=buscar) |
            Q(descripcionEquipo__icontains=buscar)
        )

    tipos = TipoEquipo.objects.all()
    modelos = Modelo.objects.all()

    return render(request, 'historial_equipos.html', {
        'historial': equipos,
        'tipos': tipos,
        'modelos': modelos,
        'estado_actual': estado.lower(),
        'tipo_actual': tipo.lower(),
    })


def historial_componentes(request):
    estado = request.GET.get('estado', '').upper()
    tipo = request.GET.get('tipo', '')
    buscar = request.GET.get('buscar', '').strip()

    componentes = Componentes.objects.select_related('idModelo', 'idTipoComponente', 'idModelo__idMarca')

    if estado in ["ACTIVO", "INACTIVO"]:
        componentes = componentes.filter(estado=estado)

    if tipo:
        componentes = componentes.filter(idTipoComponente__nombre__iexact=tipo)

    if buscar:
        componentes = componentes.filter(
            Q(nombreComponente__icontains=buscar) |
            Q(idTipoComponente__nombre__icontains=buscar) |
            Q(idModelo__nombreModelo__icontains=buscar) |
            Q(idModelo__idMarca__nombreMarca__icontains=buscar) |
            Q(numeroSerie__icontains=buscar)
        )

    tipos = TipoComponente.objects.all()
    modelos = Modelo.objects.all()

    return render(request, 'historial_componentes.html', {
        'componentes': componentes,
        'tipos': tipos,
        'modelos': modelos,
        'estado_actual': estado.lower(),
        'tipo_actual': tipo.lower(),
    })


def detalle_equipo_pdf(request, idEquipoInformatico):
    equipo = get_object_or_404(EquiposInformatico, idEquipoInformatico=idEquipoInformatico)
    componentes = Componentes.objects.filter(idEquipoInformatico=equipo)

    return generar_pdf(
        nombre_template='estructura_detalle_equipo_pdf.html',
        contexto={
            'equipo': equipo,
            'componentes': componentes
        },
        nombre_archivo=f'detalle_equipo_{idEquipoInformatico}.pdf'
    )

def componente_detalle_pdf(request, idComponente):
    componente = get_object_or_404(Componentes, pk=idComponente)
    caracteristicas = ComponenteCaracteristica.objects.filter(idComponente=componente)

    return generar_pdf(
        nombre_template='estructura_detalle_componente_pdf.html',
        contexto={
            'componente': componente,
            'caracteristicas': caracteristicas
        },
        nombre_archivo=f'detalle_componente_{idComponente}.pdf'
    )

def historial_equipos_pdf(request):
    estado = request.GET.get('estado', '').upper()
    tipo = request.GET.get('tipo', '')

    equipos = EquiposInformatico.objects.select_related('idTipoEquipo', 'idModelo', 'idModelo__idMarca')

    if estado in ["ACTIVO", "INACTIVO"]:
        equipos = equipos.filter(estado=estado)

    if tipo:
        equipos = equipos.filter(idTipoEquipo__nombre__iexact=tipo)

    return generar_pdf(
        nombre_template='historial_equipos_reporte.html',
        contexto={
            'historial': equipos,
        },
        nombre_archivo='reporte_historial_equipos.pdf'
    )

def historial_componentes_pdf(request):
    estado = request.GET.get('estado', '').upper()
    tipo = request.GET.get('tipo', '')

    componentes = Componentes.objects.select_related('idModelo', 'idTipoComponente', 'idModelo__idMarca')

    if estado in ["ACTIVO", "INACTIVO"]:
        componentes = componentes.filter(estado=estado)

    if tipo:
        componentes = componentes.filter(idTipoComponente__nombre__iexact=tipo)

    return generar_pdf(
        nombre_template='historial_componentes_reporte.html',
        contexto={'historial': componentes},
        nombre_archivo='reporte_historial_componentes.pdf'
    )

def exportar_componentes_excel(request):
    wb = Workbook()
    ws = wb.active
    ws.title = "Historial de Componentes"

    # Encabezados
    encabezados = ['Item', 'Tipo', 'Marca', 'Modelo', 'N° Serie', 'Estado']
    ws.append(encabezados)

    # Estilo encabezado
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4F81BD", end_color="4F81BD", fill_type="solid")
    center_align = Alignment(horizontal="center", vertical="center")
    thin_border = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin")
    )

    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border

    # Datos
    componentes = Componentes.objects.select_related('idModelo', 'idModelo__idMarca', 'idTipoComponente')

    for i, comp in enumerate(componentes, start=1):
        fila = [
            i,
            comp.idTipoComponente.nombre,
            comp.idModelo.idMarca.nombreMarca,
            comp.idModelo.nombreModelo,
            comp.numeroSerie,
            comp.estado.capitalize(),
        ]
        ws.append(fila)

    # Estilo filas
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=6):
        for cell in row:
            cell.alignment = center_align
            cell.border = thin_border

    # Ajuste automático de columnas
    for col in ws.columns:
        max_length = max(len(str(cell.value)) if cell.value else 0 for cell in col)
        col_letter = col[0].column_letter
        ws.column_dimensions[col_letter].width = max_length + 3

    # Exportar como respuesta HTTP
    response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = "attachment; filename=historial_componentes.xlsx"
    wb.save(response)
    return response

def exportar_equipos_excel(request):
    estado = request.GET.get('estado', '').upper()
    tipo = request.GET.get('tipo', '')

    equipos = EquiposInformatico.objects.select_related('idTipoEquipo', 'idModelo', 'idModelo__idMarca')

    if estado in ["ACTIVO", "INACTIVO"]:
        equipos = equipos.filter(estado=estado)

    if tipo:
        equipos = equipos.filter(idTipoEquipo__nombre__iexact=tipo)

    wb = Workbook()
    ws = wb.active
    ws.title = "Historial de Equipos"

    # Encabezados
    headers = ['#', 'Patrimonio', 'Tipo', 'Nombre', 'N° Serie', 'Marca', 'Modelo', 'Estado']
    ws.append(headers)

    # Estilos
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4F81BD", end_color="4F81BD", fill_type="solid")
    align_center = Alignment(horizontal="center", vertical="center")
    thin_border = Border(left=Side(style="thin"), right=Side(style="thin"),
                         top=Side(style="thin"), bottom=Side(style="thin"))

    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = align_center
        cell.border = thin_border

    # Filas de datos
    for i, equipo in enumerate(equipos, start=1):
        row = [
            i,
            equipo.codigoPatrimonial,
            equipo.idTipoEquipo.nombre,
            equipo.nombreEquipoInformatico,
            equipo.numeroSerie,
            equipo.idModelo.idMarca.nombreMarca,
            equipo.idModelo.nombreModelo,
            equipo.estado.capitalize(),
        ]
        ws.append(row)

    # Aplicar estilo a filas
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=8):
        for cell in row:
            cell.alignment = align_center
            cell.border = thin_border

    # Ajustar ancho de columnas
    for col in ws.columns:
        max_length = max(len(str(cell.value)) if cell.value else 0 for cell in col)
        ws.column_dimensions[col[0].column_letter].width = max_length + 3

    # Respuesta HTTP
    response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = "attachment; filename=historial_equipos.xlsx"
    wb.save(response)
    return response



#########################
## PARA NUEVOS MODULOS ##
#########################

def api_dni(request, dni):
    """
    Consulta DNI con respaldo entre dos APIs.
    Intenta primero con dniruc.apisperu.com, si falla usa apiperu.dev
    """
    # API Principal
    url_primary = f"https://dniruc.apisperu.com/api/v1/dni/{dni}?token=eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJlbWFpbCI6InNlY2l1ZGFkb0B1Y3Z2aXJ0dWFsLmVkdS5wZSJ9.NJM5vQLHfaoiiq39BwCvHUVliOd9shLqevdOy-uwW9s"
    
    # API de respaldo (URL corregida sin 'api.' al inicio)
    url_backup = "https://apiperu.dev/api/dni"
    token_backup = "cbe65586cf32bf8c77adbef2c486bef7140d747bf1637afb6d175b10c8406142"
    
    try:
        # Intentar con la API principal
        response = requests.get(url_primary, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            
            # Verificar si tiene datos válidos
            nombres = data.get("nombres", "").strip()
            apellido_paterno = data.get("apellidoPaterno", "").strip()
            apellido_materno = data.get("apellidoMaterno", "").strip()
            
            if nombres and apellido_paterno:  # Si tiene datos válidos
                print(f"✅ API Principal - DNI {dni}: {nombres} {apellido_paterno} {apellido_materno}")
                return JsonResponse({
                    "success": True,
                    "nombres": nombres,
                    "apellido_paterno": apellido_paterno,
                    "apellido_materno": apellido_materno,
                    "fuente": "primary"
                })
        
        # Si la API principal falla o no tiene datos, intentar con la de respaldo
        print(f"⚠️ API Principal sin resultados, intentando con API de respaldo...")
        
        headers_backup = {
            "Authorization": f"Bearer {token_backup}",
            "Content-Type": "application/json"
        }
        
        payload_backup = {"dni": dni}
        
        response_backup = requests.post(url_backup, json=payload_backup, headers=headers_backup, timeout=5)
        
        if response_backup.status_code == 200:
            data_backup = response_backup.json()
            
            # La API de apiperu.dev puede tener estructura diferente
            # Ajustar según la respuesta real de la API
            if data_backup.get("success"):
                datos = data_backup.get("data", {})
                nombres = datos.get("nombres", "").strip()
                apellido_paterno = datos.get("apellido_paterno", "").strip()
                apellido_materno = datos.get("apellido_materno", "").strip()
                
                print(f"✅ API Respaldo - DNI {dni}: {nombres} {apellido_paterno} {apellido_materno}")
                
                return JsonResponse({
                    "success": True,
                    "nombres": nombres,
                    "apellido_paterno": apellido_paterno,
                    "apellido_materno": apellido_materno,
                    "fuente": "backup"
                })
        
        # Si ambas APIs fallan
        return JsonResponse({
            "success": False,
            "error": "DNI no encontrado en ninguna base de datos"
        }, status=404)
        
    except requests.Timeout:
        return JsonResponse({
            "success": False,
            "error": "Tiempo de espera agotado al consultar el DNI"
        }, status=504)
    except Exception as e:
        print(f"❌ Error consultando DNI {dni}: {str(e)}")
        return JsonResponse({
            "success": False,
            "error": f"Error al consultar DNI: {str(e)}"
        }, status=500)


# ---------------------- RECEPCIONES ----------------------
@login_required
def listar_recepciones(request):
    try:
        recepciones_qs = RecepcionEquipo.objects.select_related(
            'idDocumento__idTipoDocumento',
            'idPersonalEnvia',  # Personal que envía
            'idPersonalJefe',  # Jefe que autoriza
            'idPersonalReceptor',  # Personal OGI receptor
            'idEstablecimiento'
        ).prefetch_related(
            'detalles__idEquipoInformatico',
            'detalles__idIncidencia__idCategoria'
        ).order_by('-fechaDeRecepcion', '-CodigoRecepcion')
        
        recepciones = list(recepciones_qs)

        for recepcion in recepciones:
            equipos_data = []
            seen = set()
            for detalle in recepcion.detalles.all():
                equipo = detalle.idEquipoInformatico
                if not equipo:
                    continue
                eq_id = equipo.idEquipoInformatico
                if eq_id in seen:
                    continue
                seen.add(eq_id)
                equipos_data.append({
                    'nombre': equipo.nombreEquipoInformatico,
                    'sticker': detalle.stickerId or ''
                })
            recepcion.whatsapp_equipos = equipos_data
            recepcion.whatsapp_equipos_json = json.dumps(equipos_data, ensure_ascii=False)

        return render(request, 'recepcion_list.html', {
            'recepciones': recepciones
        })
    except Exception as e:
        messages.error(request, f'Error al cargar recepciones: {str(e)}')
        return render(request, 'recepcion_list.html', {'recepciones': []})


@login_required
def editar_recepcion(request, id_recepcion):
    recepcion = get_object_or_404(
        RecepcionEquipo.objects.select_related(
            'idDocumento__idTipoDocumento',
            'idEstablecimiento__idMicroRed',
            'idPersonalJefe__idCargo',
            'idPersonalJefe__idArea',
            'idPersonalEnvia__idCargo',
            'idPersonalEnvia__idArea',
            'idAreaProcedencia'
        ).prefetch_related(
            'detalles__idEquipoInformatico__idModelo__idMarca',
            'detalles__idEquipoInformatico__idTipoEquipo',
            'detalles__idIncidencia__idCategoria'
        ),
        pk=id_recepcion
    )

    if request.method == 'POST':
        equipos_validos, errores_equipos = _extraer_equipos_desde_post(request.POST)
        if errores_equipos:
            messages.error(request, '💻 Corrija los datos de los equipos: ' + '; '.join(errores_equipos))
            return redirect('editar_recepcion', id_recepcion=recepcion.idRecepcionEquipo)

        # Validar stickers únicos en BD (excluyendo esta recepción)
        from .models import RecepcionEquipoDetalle
        stickers = [eq['sticker'] for eq in equipos_validos if eq.get('sticker')]
        if stickers:
            repetidos_db = RecepcionEquipoDetalle.objects.filter(stickerId__in=stickers).exclude(idRecepcionEquipo=recepcion).exists()
            if repetidos_db:
                messages.error(request, 'El ID de sticker ya está registrado en otra recepción. Use un ID único.')
                return redirect('editar_recepcion', id_recepcion=recepcion.idRecepcionEquipo)

        try:
            with transaction.atomic():
                # ACTUALIZAR DOCUMENTO
                tipo_doc_id = request.POST.get('idTipoDocumento')
                numero_doc = request.POST.get('codigoDocumento')
                fecha_doc = request.POST.get('fechaDeDocumento')
                asunto_doc = request.POST.get('asuntoDocumento')
                
                if tipo_doc_id and numero_doc and fecha_doc and asunto_doc:
                    documento = recepcion.idDocumento
                    documento.idTipoDocumento = get_object_or_404(TipoDocumento, pk=tipo_doc_id)
                    documento.codigoDocumento = numero_doc
                    documento.fechaDeDocumento = fecha_doc
                    documento.asuntoDocumento = asunto_doc
                    documento.save()
                
                # ACTUALIZAR ESTABLECIMIENTO
                id_establecimiento = request.POST.get('idEstablecimiento')
                if id_establecimiento:
                    recepcion.idEstablecimiento = get_object_or_404(Establecimiento, pk=id_establecimiento)
                
                # ACTUALIZAR PERSONAL
                dni_jefe = request.POST.get('dni_jefe')
                dni_envia = request.POST.get('dni_envia')
                id_area_procedencia = request.POST.get('idAreaRecepcion')
                
                if dni_jefe:
                    personal_jefe = Personal.objects.filter(dni=dni_jefe).first()
                    if personal_jefe:
                        recepcion.idPersonalJefe = personal_jefe
                
                if dni_envia:
                    personal_envia = Personal.objects.filter(dni=dni_envia).first()
                    if personal_envia:
                        recepcion.idPersonalEnvia = personal_envia

                if id_area_procedencia:
                    recepcion.idAreaProcedencia = get_object_or_404(Area, pk=id_area_procedencia)
                else:
                    recepcion.idAreaProcedencia = None

                # Ya no se registra personal receptor OGI
                recepcion.idPersonalReceptor = None
                
                # ACTUALIZAR CONTACTO
                recepcion.WhatsApp = request.POST.get('WhatsApp', '').strip()
                recepcion.correoEmergencia = request.POST.get('correoEmergencia', '').strip()

                # EQUIPOS E INCIDENCIAS
                primer_equipo = get_object_or_404(EquiposInformatico, pk=equipos_validos[0]['equipo_id'])
                primer_incidencia = get_object_or_404(Incidencia, pk=equipos_validos[0]['incidencias'][0])
                recepcion.idEquipoInformatico = primer_equipo
                recepcion.idIncidencia = primer_incidencia

                recepcion.save()

                recepcion.detalles.all().delete()
                for detalle_equipo in equipos_validos:
                    equipo = get_object_or_404(EquiposInformatico, pk=detalle_equipo['equipo_id'])
                    for incidencia_id in detalle_equipo['incidencias']:
                        incidencia = get_object_or_404(Incidencia, pk=incidencia_id)
                        RecepcionEquipoDetalle.objects.create(
                            idRecepcionEquipo=recepcion,
                            idEquipoInformatico=equipo,
                            idIncidencia=incidencia,
                            stickerId=detalle_equipo['sticker']
                        )
                
                # 📄 REGENERAR PDF CON LOS DATOS ACTUALIZADOS
                try:
                    from .services.pdf_generators import generar_pdf_con_cloudinary
                    
                    # Recargar la recepción con todas las relaciones
                    recepcion_completa = RecepcionEquipo.objects.select_related(
                        'idDocumento__idTipoDocumento',
                        'idEstablecimiento__idMicroRed',
                        'idPersonalJefe__idCargo',
                        'idPersonalEnvia__idCargo',
                        'idAreaProcedencia'
                    ).prefetch_related(
                        'detalles__idEquipoInformatico__idModelo__idMarca',
                        'detalles__idEquipoInformatico__idTipoEquipo',
                        'detalles__idIncidencia__idCategoria'
                    ).get(pk=recepcion.idRecepcionEquipo)
                    
                    # Preparar contexto para el PDF
                    contexto_pdf = {
                        'recepcion': recepcion_completa,
                        'detalles': recepcion_completa.detalles.all()
                    }
                    
                    # Generar PDF y subir a Cloudinary (sin timestamp para sobrescribir)
                    import time
                    nombre_cloudinary = f"recepcion_{recepcion_completa.CodigoRecepcion}.pdf"
                    url_publica = generar_pdf_con_cloudinary(
                        'pdf_recepcion.html',
                        contexto_pdf,
                        nombre_cloudinary
                    )
                    
                    if url_publica:
                        # Agregar parámetro de versión para evitar caché del navegador
                        version = int(time.time())
                        url_con_version = f"{url_publica}?v={version}"
                        recepcion.url_pdf_recepcion = url_con_version
                        recepcion.save()
                        messages.success(request, '📄 PDF de recepción actualizado correctamente')
                    
                except Exception as pdf_error:
                    # No bloquear la edición si falla el PDF
                    logger.warning('No se pudo regenerar el PDF de la recepción %s: %s', recepcion.CodigoRecepcion, pdf_error)
                
                messages.success(request, '✅ Recepción actualizada correctamente')
                
                # Sincronizar órdenes vinculadas (stickers, fecha de actualización)
                try:
                    from .models import OrdenServicio, DetalleOrdenServicio
                    mapping_stickers = {}
                    for det in recepcion.detalles.all():
                        if det.stickerId:
                            mapping_stickers[det.idEquipoInformatico_id] = det.stickerId
                    ordenes = OrdenServicio.objects.filter(idRecepcionEquipo=recepcion)
                    for orden in ordenes:
                        for det in DetalleOrdenServicio.objects.filter(idOrdenServicio=orden):
                            new_sticker = mapping_stickers.get(det.idEquipoInformatico_id)
                            if new_sticker and det.stickerId != new_sticker:
                                det.stickerId = new_sticker
                                det.save(update_fields=['stickerId'])
                        orden.fechaActualizacion = timezone.now()
                        orden.save(update_fields=['fechaActualizacion'])
                except Exception as _:
                    pass

                return redirect('listar_recepciones')
                
        except Exception as e:
            messages.error(request, f'❌ Error al actualizar: {str(e)}')

    # Catálogos
    tipos_doc = TipoDocumento.objects.all()
    establecimientos = Establecimiento.objects.filter(estado='ACTIVO')
    microredes = MicroRed.objects.filter(estado='ACTIVO')
    cargos = Cargo.objects.all()
    areas = Area.objects.filter(estado='ACTIVO')
    equipos = EquiposInformatico.objects.filter(estado='ACTIVO').select_related('idModelo__idMarca', 'idTipoEquipo')
    categorias = Categorias.objects.all()
    incidencias = Incidencia.objects.select_related('idCategoria').all()
    
    # Personal
    base_personal = Personal.objects.filter(estado='ACTIVO').select_related('idCargo', 'idArea')
    orden_personal = ('ApellidoPaterno', 'ApellidoMaterno', 'Nombres')
    personal_todos = base_personal.order_by(*orden_personal)
    personal_jefes = base_personal.filter(jefe_cargo_filter()).order_by(*orden_personal)

    # Preparar datos para JavaScript
    equipos_agrupados = {}
    for detalle in recepcion.detalles.all():
        equipo = detalle.idEquipoInformatico
        if equipo not in equipos_agrupados:
            equipos_agrupados[equipo] = []
        equipos_agrupados[equipo].append(detalle)

    equipos_form_detalles = []
    for equipo, detalles in equipos_agrupados.items():
        incidencias_info = []
        for det in detalles:
            incidencia = det.idIncidencia
            incidencias_info.append({
                'id': incidencia.idIncidencia,
                'descripcion': incidencia.descripcionIncidencia,
                'categoria': incidencia.idCategoria.nombreCategoria if getattr(incidencia, 'idCategoria', None) else '',
            })
        equipos_form_detalles.append({
            'equipo_id': equipo.idEquipoInformatico,
            'nombre': equipo.nombreEquipoInformatico,
            'tipo': equipo.idTipoEquipo.nombre if getattr(equipo, 'idTipoEquipo', None) else '',
            'id_tipo_equipo': equipo.idTipoEquipo_id,
            'idTipoEquipo': equipo.idTipoEquipo_id,
            'marca': equipo.idModelo.idMarca.nombreMarca if getattr(equipo, 'idModelo', None) and getattr(equipo.idModelo, 'idMarca', None) else '',
            'modelo': equipo.idModelo.nombreModelo if getattr(equipo, 'idModelo', None) else '',
            'serie': equipo.numeroSerie or '',
            'patrimonio': equipo.codigoPatrimonial or '',
            'estado': equipo.estado or '',
            'imagen': equipo.idModelo.Imagen.url if getattr(equipo, 'idModelo', None) and getattr(equipo.idModelo, 'Imagen', None) else '',
            'sticker': detalles[0].stickerId or '',
            'incidencias': incidencias_info,
        })

    return render(request, 'recepcion_form.html', {
        'tipos_doc': tipos_doc,
        'establecimientos': establecimientos,
        'microredes': microredes,
        'cargos': cargos,
        'areas': areas,
        'equipos': equipos.distinct(),
        'categorias': categorias,
        'incidencias': incidencias,
        'recepcion': recepcion,
        'personal': personal_todos,
        'personal_jefes': personal_jefes,
        'equipos_agrupados': equipos_agrupados,
        'equipos_form_detalles': equipos_form_detalles,
        'modo_edicion': True,
    })


@login_required
def crear_recepcion(request):
    if request.method == 'POST':
        try:
            # 📄 DATOS DEL DOCUMENTO
            tipo_doc_id = request.POST.get('idTipoDocumento')
            numero_doc = request.POST.get('codigoDocumento')
            fecha_doc = request.POST.get('fechaDeDocumento')
            asunto_doc = request.POST.get('asuntoDocumento')

            if not (tipo_doc_id and numero_doc and fecha_doc and asunto_doc):
                messages.error(request, '📄 Complete todos los datos del documento.')
                return redirect('crear_recepcion')

            tipo_doc = get_object_or_404(TipoDocumento, pk=tipo_doc_id)
            documento = Documento.objects.create(
                idTipoDocumento=tipo_doc,
                fechaDeDocumento=fecha_doc,
                codigoDocumento=numero_doc,
                asuntoDocumento=asunto_doc
            )

            # 🏢 ESTABLECIMIENTO Y PERSONAL
            id_establecimiento = request.POST.get('idEstablecimiento')
            id_area_procedencia = request.POST.get('idAreaRecepcion')
            dni_jefe = request.POST.get('dni_jefe')
            dni_envia = request.POST.get('dni_envia')
            
            if not (id_establecimiento and id_area_procedencia and dni_jefe and dni_envia):
                messages.error(request, '🏢 Debe seleccionar establecimiento, área, jefe (autoriza) y empleado (envía).')
                return redirect('crear_recepcion')

            establecimiento = get_object_or_404(Establecimiento, pk=id_establecimiento)
            area_procedencia = get_object_or_404(Area, pk=id_area_procedencia)

            # 👤 BUSCAR PERSONAL JEFE (autoriza)
            personal_jefe = Personal.objects.filter(dni=dni_jefe).first()
            if not personal_jefe:
                messages.error(request, f'❌ No existe un Personal (Jefe) con DNI {dni_jefe}. Regístrelo en Personal con su Cargo correspondiente.')
                return redirect('crear_recepcion')

            # 👤 BUSCAR PERSONAL QUE ENVÍA (empleado)
            personal_envia = Personal.objects.filter(dni=dni_envia).first()
            if not personal_envia:
                messages.error(request, f'❌ No existe un Personal (Empleado) con DNI {dni_envia}. Regístrelo en Personal.')
                return redirect('crear_recepcion')

            # 📱 DATOS DE CONTACTO ADICIONALES
            whatsapp = request.POST.get('WhatsApp', '').strip()
            correo_emergencia = request.POST.get('correoEmergencia', '').strip()

            equipos_validos, errores_equipos = _extraer_equipos_desde_post(request.POST)
            if errores_equipos:
                messages.error(request, '💻 Corrija los datos de los equipos: ' + '; '.join(errores_equipos))
                return redirect('crear_recepcion')

            # Validar stickers únicos en BD
            from .models import RecepcionEquipoDetalle
            stickers = [eq['sticker'] for eq in equipos_validos if eq.get('sticker')]
            if stickers:
                repetidos_db = RecepcionEquipoDetalle.objects.filter(stickerId__in=stickers).exists()
                if repetidos_db:
                    messages.error(request, 'El ID de sticker ya está registrado en otra recepción. Use un ID único.')
                    return redirect('crear_recepcion')

            # ✅ CREAR LA RECEPCIÓN + DETALLES en una transacción
            with transaction.atomic():
                primer_equipo_id = equipos_validos[0]['equipo_id']
                primer_incidencia_id = equipos_validos[0]['incidencias'][0]
                
                primer_equipo = get_object_or_404(EquiposInformatico, pk=primer_equipo_id)
                primer_incidencia = get_object_or_404(Incidencia, pk=primer_incidencia_id)
                
                recepcion = RecepcionEquipo.objects.create(
                    idDocumento=documento,
                    idPersonalEnvia=personal_envia,
                    idPersonalJefe=personal_jefe,
                    idAreaProcedencia=area_procedencia,
                    idEstablecimiento=establecimiento,
                    WhatsApp=whatsapp,
                    correoEmergencia=correo_emergencia,
                    idEquipoInformatico=primer_equipo,
                    idIncidencia=primer_incidencia,
                    estado='ACTIVO'
                )

                for detalle_equipo in equipos_validos:
                    equipo = get_object_or_404(EquiposInformatico, pk=detalle_equipo['equipo_id'])
                    for incidencia_id in detalle_equipo['incidencias']:
                        incidencia = get_object_or_404(Incidencia, pk=incidencia_id)
                        RecepcionEquipoDetalle.objects.create(
                            idRecepcionEquipo=recepcion,
                            idEquipoInformatico=equipo,
                            idIncidencia=incidencia,
                            stickerId=detalle_equipo['sticker']
                        )

            # 📄 GENERAR PDF AUTOMÁTICAMENTE Y GUARDAR URL
            try:
                from .services.pdf_generators import generar_pdf_con_cloudinary
                # Recargar recepción con relaciones completas
                recepcion_completa = RecepcionEquipo.objects.select_related(
                    'idDocumento', 'idDocumento__idTipoDocumento',
                    'idPersonalEnvia', 'idPersonalJefe',
                    'idAreaProcedencia',
                    'idEstablecimiento', 'idEstablecimiento__idMicroRed',
                    'idEquipoInformatico', 'idEquipoInformatico__idModelo__idMarca',
                    'idEquipoInformatico__idTipoEquipo', 'idIncidencia'
                ).prefetch_related(
                    'detalles__idEquipoInformatico',
                    'detalles__idEquipoInformatico__idModelo__idMarca',
                    'detalles__idIncidencia'
                ).get(pk=recepcion.idRecepcionEquipo)
                
                # Preparar contexto para el PDF
                contexto_pdf = {
                    'recepcion': recepcion_completa,
                    'detalles': recepcion_completa.detalles.all()
                }
                
                # Generar PDF y subir a Cloudinary
                import time
                nombre_cloudinary = f"recepcion_{recepcion_completa.CodigoRecepcion}.pdf"
                url_publica = generar_pdf_con_cloudinary(
                    'pdf_recepcion.html',
                    contexto_pdf,
                    nombre_cloudinary
                )
                
                if url_publica:
                    # Agregar parámetro de versión para evitar caché del navegador
                    version = int(time.time())
                    url_con_version = f"{url_publica}?v={version}"
                    recepcion.url_pdf_recepcion = url_con_version
                    recepcion.save()
                    messages.success(request, f'✅ Recepción creada exitosamente: {recepcion.CodigoRecepcion} - PDF generado y disponible')
                else:
                    messages.success(request, f'✅ Recepción creada: {recepcion.CodigoRecepcion} (PDF pendiente de generar)')
                    
            except Exception as pdf_error:
                logger.warning('No se pudo generar el PDF de la recepción %s: %s', recepcion.CodigoRecepcion, pdf_error)
                messages.success(request, f'✅ Recepción creada: {recepcion.CodigoRecepcion}')

            return redirect('listar_recepciones')
        except Exception as e:
            messages.error(request, f'❌ Error al crear recepción: {str(e)}')
            return redirect('crear_recepcion')

    # Contexto para el formulario
    try:
        tipos_doc = TipoDocumento.objects.filter(estado='ACTIVO') if hasattr(TipoDocumento, 'estado') else TipoDocumento.objects.all()
        establecimientos = Establecimiento.objects.filter(estado='ACTIVO')
        microredes = MicroRed.objects.filter(estado='ACTIVO')
        cargos = Cargo.objects.all()
        areas = Area.objects.filter(estado='ACTIVO')

        # Personal filtrado según su rol en el formulario
        base_personal = Personal.objects.filter(estado='ACTIVO').select_related('idCargo', 'idArea')
        orden_personal = ('ApellidoPaterno', 'ApellidoMaterno', 'Nombres')
        personal_todos = base_personal.order_by(*orden_personal)  # Para "Personal que envía" (todos)
        personal_jefes = base_personal.filter(jefe_cargo_filter()).order_by(*orden_personal)  # Para "Jefe de establecimiento"
        equipos = EquiposInformatico.objects.filter(estado='ACTIVO').select_related('idTipoEquipo', 'idModelo__idMarca')
        categorias = Categorias.objects.filter(estado='ACTIVO') if Categorias.objects.exists() else []
        incidencias = Incidencia.objects.filter(estado='ACTIVO') if Incidencia.objects.exists() else []

        return render(request, 'recepcion_form.html', {
            'tipos_doc': tipos_doc,
            'establecimientos': establecimientos,
            'microredes': microredes,
            'cargos': cargos,
            'areas': areas,
            'personal': personal_todos,
            'personal_jefes': personal_jefes,
            'equipos': equipos,
            'categorias': categorias,
            'incidencias': incidencias,
            'equipos_form_detalles': [],
        })
    except Exception as e:
        messages.error(request, f'Error al cargar formulario: {str(e)}')
        return redirect('dashboard_admin')


@login_required
def eliminar_recepcion(request, id_recepcion):
    if request.method != 'POST':
        from django.http import HttpResponseNotAllowed
        return HttpResponseNotAllowed(['POST'])
    try:
        recepcion = get_object_or_404(RecepcionEquipo, pk=id_recepcion)
        recepcion.delete()
        messages.success(request, '🗑️ Recepción eliminada correctamente.')
    except Exception as e:
        messages.error(request, f'❌ No se pudo eliminar: {str(e)}')
    return redirect('listar_recepciones')


# APIs auxiliares
@login_required
def personal_por_dni(request, dni):
    try:
        p = Personal.objects.filter(dni=dni).select_related('idCargo', 'idArea').first()
        if not p:
            return JsonResponse({'found': False}, status=404)
        return JsonResponse({
            'found': True, 
            'idPersonal': p.idPersonal,
            'Nombres': p.Nombres,
            'ApellidoPaterno': p.ApellidoPaterno,
            'ApellidoMaterno': p.ApellidoMaterno,
            'cargo': p.idCargo.Descripcion if p.idCargo else '',
            'area': p.idArea.areaNombre if p.idArea else ''
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
@require_GET
@never_cache
def api_personal_jefes(request):
    """API para obtener solo Personal con cargo de Jefe de Establecimiento"""
    try:
        jefes = Personal.objects.filter(
            jefe_cargo_filter(),
            estado='ACTIVO'
        ).select_related('idCargo', 'idArea').order_by('ApellidoPaterno', 'ApellidoMaterno', 'Nombres')
        data = [_personal_to_dict(jefe) for jefe in jefes]
        return _json_no_cache({'results': data, 'total': len(data)})
    except Exception as e:
        return _json_no_cache({'error': str(e), 'results': []}, status=500)


@login_required
@require_GET
@never_cache
def api_personal_receptores(request):
    """API para obtener Personal habilitado como receptor/OGI."""
    try:
        receptores = Personal.objects.filter(
            especialista_cargo_filter(),
            estado='ACTIVO'
        ).select_related('idCargo', 'idArea').order_by('ApellidoPaterno', 'ApellidoMaterno', 'Nombres')
        data = [_personal_to_dict(per) for per in receptores]
        return _json_no_cache({'results': data, 'total': len(data)})
    except Exception as exc:
        return _json_no_cache({'error': str(exc), 'results': []}, status=500)


@login_required
@require_GET
@never_cache
def api_personal_activos(request):
    """API para obtener todo el personal ACTIVO."""
    try:
        personal = Personal.objects.filter(
            estado='ACTIVO'
        ).select_related('idCargo', 'idArea').order_by('ApellidoPaterno', 'ApellidoMaterno', 'Nombres')
        data = [_personal_to_dict(per) for per in personal]
        return _json_no_cache({'results': data, 'total': len(data)})
    except Exception as exc:
        return _json_no_cache({'error': str(exc), 'results': []}, status=500)


@login_required
def incidencias_por_categoria(request, id_categoria):
    """Retorna incidencias activas filtradas por categoría."""
    try:
        qs = Incidencia.objects.filter(idCategoria_id=id_categoria)
        if hasattr(Incidencia, 'estado'):
            qs = qs.filter(estado='ACTIVO')
        data = list(qs.values('idIncidencia', 'descripcionIncidencia'))
        return JsonResponse(data, safe=False)
    except Exception as exc:
        return JsonResponse({'error': str(exc)}, status=500)


@login_required
def incidencias_por_tipo_equipo(request, id_tipo):
    """Retorna incidencias activas filtradas por tipo de equipo."""
    try:
        qs = Incidencia.objects.filter(idTipoEquipo_id=id_tipo, estado='ACTIVO')
        data = list(qs.values('idIncidencia', 'descripcionIncidencia', 'idCategoria_id'))
        return JsonResponse(data, safe=False)
    except Exception as exc:
        return JsonResponse({'error': str(exc)}, status=500)


# ---------------------- CRUD TIPOS DE DOCUMENTO ----------------------
@login_required
def listar_tipos_documento(request):
    # Si es POST, procesar la creación/edición aquí mismo
    if request.method == 'POST':
        return crear_tipo_documento(request)
    
    try:
        tipos_documento = TipoDocumento.objects.all().order_by('-idTipoDocumento')
        return render(request, 'tipodocumento_list.html', {
            'tipos_documento': tipos_documento
        })
    except Exception as e:
        messages.error(request, f'Error al cargar tipos de documento: {str(e)}')
        return render(request, 'tipodocumento_list.html', {'tipos_documento': []})


@login_required
def crear_tipo_documento(request):
    if request.method == 'POST':
        try:
            nombre = request.POST.get('nombreTipoDocumento', '').strip()
            id_tipo = request.POST.get('idTipoDocumento')

            if not nombre:
                messages.error(request, 'El nombre del tipo de documento es requerido.')
                return redirect('listar_tipos_documento')

            if id_tipo:  # Editar
                tipo = get_object_or_404(TipoDocumento, pk=id_tipo)
                tipo.nombreTipoDocumento = nombre
                tipo.save()
                messages.success(request, f'✅ Tipo de documento "{nombre}" actualizado correctamente.')
            else:  # Crear
                TipoDocumento.objects.create(nombreTipoDocumento=nombre)
                messages.success(request, f'✅ Tipo de documento "{nombre}" creado correctamente.')

            return redirect('listar_tipos_documento')

        except Exception as e:
            messages.error(request, f'❌ Error: {str(e)}')
            return redirect('listar_tipos_documento')

    return redirect('listar_tipos_documento')


@login_required
def eliminar_tipo_documento(request, id_tipo):
    if request.method != 'POST':
        from django.http import HttpResponseNotAllowed
        return HttpResponseNotAllowed(['POST'])
    try:
        tipo = get_object_or_404(TipoDocumento, pk=id_tipo)
        tipo.delete()
        messages.success(request, '🗑️ Tipo de documento eliminado correctamente.')
    except IntegrityError:
        messages.error(request, '❌ No se puede eliminar: el tipo de documento está en uso.')
    except Exception as e:
        messages.error(request, f'❌ Error al eliminar: {str(e)}')
    return redirect('listar_tipos_documento')


# ---------------------- CRUD CATEGORÍAS ----------------------
@login_required
def listar_categorias(request):
    # Si es POST, procesar la creación/edición aquí mismo
    if request.method == 'POST':
        return crear_categoria(request)
        
    try:
        from django.db.models import Count
        categorias = Categorias.objects.all().annotate(
            incidencias_count=Count('incidencia')
        ).order_by('-idCategoria')
        return render(request, 'categoria_list.html', {
            'categorias': categorias
        })
    except Exception as e:
        messages.error(request, f'Error al cargar categorías: {str(e)}')
        return render(request, 'categoria_list.html', {'categorias': []})


@login_required
def crear_categoria(request):
    if request.method == 'POST':
        try:
            nombre = request.POST.get('nombreCategoria', '').strip()
            id_categoria = request.POST.get('idCategoria')

            if not nombre:
                messages.error(request, 'El nombre de la categoría es requerido.')
                return redirect('listar_categorias')

            if id_categoria:  # Editar
                categoria = get_object_or_404(Categorias, pk=id_categoria)
                categoria.nombreCategoria = nombre
                categoria.save()
                messages.success(request, f'✅ Categoría "{nombre}" actualizada correctamente.')
            else:  # Crear
                Categorias.objects.create(nombreCategoria=nombre)
                messages.success(request, f'✅ Categoría "{nombre}" creada correctamente.')

            return redirect('listar_categorias')

        except Exception as e:
            messages.error(request, f'❌ Error: {str(e)}')
            return redirect('listar_categorias')

    return redirect('listar_categorias')


@login_required
def eliminar_categoria(request, id_categoria):
    if request.method != 'POST':
        from django.http import HttpResponseNotAllowed
        return HttpResponseNotAllowed(['POST'])
    try:
        categoria = get_object_or_404(Categorias, pk=id_categoria)
        categoria.delete()
        messages.success(request, '🗑️ Categoría eliminada correctamente.')
    except IntegrityError:
        messages.error(request, '❌ No se puede eliminar: la categoría tiene incidencias asociadas o está en uso.')
    except Exception as e:
        messages.error(request, f'❌ Error al eliminar: {str(e)}')
    return redirect('listar_categorias')


# ---------------------- CRUD INCIDENCIAS ----------------------
@login_required
def listar_incidencias(request):
    # Si es POST, procesar la creación/edición aquí mismo
    if request.method == 'POST':
        return crear_incidencia(request)
        
    try:
        from django.db.models import Count, Q
        from .models import TipoEquipo

        buscar = request.GET.get('buscar', '').strip()
        categoria_id = request.GET.get('categoria')
        estado = (request.GET.get('estado') or '').strip().upper()
        per_page_raw = request.GET.get('per_page', '10')
        page_number = request.GET.get('page')

        try:
            per_page = max(5, min(100, int(per_page_raw)))
        except ValueError:
            per_page = 10

        incidencias_qs = Incidencia.objects.select_related(
            'idCategoria', 'idTipoEquipo'
        ).annotate(
            recepciones_count=Count('recepcionequipo')
        ).order_by('-idIncidencia')

        if buscar:
            incidencias_qs = incidencias_qs.filter(
                Q(descripcionIncidencia__icontains=buscar) |
                Q(idCategoria__nombreCategoria__icontains=buscar) |
                Q(idTipoEquipo__nombre__icontains=buscar)
            )
        if categoria_id:
            incidencias_qs = incidencias_qs.filter(idCategoria_id=categoria_id)
        if estado in {'ACTIVO', 'INACTIVO'}:
            incidencias_qs = incidencias_qs.filter(estado=estado)

        paginator = Paginator(incidencias_qs, per_page)
        page_obj = paginator.get_page(page_number)

        query_params = request.GET.copy()
        query_params.pop('page', None)
        query_string = query_params.urlencode()

        categorias = Categorias.objects.all()
        tipos_equipo = TipoEquipo.objects.filter(estado='ACTIVO')
        return render(request, 'incidencia_list.html', {
            'page_obj': page_obj,
            'paginator': paginator,
            'categorias': categorias,
            'tipos_equipo': tipos_equipo,
            'filtros': {
                'buscar': buscar,
                'categoria': categoria_id or '',
                'estado': estado,
            },
            'per_page': per_page,
            'query_string': query_string,
        })
    except Exception as e:
        messages.error(request, f'Error al cargar incidencias: {str(e)}')
        return render(request, 'incidencia_list.html', {
            'page_obj': None,
            'paginator': None,
            'categorias': [],
            'tipos_equipo': [],
            'filtros': {'buscar': '', 'categoria': '', 'estado': ''},
            'per_page': 10,
            'query_string': '',
        })


@login_required
def crear_incidencia(request):
    if request.method == 'POST':
        try:
            descripcion = request.POST.get('descripcionIncidencia', '').strip()
            id_categoria = request.POST.get('idCategoria')
            id_incidencia = request.POST.get('idIncidencia')
            id_tipo_equipo = request.POST.get('idTipoEquipo')

            if not descripcion or not id_categoria:
                messages.error(request, 'La descripción y la categoría son requeridas.')
                return redirect('listar_incidencias')

            categoria = get_object_or_404(Categorias, pk=id_categoria)
            tipo_equipo = None
            if id_tipo_equipo:
                from .models import TipoEquipo
                tipo_equipo = TipoEquipo.objects.filter(pk=id_tipo_equipo).first()

            if id_incidencia:  # Editar
                incidencia = get_object_or_404(Incidencia, pk=id_incidencia)
                incidencia.descripcionIncidencia = descripcion
                incidencia.idCategoria = categoria
                incidencia.idTipoEquipo = tipo_equipo
                incidencia.save()
                messages.success(request, f'✅ Incidencia actualizada correctamente.')
            else:  # Crear
                Incidencia.objects.create(
                    descripcionIncidencia=descripcion,
                    idCategoria=categoria,
                    idTipoEquipo=tipo_equipo
                )
                messages.success(request, f'✅ Incidencia creada correctamente.')

            return redirect('listar_incidencias')

        except Exception as e:
            messages.error(request, f'❌ Error: {str(e)}')
            return redirect('listar_incidencias')

    return redirect('listar_incidencias')


@login_required
def eliminar_incidencia(request, id_incidencia):
    if request.method != 'POST':
        from django.http import HttpResponseNotAllowed
        return HttpResponseNotAllowed(['POST'])
    try:
        inc = get_object_or_404(Incidencia, pk=id_incidencia)
        inc.delete()
        messages.success(request, '🗑️ Incidencia eliminada correctamente.')
    except IntegrityError:
        messages.error(request, '❌ No se puede eliminar: la incidencia está referenciada por recepciones u otros registros.')
    except Exception as e:
        messages.error(request, f'❌ Error al eliminar: {str(e)}')
    return redirect('listar_incidencias')


# ---------------------- DETALLE DE RECEPCIÓN ----------------------

@login_required
def detalle_recepcion(request, id_recepcion):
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
        
        return render(request, 'recepcion_detalle.html', {
            'recepcion': recepcion,
            'equipos_agrupados': dict(equipos_agrupados)
        })
    except Exception as e:
        messages.error(request, f'Error al cargar el detalle: {str(e)}')
        return redirect('listar_recepciones')




# ============================================


def _estado_detalle_display(detalle):
    """Devuelve la etiqueta legible del estado de un detalle."""
    estado_obj = getattr(detalle, 'idEstadoDeServicio', None)
    if not estado_obj:
        return 'Sin estado'

    display_method = getattr(estado_obj, 'get_nombreEstadoDeServicio_display', None)
    if callable(display_method):
        valor = display_method()
        return valor or 'Sin estado'

    return getattr(estado_obj, 'nombreEstadoDeServicio', None) or 'Sin estado'


def _generar_acta_pdf_para_detalle(request, detalle):
    """
    Genera y sube a Cloudinary el acta por equipo para un detalle devuelto.
    Retorna True si se creó la URL correctamente.
    """
    orden = getattr(detalle, 'idOrdenServicio', None)
    recepcion = getattr(orden, 'idRecepcionEquipo', None) if orden else None
    if not orden or not recepcion:
        return False

    # Cargar incidencias asociadas a este equipo dentro de la recepción
    try:
        incidencias_qs = RecepcionEquipoDetalle.objects.filter(
            idRecepcionEquipo=recepcion,
            idEquipoInformatico=detalle.idEquipoInformatico
        ).select_related('idIncidencia__idCategoria')
        detalle.incidencias_reportadas = [
            {'descripcion': inc.idIncidencia.descripcionIncidencia or 'Sin descripción'}
            for inc in incidencias_qs if inc.idIncidencia
        ]
    except Exception as e:
        logger.warning(f'No se pudieron cargar incidencias del detalle {detalle.idDetalleOrden}: {e}')
        detalle.incidencias_reportadas = []

    # Determinar personal que entrega (usuario autenticado o receptor de recepción)
    usuario_actual = _datos_usuario_actual(request) if request else None
    personal_entrega = None
    if getattr(request, 'user', None) and request.user.is_authenticated:
        personal_entrega = Personal.objects.filter(user=request.user).select_related('idArea', 'idCargo').first()
        if not personal_entrega and usuario_actual:
            personal_entrega = SimpleNamespace(
                nombres_completos=usuario_actual.get('nombre_completo') or usuario_actual.get('nombre_corto') or '',
                dni=usuario_actual.get('dni') or '',
                idArea=None,
                idCargo=None,
                Telefono='',
            )
    if not personal_entrega:
        personal_entrega = recepcion.idPersonalReceptor or SimpleNamespace(
            nombres_completos='',
            dni='',
            idArea=None,
            idCargo=None,
            Telefono='',
        )

    # Personal que recibe nuevamente el equipo
    if detalle.idPersonalRetorno and not detalle.mismo_personal_retorno:
        personal_retorno = detalle.idPersonalRetorno
    else:
        personal_retorno = recepcion.idPersonalEnvia
    if not personal_retorno:
        personal_retorno = SimpleNamespace(
            nombres_completos='',
            dni='',
            idArea=None,
            idCargo=None,
            Telefono='',
        )

    try:
        logo_url = request.build_absolute_uri(f"{settings.MEDIA_URL.rstrip('/')}/Logo/LogoRedSalud.jpeg")
    except Exception:
        logo_url = f"{settings.MEDIA_URL.rstrip('/')}/Logo/LogoRedSalud.jpeg"

    contexto = {
        'orden': orden,
        'recepcion': recepcion,
        'detalle': detalle,
        'equipo': detalle.idEquipoInformatico,
        'fecha_actual': timezone.now(),
        'logo_url': logo_url,
        'personal_entrega': personal_entrega,
        'personal_retorno': personal_retorno,
    }

    equipo_nombre = (detalle.idEquipoInformatico.nombreEquipoInformatico or 'Equipo').replace(' ', '_')[:30]
    nombre_archivo = f"Acta_{orden.codigoOrden}_{equipo_nombre}.pdf"
    nombre_cloudinary = f"acta_{orden.codigoOrden}_{detalle.idDetalleOrden}_{int(time.time())}.pdf"

    try:
        _, url_publica = generar_pdf_con_cloudinary(
            'pdf_acta_entrega_equipo.html',
            contexto,
            nombre_archivo,
            inline=True,
            carpeta_cloudinary='actas_entrega',
            nombre_cloudinary=nombre_cloudinary
        )
    except Exception as e:
        logger.warning(f'Error generando acta para detalle {detalle.idDetalleOrden}: {e}')
        return False

    if url_publica:
        detalle.url_pdf_acta = url_publica
        detalle.save(update_fields=['url_pdf_acta'])
        return True

    return False


def _asegurar_acta_detalle(request, detalle):
    """
    Genera automáticamente el PDF de acta para un detalle si corresponde.
    Se usa en vistas JSON (WhatsApp/API) para garantizar que exista el archivo.
    """
    estado_actual = (detalle.idEstadoDeServicio.nombreEstadoDeServicio if detalle.idEstadoDeServicio else '').strip().lower()
    if estado_actual != 'devuelto' or detalle.url_pdf_acta:
        return

    try:
        if _generar_acta_pdf_para_detalle(request, detalle):
            detalle.refresh_from_db(fields=['url_pdf_acta'])
    except Exception as e:
        logger.warning(f'No se pudo generar acta automática para detalle {detalle.idDetalleOrden}: {e}')


@login_required
def listar_ordenes_servicio(request):
    """
    Lista todas las órdenes de servicio.
    NOTA: El estado ahora está en DetalleOrdenServicio (por equipo), no en OrdenServicio.
    """
    try:
        from .models import OrdenServicio
        
        # Filtros de búsqueda
        buscar = request.GET.get('buscar', '').strip()
        
        # Base queryset con relaciones optimizadas
        ordenes = OrdenServicio.objects.select_related(
            'idRecepcionEquipo__idDocumento__idTipoDocumento',
            'idRecepcionEquipo__idPersonalEnvia',
            'idRecepcionEquipo__idPersonalJefe',
            'idRecepcionEquipo__idPersonalReceptor',
            'idRecepcionEquipo__idEstablecimiento'
        ).prefetch_related(
            'detalles__idEstadoDeServicio',
            'detalles__idEquipoInformatico'
        ).order_by('-fechaCreacion')
        
        # Aplicar filtro de búsqueda
        if buscar:
            ordenes = ordenes.filter(
                Q(codigoOrden__icontains=buscar) |
                Q(idRecepcionEquipo__CodigoRecepcion__icontains=buscar) |
                Q(idRecepcionEquipo__idPersonalEnvia__Nombres__icontains=buscar) |
                Q(idRecepcionEquipo__idPersonalEnvia__ApellidoPaterno__icontains=buscar) |
                Q(idRecepcionEquipo__idEstablecimiento__NombreEstablecimiento__icontains=buscar)
            )
        
        # Paginación
        paginator = Paginator(ordenes, 15)
        page = request.GET.get('page')
        ordenes_paginadas = paginator.get_page(page)
        
        # Estadísticas del dashboard (ahora basadas en DetalleOrdenServicio)
        from .models import DetalleOrdenServicio
        
        stats = {
            'total_ordenes': OrdenServicio.objects.count(),
            'total_equipos': DetalleOrdenServicio.objects.count(),
            'nuevos': DetalleOrdenServicio.objects.filter(idEstadoDeServicio__nombreEstadoDeServicio__iexact='nuevo').count(),
            'revisando': DetalleOrdenServicio.objects.filter(idEstadoDeServicio__nombreEstadoDeServicio__iexact='revisando').count(),
            'en_garantia': DetalleOrdenServicio.objects.filter(idEstadoDeServicio__nombreEstadoDeServicio__iexact='en garantia').count(),
            'solucionados': DetalleOrdenServicio.objects.filter(idEstadoDeServicio__nombreEstadoDeServicio__iexact='solucionado').count(),
            'devueltos': DetalleOrdenServicio.objects.filter(idEstadoDeServicio__nombreEstadoDeServicio__iexact='devuelto').count(),
            'sin_estado': DetalleOrdenServicio.objects.filter(idEstadoDeServicio__isnull=True).count(),
        }
        
        for orden in ordenes_paginadas:
            equipos_info = []
            recepcion = getattr(orden, 'idRecepcionEquipo', None)
            sticker_map = {}
            if recepcion:
                sticker_map = getattr(recepcion, '_stickers_por_equipo', None)
                if sticker_map is None:
                    sticker_map = {}
                    for det in recepcion.detalles.all():
                        eq_id = det.idEquipoInformatico_id
                        if eq_id not in sticker_map and det.stickerId:
                            sticker_map[eq_id] = det.stickerId
                    recepcion._stickers_por_equipo = sticker_map

            for detalle in orden.detalles.all():
                equipo = detalle.idEquipoInformatico
                if not equipo:
                    continue
                sticker_val = detalle.stickerId or sticker_map.get(detalle.idEquipoInformatico_id, '')
                estado_nombre = ''
                if detalle.idEstadoDeServicio:
                    estado_nombre = detalle.idEstadoDeServicio.get_nombreEstadoDeServicio_display()
                equipos_info.append({
                    'nombre': equipo.nombreEquipoInformatico,
                    'sticker': sticker_val,
                    'estado': estado_nombre
                })
            orden.whatsapp_equipos = equipos_info
            orden.whatsapp_equipos_json = json.dumps(equipos_info, ensure_ascii=False)

        return render(request, 'ordenes_servicio_list.html', {
            'ordenes': ordenes_paginadas,
            'buscar_actual': buscar,
            'stats': stats,
        })
        
    except Exception as e:
        error_text = str(e)
        messages.error(request, f'Error al cargar órdenes de servicio: {error_text}')
        return render(request, 'ordenes_servicio_list.html', {
            'ordenes': [],
            'estados': [],
            'stats': {},
        })


@login_required  
def crear_orden_servicio(request):
    """
    Crear nueva orden de servicio desde una recepción.
    Ahora solo requiere: recepción + observaciones.
    El estado va en cada equipo (DetalleOrdenServicio).
    """
    if request.method == 'POST':
        try:
            from .models import (
                OrdenServicio,
                DetalleOrdenServicio,
                RecepcionEquipo
            )
            
            id_recepcion = request.POST.get('idRecepcionEquipo')
            observaciones = request.POST.get('observaciones', '').strip()
            
            if not id_recepcion:
                messages.error(request, '❌ Selecciona la recepción para crear la orden.')
                return redirect('crear_orden_servicio')
            
            # Verificar que la recepción no tenga ya una orden de servicio
            recepcion = get_object_or_404(RecepcionEquipo, pk=id_recepcion)
            if recepcion.ordenes_servicio.exists():
                messages.error(request, f'❌ La recepción {recepcion.CodigoRecepcion} ya tiene una orden de servicio asociada.')
                return redirect('crear_orden_servicio')
            
            with transaction.atomic():
                # Crear orden de servicio (SIN estado - ahora va por equipo)
                orden = OrdenServicio.objects.create(
                    idRecepcionEquipo=recepcion,
                    observaciones=observaciones
                )
                
                # Crear un detalle por cada EQUIPO ÚNICO (sin estado inicial)
                equipos_unicos = set()
                for detalle_recepcion in recepcion.detalles.all():
                    equipo_id = detalle_recepcion.idEquipoInformatico_id
                    if equipo_id not in equipos_unicos:
                        equipos_unicos.add(equipo_id)
                        DetalleOrdenServicio.objects.create(
                            idOrdenServicio=orden,
                            idEquipoInformatico=detalle_recepcion.idEquipoInformatico,
                            idEstadoDeServicio=None,  # Sin estado inicial - se asigna después
                            diagnostico='',
                            solucion='',
                            recomendacion='',
                            stickerId=detalle_recepcion.stickerId
                        )
            
            messages.success(request, f'✅ Orden de servicio creada exitosamente: {orden.codigoOrden}')
            return redirect('listar_ordenes_servicio')
            
        except Exception as e:
            error_text = str(e)
            messages.error(request, f'❌ Error al crear orden de servicio: {error_text}')
            return redirect('crear_orden_servicio')
    
    # GET - Mostrar formulario
    try:
        from .models import RecepcionEquipo

        # Recepciones sin orden de servicio asociada
        recepciones_sin_orden = (
            RecepcionEquipo.objects.filter(estado='ACTIVO')
            .annotate(tiene_orden=models.Count('ordenes_servicio'))
            .filter(tiene_orden=0)
            .select_related(
                'idDocumento__idTipoDocumento',
                'idPersonalEnvia',
                'idEstablecimiento'
            )
            .order_by('-fechaDeRecepcion')
        )

        return render(request, 'orden_servicio_form.html', {
            'recepciones': recepciones_sin_orden,
        })

    except Exception as e:
        messages.error(request, f'Error al cargar formulario: {str(e)}')
        # Asegurar que si hay error, la vista del formulario se siga mostrando
        return render(request, 'orden_servicio_form.html', {
            'recepciones': [],
        })


@login_required
def detalle_orden_servicio(request, id_orden):
    """Ver detalle completo de una orden de servicio"""
    try:
        from .models import OrdenServicio
        
        orden = get_object_or_404(
            OrdenServicio.objects.select_related(
                'idRecepcionEquipo__idDocumento__idTipoDocumento',
                'idRecepcionEquipo__idPersonalEnvia',
                'idRecepcionEquipo__idPersonalJefe',
                'idRecepcionEquipo__idPersonalReceptor',
                'idRecepcionEquipo__idEstablecimiento'
            ).prefetch_related(
                'detalles__idEquipoInformatico__idTipoEquipo',
                'detalles__idEquipoInformatico__idModelo__idMarca',
                'detalles__idEstadoDeServicio'
            ),
            pk=id_orden
        )

        preparar_tratamientos_incidencia(orden)
        
        return render(request, 'orden_servicio_detalle.html', {
            'orden': orden,
            'usuario_actual': _datos_usuario_actual(request),
        })
        
    except Exception as e:
        import traceback
        logger.error(f"Error en detalle_orden_servicio: {str(e)}\n{traceback.format_exc()}")
        error_text = str(e)
        messages.error(request, f'Error al cargar orden de servicio: {error_text}')
        return redirect('listar_ordenes_servicio')


@login_required
@require_GET
@never_cache
def api_pdf_links_orden(request, id_orden):
    """Devuelve los enlaces más recientes de los PDFs asociados a la orden."""
    from .models import OrdenServicio

    try:
        orden = OrdenServicio.objects.prefetch_related(
            'detalles__idEquipoInformatico',
            'detalles__idEstadoDeServicio'
        ).get(pk=id_orden)
    except OrdenServicio.DoesNotExist:
        return _json_no_cache({'error': 'Orden de servicio no encontrada'}, status=404)

    documentos = []
    for detalle in orden.detalles.all():
        _asegurar_acta_detalle(request, detalle)
        equipo = getattr(detalle.idEquipoInformatico, 'nombreEquipoInformatico', None) or 'Equipo sin nombre'
        serie = getattr(detalle.idEquipoInformatico, 'numeroSerie', None) or 'Sin serie'
        estado = _estado_detalle_display(detalle)

        if detalle.url_pdf_orden:
            documentos.append({
                'tipo': 'PDF orden de servicio',
                'equipo': equipo,
                'serie': serie,
                'estado': estado,
                'url': detalle.url_pdf_orden,
                'kind': 'orden',
            })

        if detalle.url_pdf_acta:
            documentos.append({
                'tipo': 'Acta de entrega',
                'equipo': equipo,
                'serie': serie,
                'estado': estado,
                'url': detalle.url_pdf_acta,
                'kind': 'acta',
            })

    return _json_no_cache({
        'orden': orden.idOrdenServicio,
        'documentos': documentos,
        'total': len(documentos),
    })


@login_required
@require_GET
@never_cache
def api_pdf_links_detalle(request, id_detalle):
    """Devuelve los enlaces más recientes de un detalle específico."""
    from .models import DetalleOrdenServicio

    detalle = get_object_or_404(
        DetalleOrdenServicio.objects.select_related(
            'idEquipoInformatico',
            'idEstadoDeServicio',
            'idOrdenServicio'
        ),
        pk=id_detalle
    )

    _asegurar_acta_detalle(request, detalle)
    equipo = getattr(detalle.idEquipoInformatico, 'nombreEquipoInformatico', None) or 'Equipo sin nombre'
    serie = getattr(detalle.idEquipoInformatico, 'numeroSerie', None) or 'Sin serie'
    estado = _estado_detalle_display(detalle)

    documentos = []
    if detalle.url_pdf_orden:
        documentos.append({
            'tipo': 'PDF orden de servicio',
            'equipo': equipo,
            'serie': serie,
            'estado': estado,
            'url': detalle.url_pdf_orden,
            'kind': 'orden',
        })

    if detalle.url_pdf_acta:
        documentos.append({
            'tipo': 'Acta de entrega',
            'equipo': equipo,
            'serie': serie,
            'estado': estado,
            'url': detalle.url_pdf_acta,
            'kind': 'acta',
        })

    return _json_no_cache({
        'detalle': detalle.idDetalleOrden,
        'orden': detalle.idOrdenServicio_id,
        'equipo': equipo,
        'serie': serie,
        'estado': estado,
        'documentos': documentos,
    })


@login_required
@require_GET
@never_cache
def api_pdf_links_recepcion(request, id_recepcion):
    """Devuelve enlace actualizado del PDF de una recepción."""
    recepcion = get_object_or_404(
        RecepcionEquipo.objects.select_related(
            'idEstablecimiento',
            'idPersonalEnvia',
            'idPersonalJefe'
        ),
        pk=id_recepcion
    )

    documentos = []
    if recepcion.url_pdf_recepcion:
        documentos.append({
            'tipo': 'Nota de Recepción',
            'equipo': recepcion.idEstablecimiento.NombreEstablecimiento if recepcion.idEstablecimiento else 'Establecimiento',
            'serie': recepcion.CodigoRecepcion or 'N/A',
            'estado': 'ACTIVO',
            'url': recepcion.url_pdf_recepcion,
            'kind': 'recepcion',
        })

    return _json_no_cache({
        'recepcion': recepcion.idRecepcionEquipo,
        'codigo': recepcion.CodigoRecepcion,
        'documentos': documentos,
        'total': len(documentos),
    })


@login_required
def gestionar_orden_servicio(request, id_orden):
    """
    Gestionar orden de servicio - cambiar estado y detalles técnicos POR EQUIPO.
    Ahora cada equipo (DetalleOrdenServicio) tiene su propio estado.
    """
    try:
        from .models import (
            OrdenServicio,
            EstadoDeServicio,
            Personal,
        )
        from django.utils import timezone

        orden = get_object_or_404(OrdenServicio, pk=id_orden)
        preparar_tratamientos_incidencia(orden)
        detalles_preparados = getattr(orden, 'detalles_enriquecidos', None)
        if detalles_preparados is None:
            detalles_preparados = list(orden.detalles.select_related('idEquipoInformatico'))
        detalle_incidencias = {}
        for detalle in detalles_preparados:
            incidencias = getattr(detalle, 'incidencias_reportadas', []) or []
            incidencias_ids = []
            incidencias_labels = []
            for inc in incidencias:
                incidencia_id = inc.get('incidencia_id')
                descripcion = inc.get('descripcion')
                if incidencia_id:
                    incidencias_ids.append(incidencia_id)
                if descripcion:
                    incidencias_labels.append(descripcion)
            detalle_incidencias[detalle.idDetalleOrden] = {
                'ids': incidencias_ids,
                'labels': incidencias_labels,
            }

        if request.method == 'POST':
            # Actualizar observaciones generales de la orden
            orden.observaciones = request.POST.get('observaciones', '')
            orden.save()

            # Actualizar cada detalle (equipo) individualmente
            from .models import DetalleOrdenServicio
            detalles_list = list(DetalleOrdenServicio.objects.filter(idOrdenServicio=orden))
            
            # Rastrear cambios de estado para solo notificar cuando realmente cambien
            cambios_estado = []
            
            for detalle in detalles_list:
                # Guardar estado anterior antes de cambiar
                estado_anterior = detalle.idEstadoDeServicio
                
                # Estado individual por equipo
                estado_equipo_id = request.POST.get(f'detalle_{detalle.idDetalleOrden}_estado')
                if estado_equipo_id:
                    nuevo_estado = get_object_or_404(EstadoDeServicio, pk=estado_equipo_id)
                    
                    # Solo marcar como cambio si el estado realmente es diferente
                    if estado_anterior is None or estado_anterior.pk != nuevo_estado.pk:
                        detalle.idEstadoDeServicio = nuevo_estado
                        cambios_estado.append({
                            'detalle': detalle,
                            'estado_anterior': estado_anterior,
                            'estado_nuevo': nuevo_estado
                        })
                        
                        # Si el estado es "solucionado" y no tiene fecha de finalización, marcarla
                        if nuevo_estado.nombreEstadoDeServicio.lower() == 'solucionado' and not detalle.fechaFinalizacion:
                            detalle.fechaFinalizacion = timezone.now()
                
                # Diagnóstico, solución, recomendación (siempre se actualizan desde catálogo)
                detalle.diagnostico = request.POST.get(f'detalle_{detalle.idDetalleOrden}_diagnostico', '').strip()
                detalle.solucion = request.POST.get(f'detalle_{detalle.idDetalleOrden}_solucion', '').strip()
                detalle.recomendacion = request.POST.get(f'detalle_{detalle.idDetalleOrden}_recomendacion', '').strip()
                detalle.comentarioEstado = request.POST.get(f'detalle_{detalle.idDetalleOrden}_comentario_estado', '').strip()
                
                # Devolución: mismo personal o uno nuevo (solo aplica si queda en estado DEVUELTO)
                mismo_personal_val = request.POST.get(f'detalle_{detalle.idDetalleOrden}_mismo_personal', 'si')
                detalle.mismo_personal_retorno = (mismo_personal_val != 'no')
                if mismo_personal_val == 'no':
                    personal_retorno_id = request.POST.get(f'detalle_{detalle.idDetalleOrden}_personal_retorno')
                    if personal_retorno_id:
                        detalle.idPersonalRetorno = Personal.objects.filter(pk=personal_retorno_id).first()
                    else:
                        detalle.idPersonalRetorno = None
                else:
                    detalle.idPersonalRetorno = None

                detalle.save()
                # Si estado del equipo es "baja" o "inoperativo", actualiza el equipo a INACTIVO
                estado_nombre = (detalle.idEstadoDeServicio.nombreEstadoDeServicio if detalle.idEstadoDeServicio else '').strip().lower()
                if estado_nombre != 'devuelto':
                    # No debe conservar datos de retorno si no está devuelto
                    detalle.mismo_personal_retorno = True
                    detalle.idPersonalRetorno = None
                    detalle.save(update_fields=['mismo_personal_retorno', 'idPersonalRetorno'])
                if estado_nombre in ('baja', 'inoperativo') and detalle.idEquipoInformatico and detalle.idEquipoInformatico.estado != 'INACTIVO':
                    detalle.idEquipoInformatico.estado = 'INACTIVO'
                    detalle.idEquipoInformatico.save(update_fields=['estado'])

            # 📄 REGENERAR PDFs SOLO PARA EQUIPOS CON CAMBIO DE ESTADO
            from .view_modules.pdf_views import generar_pdf_equipo
            pdfs_generados = 0
            try:
                for cambio in cambios_estado:
                    detalle = cambio['detalle']
                    # Regenerar PDF de orden individual solo si hubo cambio
                    try:
                        generar_pdf_equipo(request, detalle.idDetalleOrden)
                        pdfs_generados += 1
                        
                        # Si está en estado devuelto, también generar/actualizar acta (case-insensitive)
                        estado_actual = detalle.idEstadoDeServicio.nombreEstadoDeServicio.strip().lower() if detalle.idEstadoDeServicio else ''
                        if estado_actual == 'devuelto':
                            _generar_acta_pdf_para_detalle(request, detalle)
                    except Exception as e:
                        logger.warning(f'Error regenerando PDF equipo {detalle.idDetalleOrden}: {str(e)}')
                
                if pdfs_generados > 0:
                    messages.success(request, f'📄 {pdfs_generados} PDF(s) regenerado(s) por cambio de estado')
                elif cambios_estado:
                    messages.info(request, '✅ Orden actualizada (sin cambios de estado)')
            except Exception as pdf_error:
                logger.error(f'Error al regenerar PDFs: {str(pdf_error)}')
                messages.warning(request, f'⚠️ Orden actualizada pero error al regenerar PDF: {str(pdf_error)}')
            
            # Enviar emails SOLO si hubo cambios de estado
            if cambios_estado:
                try:
                    enviar_emails_orden_actualizada(request, orden)
                except Exception as e:
                    logger.error(f'Error enviando emails: {str(e)}')
                    import traceback
                    logger.error(traceback.format_exc())

            messages.success(request, '✅ Orden de servicio actualizada correctamente')
            return redirect('listar_ordenes_servicio')

        estados = EstadoDeServicio.objects.filter(estado='ACTIVO')
        from .models import DiagnosticoCatalogo, SolucionCatalogo, RecomendacionCatalogo, Personal
        diag_catalogo = [
            {
                'idDiagnosticoCatalogo': d['idDiagnosticoCatalogo'],
                'incidencia_id': d['incidencia_id'],
                'incidencia_nombre': d['incidencia__descripcionIncidencia'],
                'nombre': d['nombre'],
            }
            for d in DiagnosticoCatalogo.objects.filter(estado='ACTIVO')
            .select_related('incidencia')
            .values('idDiagnosticoCatalogo', 'incidencia_id', 'incidencia__descripcionIncidencia', 'nombre')
        ]
        sol_catalogo = list(SolucionCatalogo.objects.filter(estado='ACTIVO').values('idSolucionCatalogo', 'diagnostico_id', 'nombre'))
        rec_catalogo = list(RecomendacionCatalogo.objects.filter(estado='ACTIVO').values('idRecomendacionCatalogo', 'solucion_id', 'nombre'))
        personal_activo = Personal.objects.filter(estado='ACTIVO').select_related('idArea', 'idCargo')
        personal_json = [
            {
                'id': p.idPersonal,
                'dni': p.dni,
                'nombre': p.nombres_completos,
                'area': p.idArea.areaNombre if p.idArea else '',
                'cargo': p.idCargo.Descripcion if p.idCargo else '',
            }
            for p in personal_activo
        ]

        return render(request, 'orden_servicio_editar.html', {
            'orden': orden,
            'estados': estados,
            'diag_catalogo_json': json.dumps(diag_catalogo, ensure_ascii=False),
            'sol_catalogo_json': json.dumps(sol_catalogo, ensure_ascii=False),
            'rec_catalogo_json': json.dumps(rec_catalogo, ensure_ascii=False),
            'personal_json': json.dumps(personal_json, ensure_ascii=False),
            'detalle_incidencias_json': json.dumps(detalle_incidencias, ensure_ascii=False),
        })

    except Exception as e:
        import traceback
        logger.error(f"Error en gestionar_orden_servicio: {str(e)}\n{traceback.format_exc()}")
        error_text = str(e)
        messages.error(request, f'❌ Error al procesar: {error_text}')
        return redirect('listar_ordenes_servicio')


@login_required
@require_POST
@login_required
def eliminar_orden_servicio(request, id_orden):
    """Permite eliminar una orden de servicio"""
    if request.method != 'POST':
        messages.error(request, '❌ Método no permitido.')
        return redirect('listar_ordenes_servicio')
    
    try:
        from .models import OrdenServicio, DetalleOrdenServicio

        orden = get_object_or_404(OrdenServicio, pk=id_orden)
        
        # Permitir eliminar sin restricciones de estado
        codigo = orden.codigoOrden
        orden.delete()
        messages.success(request, f'✅ Orden {codigo} eliminada correctamente.')

    except Exception as e:
        messages.error(request, f'❌ No se pudo eliminar la orden: {str(e)}')

    return redirect('listar_ordenes_servicio')


# ---------------------- ESTADOS DE SERVICIO (CRUD) ----------------------

@login_required
def listar_estados_servicio(request):
    """Lista todos los estados de servicio"""
    try:
        from .models import EstadoDeServicio
        estados = EstadoDeServicio.objects.all().order_by('nombreEstadoDeServicio')
        total_activos = estados.filter(estado='ACTIVO').count()
        return render(request, 'estados_servicio_list.html', {
            'estados': estados,
            'total_activos': total_activos,
            'total_registrados': estados.count(),
        })
    except Exception as e:
        messages.error(request, f'Error al cargar estados: {str(e)}')
        return render(request, 'estados_servicio_list.html', {'estados': []})


@login_required
def crear_estado_servicio(request):
    """Crear nuevo estado de servicio"""
    if request.method == 'POST':
        try:
            from .models import EstadoDeServicio
            nombre = request.POST.get('nombreEstadoDeServicio', '').strip()
            color = request.POST.get('colorHex', '#2563eb').strip()

            if not nombre:
                messages.error(request, '❌ El nombre del estado es obligatorio', extra_tags='estado')
                return redirect('crear_estado_servicio')

            if EstadoDeServicio.objects.filter(nombreEstadoDeServicio__iexact=nombre).exists():
                messages.error(request, '❌ Ya existe un estado con ese nombre', extra_tags='estado')
                return redirect('crear_estado_servicio')

            if not color or not re.match(r'^#([0-9A-Fa-f]{6})$', color):
                messages.error(request, '❌ Seleccione un color válido en formato hexadecimal', extra_tags='estado')
                return redirect('crear_estado_servicio')

            EstadoDeServicio.objects.create(
                nombreEstadoDeServicio=nombre,
                colorHex=color,
                estado='ACTIVO'
            )

            messages.success(
                request,
                f'✅ Estado "{nombre}" creado correctamente.',
                extra_tags='estado'
            )
            return redirect('listar_estados_servicio')
            
        except Exception as e:
            messages.error(request, f'❌ Error al crear estado: {str(e)}', extra_tags='estado')
            return redirect('crear_estado_servicio')
    
    # GET - Mostrar formulario
    from .models import EstadoDeServicio

    return render(request, 'estado_servicio_form.html', {
        'color_default': '#2563eb'
    })


@login_required
def eliminar_estado_servicio(request, id_estado):
    """Desactivar estado de servicio"""
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])
    
    try:
        from .models import EstadoDeServicio, OrdenServicio
        
        estado = get_object_or_404(EstadoDeServicio, pk=id_estado)
        
        # Verificar que no tenga órdenes asociadas
        ordenes_count = OrdenServicio.objects.filter(idEstadoDeServicio=estado).count()
        if ordenes_count > 0:
            messages.error(
                request,
                f'No se puede desactivar. Hay {ordenes_count} órdenes con este estado.',
                extra_tags='estado'
            )
            return redirect('listar_estados_servicio')
        
        estado.estado = 'INACTIVO'
        estado.save()
        
        messages.success(
            request,
            f'✅ Estado "{estado.get_nombreEstadoDeServicio_display()}" desactivado',
            extra_tags='estado'
        )
        return redirect('listar_estados_servicio')
        
    except Exception as e:
        messages.error(request, f'Error al desactivar: {str(e)}', extra_tags='estado')
        return redirect('listar_estados_servicio')


@login_required
def activar_estado_servicio(request, id_estado):
    """Reactivar un estado previamente desactivado"""
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    try:
        from .models import EstadoDeServicio

        estado = get_object_or_404(EstadoDeServicio, pk=id_estado)

        if estado.estado == 'ACTIVO':
            messages.info(
                request,
                'El estado ya se encuentra activo.',
                extra_tags='estado'
            )
            return redirect('listar_estados_servicio')

        estado.estado = 'ACTIVO'
        estado.save(update_fields=['estado'])

        messages.success(
            request,
            f'✅ Estado "{estado.get_nombreEstadoDeServicio_display()}" reactivado.',
            extra_tags='estado'
        )
        return redirect('listar_estados_servicio')

    except Exception as e:
        messages.error(request, f'Error al reactivar: {str(e)}', extra_tags='estado')
        return redirect('listar_estados_servicio')


@login_required
def borrar_estado_servicio(request, id_estado):
    """Elimina físicamente un estado de servicio"""
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])
    try:
        from .models import EstadoDeServicio, DetalleOrdenServicio
        estado = get_object_or_404(EstadoDeServicio, pk=id_estado)

        referencias = DetalleOrdenServicio.objects.filter(idEstadoDeServicio=estado).count()
        if referencias > 0:
            messages.error(
                request,
                f'❌ No se puede eliminar. Hay {referencias} equipos utilizando este estado.',
                extra_tags='estado'
            )
            return redirect('listar_estados_servicio')

        nombre_estado = estado.get_nombreEstadoDeServicio_display()
        estado.delete()
        messages.success(
            request,
            f'🗑️ Estado "{nombre_estado}" eliminado definitivamente.',
            extra_tags='estado'
        )
    except Exception as e:
        messages.error(request, f'❌ Error al eliminar estado: {str(e)}', extra_tags='estado')
    return redirect('listar_estados_servicio')


# ---------------------- COMANDO DE INICIALIZACIÓN ----------------------

def inicializar_estados_servicio():
    """Crear los estados de servicio por defecto si no existen"""
    from .models import EstadoDeServicio
    
    created_count = 0
    for nombre_estado, _ in EstadoDeServicio.ESTADOS_CHOICES:
        estado, created = EstadoDeServicio.objects.get_or_create(
            nombreEstadoDeServicio=nombre_estado,
            defaults={'estado': 'ACTIVO'}
        )
        if created:
            created_count += 1
    
    return created_count

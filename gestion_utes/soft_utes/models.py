from django.db import models
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.urls import reverse
from datetime import datetime


class MicroRed(models.Model):
    idMicroRed = models.AutoField(primary_key=True)
    nombreMicroRed = models.CharField(max_length=100)
    estado = models.CharField(max_length=100, default='ACTIVO')

    class Meta:
        ordering = ['nombreMicroRed']

    def __str__(self):
        return self.nombreMicroRed

class Establecimiento(models.Model):
    idEstablecimiento = models.AutoField(primary_key=True)
    NombreEstablecimiento = models.CharField(max_length=100)
    estado = models.CharField(max_length=100, default='ACTIVO')
    idMicroRed = models.ForeignKey(MicroRed, on_delete=models.CASCADE, null=True, blank=True)

    class Meta:
        ordering = ['NombreEstablecimiento']

    def __str__(self):
        return self.NombreEstablecimiento

class Area(models.Model):
    idArea = models.AutoField(primary_key=True)
    areaNombre = models.CharField(max_length=100)
    estado = models.CharField(max_length=100, default='ACTIVO')

class SubArea(models.Model):
    idSubarea = models.AutoField(primary_key=True)
    subareaNombre = models.CharField(max_length=100)
    idArea = models.ForeignKey(Area, on_delete=models.CASCADE)
    estado = models.CharField(max_length=100, default='ACTIVO')

class Cargo(models.Model):
    idCargo = models.AutoField(primary_key=True)
    Descripcion = models.CharField(max_length=100)
    estado = models.CharField(max_length=100, default='ACTIVO')

class Personal(models.Model):
    idPersonal = models.AutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    dni = models.CharField('DNI', max_length=8, unique=True)
    idCargo = models.ForeignKey(Cargo, on_delete=models.CASCADE)
    idArea = models.ForeignKey(Area, on_delete=models.CASCADE)
    Nombres = models.CharField(max_length=100)
    ApellidoPaterno = models.CharField(max_length=100)
    ApellidoMaterno = models.CharField(max_length=100)
    Telefono = models.CharField(max_length=9, blank=True, null=True)
    Correo = models.EmailField(max_length=100, blank=True, null=True)
    estado = models.CharField(max_length=100, default='ACTIVO')
    
    @property
    def Apellidos(self):
        """Devuelve los apellidos concatenados para plantillas heredadas."""
        return f"{self.ApellidoPaterno or ''} {self.ApellidoMaterno or ''}".strip()
    
    @property
    def nombres_completos(self):
        return f"{self.Nombres} {self.ApellidoPaterno} {self.ApellidoMaterno}".strip()

# Tabla: TipoEquipo
class TipoEquipo(models.Model):
    idTipoEquipo = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=100)
    estado = models.CharField(max_length=100, default='ACTIVO')
    def __str__(self):
        return self.nombre

# Tabla: Marca
class Marca(models.Model):
    idMarca = models.AutoField(primary_key=True)
    nombreMarca = models.CharField(max_length=100)
    estado = models.CharField(max_length=100, default='ACTIVO')
    def __str__(self):
        return self.nombreMarca

# Tabla: Modelo
class Modelo(models.Model):
    idModelo = models.AutoField(primary_key=True)
    idMarca = models.ForeignKey(Marca, on_delete=models.CASCADE)
    nombreModelo = models.CharField(max_length=100)
    descripcionModelo = models.CharField(max_length=400)
    Imagen = models.ImageField(upload_to='modelos/', null=True, blank=True)
    estado = models.CharField(max_length=100, default='ACTIVO')
    
    def __str__(self):
        return self.nombreModelo

# Tabla: EquiposInformatico
class EquiposInformatico(models.Model):
    Tipo_descripcion = [
        ('De Marca', 'de marca'),
        ('Compatible', 'compatible'),
        ('Otros', 'otros'),
    ]
    ESTADO_CHOICES = [
        ('ACTIVO', 'Activo'),
        ('INACTIVO', 'Inactivo'),
        ('MANTENIMIENTO', 'En Mantenimiento'),
        ('BAJA', 'Dado de Baja'),
    ]
    idLote = models.ForeignKey('Lote', on_delete=models.SET_NULL, null=True, blank=True)
    idEquipoInformatico = models.AutoField(primary_key=True)
    idTipoEquipo = models.ForeignKey(TipoEquipo, on_delete=models.CASCADE)
    idModelo = models.ForeignKey(Modelo, on_delete=models.SET_NULL, null=True, blank=True)
    nombreEquipoInformatico = models.CharField(max_length=100)
    codigoPatrimonial = models.CharField(max_length=200, unique=True, null=True, blank=True)
    numeroSerie = models.CharField(max_length=200, unique=True, null=True, blank=True)
    observacionEquipo = models.CharField(max_length=400)
    descripcionEquipo = models.CharField(max_length=100, choices=Tipo_descripcion)
    añoGarantia = models.PositiveIntegerField(null=True, blank=True)  
    fechaRegistro = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=100, choices=ESTADO_CHOICES, default='ACTIVO')

    def __str__(self):
        return self.nombreEquipoInformatico

# Tabla: TipoComponente
class TipoComponente(models.Model):
    idTipoComponente = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=100)
    estado = models.CharField(max_length=100, default='ACTIVO')

    def __str__(self):
        return self.nombre

class Caracteristicas(models.Model):
    idCaracteristica = models.AutoField(primary_key=True)
    descripcionCaracteristica = models.CharField(max_length=100)
    idTipoComponente = models.ForeignKey(TipoComponente, related_name='caracteristicas', on_delete=models.CASCADE)
    estado = models.CharField(max_length=100, default='ACTIVO')

    def __str__(self):
        return f"{self.nombreCaracteristica} ({self.idTipoComponente.nombre})"



class Componentes(models.Model):
    ESTADO_CHOICES = [
        ('DISPONIBLE', 'Disponible'),
        ('ASIGNADO', 'Asignado'),
        ('MANTENIMIENTO', 'En Mantenimiento'),
        ('BAJA', 'Dado de Baja'),
    ]
    
    Tipo_descripcion = [
        ('De Marca', 'de marca'),
        ('Compatible', 'compatible'),
        ('Otros', 'otros'),
    ]
    idLote = models.ForeignKey('Lote', on_delete=models.SET_NULL, null=True, blank=True)
    idComponente = models.AutoField(primary_key=True)
    idModelo = models.ForeignKey('Modelo', on_delete=models.CASCADE)
    idTipoComponente = models.ForeignKey(TipoComponente, on_delete=models.CASCADE)
    idEquipoInformatico = models.ForeignKey('EquiposInformatico', on_delete=models.SET_NULL, null=True, blank=True)
    nombreComponente = models.CharField(max_length=100)
    numeroSerie = models.CharField(max_length=50, blank=True, null=True, unique=True)
    descripcionComponente = models.CharField(max_length=100, choices=Tipo_descripcion)
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default='DISPONIBLE')

    def __str__(self):
        return self.nombreComponente

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        for caracteristica in self.idTipoComponente.caracteristicas.all():
            ComponenteCaracteristica.objects.get_or_create(
                idComponente=self,
                idCaracteristica=caracteristica
            )

class ComponenteCaracteristica(models.Model):
    idComponenteCaracteristica = models.AutoField(primary_key=True)  
    valor = models.CharField(max_length=255)  
    idCaracteristica = models.ForeignKey(Caracteristicas, on_delete=models.CASCADE)
    idComponente = models.ForeignKey(Componentes, on_delete=models.CASCADE)

    class Meta:
        db_table = 'ComponenteCaracteristica'


class Formato(models.Model):
    idFormato = models.AutoField(primary_key=True)
    codigoFormato = models.CharField(max_length=100)
    versionFormato = models.CharField(max_length=100)
    fechaFormato = models.DateTimeField(auto_now_add=True)
    estadoFormato = models.CharField(max_length=100)

class ActaSalida(models.Model):
    idActaSalida = models.AutoField(primary_key=True)
    codReq = models.CharField(max_length=50)
    idFormato = models.ForeignKey(Formato, on_delete=models.CASCADE)
    idEstablecimiento = models.ForeignKey(Establecimiento, on_delete=models.CASCADE)
    idPersonal = models.ForeignKey(Personal, on_delete=models.CASCADE)
    idEquipoInformatico = models.ForeignKey(EquiposInformatico, on_delete=models.SET_NULL, null=True, blank=True)
    fechaRegistro = models.DateField(auto_now_add=True)
    estado = models.CharField(max_length=100, default='ACTIVO')

class Lote(models.Model):
    idLote = models.AutoField(primary_key=True)
    cantidad = models.IntegerField()
    idModelo = models.ForeignKey(Modelo, on_delete=models.CASCADE)
    fechaAdquisicion= models.DateField()
    estado = models.CharField(max_length=100, default='ACTIVO')

class AsignacionEquipo(models.Model):
    idActaSalida = models.ForeignKey(ActaSalida, on_delete=models.CASCADE)
    idEquipoInformatico = models.ForeignKey(EquiposInformatico, on_delete=models.CASCADE)
    fechaAsignacion = models.DateTimeField(auto_now_add=True)


###############################################################
##  RECEPCION DE EQUIPOS INFORMATICOS Y ORDENES DE SERVICIO  ## 
###############################################################

##########################
##  PESTAÑA DOCUMENTO  ## 
#########################
class TipoDocumento(models.Model):
    idTipoDocumento = models.AutoField(primary_key=True)
    nombreTipoDocumento = models.CharField(max_length=100)
    estado = models.CharField(max_length=100, default='ACTIVO')

class Documento(models.Model):
    idDocumento = models.AutoField(primary_key=True)
    idTipoDocumento = models.ForeignKey(TipoDocumento, on_delete=models.CASCADE)
    fechaDeDocumento = models.DateField()
    codigoDocumento = models.CharField(max_length=100)
    asuntoDocumento = models.CharField(max_length=500)

##################################################
##  PESTAÑA DE EQUIPO INFORMATICO E INCIDENCIA  ## 
##################################################

class Categorias(models.Model):
    idCategoria = models.AutoField(primary_key=True)
    nombreCategoria = models.CharField(max_length=100)
    estado = models.CharField(max_length=100, default='ACTIVO')


class Incidencia(models.Model):
    idIncidencia = models.AutoField(primary_key=True)
    idCategoria = models.ForeignKey(Categorias, on_delete=models.CASCADE, null=True, blank=True)
    idTipoEquipo = models.ForeignKey(TipoEquipo, on_delete=models.SET_NULL, null=True, blank=True, related_name='incidencias')
    descripcionIncidencia = models.CharField(max_length=500)
    estado = models.CharField(max_length=100, default='ACTIVO')
    
    def save(self, *args, **kwargs):
        """
        Override save para asignar automáticamente tipo de equipo
        si no tiene uno asignado
        """
        # Si no tiene tipo asignado, asignarlo automáticamente
        if not self.idTipoEquipo and self.descripcionIncidencia:
            from .utils.incidencia_helpers import asignar_tipo_automatico
            tipo_auto = asignar_tipo_automatico(self)
            if tipo_auto:
                self.idTipoEquipo = tipo_auto
        
        super().save(*args, **kwargs)

###################################
##  RECEPCION DE EQUIPO GENERAL  ## 
###################################

class RecepcionEquipo(models.Model):
    idRecepcionEquipo = models.AutoField(primary_key=True)
    idDocumento = models.ForeignKey(Documento, on_delete=models.CASCADE)
    
    # Personal que ENVÍA el equipo (mensajero o encargado - cualquier trabajador)
    idPersonalEnvia = models.ForeignKey(Personal, on_delete=models.CASCADE, related_name='recepciones_enviadas', null=True, blank=True)
    
    # Jefe de establecimiento que AUTORIZA/MANDA (debe tener cargo de jefe/gerente)
    idPersonalJefe = models.ForeignKey(Personal, on_delete=models.CASCADE, related_name='recepciones_autorizadas', null=True, blank=True)
    
    # Personal de OGI que RECIBE el equipo (soporte técnico/OGI)
    idPersonalReceptor = models.ForeignKey(Personal, on_delete=models.CASCADE, related_name='recepciones_ogi', null=True, blank=True)

    # Área solicitante de la recepción (procedencia dentro del establecimiento)
    idAreaProcedencia = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, blank=True, related_name='recepciones_procedencia')
    
    idEstablecimiento = models.ForeignKey(Establecimiento, on_delete=models.CASCADE)
    
    CodigoRecepcion = models.CharField(max_length=100, null=True, blank=True, unique=True)
    fechaDeRecepcion = models.DateTimeField(auto_now_add=True)
    
    # Datos adicionales del personal que envía (whatsapp y correo de emergencia)
    WhatsApp = models.CharField(max_length=15, blank=True, null=True)
    correoEmergencia = models.CharField(max_length=100, blank=True, null=True)

    idEquipoInformatico = models.ForeignKey(EquiposInformatico, on_delete=models.CASCADE)
    idIncidencia = models.ForeignKey(Incidencia, on_delete=models.CASCADE)

    estado = models.CharField(max_length=100, default='ACTIVO')
    
    # URL pública de Cloudinary para compartir PDF de recepción
    url_pdf_recepcion = models.URLField(max_length=500, blank=True, null=True, verbose_name="URL PDF Recepción (Cloudinary)")
    
    def save(self, *args, **kwargs):
        # Auto-generar código de recepción si es nuevo o tiene código temporal
        if not self.CodigoRecepcion or self.CodigoRecepcion.startswith('REC-TEMP'):
            año_actual = datetime.now().year
            mes_actual = datetime.now().month
            
            # Buscar el último número del año actual
            últimas_recepciones = RecepcionEquipo.objects.filter(
                fechaDeRecepcion__year=año_actual,
                CodigoRecepcion__startswith=f'REC-{año_actual}-'
            ).exclude(
                CodigoRecepcion__startswith='REC-TEMP'
            ).order_by('-CodigoRecepcion')
            
            if últimas_recepciones.exists():
                último_código = últimas_recepciones.first().CodigoRecepcion
                try:
                    # Extraer número: REC-2025-0001 -> 1
                    partes = último_código.split('-')
                    if len(partes) >= 3:
                        último_número = int(partes[2])
                        siguiente_número = último_número + 1
                    else:
                        siguiente_número = 1
                except (ValueError, IndexError):
                    siguiente_número = 1
            else:
                siguiente_número = 1
            
            # Generar código: REC-2025-0001
            self.CodigoRecepcion = f"REC-{año_actual}-{siguiente_número:04d}"
        
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.CodigoRecepcion} - {self.idEquipoInformatico.nombreEquipoInformatico}"
    
    class Meta:
        verbose_name = "Recepción de Equipo"
        verbose_name_plural = "Recepciones de Equipos"
        ordering = ['-fechaDeRecepcion', '-CodigoRecepcion']

###########################
##  DETALLE DE RECEPCION ## 
###########################
class RecepcionEquipoDetalle(models.Model):
    idDetalle = models.AutoField(primary_key=True)
    idRecepcionEquipo = models.ForeignKey(RecepcionEquipo, on_delete=models.CASCADE, related_name='detalles')
    idEquipoInformatico = models.ForeignKey(EquiposInformatico, on_delete=models.CASCADE)
    idIncidencia = models.ForeignKey(Incidencia, on_delete=models.CASCADE)
    stickerId = models.CharField(max_length=50, blank=True, null=True, verbose_name='ID de Sticker')

    class Meta:
        verbose_name = "Detalle de Recepción"
        verbose_name_plural = "Detalles de Recepción"

###################################
##  ORDENES DE SERVICIO         ##
###################################

class EstadoDeServicio(models.Model):
    """
    Modelo para gestionar los estados de servicio de las órdenes.
    Los estados predefinidos son: nuevo, revisando, en garantia, solucionado, devuelto
    """
    ESTADOS_CHOICES = [
        ('nuevo', 'Nuevo'),
        ('revisando', 'Revisando'),
        ('en garantia', 'En Garantía'),
        ('solucionado', 'Solucionado'),
        ('devuelto', 'Devuelto'),
    ]

    ESTADO_REGISTRO_CHOICES = [
        ('ACTIVO', 'Activo'),
        ('INACTIVO', 'Inactivo'),
    ]

    idEstadoDeServicio = models.AutoField(primary_key=True)
    nombreEstadoDeServicio = models.CharField(
        max_length=100,
        unique=True,
    )
    colorHex = models.CharField(
        max_length=7,
        default='#2563eb',
        help_text='Color hexadecimal para identificar visualmente el estado'
    )
    estado = models.CharField(
        max_length=20,
        choices=ESTADO_REGISTRO_CHOICES,
        default='ACTIVO',
    )

    class Meta:
        verbose_name = "Estado de Servicio"
        verbose_name_plural = "Estados de Servicio"
        ordering = ['nombreEstadoDeServicio']

    def __str__(self):
        return self.nombreEstadoDeServicio

    def get_nombreEstadoDeServicio_display(self):
        return self.nombreEstadoDeServicio

class OrdenServicio(models.Model):
    """
    Orden de Servicio: Solo contiene la recepción y observaciones generales.
    El estado, diagnóstico, solución y PDF están en DetalleOrdenServicio (por equipo).
    """
    idOrdenServicio = models.AutoField(primary_key=True)
    idRecepcionEquipo = models.ForeignKey(RecepcionEquipo, on_delete=models.CASCADE, related_name='ordenes_servicio')
    codigoOrden = models.CharField(max_length=100, unique=True, blank=True, null=True)
    fechaCreacion = models.DateTimeField(auto_now_add=True)
    fechaActualizacion = models.DateTimeField(auto_now=True)
    observaciones = models.TextField(blank=True, null=True, verbose_name="Observaciones generales")

    @property
    def ruta_publica(self):
        """Retorna la ruta relativa para la vista pública de la orden."""
        try:
            return reverse('orden_servicio_publica', args=[self.idOrdenServicio])
        except Exception:
            return f"/orden-publica/{self.idOrdenServicio}/"
    
    def save(self, *args, **kwargs):
        # Auto-generar código de orden si es nuevo
        if not self.codigoOrden:
            año_actual = datetime.now().year
            
            # Buscar el último número del año actual
            últimas_ordenes = OrdenServicio.objects.filter(
                fechaCreacion__year=año_actual,
                codigoOrden__startswith=f'OS-{año_actual}-'
            ).order_by('-codigoOrden')
            
            if últimas_ordenes.exists():
                último_código = últimas_ordenes.first().codigoOrden
                try:
                    partes = último_código.split('-')
                    if len(partes) >= 3:
                        último_número = int(partes[2])
                        siguiente_número = último_número + 1
                    else:
                        siguiente_número = 1
                except (ValueError, IndexError):
                    siguiente_número = 1
            else:
                siguiente_número = 1
            
            self.codigoOrden = f"OS-{año_actual}-{siguiente_número:04d}"
        
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.codigoOrden} - {self.idRecepcionEquipo.CodigoRecepcion}"
    
    class Meta:
        verbose_name = "Orden de Servicio"
        verbose_name_plural = "Órdenes de Servicio"
        ordering = ['-fechaCreacion']

class DetalleOrdenServicio(models.Model):
    """
    Detalle por equipo: Cada equipo tiene su propio estado, diagnóstico, solución y PDF.
    Permite generar actas individuales para equipos con diferentes estados.
    """
    idDetalleOrden = models.AutoField(primary_key=True)
    idOrdenServicio = models.ForeignKey(OrdenServicio, on_delete=models.CASCADE, related_name='detalles')
    idEquipoInformatico = models.ForeignKey(EquiposInformatico, on_delete=models.CASCADE)
    idEstadoDeServicio = models.ForeignKey(EstadoDeServicio, on_delete=models.CASCADE, null=True, blank=True, verbose_name="Estado del equipo")
    diagnostico = models.TextField(blank=True, null=True)
    solucion = models.TextField(blank=True, null=True)
    recomendacion = models.TextField(blank=True, null=True)
    comentarioEstado = models.CharField(max_length=300, blank=True, null=True, verbose_name="Comentario del estado")
    stickerId = models.CharField(max_length=50, blank=True, null=True, verbose_name='ID de Sticker')
    fechaInicio = models.DateTimeField(auto_now_add=True)
    fechaFinalizacion = models.DateTimeField(blank=True, null=True)
    # Devolución
    mismo_personal_retorno = models.BooleanField(default=True, verbose_name="¿Mismo personal devuelve el equipo?")
    idPersonalRetorno = models.ForeignKey(Personal, on_delete=models.SET_NULL, null=True, blank=True, related_name='detalles_retorno', verbose_name="Personal que devuelve el equipo")
    
    # URLs públicas de Cloudinary para PDFs individuales por equipo
    url_pdf_orden = models.URLField(max_length=500, blank=True, null=True, verbose_name="URL PDF Orden Individual (Cloudinary)")
    url_pdf_acta = models.URLField(max_length=500, blank=True, null=True, verbose_name="URL PDF Acta Individual (Cloudinary)")
    
    def __str__(self):
        return f"Detalle {self.idDetalleOrden} - {self.idEquipoInformatico.nombreEquipo} ({self.idEstadoDeServicio.nombreEstadoDeServicio if self.idEstadoDeServicio else 'Sin estado'})"
    
    class Meta:
        verbose_name = "Detalle de Orden de Servicio"
        verbose_name_plural = "Detalles de Órdenes de Servicio"

    @property
    def sticker_resuelto(self):
        """
        Devuelve el sticker asociado al equipo, buscando en la recepción si no está guardado.
        """
        orden = getattr(self, 'idOrdenServicio', None)
        recepcion = getattr(orden, 'idRecepcionEquipo', None) if orden else None
        mapping_val = None
        if recepcion:
            mapping = getattr(recepcion, '_stickers_por_equipo', None)
            if mapping is None:
                mapping = {}
                for detalle in recepcion.detalles.all():
                    eq_id = detalle.idEquipoInformatico_id
                    if eq_id not in mapping and detalle.stickerId:
                        mapping[eq_id] = detalle.stickerId
                recepcion._stickers_por_equipo = mapping
            mapping_val = mapping.get(self.idEquipoInformatico_id, '')

        # Priorizar siempre el sticker de la recepción (última edición); si no existe, usar el guardado en la orden
        if mapping_val:
            return mapping_val
        return self.stickerId or ''


class DiagnosticoCatalogo(models.Model):
    idDiagnosticoCatalogo = models.AutoField(primary_key=True)
    incidencia = models.ForeignKey(Incidencia, on_delete=models.CASCADE, related_name='diagnosticos_catalogo')
    nombre = models.CharField(max_length=400)
    estado = models.CharField(max_length=20, default='ACTIVO')

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class SolucionCatalogo(models.Model):
    idSolucionCatalogo = models.AutoField(primary_key=True)
    diagnostico = models.ForeignKey(DiagnosticoCatalogo, on_delete=models.CASCADE, related_name='soluciones_catalogo')
    nombre = models.CharField(max_length=400)
    estado = models.CharField(max_length=20, default='ACTIVO')

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class RecomendacionCatalogo(models.Model):
    idRecomendacionCatalogo = models.AutoField(primary_key=True)
    solucion = models.ForeignKey(SolucionCatalogo, on_delete=models.CASCADE, related_name='recomendaciones_catalogo')
    nombre = models.CharField(max_length=400)
    estado = models.CharField(max_length=20, default='ACTIVO')

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

from django.core.management.base import BaseCommand
from django.db import transaction
from soft_utes.models import OrdenServicio, DetalleOrdenServicio


class Command(BaseCommand):
    help = 'Elimina detalles de orden duplicados (mismo equipo en la misma orden)'

    def handle(self, *args, **options):
        ordenes_afectadas = 0
        detalles_eliminados = 0
        
        ordenes = OrdenServicio.objects.all()
        
        for orden in ordenes:
            equipos_vistos = set()
            detalles_a_eliminar = []
            
            for detalle in orden.detalles.all().order_by('idDetalleOrden'):
                equipo_id = detalle.idEquipoInformatico_id
                
                if equipo_id in equipos_vistos:
                    # Este es un duplicado
                    detalles_a_eliminar.append(detalle.idDetalleOrden)
                else:
                    equipos_vistos.add(equipo_id)
            
            if detalles_a_eliminar:
                with transaction.atomic():
                    DetalleOrdenServicio.objects.filter(
                        idDetalleOrden__in=detalles_a_eliminar
                    ).delete()
                    
                    ordenes_afectadas += 1
                    detalles_eliminados += len(detalles_a_eliminar)
                    
                    self.stdout.write(
                        self.style.WARNING(
                            f'Orden {orden.codigoOrden}: Eliminados {len(detalles_a_eliminar)} detalles duplicados'
                        )
                    )
        
        if ordenes_afectadas > 0:
            self.stdout.write(
                self.style.SUCCESS(
                    f'✅ Proceso completado: {ordenes_afectadas} órdenes limpiadas, {detalles_eliminados} detalles duplicados eliminados'
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS('✅ No se encontraron detalles duplicados')
            )

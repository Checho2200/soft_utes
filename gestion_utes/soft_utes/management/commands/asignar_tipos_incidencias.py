"""
Comando de gestión Django para asignar tipos a incidencias
"""
from django.core.management.base import BaseCommand
from soft_utes.utils.incidencia_helpers import procesar_incidencias_sin_tipo


class Command(BaseCommand):
    help = 'Asigna tipos de equipo automáticamente a incidencias sin tipo'

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING('Procesando incidencias sin tipo...'))
        
        contador = procesar_incidencias_sin_tipo()
        
        if contador > 0:
            self.stdout.write(
                self.style.SUCCESS(f'✅ Se asignaron tipos a {contador} incidencias')
            )
        else:
            self.stdout.write(
                self.style.SUCCESS('✅ No hay incidencias sin tipo para procesar')
            )

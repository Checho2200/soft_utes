from django.core.management.base import BaseCommand
from soft_utes.views import inicializar_estados_servicio

class Command(BaseCommand):
    help = 'Inicializa los estados de servicio por defecto si no existen'

    def handle(self, *args, **options):
        created = inicializar_estados_servicio()
        if created:
            self.stdout.write(self.style.SUCCESS(f'Estados creados: {created}'))
        else:
            self.stdout.write('No se crearon estados (ya existían)')

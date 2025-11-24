from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('soft_utes', '0014_tratamientoincidenciaorden'),
    ]

    operations = [
        migrations.DeleteModel(
            name='TratamientoIncidenciaOrden',
        ),
    ]

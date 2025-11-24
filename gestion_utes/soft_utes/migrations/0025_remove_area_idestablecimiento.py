from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('soft_utes', '0024_detalleordenservicio_comentarioestado_and_more'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='area',
            name='idEstablecimiento',
        ),
    ]

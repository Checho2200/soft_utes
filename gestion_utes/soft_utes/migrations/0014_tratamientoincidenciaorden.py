from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('soft_utes', '0013_recepcionequipo_idpersonaljefe_and_more'),
    ]

    operations = [
        migrations.CreateModel(
            name='TratamientoIncidenciaOrden',
            fields=[
                ('idTratamientoIncidencia', models.AutoField(primary_key=True, serialize=False)),
                ('diagnostico', models.TextField(blank=True, null=True)),
                ('solucion', models.TextField(blank=True, null=True)),
                ('recomendacion', models.TextField(blank=True, null=True)),
                ('detalle_orden', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='tratamientos_incidencia', to='soft_utes.detalleordenservicio')),
                ('detalle_recepcion', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='tratamientos_de_orden', to='soft_utes.recepcionequipodetalle')),
            ],
            options={
                'verbose_name': 'Tratamiento de Incidencia',
                'verbose_name_plural': 'Tratamientos de Incidencias',
                'unique_together': {('detalle_orden', 'detalle_recepcion')},
            },
        ),
    ]

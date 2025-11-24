from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('soft_utes', '0025_remove_area_idestablecimiento'),
    ]

    operations = [
        migrations.AddField(
            model_name='recepcionequipo',
            name='idAreaProcedencia',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='recepciones_procedencia', to='soft_utes.area'),
        ),
    ]

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('website', '0024_calificacionservicio'),
    ]

    operations = [
        migrations.AddField(
            model_name='reserva',
            name='recordatorio_24h_enviado',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='suscripcionprestador',
            name='recordatorio_fin_periodo_enviado',
            field=models.BooleanField(default=False),
        ),
    ]

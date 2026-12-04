from django.db import migrations


def ensure_certification_column(apps, schema_editor):
    Prestador = apps.get_model('website', 'Prestador')
    field = Prestador._meta.get_field('numero_certificacion_sanitaria')
    table = Prestador._meta.db_table

    with schema_editor.connection.cursor() as cursor:
        columns = {
            column.name
            for column in schema_editor.connection.introspection.get_table_description(
                cursor,
                table,
            )
        }

    if field.column not in columns:
        schema_editor.add_field(Prestador, field)


class Migration(migrations.Migration):

    atomic = False

    dependencies = [
        ('website', '0020_alter_documentocertificacionsanitaria_table'),
    ]

    operations = [
        migrations.RunPython(
            ensure_certification_column,
            migrations.RunPython.noop,
        ),
    ]

from django.db import migrations


def fix_admin_roles(apps, schema_editor):
    CustomUser = apps.get_model('userprofile', 'CustomUser')
    CustomUser.objects.filter(is_staff=True, role='user').update(role='admin')


class Migration(migrations.Migration):

    dependencies = [
        ('userprofile', '0003_notification'),
    ]

    operations = [
        migrations.RunPython(fix_admin_roles, migrations.RunPython.noop),
    ]

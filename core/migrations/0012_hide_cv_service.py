"""Take the CV service off the site. Rows are hidden, not deleted, in case an order refers to them."""

from django.db import migrations


def hide(apps, schema_editor):
    apps.get_model("core", "Service").objects.filter(slug="cv-job-applications").update(is_published=False)
    apps.get_model("core", "Package").objects.filter(name="CV & Job Applications").update(is_published=False)


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0011_cv_contact_choice"),
    ]

    operations = [
        migrations.RunPython(hide, migrations.RunPython.noop),
    ]

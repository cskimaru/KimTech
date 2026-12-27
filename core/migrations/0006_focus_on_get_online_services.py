"""Hide the vendor partnerships and the cloud consulting services and packages.

The business is starting with domains, email, websites and backups. Nothing is deleted:
tick "is published" in the admin (or reverse this migration) to show a row again.
"""

from django.db import migrations

SERVICES = [
    "cloud-multi-cloud-consulting",
    "thales-data-protection-key-management",
    "managed-security-services",
    "security-compliance-advisory",
]
PARTNERS = ["thales", "emudhra"]
PACKAGES = [
    "Cloud Key Audit",
    "Multi-Cloud Key Protection",
    "Managed Oversight Retainer",
    "Digital Signature Enablement",
]


def set_published(apps, value):
    apps.get_model("core", "Service").objects.filter(slug__in=SERVICES).update(is_published=value)
    apps.get_model("core", "Partner").objects.filter(slug__in=PARTNERS).update(is_published=value)
    apps.get_model("core", "Package").objects.filter(name__in=PACKAGES, category="cloud").update(is_published=value)


def hide(apps, schema_editor):
    set_published(apps, False)


def show(apps, schema_editor):
    set_published(apps, True)


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0005_seed_hosting_and_domain_packages"),
    ]

    operations = [
        migrations.RunPython(hide, show),
    ]

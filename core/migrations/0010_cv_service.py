"""Add the CV and job application service and package. Existing rows are left alone."""

from django.db import migrations


def add(apps, schema_editor):
    apps.get_model("core", "Service").objects.get_or_create(
        slug="cv-job-applications",
        defaults={
            "category": "online",
            "title": "CVs & job applications",
            "icon": "📄",
            "summary": "Your CV, cover letter and LinkedIn profile, written clearly and laid out well.",
            "description": "Send us your current CV or your details on WhatsApp. We write and lay it out using "
            "only the information you give us, and send it to you as Word and PDF. We can't promise you a job or an interview.",
            "order": 0,
        },
    )
    apps.get_model("core", "Package").objects.get_or_create(
        name="CV & Job Applications",
        defaults={
            "category": "online",
            "tagline": "A clear, professional CV",
            "price_description": "From KES 500",
            "features": (
                "CV rewritten and laid out: KES 500\n"
                "CV and cover letter: KES 800\n"
                "CV, cover letter and LinkedIn profile: KES 1,500\n"
                "Sent to you as Word and PDF\n"
                "One round of changes included"
            ),
            "order": 0,
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0009_contact_service_choices"),
    ]

    operations = [
        # Kept on reverse: customers' orders may refer to it. Unpublish it in the admin instead.
        migrations.RunPython(add, migrations.RunPython.noop),
    ]

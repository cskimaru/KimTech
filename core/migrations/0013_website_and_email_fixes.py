"""Add the "Website & Email Fixes" service and package. Existing rows are left alone."""

from django.db import migrations

NAME = "Website & Email Fixes"


def add(apps, schema_editor):
    apps.get_model("core", "Service").objects.get_or_create(
        slug="website-email-fixes",
        defaults={
            "category": "online",
            "title": NAME,
            "icon": "🔧",
            "summary": "Email going to spam, a website that is down or shows \"Not secure\"? We find the cause and fix it.",
            "description": "We look at the problem first, then tell you what is wrong and what the fix costs. We work "
            "remotely and make a backup before changing your website. Please don't send passwords through our "
            "forms; we'll agree a safe way to give us access.",
            "order": 0,
        },
    )
    apps.get_model("core", "Package").objects.get_or_create(
        name=NAME,
        defaults={
            "category": "online",
            "tagline": "For a website or email that isn't working",
            "price_description": "From KES 2,500 per fix",
            "features": (
                "Business email going to spam or not arriving\n"
                "Website down or showing \"Not secure\"\n"
                "Moving a domain, website or email to a new provider\n"
                "We check the problem and agree the price first\n"
                "We tell you honestly if we can't help"
            ),
            "order": 0,
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0012_hide_cv_service"),
    ]

    operations = [
        # Kept on reverse: customers' orders may refer to it. Unpublish it in the admin instead.
        migrations.RunPython(add, migrations.RunPython.noop),
    ]

"""Add the "Get Found on Google" package. Does nothing if one with that name exists."""

from django.db import migrations

NAME = "Get Found on Google"


def add(apps, schema_editor):
    apps.get_model("core", "Package").objects.get_or_create(
        name=NAME,
        defaults={
            "category": "online",
            "tagline": "Help nearby customers find you",
            "price_description": "KES 1,500 one-time",
            "features": (
                "Google Business Profile created or tidied up\n"
                "Phone, opening hours and location added, with photos you send us\n"
                "WhatsApp link customers can tap\n"
                "Your profile stays in your own Google account\n"
                "Google decides when it is verified, which can take several days"
            ),
            "order": 0,
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0006_focus_on_get_online_services"),
    ]

    operations = [
        # Kept on reverse: customers' orders may refer to it. Unpublish it in the admin instead.
        migrations.RunPython(add, migrations.RunPython.noop),
    ]

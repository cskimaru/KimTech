"""Rewrite the service and package text so it only promises what can be delivered.

Removes guarantees outside our control and hides email/SMS campaigns, which aren't
offered yet. Nothing is deleted; hidden rows can be published again in the admin.
"""

from django.db import migrations

SERVICES = {
    "domain-names": (
        "Domain names",
        "Your own web address, like yourname.co.ke or yourname.com, registered in your name.",
        "We check that the name is available, register it for you once you've paid, connect it to your "
        "website or email, and remind you before it's due for renewal.",
    ),
    "business-email": (
        "Business email",
        "An address like info@yourname.co.ke that arrives in the inbox you already use.",
        "We forward your new address to your Gmail or Outlook, help you send from it, and add the records "
        "(SPF, DKIM and DMARC) that help other mail services trust your messages.",
    ),
    "websites": (
        "Websites",
        "Simple websites that work well on phones, for shops, churches, schools and professionals.",
        "Up to five pages in the standard package, with a secure connection (HTTPS), a WhatsApp button and a "
        "map. We agree the pages and the price with you before we start.",
    ),
    "memorial-websites": (
        "Memorial websites",
        "A website for a loved one's story, photos and tributes that invited family members can add to.",
        "Family members sign in to add stories and photographs to each chapter. Tributes appear only after "
        "the family approves them, and the family can preview the site privately before it opens.",
    ),
    "cloud-backup": (
        "Backup setup",
        "We set up automatic copies of your photos and documents to your own cloud account.",
        "We use a service such as Google Drive or OneDrive, in your name, and show you how to get a file "
        "back. Any storage you need beyond the free allowance is paid to that service.",
    ),
}

PACKAGES = {
    "Starter": (
        "Domain + business email",
        [
            "A .co.ke domain in your name",
            "One email address on your domain, forwarded to your inbox",
            "Set up for you, with help sending from it",
            "Renewal from KES 2,500 a year",
        ],
    ),
    "Business Website": (
        "Everything in Starter, plus a website",
        [
            "Website up to 5 pages",
            "WhatsApp button and map",
            "Secure connection (HTTPS)",
            "You provide the text and photos; we help you tidy them",
            "Hosting and small updates from KES 6,000 a year",
        ],
    ),
    "Memorial Website": (
        "A place for their story",
        [
            "Domain in the family's name",
            "Family accounts, life chapters and tributes",
            "Private preview before it opens",
            "Hosting, with daily backups, from KES 18,000 a year",
        ],
    ),
    "Web Hosting": (
        "Hosting for one website",
        [
            "Hosting account set up for you",
            "Secure connection (HTTPS)",
            "Help moving an existing website",
            "We confirm the space and features before you pay",
        ],
    ),
    "Domain Name": (
        "Your own web address",
        [
            "Registered in your name",
            "Connected to your website or email",
            "Reminder before renewal is due",
            "Help transferring from another provider",
        ],
    ),
}


def rewrite(apps, schema_editor):
    Service = apps.get_model("core", "Service")
    Package = apps.get_model("core", "Package")
    for slug, (title, summary, description) in SERVICES.items():
        Service.objects.filter(slug=slug).update(title=title, summary=summary, description=description)
    for name, (tagline, features) in PACKAGES.items():
        Package.objects.filter(name=name, category="online").update(tagline=tagline, features="\n".join(features))
    Service.objects.filter(slug="email-sms-campaigns").update(is_published=False)
    Package.objects.filter(name="Cloud & Campaigns").update(is_published=False)
    Service.objects.get_or_create(
        slug="google-business-profile",
        defaults={
            "category": "online",
            "title": "Google Business Profile",
            "icon": "📍",
            "summary": "Help nearby customers find you on Google Search and Maps.",
            "description": "We create or tidy up your profile with your phone number, opening hours, location "
            "and the photos you send us. Google decides when a profile is verified and where it appears.",
            "order": 0,
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0007_get_found_on_google_package"),
    ]

    operations = [
        migrations.RunPython(rewrite, migrations.RunPython.noop),
    ]

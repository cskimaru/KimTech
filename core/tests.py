from django.core import mail
from django.core.cache import cache
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .middleware import (
    ADMIN_LOGIN_MAX_ATTEMPTS,
    CLOUDFLARE_WORKER_IP,
    admin_login_throttle_key,
    get_client_ip,
)
from .models import ContactMessage, EngagementModel, Package, Partner, Service


class PublicPagesTests(TestCase):
    def test_home_page_loads(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nabec Networks Connection")

    def test_about_page_loads(self):
        response = self.client.get(reverse("about"))
        self.assertEqual(response.status_code, 200)

    def test_services_page_lists_published_services_only(self):
        Service.objects.create(title="Visible Service", summary="x", is_published=True)
        Service.objects.create(title="Hidden Service", summary="x", is_published=False)
        response = self.client.get(reverse("services"))
        self.assertContains(response, "Visible Service")
        self.assertNotContains(response, "Hidden Service")

    def test_partnerships_hub_lists_published_partners_only(self):
        Partner.objects.create(name="Visible Partner", one_liner="x", about="x", is_published=True)
        Partner.objects.create(name="Hidden Partner", one_liner="x", about="x", is_published=False)
        response = self.client.get(reverse("partnerships"))
        self.assertContains(response, "Visible Partner")
        self.assertNotContains(response, "Hidden Partner")

    def test_partner_detail_page_loads(self):
        partner = Partner.objects.create(name="Test Partner", slug="test-partner", one_liner="x", about="x")
        EngagementModel.objects.create(
            partner=partner, name="Test Model", how_it_works="works", how_beka_monetizes="pays"
        )
        response = self.client.get(reverse("partner_detail", args=["test-partner"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Model")

    def test_unpublished_partner_detail_returns_404(self):
        Partner.objects.create(
            name="Hidden Partner", slug="hidden-partner", one_liner="x", about="x", is_published=False
        )
        response = self.client.get(reverse("partner_detail", args=["hidden-partner"]))
        self.assertEqual(response.status_code, 404)

    def test_old_thales_partnership_url_redirects(self):
        # The starter content already includes Thales; create it only if it's missing.
        Partner.objects.get_or_create(slug="thales", defaults={"name": "Thales", "one_liner": "x", "about": "x"})
        Partner.objects.filter(slug="thales").update(is_published=True)
        response = self.client.get("/thales-partnership/")
        self.assertRedirects(response, reverse("partner_detail", args=["thales"]), status_code=301)

    def test_packages_page_loads(self):
        Package.objects.create(
            name="Test Package", price_description="Free", features="One\nTwo"
        )
        response = self.client.get(reverse("packages"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Package")

    def test_privacy_policy_loads(self):
        response = self.client.get(reverse("privacy_policy"))
        self.assertEqual(response.status_code, 200)

    def test_sitemap_and_robots(self):
        self.assertEqual(
            self.client.get("/sitemap.xml").status_code, 200
        )
        self.assertEqual(self.client.get("/robots.txt").status_code, 200)

    @override_settings(ALLOWED_HOSTS=["nabec.co.ke"])
    def test_sitemap_uses_the_real_domain(self):
        response = self.client.get("/sitemap.xml", HTTP_HOST="nabec.co.ke")
        self.assertContains(response, "://nabec.co.ke/packages/")
        self.assertNotContains(response, "example.com")

    def test_canonical_link_ignores_query_string(self):
        with self.settings(CANONICAL_HOST="testserver"):
            response = self.client.get(reverse("contact") + "?service=memorial")
        self.assertContains(response, '<link rel="canonical" href="http://testserver/contact/">')

    def test_privacy_policy_covers_orders(self):
        self.assertContains(self.client.get(reverse("privacy_policy")), "M-Pesa confirmation")

    def test_privacy_policy_names_the_services_that_receive_visit_data(self):
        response = self.client.get(reverse("privacy_policy"))
        for name in ["Render", "Cloudflare", "ora.ai"]:
            self.assertContains(response, name)

    def test_404_uses_custom_template(self):
        response = self.client.get("/this-page-does-not-exist/")
        self.assertEqual(response.status_code, 404)


class ContactFormTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_valid_submission_saves_and_redirects(self):
        response = self.client.post(
            reverse("contact"),
            {
                "name": "Jane Doe",
                "email": "jane@example.com",
                "company": "Example Co",
                "phone": "",
                "service_interest": "website",
                "message": "We need a website.",
                "website": "",
            },
        )
        self.assertRedirects(response, reverse("contact"))
        self.assertEqual(ContactMessage.objects.count(), 1)
        saved = ContactMessage.objects.first()
        self.assertEqual(saved.email, "jane@example.com")

    def test_honeypot_field_rejects_bots(self):
        response = self.client.post(
            reverse("contact"),
            {
                "name": "Bot",
                "email": "bot@example.com",
                "message": "spam",
                "service_interest": "other",
                "website": "http://spam.example",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_missing_required_field_does_not_save(self):
        response = self.client.post(
            reverse("contact"),
            {"name": "", "email": "jane@example.com", "message": "Hi"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_notification_email_sent_when_configured(self):
        with self.settings(CONTACT_NOTIFY_EMAIL="ops@beka.co.ke"):
            self.client.post(
                reverse("contact"),
                {
                    "name": "Jane Doe",
                    "email": "jane@example.com",
                    "message": "Need a quote.",
                    "service_interest": "backup",
                    "website": "",
                },
            )
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("ops@beka.co.ke", mail.outbox[0].to)


class ContactFormRateLimitTests(TestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def _post(self):
        return self.client.post(
            reverse("contact"),
            {
                "name": "Jane Doe",
                "email": "jane@example.com",
                "message": "Hello there, this is a test message.",
                "service_interest": "other",
                "website": "",
            },
        )

    def test_excess_submissions_from_same_ip_are_blocked(self):
        from .views import CONTACT_RATE_LIMIT_MAX_ATTEMPTS

        for _ in range(CONTACT_RATE_LIMIT_MAX_ATTEMPTS):
            response = self._post()
            self.assertRedirects(response, reverse("contact"))

        blocked_count_before = ContactMessage.objects.count()
        response = self._post()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "too many times")
        self.assertEqual(ContactMessage.objects.count(), blocked_count_before)


class AdminLoginThrottleTests(TestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def test_admin_login_blocked_after_too_many_failures(self):
        login_url = reverse("admin:login")
        for _ in range(ADMIN_LOGIN_MAX_ATTEMPTS):
            self.client.post(login_url, {"username": "nope", "password": "wrong"})

        key = admin_login_throttle_key("127.0.0.1")
        self.assertGreaterEqual(cache.get(key, 0), ADMIN_LOGIN_MAX_ATTEMPTS)

        response = self.client.post(login_url, {"username": "nope", "password": "wrong"})
        self.assertEqual(response.status_code, 429)


    def _attempts(self, count, headers_for):
        login_url = reverse("admin:login")
        for n in range(count):
            response = self.client.post(
                login_url, {"username": "nope", "password": "wrong"}, **headers_for(n)
            )
        return response

    @override_settings(TRUST_CLOUDFLARE_HEADERS=True)
    def test_changing_x_forwarded_for_does_not_avoid_the_block(self):
        response = self._attempts(
            ADMIN_LOGIN_MAX_ATTEMPTS + 1,
            lambda n: {
                "HTTP_X_FORWARDED_FOR": f"198.51.100.{n}, 203.0.113.7, 172.71.0.1, 10.0.0.{n}",
                "HTTP_CF_CONNECTING_IP": "203.0.113.7",
                "REMOTE_ADDR": f"10.0.0.{n}",
            },
        )
        self.assertEqual(response.status_code, 429)

    @override_settings(TRUST_CLOUDFLARE_HEADERS=True)
    def test_block_does_not_affect_other_visitors(self):
        self._attempts(ADMIN_LOGIN_MAX_ATTEMPTS + 1, lambda n: {"HTTP_CF_CONNECTING_IP": "203.0.113.7"})
        response = self._attempts(1, lambda n: {"HTTP_CF_CONNECTING_IP": "203.0.113.8"})
        self.assertEqual(response.status_code, 200)

    @override_settings(TRUST_CLOUDFLARE_HEADERS=False)
    def test_forged_cloudflare_header_does_not_avoid_the_block_elsewhere(self):
        response = self._attempts(
            ADMIN_LOGIN_MAX_ATTEMPTS + 1,
            lambda n: {"HTTP_CF_CONNECTING_IP": f"198.51.100.{n}", "HTTP_X_FORWARDED_FOR": f"198.51.100.{n}"},
        )
        self.assertEqual(response.status_code, 429)


@override_settings(TRUST_CLOUDFLARE_HEADERS=True)
class ClientIpTests(SimpleTestCase):
    def _ip(self, **headers):
        return get_client_ip(RequestFactory().get("/", **{"REMOTE_ADDR": "10.0.0.1", **headers}))

    def test_missing_or_invalid_header_falls_back_to_the_connection(self):
        self.assertEqual(self._ip(HTTP_X_FORWARDED_FOR="198.51.100.1"), "10.0.0.1")
        self.assertEqual(self._ip(HTTP_CF_CONNECTING_IP="not-an-address"), "10.0.0.1")
        self.assertEqual(self._ip(REMOTE_ADDR=""), "unknown")

    def test_ipv6_addresses_in_one_network_count_as_one_visitor(self):
        first = self._ip(HTTP_CF_CONNECTING_IP="2001:db8:1:2::1")
        self.assertEqual(first, self._ip(HTTP_CF_CONNECTING_IP="2001:db8:1:2:ffff::9"))
        self.assertNotEqual(first, self._ip(HTTP_CF_CONNECTING_IP="2001:db8:1:3::1"))

    def test_visitor_is_found_behind_our_worker(self):
        worker = str(CLOUDFLARE_WORKER_IP)
        for forged in ["", "198.51.100.1, ", f"198.51.100.1, {worker}, "]:
            with self.subTest(forged=forged):
                ip = self._ip(
                    HTTP_CF_CONNECTING_IP=worker,
                    HTTP_X_FORWARDED_FOR=f"{forged}203.0.113.7, {worker}, 10.0.0.1",
                )
                self.assertEqual(ip, "203.0.113.7")

    def test_someone_elses_worker_cannot_choose_its_address(self):
        worker = str(CLOUDFLARE_WORKER_IP)
        shared = self._ip(HTTP_CF_CONNECTING_IP=worker)
        ip = self._ip(
            HTTP_CF_CONNECTING_IP=worker,
            HTTP_X_FORWARDED_FOR=f"198.51.100.1, {worker}, {worker}, 10.0.0.1",
        )
        self.assertEqual(ip, shared)


class SecurityHeadersTests(TestCase):
    def test_public_page_has_strict_csp(self):
        response = self.client.get(reverse("home"))
        self.assertIn("Content-Security-Policy", response.headers)
        self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])
        self.assertIn("Permissions-Policy", response.headers)

    def test_admin_page_is_not_forced_into_site_csp(self):
        response = self.client.get(reverse("admin:login"))
        self.assertNotIn("Content-Security-Policy", response.headers)


class GetOnlineContentTests(TestCase):
    """The Get online services, packages and memorial section, seeded on first deploy."""

    def test_starter_content_is_seeded_by_migrations(self):
        self.assertTrue(Service.objects.filter(slug="memorial-websites", category="online").exists())
        self.assertEqual(Service.objects.filter(category="online").count(), 9)
        self.assertEqual(Service.objects.filter(category="cloud").count(), 4)
        self.assertEqual(Package.objects.filter(category="online").count(), 9)
        self.assertTrue(Partner.objects.filter(slug="thales", status="planned").exists())

    def test_home_shows_online_services_memorial_section_and_whatsapp(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "What we can set up for you")
        self.assertContains(response, "Business email")
        self.assertContains(response, "Keep their story, together")
        self.assertContains(response, "https://wa.me/254702857036")

    def test_vendor_and_cloud_consulting_offers_are_hidden_but_kept(self):
        pages = ["home", "about", "services", "packages", "contact", "order", "privacy_policy"]
        for name in pages:
            html = self.client.get(reverse(name)).content.decode().lower()
            for word in ["thales", "emudhra", "multi-cloud", "ciphertrust", "/partnerships/"]:
                self.assertNotIn(word, html, f"{word} on {name}")
        self.assertRedirects(self.client.get(reverse("partnerships")), reverse("services"))
        self.assertEqual(self.client.get(reverse("partner_detail", args=["thales"])).status_code, 404)
        self.assertNotContains(self.client.get("/sitemap.xml"), "partnerships")
        self.assertEqual(Partner.objects.count(), 2)

    def test_site_makes_no_promises_it_cannot_keep(self):
        banned = [
            "always works", "never lapses", "not spam", "nothing is lost", "renewed on time", "free ssl",
            "every photo backed up", "bulk sms", "campaigns", "same day", "whenever you need", "new, registered",
        ]  # fmt: skip
        for name in ["home", "about", "services", "packages", "contact", "order"]:
            html = self.client.get(reverse(name)).content.decode().lower()
            for phrase in banned:
                self.assertNotIn(phrase, html, f"{phrase} on {name}")

    def test_publishing_a_partner_brings_the_section_back(self):
        Partner.objects.filter(slug="thales").update(is_published=True)
        self.assertContains(self.client.get(reverse("home")), "/partnerships/thales/")
        self.assertContains(self.client.get("/sitemap.xml"), "/partnerships/")

    def test_unpublished_online_service_is_hidden(self):
        Service.objects.filter(slug="cloud-backup").update(is_published=False)
        response = self.client.get(reverse("services"))
        self.assertContains(response, "Business email")
        self.assertNotContains(response, "Backup setup")

    def test_packages_page_shows_online_packages(self):
        response = self.client.get(reverse("packages"))
        self.assertContains(response, "Memorial Website")

    def test_contact_link_preselects_the_service(self):
        response = self.client.get(reverse("contact") + "?service=memorial")
        self.assertContains(response, '<option value="memorial" selected>')
        response = self.client.get(reverse("contact") + "?service=nonsense")
        self.assertContains(response, '<option value="other" selected>')


@override_settings(ALLOWED_HOSTS=["nabec.co.ke", "nabec-networks-connection.onrender.com"])
class CanonicalHostTests(TestCase):
    def test_other_host_redirects_to_the_real_domain(self):
        with self.settings(CANONICAL_HOST="nabec.co.ke"):
            response = self.client.get("/packages/?x=1", HTTP_HOST="nabec-networks-connection.onrender.com")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "https://nabec.co.ke/packages/?x=1")

    def test_real_domain_is_served(self):
        with self.settings(CANONICAL_HOST="nabec.co.ke"):
            response = self.client.get("/", HTTP_HOST="nabec.co.ke")
        self.assertEqual(response.status_code, 200)


class NavigationTests(TestCase):
    def test_menu_has_home_and_marks_the_current_page(self):
        response = self.client.get(reverse("packages"))
        self.assertContains(response, '>Home</a>')
        self.assertContains(response, 'class="is-current" aria-current="page">Packages</a>')


class EnsureAdminCommandTests(TestCase):
    def _run(self, **env):
        import os
        from io import StringIO
        from unittest import mock

        from django.core.management import call_command

        with mock.patch.dict(os.environ, env, clear=False):
            call_command("ensure_admin", stdout=StringIO(), stderr=StringIO())

    def test_creates_admin_once_and_never_changes_it(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        self._run(DJANGO_SUPERUSER_USERNAME="kimaru", DJANGO_SUPERUSER_EMAIL="info@nabec.co.ke",
                  DJANGO_SUPERUSER_PASSWORD="a-long-and-unusual-passphrase-42")  # fmt: skip
        admin = User.objects.get(username="kimaru")
        self.assertTrue(admin.is_superuser)
        self._run(DJANGO_SUPERUSER_USERNAME="kimaru", DJANGO_SUPERUSER_PASSWORD="something-else-entirely-77")
        admin.refresh_from_db()
        self.assertTrue(admin.check_password("a-long-and-unusual-passphrase-42"))
        self.assertEqual(User.objects.count(), 1)

    def test_weak_password_or_missing_settings_create_nothing(self):
        from django.contrib.auth import get_user_model

        self._run(DJANGO_SUPERUSER_USERNAME="kimaru", DJANGO_SUPERUSER_PASSWORD="123")
        self._run(DJANGO_SUPERUSER_USERNAME="", DJANGO_SUPERUSER_PASSWORD="")
        self.assertEqual(get_user_model().objects.count(), 0)


class OrderTests(TestCase):
    def setUp(self):
        cache.clear()

    def _order(self, **extra):
        data = {
            "services": ["domain", "hosting"], "domain_name": "https://www.MyShop.co.ke/",
            "name": "Wanjiru", "email": "w@example.com", "phone": "0712345678", "website": "",
        }  # fmt: skip
        data.update(extra)
        return self.client.post(reverse("order"), data)

    def test_order_is_saved_emailed_and_shows_till(self):
        from .models import Order

        with self.settings(CONTACT_NOTIFY_EMAIL="info@nabec.co.ke"):
            response = self._order()
        o = Order.objects.get()
        self.assertEqual(o.domain_name, "myshop.co.ke")
        self.assertEqual(o.services, "domain,hosting")
        self.assertTrue(o.reference.startswith("NB-"))
        self.assertRedirects(response, reverse("order_detail", args=[o.token]))
        page = self.client.get(reverse("order_detail", args=[o.token]))
        self.assertContains(page, o.reference)
        self.assertContains(page, "1790136")
        self.assertContains(page, "Please wait before paying.")
        Order.objects.update(amount_quoted=3500)
        page = self.client.get(reverse("order_detail", args=[o.token]))
        self.assertNotContains(page, "Please wait before paying.")
        self.assertEqual(page["X-Robots-Tag"], "noindex, nofollow")
        self.assertIn(o.reference, mail.outbox[0].subject)

    def test_order_survives_and_logs_a_mail_failure(self):
        from unittest import mock

        from .models import Order

        with self.settings(CONTACT_NOTIFY_EMAIL="info@nabec.co.ke"):
            with mock.patch("core.views.send_mail", side_effect=OSError("mail server down")) as send:
                with self.assertLogs("core.views", level="ERROR"):
                    response = self._order()
        self.assertFalse(send.call_args.kwargs["fail_silently"])
        self.assertRedirects(response, reverse("order_detail", args=[Order.objects.get().token]))

    def test_payment_code_is_recorded(self):
        from .models import Order

        self._order()
        o = Order.objects.get()
        url = reverse("order_detail", args=[o.token])
        bad = self.client.post(url, {"mpesa_code": "not a code"})
        self.assertContains(bad, "10 letters and numbers")
        self.client.post(url, {"mpesa_code": "sjk4a2b9xy"})
        o.refresh_from_db()
        self.assertEqual((o.mpesa_code, o.status), ("SJK4A2B9XY", "payment_sent"))

    def test_domain_required_when_ordering_a_domain_and_validated(self):
        from .models import Order

        self.assertContains(self._order(domain_name=""), "the domain name you")
        self.assertContains(self._order(domain_name="my shop.co.ke"), "Enter a domain like")
        self.assertEqual(Order.objects.count(), 0)

    def test_unknown_order_link_is_404_and_honeypot_blocks(self):
        from .models import Order

        self.assertEqual(self.client.get(reverse("order_detail", args=["nope"])).status_code, 404)
        self._order(website="http://spam.example")
        self.assertEqual(Order.objects.count(), 0)

    def test_get_found_on_google_can_be_ordered_without_a_domain(self):
        from .models import Order

        pkg = Package.objects.get(name="Get Found on Google")
        page = self.client.get(reverse("packages"))
        self.assertContains(page, "KES 1,500 one-time")
        self.assertContains(page, f"?package={pkg.pk}")
        self._order(package=pkg.pk, services=["google_profile"], domain_name="")
        self.assertEqual(Order.objects.get().service_labels(), ["Google Business Profile"])

    def test_website_fix_can_be_ordered_without_a_domain(self):
        from .models import Order

        pkg = Package.objects.get(name="Website & Email Fixes")
        self.assertContains(self.client.get(reverse("packages")), "From KES 2,500 per fix")
        self.assertContains(self.client.get(reverse("services")), "Website &amp; Email Fixes")
        self._order(package=pkg.pk, services=["fixes"], domain_name="")
        self.assertEqual(Order.objects.get().service_labels(), ["Website or email fix"])

    def test_cv_service_is_not_offered(self):
        for name in ["home", "services", "packages", "order", "contact", "privacy_policy"]:
            html = self.client.get(reverse(name)).content.decode()
            self.assertNotRegex(html, r"\bCVs?\b", name)

    def test_package_link_preselects_package(self):
        pkg = Package.objects.get(name="Web Hosting")
        response = self.client.get(reverse("order") + f"?package={pkg.pk}")
        self.assertContains(response, f'<option value="{pkg.pk}" selected>')


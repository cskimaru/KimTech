import ipaddress

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse, HttpResponsePermanentRedirect
from django.urls import NoReverseMatch, reverse

ADMIN_LOGIN_MAX_ATTEMPTS = 10
ADMIN_LOGIN_WINDOW_SECONDS = 15 * 60

# The address Cloudflare reports for requests made by a Worker to another zone:
# https://developers.cloudflare.com/fundamentals/reference/http-headers/
CLOUDFLARE_WORKER_IP = ipaddress.ip_address("2a06:98c0:3600::103")


def admin_login_throttle_key(ip_address):
    return f"admin-login-failures:{ip_address}"


def _parse_ip(value):
    try:
        return ipaddress.ip_address(value.strip())
    except ValueError:
        return None


def _visitor_behind_worker(request, worker_ip):
    """The site's own Cloudflare Worker may reach Render from an address shared by
    every Worker. Each Cloudflare hop appends the address that connected to it, so
    the entry just before the Worker's own is the visitor. Anything a visitor makes
    up lands further left and is never read."""
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR", "")
    hops = [_parse_ip(hop) for hop in forwarded_for.split(",")]
    for position in range(len(hops) - 1, 0, -1):
        if hops[position] == worker_ip:
            return hops[position - 1]
    return None


def get_client_ip(request):
    """The visitor's address, for rate limiting.

    The start of X-Forwarded-For is whatever the visitor sent, so it can't be
    trusted. On Render every request passes through Cloudflare, which sets
    CF-Connecting-IP itself. Elsewhere (TRUST_CLOUDFLARE_HEADERS off) that header
    could be forged too, so only the connecting address is used.

    IPv6 visitors are grouped by /64 network, because one connection usually
    controls a whole /64 and could otherwise switch address for every attempt.
    """
    ip = None
    if settings.TRUST_CLOUDFLARE_HEADERS:
        ip = _parse_ip(request.META.get("HTTP_CF_CONNECTING_IP", ""))
        if ip == CLOUDFLARE_WORKER_IP:
            ip = _visitor_behind_worker(request, ip) or ip
    if ip is None:
        ip = _parse_ip(request.META.get("REMOTE_ADDR", ""))
    if ip is None:
        return "unknown"
    if ip.version == 6:
        return str(ipaddress.ip_network((int(ip), 64), strict=False))
    return str(ip)


class SecurityHeadersMiddleware:
    """Adds a strict Content-Security-Policy and Permissions-Policy to
    public pages. The admin is exempted: it is authenticated-only and
    Django's own admin assets aren't guaranteed to satisfy a strict CSP.
    """

    CSP = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self'; "
        "img-src 'self' data:; "
        "font-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    PERMISSIONS_POLICY = (
        "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        admin_prefix = f"/{settings.ADMIN_URL}/"
        if not request.path.startswith(admin_prefix):
            response.setdefault("Content-Security-Policy", self.CSP)
            response.setdefault("Permissions-Policy", self.PERMISSIONS_POLICY)
        return response


class AdminLoginThrottleMiddleware:
    """Blocks further admin login attempts from an IP after too many
    failures in a short window. Pairs with the `user_login_failed` signal
    receiver in core.signals, which increments the counter.

    This uses Django's default cache (in-process LocMemCache), which is
    correct for the current single-worker, single-instance deployment.
    If this app is ever scaled to multiple workers/instances, switch to a
    shared cache backend (e.g. Redis) or this throttle becomes per-process
    and much weaker.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.admin_login_path = None

    def __call__(self, request):
        if self.admin_login_path is None:
            try:
                self.admin_login_path = reverse("admin:login")
            except NoReverseMatch:
                self.admin_login_path = f"/{settings.ADMIN_URL}/login/"

        if request.method == "POST" and request.path == self.admin_login_path:
            ip_address = get_client_ip(request)
            attempts = cache.get(admin_login_throttle_key(ip_address), 0)
            if attempts >= ADMIN_LOGIN_MAX_ATTEMPTS:
                return HttpResponse(
                    "Too many failed login attempts. Please try again later.",
                    status=429,
                    content_type="text/plain",
                )

        return self.get_response(request)


class CanonicalHostMiddleware:
    """Sends visitors who arrive on another host name (e.g. the Render onrender.com
    address, or www) to CANONICAL_HOST, keeping the path, so search engines and
    shared links only ever use the real domain. Does nothing when CANONICAL_HOST
    is unset (development and tests)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        canonical = getattr(settings, "CANONICAL_HOST", "")
        if canonical and request.get_host().split(":")[0].lower() != canonical:
            return HttpResponsePermanentRedirect(f"https://{canonical}{request.get_full_path()}")
        return self.get_response(request)

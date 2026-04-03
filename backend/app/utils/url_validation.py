"""URL validation helpers for SSRF prevention."""
from urllib.parse import urlparse

# Private/internal hostnames and IP prefixes to block
_BLOCKED_HOSTNAMES = {"localhost", "127.0.0.1", "0.0.0.0", "[::1]"}
_BLOCKED_IP_PREFIXES = (
    "10.", "172.16.", "172.17.", "172.18.", "172.19.", "172.20.",
    "172.21.", "172.22.", "172.23.", "172.24.", "172.25.", "172.26.",
    "172.27.", "172.28.", "172.29.", "172.30.", "172.31.", "192.168.",
    "169.254.",
)


def validate_url_safe(url: str) -> str:
    """Validate that a URL is HTTPS and not targeting private/internal addresses.

    Returns the URL if valid, raises ValueError otherwise.
    """
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise ValueError("Alleen HTTPS URLs zijn toegestaan.")
    hostname = parsed.hostname or ""
    if hostname in _BLOCKED_HOSTNAMES or hostname.startswith(_BLOCKED_IP_PREFIXES):
        raise ValueError("Privé IP-adressen zijn niet toegestaan.")
    if parsed.scheme == "file":
        raise ValueError("file:// URLs zijn niet toegestaan.")
    return url

import http.client
import ipaddress
import socket
import ssl
import urllib.parse

# Nova fetches addresses that owners type (a webhook, their website). Such a request must never reach
# the server itself or a private network (SSRF): every host is checked, also after each redirect.
#
# The host name is resolved ONCE per request and the socket connects to that exact checked address.
# A plain "resolve, check, then open(url)" resolves the name a second time when it connects, and a
# name can answer with a public address for the check and a private one a moment later (DNS rebinding):
# the connection must go to the address we actually checked, not to a fresh lookup.

USER_AGENT = "Mozilla/5.0 (compatible; NovaBot/1.0; reads a business's site to set up its chat assistant)"
DEFAULT_PORTS = {"http": 80, "https": 443}


class UnsafeAddressError(Exception):
    pass


def check_public_host(host, port=443):
    """The host's addresses, only if every one of them is on the public internet (else UnsafeAddressError).
    Returns the resolved IPs so the caller can connect to a checked address instead of resolving again."""
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)}
    except socket.gaierror:
        raise UnsafeAddressError(f"The site {host} was not found")
    if not addresses:
        raise UnsafeAddressError(f"The site {host} was not found")
    for address in addresses:
        if not ipaddress.ip_address(address.split("%")[0]).is_global:
            raise UnsafeAddressError("This address is in a private network. Use a public address.")
    return sorted(addresses)


_tls_context = ssl.create_default_context()  # verifies the certificate and that it matches the host name


def _connect(parts, timeout):
    """A connection to a checked public address of `parts.hostname`, with the host name kept for the
    Host header and (over HTTPS) for the certificate check and SNI. Raises UnsafeAddressError for a
    private or unknown host, after resolving the name exactly once."""
    scheme = parts.scheme
    host = parts.hostname
    port = parts.port or DEFAULT_PORTS[scheme]
    ip = check_public_host(host, port)[0]  # every resolved address was checked; connect to one of them
    sock = socket.create_connection((ip, port), timeout=timeout)
    try:
        if scheme == "https":
            sock = _tls_context.wrap_socket(sock, server_hostname=host)
        connection = http.client.HTTPConnection(host, port, timeout=timeout)
        connection.sock = sock  # already open to the checked IP; http.client still sends Host: host
        return connection
    except Exception:
        sock.close()
        raise


def _path(parts):
    return urllib.parse.urlunsplit(("", "", parts.path or "/", parts.query, ""))


def _validate_url(url):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
        raise UnsafeAddressError("Only http:// and https:// addresses")
    return parts


def request(method, url, max_bytes, timeout=10, headers=None, body=None, follow_redirects=True, max_redirects=5):
    """One request to a public http(s) address, connecting only to a checked IP (see module docstring).
    Returns (final url, status, headers, body bytes). Redirects are followed by hand, each one checked.
    Bodies over `max_bytes` are cut."""
    headers = {"User-Agent": USER_AGENT, **(headers or {})}
    for _ in range(max_redirects + 1):
        parts = _validate_url(url)
        connection = _connect(parts, timeout)
        try:
            connection.request(method, _path(parts), body=body, headers=headers)
            response = connection.getresponse()
            location = response.getheader("Location") if response.status in (301, 302, 303, 307, 308) else None
            if follow_redirects and location:
                response.read()  # drain before the socket is dropped
                url = urllib.parse.urljoin(url, location)
                continue
            data = response.read(max_bytes)
            return url, response.status, response.msg, data
        finally:
            connection.close()
    raise UnsafeAddressError("Too many redirects")


class FetchError(Exception):
    """A public page could not be read (not an SSRF block)."""


def fetch(url, max_bytes, timeout=10, max_redirects=5):
    """GET a public http(s) page: (final url, content type, charset, body bytes).
    Redirects are followed by hand, checking every new address. Bodies over `max_bytes` are cut.
    Raises UnsafeAddressError for a private/invalid address, FetchError for an HTTP error status."""
    final_url, status, msg, body = request(
        "GET", url, max_bytes, timeout=timeout, headers={"Accept-Language": "he,en;q=0.8,ru;q=0.6"},
        follow_redirects=True, max_redirects=max_redirects,
    )
    if status >= 400:
        raise FetchError(f"HTTP {status}")
    return final_url, msg.get_content_type(), msg.get_content_charset(), body

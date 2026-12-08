import ipaddress
import socket
import urllib.error
import urllib.parse
import urllib.request

# Nova fetches addresses that owners type (a webhook, their website). Such a request must never reach
# the server itself or a private network (SSRF): every host is checked, also after each redirect.

USER_AGENT = "Mozilla/5.0 (compatible; NovaBot/1.0; reads a business's site to set up its chat assistant)"


class UnsafeAddressError(Exception):
    pass


def check_public_host(host):
    """Only hosts whose every address is on the public internet."""
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)}
    except socket.gaierror:
        raise UnsafeAddressError(f"The site {host} was not found")
    for address in addresses:
        if not ipaddress.ip_address(address.split("%")[0]).is_global:
            raise UnsafeAddressError("This address is in a private network. Use a public address.")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def fetch(url, max_bytes, timeout=10, max_redirects=5):
    """GET a public http(s) page: (final url, content type, charset, body bytes).
    Redirects are followed by hand, checking every new address. Bodies over `max_bytes` are cut."""
    for _ in range(max_redirects + 1):
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
            raise UnsafeAddressError("Only http:// and https:// addresses")
        check_public_host(parts.hostname)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "he,en;q=0.8,ru;q=0.6"})
        try:
            with _opener.open(request, timeout=timeout) as response:
                return (response.geturl(), response.headers.get_content_type(),
                        response.headers.get_content_charset(), response.read(max_bytes))
        except urllib.error.HTTPError as err:
            location = err.headers.get("Location") if err.code in (301, 302, 303, 307, 308) else None
            if not location:
                raise
            url = urllib.parse.urljoin(url, location)
    raise urllib.error.URLError("Too many redirects")

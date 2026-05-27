from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import socket
import time
import urllib.error
import urllib.request


@dataclass
class CheckResults:
    local_ip: str | None
    gateway: str | None
    dns_ok: bool
    internet_ok: bool
    public_ip: str | None
    response_seconds: float | None
    checked_at: datetime | None = None


@dataclass
class ResultSummary:
    level: str
    title: str
    message: str
    next_steps: list[str]


def parse_linux_gateway_hex(gateway_hex: str) -> str | None:
    """Convert Linux /proc/net/route little-endian gateway hex to dotted IPv4."""
    if not gateway_hex or len(gateway_hex) != 8:
        return None
    try:
        raw = bytes.fromhex(gateway_hex)
    except ValueError:
        return None
    return socket.inet_ntoa(raw[::-1])


def get_default_gateway_linux(route_path: str = "/proc/net/route") -> str | None:
    try:
        with open(route_path, "r", encoding="utf-8") as route_file:
            next(route_file, None)
            for line in route_file:
                parts = line.split()
                if len(parts) >= 3 and parts[1] == "00000000":
                    return parse_linux_gateway_hex(parts[2])
    except OSError:
        return None
    return None


def get_local_ip() -> str | None:
    """Best-effort local IP detection without sending data."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(1)
            sock.connect(("8.8.8.8", 80))
            ip = sock.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass

    try:
        hostname = socket.gethostname()
        ip = socket.gethostbyname(hostname)
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass

    return None


def check_dns(hostname: str = "example.com") -> bool:
    try:
        socket.gethostbyname(hostname)
        return True
    except OSError:
        return False


def _fetch_text(url: str, timeout: float = 4.0) -> str | None:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "NetworkHealthChecker/0.1"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read(4096).decode("utf-8", errors="replace").strip()
    except (OSError, urllib.error.URLError, TimeoutError):
        return None


def check_internet(url: str = "https://example.com", timeout: float = 4.0) -> bool:
    return _fetch_text(url, timeout=timeout) is not None


def get_public_ip(url: str = "https://api.ipify.org", timeout: float = 4.0) -> str | None:
    text = _fetch_text(url, timeout=timeout)
    if not text:
        return None
    candidate = text.split()[0].strip()
    try:
        import ipaddress

        ipaddress.ip_address(candidate)
        return candidate
    except ValueError:
        return None


def measure_response_time(url: str = "https://example.com", timeout: float = 4.0) -> float | None:
    start = time.perf_counter()
    ok = check_internet(url=url, timeout=timeout)
    if not ok:
        return None
    return time.perf_counter() - start


def response_time_label(response_seconds: float | None) -> str:
    if response_seconds is None:
        return "No response"
    if response_seconds < 0.5:
        return "Fast"
    if response_seconds <= 2.0:
        return "OK"
    return "Slow"


def interpret_results(results: CheckResults) -> ResultSummary:
    if not results.local_ip:
        return ResultSummary(
            level="red",
            title="Local network issue detected",
            message="No active local network address was found. Check Wi-Fi or Ethernet connection first.",
            next_steps=["Check that Wi-Fi or Ethernet is connected.", "Try reconnecting to your network."],
        )

    if not results.dns_ok:
        return ResultSummary(
            level="red",
            title="DNS issue detected",
            message="Your computer appears connected to a network, but website names are not resolving. This may be a DNS problem.",
            next_steps=["Try restarting your router.", "If you use a VPN, try disconnecting it and checking again."],
        )

    if not results.internet_ok:
        return ResultSummary(
            level="red",
            title="Internet issue detected",
            message="Your computer has a network address, but the internet check failed. This could be a router, ISP, firewall, VPN, or captive portal issue.",
            next_steps=["Try opening a common website in your browser.", "Restart your router if other devices also have trouble."],
        )

    if not results.public_ip:
        return ResultSummary(
            level="yellow",
            title="Some checks could not be completed",
            message="Your internet appears to work, but the public IP check could not be completed.",
            next_steps=["This is usually not serious if websites are loading.", "Try checking again later if you need the public IP."],
        )

    if response_time_label(results.response_seconds) == "Slow":
        return ResultSummary(
            level="yellow",
            title="Network looks connected, but response is slow",
            message="Your internet appears to work, but the response time was slow during this check.",
            next_steps=["Try checking again in a minute.", "If it stays slow, restart your router or test another website."],
        )

    return ResultSummary(
        level="green",
        title="Network looks good",
        message="Your network looks good. Websites should usually load from this connection.",
        next_steps=["No action needed."],
    )


def run_all_checks() -> CheckResults:
    local_ip = get_local_ip()
    gateway = get_default_gateway_linux()
    dns_ok = check_dns()
    response_seconds = measure_response_time()
    internet_ok = response_seconds is not None
    public_ip = get_public_ip() if internet_ok else None
    return CheckResults(
        local_ip=local_ip,
        gateway=gateway,
        dns_ok=dns_ok,
        internet_ok=internet_ok,
        public_ip=public_ip,
        response_seconds=response_seconds,
        checked_at=datetime.now(),
    )

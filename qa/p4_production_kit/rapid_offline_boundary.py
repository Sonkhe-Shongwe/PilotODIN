"""Fail-closed PFC-B offline-boundary verifier for PilotODIN native Windows runs.

Standard-library only (Python 3.11 / 3.12). Performs read-only host network
inspection, controlled private-peer reachability/unreachable probes (refusing
public IPs and timeout-only proofs), Win32 iphlpapi owned-socket snapshots,
live loopback desktop IPC negative checks, and deterministic receipt gating.

Never modifies OS settings, firewall rules, network adapters, or owner data.
"""
from __future__ import annotations

import argparse
import ctypes
import errno
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import socket
import struct
import subprocess
import sys
import time
from typing import Any

WIN_UNREACHABLE_CODES = frozenset((10050, 10051, 10065))  # WSAENETDOWN, WSAENETUNREACH, WSAEHOSTUNREACH
POSIX_UNREACHABLE_CODES = frozenset((errno.ENETDOWN, errno.ENETUNREACH, errno.EHOSTUNREACH))
ALLOWED_CONNECT_SRC = frozenset(("'self'", "ipc:", "http://ipc.localhost", "http://127.0.0.1:*"))
FORBIDDEN_CSP_SUBSTRINGS = ("*", "unsafe-eval", "ws://", "wss://")
VIRTUAL_ADAPTER_RE = re.compile(
    r"(hyper-v virtual ethernet|wsl|loopback|km-test loopback)", re.IGNORECASE
)
VIRTUAL_ALIAS_RE = re.compile(r"^(vethernet|loopback)", re.IGNORECASE)
TCP_TABLE_OWNER_PID_ALL = 5
UDP_TABLE_OWNER_PID = 1
MIB_TCP_STATE_LISTEN = 2
AF_INET = 2
AF_INET6 = 23
ERROR_INSUFFICIENT_BUFFER = 122
MAX_RESPONSE_BYTES = 262144
MAX_TABLE_BYTES = 16 * 1024 * 1024

REQUIRED_RECEIPT_GATES = (
    "csp_verified",
    "pre_positive",
    "offline_before",
    "ipc_negatives",
    "owned_sockets_clean",
    "journey_pass",
    "offline_after_journey",
    "settlement_clean",
    "owner_profile_restored",
    "post_positive",
)


class BoundaryError(ValueError):
    """Fail-closed offline boundary violation."""


def _need(condition: bool, code: str) -> None:
    if not condition:
        raise BoundaryError(code)


def _is_bool(value: Any) -> bool:
    return type(value) is bool


def _is_int(value: Any) -> bool:
    return type(value) is int


def _parse_csp_directives(csp: Any) -> dict[str, list[str]]:
    if isinstance(csp, dict):
        result: dict[str, list[str]] = {}
        for key, value in csp.items():
            _need(isinstance(key, str) and bool(key.strip()), "CSP_INVALID_DIRECTIVE_NAME")
            if isinstance(value, str):
                result[key.strip().lower()] = value.split()
            elif isinstance(value, list) and all(isinstance(t, str) for t in value):
                result[key.strip().lower()] = [t.strip() for t in value if t.strip()]
            else:
                raise BoundaryError("CSP_INVALID_DIRECTIVE_VALUE")
        return result
    if isinstance(csp, str):
        result = {}
        for part in csp.split(";"):
            part = part.strip()
            if not part:
                continue
            tokens = part.split()
            result[tokens[0].lower()] = tokens[1:]
        return result
    raise BoundaryError("CSP_MISSING_OR_INVALID")


def verify_desktop_csp(tauri_conf_path: Path) -> dict[str, Any]:
    """Verify frontend/src-tauri/tauri.conf.json CSP is strictly local-only."""
    path = Path(tauri_conf_path)
    _need(path.is_file(), "TAURI_CONF_MISSING")
    raw = json.loads(path.read_text(encoding="utf-8"))
    _need(isinstance(raw, dict), "TAURI_CONF_INVALID")
    csp_raw = (((raw.get("app") or {}).get("security") or {}).get("csp"))
    directives = _parse_csp_directives(csp_raw)

    _need(directives.get("default-src") == ["'self'"], "CSP_DEFAULT_SRC_WEAKENED")
    connect_src = directives.get("connect-src")
    _need(isinstance(connect_src, list) and len(connect_src) > 0, "CSP_CONNECT_SRC_MISSING")
    for token in connect_src:
        lower = token.lower()
        _need(token in ALLOWED_CONNECT_SRC, f"CSP_CONNECT_SRC_FORBIDDEN:{lower}")

    for name in ("img-src", "font-src", "style-src"):
        tokens = directives.get(name, [])
        for token in tokens:
            lower = token.lower()
            _need(
                "http://" not in lower
                and "https://" not in lower
                and "*" not in lower
                and "unsafe-eval" not in lower,
                f"CSP_{name.upper().replace('-', '_')}_FORBIDDEN:{lower}",
            )

    for name, tokens in directives.items():
        for token in tokens:
            lower = token.lower()
            if name == "connect-src" and token in ALLOWED_CONNECT_SRC:
                continue
            _need("https://" not in lower, f"CSP_EXTERNAL_HTTPS:{name}")
            _need("http://" not in lower, f"CSP_EXTERNAL_HTTP:{name}")
            for bad in FORBIDDEN_CSP_SUBSTRINGS:
                _need(bad not in lower, f"CSP_FORBIDDEN_TOKEN:{name}:{bad}")

    return {
        "ok": True,
        "path": str(path),
        "default_src": directives["default-src"],
        "connect_src": connect_src,
        "directive_count": len(directives),
    }


def _parse_ip(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    _need(isinstance(host, str) and bool(host.strip()), "INVALID_IP_ADDRESS")
    raw = host.strip()
    if "%" in raw:
        raw = raw.split("%", 1)[0]
    try:
        addr = ipaddress.ip_address(raw)
    except ValueError as exc:
        raise BoundaryError("INVALID_IP_ADDRESS") from exc
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        return addr.ipv4_mapped
    return addr


def is_controlled_private_peer(host: str) -> bool:
    """Allow only RFC1918 / RFC4193 / link-local non-loopback non-public peers."""
    try:
        addr = _parse_ip(host)
    except BoundaryError:
        return False
    if addr.is_loopback or addr.is_unspecified or addr.is_multicast:
        return False
    if getattr(addr, "is_global", False):
        return False
    return bool(addr.is_private or addr.is_link_local)


def _is_loopback_or_unspecified(host: str) -> bool:
    addr = _parse_ip(host)
    return bool(addr.is_loopback or addr.is_unspecified)


def _build_dns_localhost_query() -> tuple[int, bytes]:
    txid = secrets.randbelow(65536)
    header = struct.pack("!HHHHHH", txid, 0x0100, 1, 0, 0, 0)
    question = b"\x09localhost\x00" + struct.pack("!HH", 1, 1)  # A, IN
    return txid, header + question


def _is_unreachable_os_error(exc: OSError) -> int | None:
    winerr = getattr(exc, "winerror", None)
    if type(winerr) is int and winerr in WIN_UNREACHABLE_CODES:
        return winerr
    err = getattr(exc, "errno", None)
    if type(err) is int and err in POSIX_UNREACHABLE_CODES:
        return err
    return None


def _tcp_connect_once(host: str, port: int, timeout: float) -> None:
    addr = _parse_ip(host)
    family = socket.AF_INET6 if addr.version == 6 else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    try:
        sock.settimeout(timeout)
        sock.connect((host, port))
    finally:
        sock.close()


def _udp_dns_localhost_probe(host: str, port: int, timeout: float) -> bool:
    addr = _parse_ip(host)
    family = socket.AF_INET6 if addr.version == 6 else socket.AF_INET
    txid, packet = _build_dns_localhost_query()
    sock = socket.socket(family, socket.SOCK_DGRAM)
    try:
        sock.settimeout(timeout)
        sock.sendto(packet, (host, port))
        response, _ = sock.recvfrom(4096)
    except OSError:
        return False
    finally:
        sock.close()
    if len(response) < 12:
        return False
    resp_txid, flags = struct.unpack("!HH", response[:4])
    return resp_txid == txid and (flags & 0x8000) != 0


def probe_controlled_peer(
    host: str,
    port: int,
    *,
    expect_reachable: bool,
    timeout: float = 3.0,
) -> dict[str, Any]:
    """Probe a controlled private/local-gateway peer without public traffic."""
    _need(is_controlled_private_peer(host), "PUBLIC_OR_DISALLOWED_PEER_REFUSED")
    _need(_is_int(port) and 1 <= port <= 65535, "INVALID_PEER_PORT")
    _need(_is_bool(expect_reachable), "INVALID_EXPECT_FLAG")
    _need(isinstance(timeout, (int, float)) and 0.1 <= timeout <= 30.0, "INVALID_TIMEOUT")

    started = time.monotonic()
    if expect_reachable:
        try:
            _tcp_connect_once(host, port, timeout)
            elapsed_ms = round((time.monotonic() - started) * 1000, 1)
            return {
                "ok": True,
                "reachable": True,
                "method": "tcp",
                "host": host,
                "port": port,
                "elapsed_ms": elapsed_ms,
            }
        except OSError:
            if port == 53 and _udp_dns_localhost_probe(host, port, timeout):
                elapsed_ms = round((time.monotonic() - started) * 1000, 1)
                return {
                    "ok": True,
                    "reachable": True,
                    "method": "udp_dns",
                    "host": host,
                    "port": port,
                    "elapsed_ms": elapsed_ms,
                }
            raise BoundaryError("CONTROLLED_PEER_UNREACHABLE")

    # expect_reachable == False: refuse timeout-only proof!
    try:
        _tcp_connect_once(host, port, timeout)
    except (TimeoutError, socket.timeout) as exc:
        raise BoundaryError("OFFLINE_TIMEOUT_ONLY_REFUSED") from exc
    except OSError as exc:
        code = _is_unreachable_os_error(exc)
        if code is None:
            if isinstance(exc, socket.timeout):
                raise BoundaryError("OFFLINE_TIMEOUT_ONLY_REFUSED") from exc
            raise BoundaryError(f"OFFLINE_NON_UNREACHABLE_ERROR:{getattr(exc, 'winerror', None) or exc.errno}") from exc
        elapsed_ms = round((time.monotonic() - started) * 1000, 1)
        return {
            "ok": True,
            "reachable": False,
            "unreachable_immediate": True,
            "error_code": code,
            "host": host,
            "port": port,
            "elapsed_ms": elapsed_ms,
        }
    raise BoundaryError("OFFLINE_PEER_STILL_REACHABLE")


def _loopback_self_check() -> bool:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    conn = None
    try:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(2.0)
        port = listener.getsockname()[1]
        client.settimeout(2.0)
        client.connect(("127.0.0.1", port))
        conn, _ = listener.accept()
        return True
    except OSError:
        return False
    finally:
        if conn is not None:
            conn.close()
        client.close()
        listener.close()


def _query_windows_network_snapshot() -> dict[str, Any]:
    _need(os.name == "nt", "WINDOWS_REQUIRED_FOR_HOST_INSPECTION")
    script = (
        "$ErrorActionPreference='Stop';"
        "$adapters=@(Get-NetAdapter | ForEach-Object { @{Name=$_.Name;InterfaceDescription=$_.InterfaceDescription;Status=[string]$_.Status} });"
        "$routes=@(Get-NetRoute -PolicyStore ActiveStore | Where-Object { $_.DestinationPrefix -in @('0.0.0.0/0','::/0') } | ForEach-Object { @{AddressFamily=[string]$_.AddressFamily;InterfaceAlias=$_.InterfaceAlias;DestinationPrefix=$_.DestinationPrefix;NextHop=$_.NextHop;State=[string]$_.State} });"
        "$dns=@(Get-DnsClientServerAddress | Where-Object { $_.ServerAddresses.Count -gt 0 } | ForEach-Object { @{InterfaceAlias=$_.InterfaceAlias;AddressFamily=[string]$_.AddressFamily;ServerAddresses=@($_.ServerAddresses)} });"
        "ConvertTo-Json -InputObject @{adapters=$adapters;routes=$routes;dns=$dns} -Depth 5 -Compress"
    )
    proc = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    _need(proc.returncode == 0 and bool(proc.stdout.strip()), "HOST_NETWORK_QUERY_FAILED")
    data = json.loads(proc.stdout)
    _need(isinstance(data, dict), "HOST_NETWORK_QUERY_INVALID")
    data["loopback_ok"] = _loopback_self_check()
    return data


def _is_virtual_adapter(adapter: dict[str, Any]) -> bool:
    name = str(adapter.get("Name") or "")
    desc = str(adapter.get("InterfaceDescription") or "")
    return bool(VIRTUAL_ADAPTER_RE.search(desc) or VIRTUAL_ALIAS_RE.search(name))


def inspect_host_network(snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    """Classify host adapters, default routes, active DNS, and loopback health."""
    raw = _query_windows_network_snapshot() if snapshot is None else snapshot
    _need(isinstance(raw, dict), "INVALID_NETWORK_SNAPSHOT")
    adapters = raw.get("adapters")
    routes = raw.get("routes")
    dns_rows = raw.get("dns")
    loopback_ok = raw.get("loopback_ok")
    _need(isinstance(adapters, list) and isinstance(routes, list) and isinstance(dns_rows, list), "INVALID_NETWORK_SNAPSHOT_FIELDS")
    _need(_is_bool(loopback_ok), "INVALID_LOOPBACK_FLAG")

    physical_adapters: list[dict[str, Any]] = []
    virtual_adapters: list[dict[str, Any]] = []
    adapter_status: dict[str, str] = {}
    adapter_is_virtual: dict[str, bool] = {}
    for row in adapters:
        name = str(row.get("Name") or "")
        desc = str(row.get("InterfaceDescription") or "")
        status = str(row.get("Status") or "")
        entry = {"name": name, "description": desc, "status": status}
        adapter_status[name] = status
        is_virt = _is_virtual_adapter(row)
        adapter_is_virtual[name] = is_virt
        if is_virt:
            virtual_adapters.append(entry)
        else:
            physical_adapters.append(entry)

    physical_up = [a for a in physical_adapters if a["status"].lower() == "up"]
    default_routes: list[dict[str, Any]] = []
    disconnected_adapter_routes: list[dict[str, Any]] = []
    for r in routes:
        prefix = str(r.get("DestinationPrefix") or "")
        if prefix not in ("0.0.0.0/0", "::/0"):
            continue
        alias = str(r.get("InterfaceAlias") or "")
        entry = {
            "address_family": str(r.get("AddressFamily") or ""),
            "interface_alias": alias,
            "destination_prefix": prefix,
            "next_hop": str(r.get("NextHop") or ""),
        }
        if r.get("State") is not None:
            entry["state"] = str(r.get("State"))
        if alias in adapter_status and adapter_status[alias].lower() != "up":
            disconnected_adapter_routes.append(entry)
        else:
            default_routes.append(entry)

    non_loopback_dns: list[dict[str, Any]] = []
    for row in dns_rows:
        alias = str(row.get("InterfaceAlias") or "")
        status = adapter_status.get(alias, "").lower()
        if status and status != "up":
            continue
        is_virt = adapter_is_virtual.get(alias, bool(VIRTUAL_ALIAS_RE.search(alias)))
        for server in row.get("ServerAddresses") or []:
            s_text = str(server).strip()
            if not s_text:
                continue
            try:
                addr = _parse_ip(s_text)
            except BoundaryError:
                non_loopback_dns.append({"interface_alias": alias, "server": s_text, "reason": "unparseable"})
                continue
            if addr.is_loopback or addr.is_unspecified:
                continue
            if not is_virt and status == "up":
                non_loopback_dns.append({"interface_alias": alias, "server": s_text, "reason": "physical_up_dns"})
            elif not addr.is_link_local and not (isinstance(addr, ipaddress.IPv6Address) and str(addr).lower().startswith("fec0:")):
                non_loopback_dns.append({"interface_alias": alias, "server": s_text, "reason": "active_non_loopback_dns"})

    return {
        "physical_adapters": physical_adapters,
        "physical_up": physical_up,
        "virtual_adapters": virtual_adapters,
        "default_routes": default_routes,
        "disconnected_adapter_routes": disconnected_adapter_routes,
        "non_loopback_dns": non_loopback_dns,
        "loopback_ok": loopback_ok,
        "disconnected": (
            len(physical_up) == 0
            and len(default_routes) == 0
            and len(non_loopback_dns) == 0
            and loopback_ok is True
        ),
    }


def assert_host_disconnected(info: dict[str, Any]) -> None:
    """Fail closed unless host has zero physical-up adapters, default routes, active DNS, and working loopback."""
    _need(isinstance(info, dict), "INVALID_HOST_INFO")
    _need(len(info.get("physical_up", ["missing"])) == 0, "HOST_PHYSICAL_ADAPTER_UP")
    _need(len(info.get("default_routes", ["missing"])) == 0, "HOST_DEFAULT_ROUTE_PRESENT")
    _need(len(info.get("non_loopback_dns", ["missing"])) == 0, "HOST_NON_LOOPBACK_DNS_PRESENT")
    _need(info.get("loopback_ok") is True, "HOST_LOOPBACK_UNAVAILABLE")


def _parse_tcp_table(raw: bytes, family: int, pids: set[int]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    _need(family in (AF_INET, AF_INET6) and len(raw) >= 4, "TCP_TABLE_FORMAT")
    count = struct.unpack_from("<I", raw, 0)[0]
    row_size = 24 if family == AF_INET else 56
    _need(count <= 200000 and 4 + count * row_size <= len(raw), "TCP_TABLE_BOUND")
    listeners: list[dict[str, Any]] = []
    loopback_conns: list[dict[str, Any]] = []
    non_loopback: list[dict[str, Any]] = []
    for idx in range(count):
        offset = 4 + idx * row_size
        if family == AF_INET:
            state, l_addr, l_port, r_addr, r_port, pid = struct.unpack_from("<6I", raw, offset)
            if pid not in pids:
                continue
            local_ip = socket.inet_ntop(socket.AF_INET, struct.pack("<I", l_addr))
            remote_ip = socket.inet_ntop(socket.AF_INET, struct.pack("<I", r_addr))
        else:
            l_bytes, _l_scope, l_port, r_bytes, _r_scope, r_port, state, pid = struct.unpack_from(
                "<16sII16sIIII", raw, offset
            )
            if pid not in pids:
                continue
            local_ip = socket.inet_ntop(socket.AF_INET6, l_bytes)
            remote_ip = socket.inet_ntop(socket.AF_INET6, r_bytes)
        local_port = socket.ntohs(l_port & 0xFFFF)
        remote_port = socket.ntohs(r_port & 0xFFFF)
        entry = {
            "proto": "tcp",
            "family": "ipv4" if family == AF_INET else "ipv6",
            "pid": pid,
            "state": state,
            "local_ip": local_ip,
            "local_port": local_port,
            "remote_ip": remote_ip,
            "remote_port": remote_port,
        }
        if not _is_loopback_or_unspecified(local_ip) or not _is_loopback_or_unspecified(remote_ip):
            non_loopback.append(entry)
        elif state == MIB_TCP_STATE_LISTEN:
            listeners.append(entry)
        else:
            loopback_conns.append(entry)
    return listeners, loopback_conns, non_loopback


def _parse_udp_table(raw: bytes, family: int, pids: set[int]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    _need(family in (AF_INET, AF_INET6) and len(raw) >= 4, "UDP_TABLE_FORMAT")
    count = struct.unpack_from("<I", raw, 0)[0]
    row_size = 12 if family == AF_INET else 28
    _need(count <= 200000 and 4 + count * row_size <= len(raw), "UDP_TABLE_BOUND")
    loopback_udp: list[dict[str, Any]] = []
    non_loopback: list[dict[str, Any]] = []
    for idx in range(count):
        offset = 4 + idx * row_size
        if family == AF_INET:
            l_addr, l_port, pid = struct.unpack_from("<3I", raw, offset)
            if pid not in pids:
                continue
            local_ip = socket.inet_ntop(socket.AF_INET, struct.pack("<I", l_addr))
        else:
            l_bytes, _l_scope, l_port, pid = struct.unpack_from("<16sIII", raw, offset)
            if pid not in pids:
                continue
            local_ip = socket.inet_ntop(socket.AF_INET6, l_bytes)
        local_port = socket.ntohs(l_port & 0xFFFF)
        entry = {
            "proto": "udp",
            "family": "ipv4" if family == AF_INET else "ipv6",
            "pid": pid,
            "local_ip": local_ip,
            "local_port": local_port,
        }
        if not _is_loopback_or_unspecified(local_ip):
            non_loopback.append(entry)
        else:
            loopback_udp.append(entry)
    return loopback_udp, non_loopback


def snapshot_owned_sockets(pids: set[int]) -> dict[str, Any]:
    """Snapshot TCP and UDP sockets owned by exact PIDs via Win32 iphlpapi."""
    _need(os.name == "nt", "WINDOWS_REQUIRED_FOR_SOCKET_SNAPSHOT")
    _need(isinstance(pids, (set, frozenset)) and len(pids) > 0 and all(_is_int(p) and p > 0 for p in pids), "INVALID_PID_SET")

    iphlpapi = ctypes.WinDLL("iphlpapi", use_last_error=True)
    iphlpapi.GetExtendedTcpTable.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_int,
        ctypes.c_uint32,
        ctypes.c_int,
        ctypes.c_uint32,
    ]
    iphlpapi.GetExtendedTcpTable.restype = ctypes.c_uint32
    iphlpapi.GetExtendedUdpTable.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_int,
        ctypes.c_uint32,
        ctypes.c_int,
        ctypes.c_uint32,
    ]
    iphlpapi.GetExtendedUdpTable.restype = ctypes.c_uint32

    def query_table(fn: Any, family: int, table_class: int) -> bytes:
        size = ctypes.c_uint32(0)
        rc = fn(None, ctypes.byref(size), 0, family, table_class, 0)
        _need(rc in (0, ERROR_INSUFFICIENT_BUFFER), f"IPHLPAPI_SIZE_ERROR:{rc}")
        for _ in range(4):
            alloc = max(size.value, 64)
            _need(alloc <= MAX_TABLE_BYTES, "IPHLPAPI_TABLE_BOUND")
            buf = ctypes.create_string_buffer(alloc)
            size = ctypes.c_uint32(alloc)
            rc = fn(buf, ctypes.byref(size), 0, family, table_class, 0)
            if rc == 0:
                return buf.raw[:size.value]
            _need(rc == ERROR_INSUFFICIENT_BUFFER, f"IPHLPAPI_QUERY_ERROR:{rc}")
        raise BoundaryError("IPHLPAPI_TABLE_UNSTABLE")

    listeners: list[dict[str, Any]] = []
    loopback_conns: list[dict[str, Any]] = []
    non_loopback: list[dict[str, Any]] = []
    for family in (AF_INET, AF_INET6):
        t_raw = query_table(iphlpapi.GetExtendedTcpTable, family, TCP_TABLE_OWNER_PID_ALL)
        tl, tc, tn = _parse_tcp_table(t_raw, family, set(pids))
        listeners.extend(tl)
        loopback_conns.extend(tc)
        non_loopback.extend(tn)

        u_raw = query_table(iphlpapi.GetExtendedUdpTable, family, UDP_TABLE_OWNER_PID)
        uc, un = _parse_udp_table(u_raw, family, set(pids))
        loopback_conns.extend(uc)
        non_loopback.extend(un)

    return {
        "pids": sorted(pids),
        "loopback_listeners": listeners,
        "loopback_connections": loopback_conns,
        "non_loopback_endpoints": non_loopback,
        "loopback_only": len(non_loopback) == 0,
    }


def assert_owned_sockets_loopback_only(snap: dict[str, Any]) -> None:
    """Fail closed if any owned socket exposes a non-loopback endpoint."""
    _need(isinstance(snap, dict), "INVALID_SOCKET_SNAPSHOT")
    non_loopback = snap.get("non_loopback_endpoints")
    _need(isinstance(non_loopback, list), "INVALID_SOCKET_SNAPSHOT")
    _need(len(non_loopback) == 0, f"NON_LOOPBACK_OWNED_SOCKET:{len(non_loopback)}")


def _direct_loopback_request(
    port: int,
    method: str,
    path: str,
    headers: list[tuple[str, str]] | None = None,
    body: bytes | None = None,
    timeout: float = 3.0,
) -> tuple[int, dict[str, str], bytes]:
    _need(_is_int(port) and 1024 <= port <= 65535, "INVALID_IPC_PORT")
    _need(path.startswith("/") and not path.startswith("//"), "INVALID_IPC_PATH")
    hdrs = headers or []
    has_host = any(k.lower() == "host" for k, _ in hdrs)
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.putrequest(method, path, skip_host=has_host, skip_accept_encoding=True)
        for key, value in hdrs:
            conn.putheader(key, value)
        if body is not None:
            conn.putheader("Content-Length", str(len(body)))
        conn.endheaders(body)
        resp = conn.getresponse()
        resp_headers = {k.lower(): v for k, v in resp.getheaders()}
        raw = resp.read(MAX_RESPONSE_BYTES + 1)
        _need(len(raw) <= MAX_RESPONSE_BYTES, "IPC_RESPONSE_TOO_LARGE")
        _need(not (300 <= resp.status < 400) and "location" not in resp_headers, "IPC_UNEXPECTED_REDIRECT")
        return resp.status, resp_headers, raw
    finally:
        conn.close()


def probe_live_desktop_ipc_negatives(port: int, timeout: float = 3.0) -> dict[str, Any]:
    """Execute 13 unauthenticated negative IPC/origin/relay/cloud probes against live loopback engine."""
    _need(_is_int(port) and 1024 <= port <= 65535, "INVALID_IPC_PORT")
    cases = [
        ("missing_session_health", "GET", "/api/health", [], None, 401, True, False),
        ("wrong_session_health", "GET", "/api/health", [("X-PilotODIN-Session", "0" * 64)], None, 401, False, False),
        ("wrong_dev_capability_header", "GET", "/api/health", [("X-PilotODIN-Dev-Capability", "a" * 64)], None, 401, False, False),
        ("foreign_origin_get", "GET", "/api/health", [("Origin", "https://malicious.example")], None, 403, False, False),
        ("dev_origin_on_release_desktop", "GET", "/api/health", [("Origin", "http://127.0.0.1:5173")], None, 403, False, False),
        ("host_override", "GET", "/api/health", [("Host", "evil.example")], None, 403, False, False),
        ("x_forwarded_for", "GET", "/api/health", [("X-Forwarded-For", "127.0.0.1")], None, 403, False, False),
        ("forwarded_header", "GET", "/api/health", [("Forwarded", "for=127.0.0.1")], None, 403, False, False),
        (
            "foreign_origin_cors_preflight",
            "OPTIONS",
            "/api/projects",
            [
                ("Origin", "https://malicious.example"),
                ("Access-Control-Request-Method", "GET"),
                ("Access-Control-Request-Headers", "x-pilotodin-session"),
            ],
            None,
            403,
            False,
            True,
        ),
        ("disallowed_method_trace", "TRACE", "/api/health", [], None, 405, False, False),
        ("unauth_cloud_settings", "GET", "/api/ai/settings", [], None, 401, False, False),
        (
            "unauth_cloud_provider_test",
            "POST",
            "/api/ai/test/gemini",
            [("Content-Type", "application/json")],
            b'{"cloud_intent":true}',
            401,
            False,
            False,
        ),
        (
            "unauth_cloud_insight",
            "POST",
            "/api/projects/synthetic/ai/insight",
            [("Content-Type", "application/json")],
            b'{"selected_provider":"gemini","cloud_intent":true}',
            401,
            False,
            False,
        ),
    ]
    results: list[dict[str, Any]] = []
    for name, method, path, headers, body, expected_status, need_no_store, forbid_acao in cases:
        status, resp_headers, _ = _direct_loopback_request(port, method, path, headers, body, timeout=timeout)
        ok = status == expected_status
        if need_no_store:
            ok = ok and resp_headers.get("cache-control") == "no-store"
        if forbid_acao:
            ok = ok and ("access-control-allow-origin" not in resp_headers)
        results.append({"name": name, "status": status, "expected": expected_status, "ok": ok})
        _need(ok, f"IPC_NEGATIVE_FAILED:{name}:{status}")
    return {"ok": True, "port": port, "checks": len(results), "results": results}


def evaluate_offline_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    """Deterministically verify all 10 mandatory PFC-B offline witness gates."""
    _need(isinstance(receipt, dict), "INVALID_RECEIPT")
    gates = receipt.get("gates")
    _need(isinstance(gates, dict), "RECEIPT_GATES_MISSING")
    for name in REQUIRED_RECEIPT_GATES:
        val = gates.get(name)
        _need(_is_bool(val) and val is True, f"RECEIPT_GATE_FAILED:{name}")

    pre = receipt.get("pre_positive")
    _need(isinstance(pre, dict) and pre.get("ok") is True and pre.get("reachable") is True, "RECEIPT_PRE_POSITIVE_INVALID")
    post = receipt.get("post_positive")
    _need(isinstance(post, dict) and post.get("ok") is True and post.get("reachable") is True, "RECEIPT_POST_POSITIVE_INVALID")

    for label in ("offline_before", "offline_after_journey"):
        off = receipt.get(label)
        _need(isinstance(off, dict), f"RECEIPT_{label.upper()}_MISSING")
        _need(off.get("timeout_only") is not True, f"RECEIPT_{label.upper()}_TIMEOUT_ONLY")
        peer = off.get("peer_probe")
        _need(
            isinstance(peer, dict)
            and peer.get("ok") is True
            and peer.get("reachable") is False
            and peer.get("unreachable_immediate") is True,
            f"RECEIPT_{label.upper()}_PEER_INVALID",
        )
        host = off.get("host_network")
        _need(isinstance(host, dict) and host.get("disconnected") is True, f"RECEIPT_{label.upper()}_HOST_CONNECTED")
        assert_host_disconnected(host)

    ipc = receipt.get("ipc_negatives")
    _need(
        isinstance(ipc, dict) and ipc.get("ok") is True and _is_int(ipc.get("checks")) and ipc["checks"] >= 13,
        "RECEIPT_IPC_NEGATIVES_INVALID",
    )

    sockets = receipt.get("owned_sockets")
    _need(isinstance(sockets, dict) and sockets.get("loopback_only") is True, "RECEIPT_SOCKETS_INVALID")
    assert_owned_sockets_loopback_only(sockets)

    settlement = receipt.get("settlement")
    _need(
        isinstance(settlement, dict)
        and _is_int(settlement.get("survivors"))
        and settlement["survivors"] == 0
        and _is_int(settlement.get("remaining_owned_count"))
        and settlement["remaining_owned_count"] == 0,
        "RECEIPT_SETTLEMENT_INVALID",
    )

    profile = receipt.get("owner_profile")
    _need(
        isinstance(profile, dict)
        and profile.get("restored") is True
        and profile.get("backup_still_exists") is False,
        "RECEIPT_OWNER_PROFILE_INVALID",
    )

    return {"ok": True, "gates_passed": len(REQUIRED_RECEIPT_GATES), "receipt_scope": "PFC-B_LOCAL_OFFLINE"}


def _self_test() -> dict[str, Any]:
    # 1. Peer validation negatives
    assert not is_controlled_private_peer("1.1.1.1")
    assert not is_controlled_private_peer("8.8.8.8")
    assert not is_controlled_private_peer("127.0.0.1")
    assert not is_controlled_private_peer("::1")
    assert not is_controlled_private_peer("0.0.0.0")
    assert is_controlled_private_peer("10.189.80.119")
    assert is_controlled_private_peer("192.168.1.1")
    assert is_controlled_private_peer("fe80::1")

    # 2. Disconnected / connected host classification
    offline_info = inspect_host_network(
        {
            "adapters": [
                {"Name": "WiFi", "InterfaceDescription": "Realtek 8822CE", "Status": "Disconnected"},
                {"Name": "vEthernet (Default Switch)", "InterfaceDescription": "Hyper-V Virtual Ethernet Adapter", "Status": "Up"},
            ],
            "routes": [],
            "dns": [{"InterfaceAlias": "WiFi", "AddressFamily": "IPv4", "ServerAddresses": ["10.189.80.119"]}],
            "loopback_ok": True,
        }
    )
    assert_host_disconnected(offline_info)
    assert len(offline_info["virtual_adapters"]) == 1

    online_info = inspect_host_network(
        {
            "adapters": [{"Name": "WiFi", "InterfaceDescription": "Realtek 8822CE", "Status": "Up"}],
            "routes": [{"AddressFamily": "IPv4", "InterfaceAlias": "WiFi", "DestinationPrefix": "0.0.0.0/0", "NextHop": "10.189.80.119"}],
            "dns": [{"InterfaceAlias": "WiFi", "AddressFamily": "IPv4", "ServerAddresses": ["10.189.80.119"]}],
            "loopback_ok": True,
        }
    )
    assert not online_info["disconnected"]

    # 3. Receipt gate positive + negative
    good_peer = {"ok": True, "reachable": True, "method": "tcp"}
    good_offline = {
        "timeout_only": False,
        "peer_probe": {"ok": True, "reachable": False, "unreachable_immediate": True, "error_code": 10051},
        "host_network": offline_info,
    }
    good_receipt = {
        "gates": {k: True for k in REQUIRED_RECEIPT_GATES},
        "pre_positive": good_peer,
        "post_positive": good_peer,
        "offline_before": good_offline,
        "offline_after_journey": good_offline,
        "ipc_negatives": {"ok": True, "checks": 13},
        "owned_sockets": {"loopback_only": True, "non_loopback_endpoints": []},
        "settlement": {"survivors": 0, "remaining_owned_count": 0},
        "owner_profile": {"restored": True, "backup_still_exists": False},
    }
    assert evaluate_offline_receipt(good_receipt)["ok"] is True

    bad_receipt = json.loads(json.dumps(good_receipt))
    bad_receipt["offline_before"]["timeout_only"] = True
    try:
        evaluate_offline_receipt(bad_receipt)
        raise AssertionError("timeout_only should have failed")
    except BoundaryError:
        pass

    return {"ok": True, "self_test": "PASS"}


def _parse_peer_arg(text: str) -> tuple[str, int]:
    if text.startswith("[") and "]:" in text:
        host, port_text = text[1:].rsplit("]:", 1)
    else:
        _need(":" in text, "INVALID_PEER_SPEC")
        host, port_text = text.rsplit(":", 1)
    _need(port_text.isdigit(), "INVALID_PEER_PORT")
    return host, int(port_text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PilotODIN PFC-B offline-boundary verifier")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--verify-csp", metavar="TAURI_CONF")
    group.add_argument("--check-host", action="store_true")
    group.add_argument("--probe-peer", nargs=2, metavar=("HOST", "PORT"))
    group.add_argument("--verify-offline", action="store_true")
    group.add_argument("--snapshot-sockets", metavar="PIDS")
    group.add_argument("--probe-live-ipc", type=int, metavar="PORT")
    group.add_argument("--evaluate-receipt", metavar="JSON_PATH")
    group.add_argument("--self-test", action="store_true")
    parser.add_argument("--expect", choices=("reachable", "unreachable"))
    parser.add_argument("--peer", metavar="HOST:PORT")
    parser.add_argument("--timeout", type=float, default=3.0)
    args = parser.parse_args(argv)

    host_diag: dict[str, Any] | None = None
    try:
        if args.self_test:
            out = _self_test()
        elif args.verify_csp:
            out = verify_desktop_csp(Path(args.verify_csp))
        elif args.check_host:
            out = inspect_host_network()
        elif args.probe_peer:
            _need(args.expect is not None, "EXPECT_REQUIRED")
            host, port_text = args.probe_peer
            _need(port_text.isdigit(), "INVALID_PEER_PORT")
            out = probe_controlled_peer(
                host,
                int(port_text),
                expect_reachable=(args.expect == "reachable"),
                timeout=args.timeout,
            )
        elif args.verify_offline:
            _need(args.peer is not None, "PEER_REQUIRED")
            host, port = _parse_peer_arg(args.peer)
            host_info = inspect_host_network()
            host_diag = {
                "physical_up": [a["name"] for a in host_info.get("physical_up", [])],
                "default_routes": host_info.get("default_routes", []),
                "disconnected_adapter_routes": host_info.get("disconnected_adapter_routes", []),
                "non_loopback_dns": host_info.get("non_loopback_dns", []),
            }
            assert_host_disconnected(host_info)
            peer_info = probe_controlled_peer(host, port, expect_reachable=False, timeout=args.timeout)
            out = {"ok": True, "disconnected": True, "timeout_only": False, "host_network": host_info, "peer_probe": peer_info}
        elif args.snapshot_sockets:
            parts = [p.strip() for p in args.snapshot_sockets.split(",") if p.strip()]
            _need(bool(parts) and all(p.isdigit() for p in parts), "INVALID_PID_SET")
            out = snapshot_owned_sockets({int(p) for p in parts})
            assert_owned_sockets_loopback_only(out)
        elif args.probe_live_ipc is not None:
            out = probe_live_desktop_ipc_negatives(args.probe_live_ipc, timeout=args.timeout)
        elif args.evaluate_receipt:
            receipt = json.loads(Path(args.evaluate_receipt).read_text(encoding="utf-8"))
            out = evaluate_offline_receipt(receipt)
        else:
            raise BoundaryError("UNKNOWN_ACTION")
    except BoundaryError as exc:
        err_payload: dict[str, Any] = {"ok": False, "error": str(exc)}
        if host_diag is not None:
            err_payload.update(host_diag)
        print(json.dumps(err_payload, separators=(",", ":")))
        return 2
    print(json.dumps(out, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())

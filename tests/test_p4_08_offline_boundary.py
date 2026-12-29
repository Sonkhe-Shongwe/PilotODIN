"""Tests for qa.p4_production_kit.rapid_offline_boundary (PFC-B / P4 Package 08).

No external public probes, no firewall/network changes, no desktop launch.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import threading
import time
from unittest.mock import patch

import pytest

from qa.p4_production_kit import rapid_offline_boundary as ob

ROOT = Path(__file__).resolve().parents[1]
TAURI_CONF = ROOT / "frontend" / "src-tauri" / "tauri.conf.json"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_verify_desktop_csp_passes_repo_config():
    res = ob.verify_desktop_csp(TAURI_CONF)
    assert res["ok"] is True
    assert res["default_src"] == ["'self'"]
    assert "http://127.0.0.1:*" in res["connect_src"]


@pytest.mark.parametrize(
    "bad_csp",
    [
        {"default-src": "'self' https://example.com", "connect-src": "'self'"},
        {"default-src": "'self'", "connect-src": "'self' https://api.example.com"},
        {"default-src": "'self'", "connect-src": "'self' *"},
        {"default-src": "'self'", "connect-src": "'self' http://127.0.0.1:*", "style-src": "'unsafe-eval'"},
        {"default-src": "'self'", "connect-src": "'self' ws://127.0.0.1:5173"},
        {"connect-src": "'self'"},
        {"default-src": "'self'", "connect-src": "'self'", "img-src": "'self' https://cdn.example"},
    ],
)
def test_verify_desktop_csp_rejects_weakened_policies(tmp_path, bad_csp):
    conf = tmp_path / "tauri.conf.json"
    conf.write_text(json.dumps({"app": {"security": {"csp": bad_csp}}}), encoding="utf-8")
    with pytest.raises(ob.BoundaryError):
        ob.verify_desktop_csp(conf)


@pytest.mark.parametrize(
    "host,expected",
    [
        ("10.189.80.119", True),
        ("192.168.1.1", True),
        ("172.20.208.1", True),
        ("169.254.1.1", True),
        ("fd00::1", True),
        ("fe80::1", True),
        ("127.0.0.1", False),
        ("::1", False),
        ("0.0.0.0", False),
        ("1.1.1.1", False),
        ("8.8.8.8", False),
        ("224.0.0.1", False),
        ("::ffff:1.1.1.1", False),
        ("not-an-ip", False),
    ],
)
def test_is_controlled_private_peer(host, expected):
    assert ob.is_controlled_private_peer(host) is expected


def test_probe_controlled_peer_refuses_public_and_loopback():
    for bad in ("1.1.1.1", "8.8.8.8", "127.0.0.1"):
        with pytest.raises(ob.BoundaryError, match="PUBLIC_OR_DISALLOWED_PEER_REFUSED"):
            ob.probe_controlled_peer(bad, 53, expect_reachable=False)


def test_probe_controlled_peer_rejects_timeout_as_offline_proof():
    with patch.object(ob, "_tcp_connect_once", side_effect=TimeoutError("timed out")):
        with pytest.raises(ob.BoundaryError, match="OFFLINE_TIMEOUT_ONLY_REFUSED"):
            ob.probe_controlled_peer("10.189.80.119", 53, expect_reachable=False, timeout=0.5)


@pytest.mark.parametrize("winerror", [10050, 10051, 10065])
def test_probe_controlled_peer_accepts_immediate_unreachable(winerror):
    err = OSError("network unreachable")
    err.winerror = winerror
    with patch.object(ob, "_tcp_connect_once", side_effect=err):
        res = ob.probe_controlled_peer("10.189.80.119", 53, expect_reachable=False, timeout=0.5)
    assert res["ok"] is True
    assert res["reachable"] is False
    assert res["unreachable_immediate"] is True
    assert res["error_code"] == winerror


def test_probe_controlled_peer_rejects_reachable_when_expecting_offline():
    with patch.object(ob, "_tcp_connect_once", return_value=None):
        with pytest.raises(ob.BoundaryError, match="OFFLINE_PEER_STILL_REACHABLE"):
            ob.probe_controlled_peer("10.189.80.119", 53, expect_reachable=False)


def test_probe_controlled_peer_positive_tcp_via_local_mock():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]

        def accept_one():
            conn, _ = srv.accept()
            conn.close()

        t = threading.Thread(target=accept_one, daemon=True)
        t.start()
        with patch.object(ob, "is_controlled_private_peer", return_value=True):
            res = ob.probe_controlled_peer("127.0.0.1", port, expect_reachable=True, timeout=1.0)
        t.join(timeout=2.0)
    assert res["ok"] is True and res["reachable"] is True and res["method"] == "tcp"


def test_inspect_host_network_and_disconnected_assertions():
    base = {
        "adapters": [
            {"Name": "WiFi", "InterfaceDescription": "Realtek 8822CE", "Status": "Disconnected"},
            {"Name": "Ethernet", "InterfaceDescription": "Realtek PCIe GbE", "Status": "Disconnected"},
            {"Name": "vEthernet (Default Switch)", "InterfaceDescription": "Hyper-V Virtual Ethernet Adapter", "Status": "Up"},
            {"Name": "vEthernet (WSL (Hyper-V firewall))", "InterfaceDescription": "Hyper-V Virtual Ethernet Adapter #2", "Status": "Up"},
        ],
        "routes": [],
        "dns": [{"InterfaceAlias": "WiFi", "AddressFamily": "IPv4", "ServerAddresses": ["10.189.80.119"]}],
        "loopback_ok": True,
    }
    info = ob.inspect_host_network(base)
    assert info["disconnected"] is True
    assert len(info["virtual_adapters"]) == 2
    assert len(info["physical_up"]) == 0
    ob.assert_host_disconnected(info)

    # Physical adapter Up -> fail
    bad_up = copy.deepcopy(base)
    bad_up["adapters"][0]["Status"] = "Up"
    with pytest.raises(ob.BoundaryError, match="HOST_PHYSICAL_ADAPTER_UP"):
        ob.assert_host_disconnected(ob.inspect_host_network(bad_up))

    # Cached default route on a Disconnected physical adapter -> disclosed, allowed
    cached_disc = copy.deepcopy(base)
    cached_disc["routes"] = [{"AddressFamily": "IPv4", "InterfaceAlias": "WiFi", "DestinationPrefix": "0.0.0.0/0", "NextHop": "10.189.80.119", "State": "Alive"}]
    cached_info = ob.inspect_host_network(cached_disc)
    assert cached_info["disconnected"] is True
    assert len(cached_info["default_routes"]) == 0
    assert len(cached_info["disconnected_adapter_routes"]) == 1
    ob.assert_host_disconnected(cached_info)

    # Default route on an Up virtual switch -> fail
    bad_virt_route = copy.deepcopy(base)
    bad_virt_route["routes"] = [{"AddressFamily": "IPv6", "InterfaceAlias": "vEthernet (Default Switch)", "DestinationPrefix": "::/0", "NextHop": "fe80::1"}]
    with pytest.raises(ob.BoundaryError, match="HOST_DEFAULT_ROUTE_PRESENT"):
        ob.assert_host_disconnected(ob.inspect_host_network(bad_virt_route))

    # Default route on an Up physical adapter -> fail
    bad_route = copy.deepcopy(base)
    bad_route["adapters"][0]["Status"] = "Up"
    bad_route["routes"] = [{"AddressFamily": "IPv6", "InterfaceAlias": "WiFi", "DestinationPrefix": "::/0", "NextHop": "fe80::1"}]
    with pytest.raises(ob.BoundaryError, match="HOST_PHYSICAL_ADAPTER_UP"):
        ob.assert_host_disconnected(ob.inspect_host_network(bad_route))

    # Default route on unknown adapter alias -> fail closed
    bad_unknown_route = copy.deepcopy(base)
    bad_unknown_route["routes"] = [{"AddressFamily": "IPv4", "InterfaceAlias": "UnknownNIC", "DestinationPrefix": "0.0.0.0/0", "NextHop": "10.0.0.1"}]
    with pytest.raises(ob.BoundaryError, match="HOST_DEFAULT_ROUTE_PRESENT"):
        ob.assert_host_disconnected(ob.inspect_host_network(bad_unknown_route))

    # Active non-loopback DNS -> fail
    bad_dns = copy.deepcopy(base)
    bad_dns["dns"].append({"InterfaceAlias": "vEthernet (Default Switch)", "AddressFamily": "IPv4", "ServerAddresses": ["10.189.80.119"]})
    with pytest.raises(ob.BoundaryError, match="HOST_NON_LOOPBACK_DNS_PRESENT"):
        ob.assert_host_disconnected(ob.inspect_host_network(bad_dns))

    # Loopback down -> fail
    bad_lo = copy.deepcopy(base)
    bad_lo["loopback_ok"] = False
    with pytest.raises(ob.BoundaryError, match="HOST_LOOPBACK_UNAVAILABLE"):
        ob.assert_host_disconnected(ob.inspect_host_network(bad_lo))


def test_evaluate_offline_receipt_positive_and_every_gate_negative():
    offline_host = ob.inspect_host_network(
        {
            "adapters": [{"Name": "WiFi", "InterfaceDescription": "Realtek 8822CE", "Status": "Disconnected"}],
            "routes": [],
            "dns": [],
            "loopback_ok": True,
        }
    )
    good_offline = {
        "timeout_only": False,
        "peer_probe": {"ok": True, "reachable": False, "unreachable_immediate": True, "error_code": 10051},
        "host_network": offline_host,
    }
    valid = {
        "gates": {k: True for k in ob.REQUIRED_RECEIPT_GATES},
        "pre_positive": {"ok": True, "reachable": True},
        "post_positive": {"ok": True, "reachable": True},
        "offline_before": good_offline,
        "offline_after_journey": copy.deepcopy(good_offline),
        "ipc_negatives": {"ok": True, "checks": 13},
        "owned_sockets": {"loopback_only": True, "non_loopback_endpoints": []},
        "settlement": {"survivors": 0, "remaining_owned_count": 0},
        "owner_profile": {"restored": True, "backup_still_exists": False},
    }
    assert ob.evaluate_offline_receipt(valid)["ok"] is True

    for gate in ob.REQUIRED_RECEIPT_GATES:
        tampered = copy.deepcopy(valid)
        tampered["gates"][gate] = False
        with pytest.raises(ob.BoundaryError, match=f"RECEIPT_GATE_FAILED:{gate}"):
            ob.evaluate_offline_receipt(tampered)

        tampered_int = copy.deepcopy(valid)
        tampered_int["gates"][gate] = 1
        with pytest.raises(ob.BoundaryError, match=f"RECEIPT_GATE_FAILED:{gate}"):
            ob.evaluate_offline_receipt(tampered_int)

    bad_sock = copy.deepcopy(valid)
    bad_sock["owned_sockets"]["non_loopback_endpoints"] = [{"proto": "tcp", "remote_ip": "1.1.1.1"}]
    with pytest.raises(ob.BoundaryError):
        ob.evaluate_offline_receipt(bad_sock)

    bad_surv = copy.deepcopy(valid)
    bad_surv["settlement"]["survivors"] = 1
    with pytest.raises(ob.BoundaryError, match="RECEIPT_SETTLEMENT_INVALID"):
        ob.evaluate_offline_receipt(bad_surv)


def test_live_desktop_runner_socket_snapshot_and_13_ipc_negatives(tmp_path):
    from backend.desktop_runner import SHUTDOWN_REQUEST

    port = _free_port()
    token = secrets.token_hex(32)
    home = tmp_path / "offline-ipc-home"
    home.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PILOTODIN_", "VITE_PILOTODIN_"))}
    py_path = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env.update(
        {
            "PYTHONPATH": py_path,
            "PILOTODIN_DESKTOP_SESSION": token,
            "PILOTODIN_HOME": str(home),
            "PILOTODIN_DESKTOP_PORT": str(port),
            "PILOTODIN_DESKTOP_ALLOW_DEV": "0",
            "PILOTODIN_DESKTOP_WATCH_STDIN": "1",
        }
    )
    proc = subprocess.Popen(
        [sys.executable, "-B", "-m", "backend.desktop_runner"],
        cwd=home,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
                raise AssertionError(f"desktop_runner exited early ({proc.returncode}): {err}")
            try:
                status, _, _ = ob._direct_loopback_request(port, "GET", "/api/health", timeout=1.0)
                if status == 401:
                    break
            except (OSError, TimeoutError):
                pass
            time.sleep(0.12)
        else:
            raise AssertionError("desktop_runner did not bind loopback port in time")

        if os.name == "nt":
            owned_pids = {proc.pid}
            ps_out = subprocess.check_output(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    f"@(Get-CimInstance Win32_Process -Filter 'ParentProcessId={proc.pid}' | Select-Object -ExpandProperty ProcessId) | ConvertTo-Json -Compress",
                ],
                text=True,
                timeout=10,
            ).strip()
            if ps_out:
                parsed = json.loads(ps_out)
                if isinstance(parsed, int):
                    owned_pids.add(parsed)
                elif isinstance(parsed, list):
                    owned_pids.update(int(x) for x in parsed)
            snap = ob.snapshot_owned_sockets(owned_pids)
            ob.assert_owned_sockets_loopback_only(snap)
            assert any(
                row["local_ip"] == "127.0.0.1" and row["local_port"] == port
                for row in snap["loopback_listeners"]
            )

        neg = ob.probe_live_desktop_ipc_negatives(port)
        assert neg["ok"] is True
        assert neg["checks"] == 13
        assert all(item["ok"] is True for item in neg["results"])

        proc.stdin.write(SHUTDOWN_REQUEST)
        proc.stdin.flush()
        assert proc.wait(timeout=15) == 0
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.communicate(timeout=7)

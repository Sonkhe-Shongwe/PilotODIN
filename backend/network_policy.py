"""Immutable paired Live Dev application policy; not OS isolation."""
import os
import re

MODE_KEY = "PILOTODIN_NETWORK_MODE"
LOCAL_ONLY_REASON = "Application local-only mode: cloud disabled; OS isolation not verified"

def parse_network_mode(env):
    mode = env.get(MODE_KEY)
    if mode is None:
        return "standard"
    if (mode not in ("standard", "local-only")
            or env.get("PILOTODIN_SERVER_MODE") != "dev"
            or env.get("PILOTODIN_DEV_ORIGIN") != "http://127.0.0.1:5173"
            or env.get("PILOTODIN_DEV_PORT") != "8000"
            or env.get("PILOTODIN_HOSTED_NATIVE_AUTH") is not None
            or env.get("PILOTODIN_DESKTOP_SESSION")
            or not re.fullmatch(r"[a-f0-9]{64}", env.get("PILOTODIN_DEV_CAPABILITY", ""))):
        raise RuntimeError("Invalid paired Live Dev network mode")
    return mode

SESSION_MODE = parse_network_mode(os.environ)
EXPLICIT_MODE = MODE_KEY in os.environ

def local_only():
    return SESSION_MODE == "local-only"

def require_cloud_allowed():
    if local_only():
        raise RuntimeError(LOCAL_ONLY_REASON)

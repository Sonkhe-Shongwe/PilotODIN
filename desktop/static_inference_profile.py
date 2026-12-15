"""Packaging-only static b12864 manifest contract; no acquisition or execution."""
PROFILE = "static-b12864"
MODEL_BYTES = 1282439264
MODEL_SHA256 = "d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5"


def static_manifest_fields(expected):
    """Return v2-only fields after checking the independently supplied rows."""
    if expected.get("runtime_profile") != PROFILE:
        raise ValueError("UNKNOWN_STATIC_RUNTIME_PROFILE")
    if type(expected.get("dlls")) is not dict or expected["dlls"]:
        raise ValueError("STATIC_PRIVATE_DLLS_FORBIDDEN")
    if expected.get("model") != {"bytes": MODEL_BYTES, "sha256": MODEL_SHA256}:
        raise ValueError("STATIC_MODEL_PIN_MISMATCH")
    return {"schema_version": 2, "runtime_profile": PROFILE, "model_bytes": MODEL_BYTES}

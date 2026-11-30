"""Pure C5-HDP-01 helpers: no IO, native imports or acquisition."""
import re


def independent_profile(profiles, profile, foreign_receipt):
    if (len(profiles) != 2 or [p['id'] for p in profiles] !=
            ['windows-x64-cp311-source-test', 'linux-x64-cp311-source-test']
            or profile not in profiles or foreign_receipt is not None):
        raise ValueError('HDP_PROFILE_SCOPE')


def pillow_first(rows):
    selected = [r for r in rows if r['name'] == 'pillow']
    if len(selected) != 1:
        raise ValueError('HDP_PILLOW_SET')
    return selected, [r for r in rows if r['name'] != 'pillow']


def transport_fields(raw):
    # curl write-out: HTTP code, redirect URL, received size, content length.
    # Keep the URL private. Invalid/absent numeric diagnostics are UNKNOWN.
    if not isinstance(raw, bytes) or len(raw) > 16464:
        return None, None, None, None
    parts = raw.replace(b'\r\n', b'\n').split(b'\n')
    if len(parts) != 4:
        return None, None, None, None
    status, target, received, declared = parts
    def number(value):
        if re.fullmatch(rb'[0-9]{1,18}', value):
            return int(value)
        return None
    code = int(status) if re.fullmatch(rb'[1-5][0-9]{2}', status) else None
    prefix = status + b'\n' + target
    return prefix, code, number(received), number(declared)


def observation_line(raw, exit_code):
    _, code, received, declared = transport_fields(raw)
    if type(exit_code) is not int or not 0 <= exit_code <= 255:
        raise ValueError('HDP_CURL_EXIT')
    def safe(value):
        return 'UNKNOWN' if value is None else str(value)
    return 'C5_HDP_PILLOW_TRANSFER '+ ' '.join(map(safe, (exit_code, code, declared, received)))

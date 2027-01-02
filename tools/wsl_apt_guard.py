"""Pure offline APT transaction/evidence guards; never execute an installer."""
import re


class GateError(ValueError):
    pass


def need(ok, reason):
    if not ok:
        raise GateError(reason)


NAME = r'[a-z0-9][a-z0-9+.-]*'
VERSION = r'[A-Za-z0-9.+:~\-]+'
ARCH = r'[a-z0-9][a-z0-9-]*'
EVENT = re.compile(rf'(Inst|Conf) ({NAME})(?::({ARCH}))?(?: \[({VERSION})\])? \(({VERSION}) [^\r\n]*\[({ARCH})\]\)')


def plan_map(rows):
    result = {}
    for r in rows:
        n, a, v, p = (r[k] for k in ('package', 'architecture', 'version', 'previous'))
        need(re.fullmatch(NAME, n) and a in ('amd64', 'all') and re.fullmatch(VERSION, v)
             and (p is None or re.fullmatch(VERSION, p)), 'PLAN_IDENTITY')
        need(n not in result, 'DUPLICATE_PLAN_PACKAGE')
        result[n] = (a, v, p)
    need(bool(result), 'EMPTY_PLAN')
    return result


def check_simulation(text, rows):
    expected = plan_map(rows)
    seen = {'Inst': set(), 'Conf': set()}
    for line in text.splitlines():
        if line.startswith(('Remv ', 'Purg ')):
            raise GateError('REMOVAL_REFUSED')
        if not line.startswith(('Inst ', 'Conf ')):
            continue
        m = EVENT.fullmatch(line)
        need(m is not None, 'SOLVER_EVENT_FORMAT')
        action, name, suffix, prior, version, arch = m.groups()
        need(name in expected and name not in seen[action], 'UNEXPECTED_OR_DUPLICATE_EVENT')
        ea, ev, ep = expected[name]
        need(arch == ea and suffix in (None, ea) and version == ev, 'SOLVER_IDENTITY_DRIFT')
        need(prior == (ep if action == 'Inst' else None), 'SOLVER_BASELINE_DRIFT')
        seen[action].add(name)
    need(seen['Inst'] == seen['Conf'] == set(expected), 'INCOMPLETE_TRANSACTION')
    return {'packages': len(expected), 'upgrades': sum(p is not None for _, _, p in expected.values()), 'removals': 0}


def inventory(text):
    found = {}
    for line in text.splitlines():
        fields = line.split('\t')
        need(len(fields) == 4, 'INVENTORY_FORMAT')
        binary, state, version, arch = fields
        name, sep, suffix = binary.partition(':')
        need(re.fullmatch(NAME, name) and re.fullmatch(ARCH, arch) and (not sep or suffix == arch), 'INVENTORY_IDENTITY')
        need(state in ('installed', 'config-files', 'not-installed'), 'DIRTY_DPKG_STATE')
        if state != 'installed':
            continue
        need(re.fullmatch(VERSION, version) and (name, arch) not in found, 'INVENTORY_VERSION')
        found[name, arch] = version
    return found


def expected_after(before, rows):
    wanted = dict(before)
    expected = plan_map(rows)
    for name, (arch, version, prior) in expected.items():
        need(not any(n == name and a != arch for n, a in before), 'UNEXPECTED_PACKAGE_ARCHITECTURE')
        need(before.get((name, arch)) == prior, 'PACKAGE_BASELINE_DRIFT')
        wanted[name, arch] = version
    return wanted


def check_delta(before, after, rows):
    wanted = expected_after(before, rows)
    need(after == wanted, 'UNEXPECTED_INSTALLED_PACKAGE_DELTA')
    return {'packages': len(rows), 'other_installed_package_changes': 0}

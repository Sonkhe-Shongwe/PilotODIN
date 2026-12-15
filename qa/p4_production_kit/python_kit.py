"""Inert same-job Python kit preparation. No network, build or install entrypoint.

The authorised caller supplies already owned exact wheel files, the retained C5
archive inspector, and the current job's inspected Pillow build receipt.
"""
from email.parser import BytesParser
from email import policy
import hashlib
import io
import re
from pathlib import Path
import zipfile

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.tags import cpython_tags, compatible_tags
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

PYTHON = "3.11.9"
WINDOWS = dict(default_environment(), implementation_name="cpython",
               implementation_version=PYTHON, os_name="nt", sys_platform="win32",
               platform_machine="AMD64", platform_python_implementation="CPython",
               platform_system="Windows", python_version="3.11",
               python_full_version=PYTHON)
TAGS = set(cpython_tags((3, 11), ["cp311"], ["win_amd64"])) | set(compatible_tags((3, 11), "cp311", ["win_amd64"]))


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_row(row):
    name, version, _, tags = parse_wheel_filename(row["filename"])
    need(str(name) == row["name"] and version == Version(row["version"]) and bool(tags & TAGS), "WHEEL_TAG_OR_IDENTITY")
    need(type(row["bytes"]) is int and 0 < row["bytes"] <= 64 * 1024**2, "WHEEL_SIZE")
    need(all(re.fullmatch(r"[a-f0-9]{64}", row[k]) for k in ("sha256", "metadata_sha256")), "WHEEL_DIGEST")


def validate_manifest(plan):
    rows = plan["rows"]
    need(plan["profile"] == "windows-x64-cp311-production-build", "PROFILE")
    need(len(rows) == plan["publisher_count"] == 42 and plan["expected_wheel_count"] == 43, "COUNT")
    need(len({r["name"] for r in rows}) == 42 and len({r["filename"] for r in rows}) == 42, "DUPLICATE")
    need(sum(r["bytes"] for r in rows) == plan["publisher_bytes"] == 80685861, "TOTAL_BYTES")
    for r in rows:
        verify_row(r)
        need(re.fullmatch(r"https://files\.pythonhosted\.org/packages/[a-f0-9]{2}/[a-f0-9]{2}/[a-f0-9]{60}/" + re.escape(r["filename"]), r["url"]), "URL")
    p = plan["pillow"]
    need(p["name"] == "pillow" and p["version"] == "13.1.0.dev0" and p["sha256"] is None and p["bytes"] is None and p["actual_digest_required"] and p["private_inspector_required"], "PILLOW_RECIPE")
    need("pillow" not in {r["name"] for r in rows}, "PILLOW_NOT_PUBLISHER_PIN")
    need(len(plan["roots"]) == 12 and len(plan["active_edges"]) == 48, "PROJECTED_GRAPH")


def read_exact(root, row):
    verify_row(row)
    root = root.resolve(strict=True)
    file = root / row["filename"]
    need(file.is_file() and not file.is_symlink() and file.resolve(strict=True) == file and file.stat().st_size == row["bytes"], "OWNED_WHEEL_IDENTITY")
    raw = file.read_bytes()
    need(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "WHEEL_BODY_DIGEST")
    return raw


def metadata(raw, row):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        paths = [n for n in z.namelist() if n.count("/") == 1 and n.endswith(".dist-info/METADATA")]
        need(len(paths) == 1 and z.getinfo(paths[0]).file_size <= 1024**2, "METADATA_ROOT")
        data = z.read(paths[0])
    need(digest(data) == row["metadata_sha256"], "METADATA_DIGEST")
    msg = BytesParser(policy=policy.default).parsebytes(data)
    need(not msg.defects and len(msg.get_all("Name", [])) == len(msg.get_all("Version", [])) == 1, "METADATA_HEADERS")
    need(canonicalize_name(str(msg["Name"])) == row["name"] and str(msg["Version"]) == row["version"], "METADATA_IDENTITY")
    rp = msg.get_all("Requires-Python", [])
    need(len(rp) <= 1 and (str(rp[0]) if rp else None) == row["requires_python"], "PYTHON_DECLARATION")
    return {"name": row["name"], "version": row["version"], "requires_python": row["requires_python"],
            "requires_dist": [str(x) for x in msg.get_all("Requires-Dist", [])],
            "extras": [canonicalize_name(str(x)) for x in msg.get_all("Provides-Extra", [])]}


def resolve(roots, records):
    """Validate all roots, active Windows CP311 edges, extras and exact closure."""
    by = {r["name"]: r for r in records}
    need(len(by) == len(records), "DUPLICATE_RECORD")
    selected, edges, pending, unknown = {}, set(), [(None, x) for x in roots], set()
    while pending:
        parent, raw = pending.pop()
        req = Requirement(raw)
        need(parent is not None or req.marker is None, "ROOT_MARKER_UNREVIEWED")
        name = canonicalize_name(req.name)
        need(req.url is None and name in by, "UNRESOLVED_REQUIREMENT:" + name)
        rec = by[name]
        # Pillow is an explicitly pinned reviewed development version, not a
        # floating prerelease or an implicit substitute for a publisher wheel.
        need(req.specifier.contains(Version(rec["version"]), prereleases=True), "VERSION_CONFLICT:" + name)
        if parent is not None:
            edges.add((parent, name, str(req)))
        extra = {canonicalize_name(e) for e in req.extras}
        need(extra <= set(rec["extras"]), "UNDECLARED_EXTRA:" + name)
        if name in selected and extra <= selected[name]:
            continue
        selected.setdefault(name, set()).update(extra)
        if rec["requires_python"] is None:
            unknown.add(name)
        else:
            need(SpecifierSet(rec["requires_python"]).contains(PYTHON, prereleases=True), "PYTHON_CONFLICT:" + name)
        for dep in rec["requires_dist"]:
            parsed = Requirement(dep)
            need(parsed.marker is None or not re.search(r"\bplatform_(release|version)\b", str(parsed.marker)), "HOST_MARKER_UNREVIEWED")
            if parsed.marker is None or any(parsed.marker.evaluate(dict(WINDOWS, extra=e)) for e in {""} | selected[name]):
                pending.append((name, dep))
    need(set(selected) == set(by), "UNEXPECTED_OR_UNREACHED_DISTRIBUTION")
    return edges, unknown


def validate_graph(plan, records):
    edges, unknown = resolve(plan["roots"], records)
    expected = {(e["from"], e["to"], str(Requirement(e["requirement"]))) for e in plan["active_edges"]}
    need(edges == expected, "ACTIVE_EDGE_DRIFT")
    need(unknown == {"altgraph", "pytz"}, "PYTHON_DECLARATION_DRIFT")
    return {"roots": len(plan["roots"]), "nodes": len(records), "edges": len(edges), "unknown_python": sorted(unknown)}


def preflight(plan, archive_root, inspector):
    """Cheap publisher/archive/graph checks BEFORE invoking the native builder."""
    validate_manifest(plan)
    records, receipts = [], []
    for row in plan["rows"]:
        raw = read_exact(archive_root, row)
        receipts.append(inspector.inspect(raw, row))
        records.append(metadata(raw, row))
    # The earlier actual inspected Pillow metadata has no active base runtime
    # edges. This provisional row is NOT evidence of a current wheel body.
    provisional = {"name": "pillow", "version": plan["pillow"]["version"], "requires_python": plan["pillow"]["requires_python"], "requires_dist": [], "extras": []}
    graph = validate_graph(plan, records + [provisional])
    return records, receipts, graph


def complete(plan, publisher_records, pillow_root, build_receipt, inspection_output):
    """Bind only the CURRENT job's actual, successfully inspected Pillow output."""
    need("PILLOW_INSPECTION_PASS" in inspection_output.splitlines(), "PILLOW_INSPECTION_NOT_PASSED")
    p = dict(plan["pillow"], bytes=build_receipt["bytes"], sha256=build_receipt["sha256"])
    need(build_receipt["filename"] == p["filename"], "PILLOW_BUILD_FILENAME")
    raw = read_exact(pillow_root, p)
    graph = validate_graph(plan, publisher_records + [metadata(raw, p)])
    rows = sorted(plan["rows"] + [p], key=lambda r: r["name"])
    lock = "".join(f'{r["name"]}=={r["version"]} --hash=sha256:{r["sha256"]}\n' for r in rows)
    return lock, graph, {"filename": p["filename"], "bytes": p["bytes"], "sha256": p["sha256"]}


def reportlab_smoke():
    """Real downstream image-to-PDF use; call only in the admitted kit venv."""
    from importlib.metadata import version
    from PIL import Image
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    need(version("Pillow") == "13.1.0.dev0" and version("reportlab") == "5.1.3", "CONSUMER_VERSION")
    image = Image.new("RGB", (4, 4), (31, 97, 173))
    stream = io.BytesIO()
    doc = canvas.Canvas(stream, pagesize=(100, 100), invariant=1)
    doc.drawImage(ImageReader(image), 10, 10, width=40, height=40)
    doc.showPage()
    doc.save()
    raw = stream.getvalue()
    need(raw.startswith(b"%PDF-") and b"/Subtype /Image" in raw and raw.rstrip().endswith(b"%%EOF"), "REPORTLAB_PILLOW_CONSUMER")
    return {"bytes": len(raw), "sha256": digest(raw), "status": "GENERATED_IMAGE_PDF_PASS"}

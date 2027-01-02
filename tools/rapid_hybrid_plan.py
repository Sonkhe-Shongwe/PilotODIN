"""Read-only RAPID hybrid planner. It never builds, launches, fetches or publishes."""
import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRANCH = "feature/live-dev-workspace-20261023"
BASELINES = {
    "frontend": "fab89779bbbb3db1c525534a3d49b244b59932d4",
    "engine": "b2c4e57e65d5fe4dbe2b54240a9ff400acd0a5fa",
    "cargo": "97d3f503550f5811ebf343db42799f62d25290d0",
}


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, timeout=30)


def verify(root, sha):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("EXACT_COMMIT_REQUIRED")
    try:
        actual = git(root, "rev-parse", "--verify", sha + "^{commit}").decode().strip()
    except subprocess.CalledProcessError:
        raise ValueError("COMMIT_NOT_AVAILABLE") from None
    if actual != sha:
        raise ValueError("COMMIT_IDENTITY")


def diff(root, base, target):
    return [p.decode("utf-8", "surrogateescape") for p in git(
        root, "diff", "--name-only", "--no-renames", "-z", base, target, "--"
    ).split(b"\0") if p]


def classify(component, paths):
    direct = {
        "frontend": lambda p: p.startswith("frontend/") and not p.startswith("frontend/src-tauri/"),
        "engine": lambda p: p.startswith("backend/"),
        "cargo": lambda p: p.startswith(("frontend/src-tauri/", "third_party/")),
    }[component]
    # Recipe, shared contracts and packaging changes need separate compatibility review.
    shared = lambda p: p.startswith(("desktop/", "contracts/", "third_party/", "tools/", "qa/", ".github/"))
    direct_count = sum(direct(p) for p in paths)
    review_count = sum(not direct(p) and shared(p) for p in paths)
    # No source-diff result alone can qualify a retained binary or dependency cache.
    return {"directChanges": direct_count, "sharedReviewChanges": review_count,
            "sourceScopeUnchanged": direct_count == 0,
            "reuse": "REBUILD_OR_REQUALIFY" if direct_count else "COMPATIBILITY_CHECK_REQUIRED"}


def route(task, held, reusable):
    if task == "source":
        return "AGENT", 1
    if task == "diagnostic":
        return "LOCAL_LIGHTWEIGHT_OR_AGENT", 5
    if task in ("native-launch", "physical"):
        return ("LOCAL_HOLD" if held else "LOCAL_SCOPED_AUTHORITY_REQUIRED"), None
    if task == "clean-build":
        return "HOSTED_JUSTIFIED_MILESTONE", None
    if held or not reusable:
        return "HOSTED_FOCUSED_FIRST", 10
    return "LOCAL_INCREMENTAL_SCOPED_AUTHORITY_REQUIRED", 10


def cache_observation(state, catalogue):
    """Report retained evidence, never grant public-cache admission."""
    engine = catalogue.get("engine", {})
    op = state.get("operation", {})
    actual = op.get("actual", {})
    frontend = (op.get("id") == "P4-RAPID-CACHE-45"
                and op.get("state") == "RECONCILED"
                and op.get("conclusion") == "success"
                and actual.get("exact_hit") is True
                and actual.get("build") is False and actual.get("save") is False)
    return {
        "frontend": {
            "crossRunRestoreRecorded": frontend,
            "runtimeParityVerified": False,
        },
        "engine": {
            "recordedPublisherNotices": engine.get("publisher_notice_count"),
            "recordedNativeCandidates": engine.get("publisher_native_candidates"),
            "recordedPillowNotices": engine.get("pillow_notice_count"),
            "recordedRedistributionStatus": engine.get("public_redistribution", "UNKNOWN"),
            "recordedBinaryRetained": engine.get("binary_retained"),
            "publicCacheAdmitted": False,
            "required": ["exact binary rights and notice closure", "producer provenance and compatibility", "live bounded capacity admission"],
        },
    }


def plan(root, head, target, task, baselines):
    verify(root, head)
    if git(root, "rev-parse", "HEAD").decode().strip() != head:
        raise ValueError("HEAD_MISMATCH")
    if git(root, "branch", "--show-current").decode().strip() != BRANCH:
        raise ValueError("BRANCH_MISMATCH")
    if git(root, "status", "--porcelain"):
        raise ValueError("WORKTREE_NOT_CLEAN")
    state = json.loads(git(root, "show", head + ":CONTINUATION_STATE.json"))
    incident = state.get("task", {}).get("local_native", {}).get("fourth", {})
    held = incident.get("local_relaunch_held") is not False
    verify(root, target)
    from rapid_local_migration_binding import binding, route as migration_route
    target_tree = git(root, "rev-parse", target+"^{tree}").decode().strip()
    migration = binding(state, target, target_tree)
    results = {}
    for name, base in baselines.items():
        verify(root, base)
        results[name] = classify(name, diff(root, base, target))
    # Migration planning never routes to hosted execution or grants local authority.
    if migration is not None:
        preferred, budget = migration_route(task, held)
        return {"schema": 1, "scope": "READ_ONLY_LOCAL_FIRST_PLAN", "sourceHead": head,
                "candidate": target, "baselines": baselines, "components": results,
                "localNativeHold": held, "retainedCompatibilityVerified": False,
                "migrationBinding": migration, "preferredRoute": preferred,
                "targetMinutes": budget, "executionAuthorised": False, "formalCredit": 0}
    # Actual compatibility evidence must be verified by the existing build tools, not this planner.
    preferred, budget = route(task, held, False)
    # Immutable historical observation, not an assertion about current cache availability.
    cache_state = json.loads(git(root, "show", "df07802b26e5cd9ad56597473bfceede0fc353e9:CONTINUATION_STATE.json"))
    cache_catalogue = json.loads(git(root, "show", "df07802b26e5cd9ad56597473bfceede0fc353e9:qa/p4_production_kit/desktop_inputs.RECONCILED.json"))
    cache = cache_observation(cache_state, cache_catalogue)
    return {"schema": 1, "scope": "READ_ONLY_HYBRID_PLAN", "sourceHead": head,
            "candidate": target, "baselines": baselines, "components": results,
            "localNativeHold": held, "retainedCompatibilityVerified": False, "recordedCacheEvidence": cache,
            "preferredRoute": preferred, "targetMinutes": budget,
            "executionAuthorised": False, "formalCredit": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--task", choices=("source", "diagnostic", "native-build", "native-launch", "clean-build", "physical"), required=True)
    for component, sha in BASELINES.items():
        parser.add_argument("--" + component + "-head", default=sha)
    args = parser.parse_args()
    try:
        print(json.dumps(plan(ROOT, args.expected_head, args.target, args.task,
                              {k: getattr(args, k + "_head") for k in BASELINES}), indent=2))
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(json.dumps({"scope": "READ_ONLY_HYBRID_PLAN", "status": "BLOCKED",
                          "reason": str(exc) if isinstance(exc, ValueError) and re.fullmatch(r"[A-Z_]+", str(exc)) else type(exc).__name__}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

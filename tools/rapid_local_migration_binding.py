"""Local-first source planning only; never grants build or launch authority."""
import re


def binding(state, target, observed_tree):
    migration = state.get("task", {}).get("local_first_migration", {})
    if migration.get("hosted_activation") != "SUSPENDED_DURING_MIGRATION":
        return None
    if (state.get("pending_runs") or state.get("pending_operations")
            or state.get("operation", {}).get("state") != "RECONCILED"
            or any(a.get("state") in ("ISSUED", "UNKNOWN")
                   for a in state.get("authority", {}).get("restricted_active", []))):
        raise ValueError("MIGRATION_OPERATION_UNRECONCILED")
    if str(state.get("task", {}).get("owner_directed_halt", {}).get("status", "")).startswith("OWNER_STOP"):
        raise ValueError("MIGRATION_OWNER_STOP")
    row = migration.get("m03") or migration.get("m02") or {}
    if (not re.fullmatch(r"[0-9a-f]{40}", target or "")
            or row.get("candidate") != target
            or not re.fullmatch(r"[0-9a-f]{40}", observed_tree or "")
            or row.get("tree") != observed_tree
            or row.get("source_tree_verified") is not True):
        raise ValueError("MIGRATION_CANDIDATE_IDENTITY")
    return {"candidate": target, "tree": observed_tree,
            "branch": row.get("branch"), "sourceOnly": True,
            "executionAuthorised": False,
            "localCheckoutVerified": migration.get("local_checkout_verified") is True,
            "localExecutionAdmitted": migration.get("local_execution_admitted") is True}


def route(task, held):
    if task == "source":
        return "AGENT_LOCAL_FIRST_SOURCE", 1
    if task == "diagnostic":
        return "LOCAL_LIGHTWEIGHT_EXISTING_SCOPE_ONLY", 5
    if task in ("native-build", "native-launch", "physical", "clean-build"):
        return ("LOCAL_NATIVE_HOLD" if held else "LOCAL_QUALIFICATION_AND_AUTHORITY_REQUIRED"), None
    raise ValueError("MIGRATION_TASK_UNKNOWN")

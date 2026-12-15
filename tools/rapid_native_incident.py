"""Recover native-004 interruption evidence without building or launching anything."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import rapid_local_engine_diagnostic as diag
from rapid_local_frontend_build import plain, digest

ROOT, LOCAL=diag.ROOT, diag.LOCAL
CHECKS=("desktop_retained","build_log_finished","engine_identity","session_log_retained",
        "prior_summary_present","system_events_read","application_events_read","source_unchanged")
SIGNALS=("unexpected_restart","resource_exhaustion","display_driver_reset","hardware_error",
         "pilotodin_application_hang","pilotodin_application_error","webview_application_hang",
         "webview_application_error","system_events_read","application_events_read")
PS=r"""
$ErrorActionPreference='Stop'
$start=[DateTimeOffset]::FromUnixTimeSeconds([long]$env:RAPID_INCIDENT_TIME).LocalDateTime.AddMinutes(-2)
$end=$start.AddMinutes(32)
$r=[ordered]@{}
function Read-ScopedEvents($filter) {
    try { return @(Get-WinEvent -FilterHashtable $filter -MaxEvents 300 -ErrorAction Stop) }
    catch {
        if ($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*') { return @() }
        throw
    }
}
try {
    $sys=@(Read-ScopedEvents @{LogName='System'; StartTime=$start; EndTime=$end; Id=41,6008,2004,4101,17,18,19})
    $r.system_events_read=$true
    $r.unexpected_restart=[bool](@($sys | Where-Object {($_.Id -eq 41 -and $_.ProviderName -eq 'Microsoft-Windows-Kernel-Power') -or ($_.Id -eq 6008 -and $_.ProviderName -eq 'EventLog')}).Count)
    $r.resource_exhaustion=[bool](@($sys | Where-Object {$_.Id -eq 2004 -and $_.ProviderName -eq 'Microsoft-Windows-Resource-Exhaustion-Detector'}).Count)
    $r.display_driver_reset=[bool](@($sys | Where-Object {$_.Id -eq 4101 -and $_.ProviderName -eq 'Display'}).Count)
    $r.hardware_error=[bool](@($sys | Where-Object {$_.Id -in @(17,18,19) -and $_.ProviderName -eq 'Microsoft-Windows-WHEA-Logger'}).Count)
} catch { $r.system_events_read=$false }
try {
    $app=@(Read-ScopedEvents @{LogName='Application'; StartTime=$start; EndTime=$end; Id=1000,1002})
    $r.application_events_read=$true
    $r.pilotodin_application_hang=[bool](@($app | Where-Object {$_.Id -eq 1002 -and $_.ProviderName -eq 'Application Hang' -and $_.Message -match '(?i)pilotodin-desktop\.exe'}).Count)
    $r.pilotodin_application_error=[bool](@($app | Where-Object {$_.Id -eq 1000 -and $_.ProviderName -eq 'Application Error' -and $_.Message -match '(?i)pilotodin-desktop\.exe'}).Count)
    $r.webview_application_hang=[bool](@($app | Where-Object {$_.Id -eq 1002 -and $_.ProviderName -eq 'Application Hang' -and $_.Message -match '(?i)msedgewebview2\.exe'}).Count)
    $r.webview_application_error=[bool](@($app | Where-Object {$_.Id -eq 1000 -and $_.ProviderName -eq 'Application Error' -and $_.Message -match '(?i)msedgewebview2\.exe'}).Count)
} catch { $r.application_events_read=$false }
$r | ConvertTo-Json -Compress
"""
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--expected-head",required=True)
    p.add_argument("--publish",action="store_true")
    a=p.parse_args()
    need=diag.need
    need(os.name=="nt" and re.fullmatch(r"[0-9a-f]{40}",a.expected_head),"WINDOWS_HEAD")
    need(diag.git("rev-parse","HEAD")==a.expected_head and diag.git("branch","--show-current")==
         "feature/live-dev-workspace-20261023","HEAD_OR_BRANCH")
    need(not diag.git("status","--porcelain"),"WORKTREE_NOT_CLEAN")
    prior=LOCAL/"desktop/native-004"
    for path in (LOCAL,LOCAL/"desktop",prior,LOCAL/"diagnostics"):
        plain(path,True)
    n=1
    while os.path.lexists(LOCAL/"diagnostics"/("native-incident-%03d"%n)):
        n+=1
    work=LOCAL/"diagnostics"/("native-incident-%03d"%n)
    need(subprocess.run(["git","check-ignore","-q","--",str(work.relative_to(ROOT))],cwd=ROOT).returncode==0,"WORKSPACE_NOT_IGNORED")
    work.mkdir()
    start=time.monotonic()
    report={"schema":1,"scope":"LOCAL_NATIVE_INTERRUPTION_INSPECTION","sourceHead":a.expected_head,
            "status":"FAIL","nativeDesktopVerified":False,"releaseQualified":False,
            "checks":{},"incidentSignals":{}}
    def check(k,fn):
        try:
            v=bool(fn())
        except Exception:
            v=False
        report["checks"][k]=v
        print("NATIVE_INCIDENT",k,v,flush=True)
        return v
    exe=prior/"launch/pilotodin-desktop.exe"
    engine=prior/"launch/pilotodin-engine.exe"
    def retained():
        plain(prior/"launch",True)
        plain(exe,False)
        target=prior/"cargo-target/x86_64-pc-windows-msvc/release/pilotodin-desktop.exe"
        plain(target,False)
        h=digest(exe)
        report["binary"]={"sha256":h,"bytes":exe.stat().st_size}
        return digest(target)==h and target.stat().st_size==exe.stat().st_size and exe.stat().st_size>0
    def finished():
        log=prior/"cargo-build.log"
        plain(log,False)
        with log.open("rb") as inp:
            inp.seek(max(0,log.stat().st_size-131072))
            return bool(re.search(rb"Finished\s+.*release.*target",inp.read(131072),re.I))
    def engine_ok():
        plain(prior/"launch",True)
        plain(engine,False)
        return engine.stat().st_size==109040595 and digest(engine)=="ef04cc4eeedb8d9dc2216d2eff13c76bc5aa95f72237fd8b15e513c0b7b089c5"
    def present(path):
        plain(path,False)
        return True
    check("desktop_retained",retained)
    check("build_log_finished",finished)
    check("engine_identity",engine_ok)
    session=prior/"desktop-1.log"
    session_ok=check("session_log_retained",lambda:present(session))
    check("prior_summary_present",lambda:present(prior/"summary.json"))
    if session_ok:
        try:
            # Creation time of the exact first-session log. Only fixed booleans
            # are emitted from PowerShell, no event messages/IDs/times/paths.
            stamp=int(session.stat().st_ctime)
            data=subprocess.check_output(["powershell.exe","-NoProfile","-NonInteractive","-Command",PS],
                cwd=work,env={**os.environ,"RAPID_INCIDENT_TIME":str(stamp)},timeout=45)
            signals=json.loads(data.decode("utf-8-sig"))
            report["incidentSignals"]={k:signals[k] for k in SIGNALS if type(signals.get(k)) is bool}
        except Exception:
            pass
    for k in ("system_events_read","application_events_read"):
        check(k,lambda k=k:report["incidentSignals"].get(k) is True)
    check("source_unchanged",lambda:diag.git("rev-parse","HEAD")==a.expected_head and not diag.git("status","--porcelain"))
    required=("desktop_retained","engine_identity","session_log_retained","source_unchanged")
    report["status"]="PASS" if all(report["checks"].get(k) for k in required) else "FAIL"
    report["durationMs"]=round((time.monotonic()-start)*1000)
    with (work/"summary.json").open("x",encoding="utf-8") as out:
        json.dump(report,out,indent=2)
    print(json.dumps(report,indent=2),flush=True)
    print("NATIVE_INCIDENT_INSPECTION_"+report["status"],flush=True)
    if a.publish:
        subprocess.run([sys.executable,str(ROOT/"tools/rapid_local_evidence.py"),"--expected-head",a.expected_head,
                        "--run",work.relative_to(LOCAL).as_posix(),"--publish"],cwd=ROOT,check=True,timeout=300)
    return 0 if report["status"]=="PASS" else 1

if __name__=="__main__":
    raise SystemExit(main())

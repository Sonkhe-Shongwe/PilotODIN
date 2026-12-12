"""Disposable production-profile shell fixture. No engine, model or product UI."""
import json
import os
from pathlib import Path
import re
import sys
import tomllib
from rapid_windows_binding import Binding, ROOT, GIT, TARGET, LOCK, stage_cargo_binary, emit
from assembly_controller import project_source, git_blob, require

RUST = r'''
// Only injected into this disposable fixture checkout, never into product source.
#[tauri::command]
async fn rapid_profile_fixture(window: tauri::WebviewWindow, stage: String,
    x: u32, y: u32, width: u32, height: u32) -> Result<(), String> {
    if window.label() != "main" || window.app_handle().config().identifier != "com.pilotodin.studio"
        || !matches!(stage.as_str(), "ready" | "clicked") || width == 0 || height == 0
        || width > 16384 || height > 16384 || x >= width || y >= height {
        return Err("Fixture scope".into());
    }
    if let Err(error) = verify_effective_desktop_profile(&window).await {
        let reason = match error.as_str() {
            "Effective WebView2 profile differs from the owned workspace" => "PROFILE_MISMATCH",
            "Effective WebView2 profile verification timed out" => "PROFILE_TIMEOUT",
            "Effective WebView2 profile interface unavailable" => "PROFILE_INTERFACE",
            "Effective WebView2 profile unavailable" => "PROFILE_UNAVAILABLE",
            "Desktop profile storage is unavailable or unsafe" => "PROFILE_UNSAFE",
            _ => "PROFILE_OTHER",
        };
        eprintln!("RAPID_PROFILE_FIXTURE_REFUSED {}", reason);
        return Err(error);
    }
    let hwnd = window.hwnd().map_err(|_| "Fixture HWND unavailable")?;
    eprintln!("RAPID_PROFILE_FIXTURE {} {} {} {} {} {}", stage, hwnd.0 as usize, x, y, width, height);
    Ok(())
}
'''
HTML = '<!doctype html><html><head><meta charset="utf-8"><title>Profile fixture</title><script defer src="fixture.js"></script><link rel="stylesheet" href="fixture.css"></head><body><button id="probe" aria-label="Profile fixture action">Profile fixture action</button></body></html>'
CSS = 'html,body{margin:0;width:100%;height:100%;}body{display:grid;place-items:center;}button{width:240px;height:80px;font-size:20px;}'
JS = r'''
"use strict";
const invoke=(name,args={})=>window.__TAURI_INTERNALS__.invoke(name,args);
let ready=false, closing=false;
const button=document.getElementById("probe");
async function report(stage) {
 const r=button.getBoundingClientRect(), d=window.devicePixelRatio;
 const x=r.left+r.width/2, y=r.top+r.height/2;
 if(document.elementFromPoint(x,y)!==button)throw Error("fixture hit");
 await invoke("rapid_profile_fixture",{stage,x:Math.round(x*d),y:Math.round(y*d),
 width:Math.round(innerWidth*d),height:Math.round(innerHeight*d)});
}
button.addEventListener("click",async e=>{
 if(ready&&e.isTrusted){try{await report("clicked");}catch{button.textContent="Fixture error";}}
});
async function poll(){
 try{
  const p=await invoke("pending_native_close");
  if(!closing&&p&&typeof p.token==="string"&&/^[a-f0-9]{32}$/i.test(p.token)){
   closing=true;
   // No data or editable state exists in this fixture; resolve only actual OS ticket.
   try{await invoke("resolve_native_close_request",{token:p.token,approve:true});}
   catch{closing=false;}
  }
 }catch{}
 finally{setTimeout(poll,1250);}
}
(async()=>{void poll();try{await report("ready");ready=true;}catch{button.textContent="Profile verification failed";}})();
'''
def main():
    runner=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    b=Binding(ROOT,runner)
    b.preflight(ROOT,{})
    b.admit_toolchain()
    product=b.work/"projection-baseline"
    project_source(product,ROOT)
    crate=product/"frontend/src-tauri"
    config_path=crate/"tauri.conf.json"
    config=json.loads(config_path.read_text(encoding="utf-8"))
    require(config["identifier"]=="com.pilotodin.studio" and len(config["app"]["windows"])==1
            and "appDirectoriesOverride" not in config["app"]
            and "dataDirectory" not in config["app"]["windows"][0]
            and "additionalBrowserArgs" not in config["app"]["windows"][0],"PRODUCTION_CONFIG")
    # Only bundle inputs removed in this disposable no-sidecar fixture.
    config["bundle"].update(active=False,externalBin=[],resources={})
    config_path.write_text(json.dumps(config,indent=2),encoding="utf-8")
    rust=crate/"src/lib.rs"
    require(git_blob(rust)=="eae69071d3fcd392206c46be117394150f811cc4","PRODUCT_RUST_PIN")
    src=rust.read_text(encoding="utf-8")
    needle="        .invoke_handler(tauri::generate_handler![\n"
    require(src.count(needle)==1 and src.count("pub fn run() {")==1,"FIXTURE_INJECTION_ANCHOR")
    src=src.replace("pub fn run() {",RUST+"\npub fn run() {").replace(needle,needle+"            rapid_profile_fixture,\n")
    rust.write_text(src,encoding="utf-8")
    dist=product/"frontend/dist"
    require(not dist.exists(),"FIXTURE_DIST_EXISTS")
    dist.mkdir()
    for name,body in (("index.html",HTML),("fixture.js",JS),("fixture.css",CSS)):
        (dist/name).write_text(body,encoding="utf-8")
    lock=crate/"Cargo.lock"
    require(git_blob(lock)==LOCK,"LOCK_PIN")
    for p in tomllib.loads(lock.read_text(encoding="utf-8"))["package"]:
        if "source" in p:
            require(p["source"]=="registry+https://github.com/rust-lang/crates.io-index"
                    and re.fullmatch("[0-9a-f]{64}",p.get("checksum","")),"REGISTRY_PIN")
    emit("PROFILE_FIXTURE_STAGED",identifier=config["identifier"],engine=False,model=False,
         product_source_changed=False,fixture_injection=True)
    b.run([b.cargo,"fetch","--locked","--target",TARGET],cwd=crate,seconds=150,env=b.cargo_env)
    b.cargo_env["CARGO_NET_OFFLINE"]="true"
    b.run([b.cargo,"build","--frozen","--release","--target",TARGET,
           "--features","tauri/custom-protocol","--bin","pilotodin-desktop"],
          cwd=crate,seconds=480,native=True,env=b.cargo_env)
    require(git_blob(lock)==LOCK,"LOCK_DRIFT")
    launch=b.work/"profile-fixture-launch"; launch.mkdir()
    exe=launch/"pilotodin-desktop.exe"
    release=Path(b.cargo_env["CARGO_TARGET_DIR"])/TARGET/"release"
    binary=stage_cargo_binary(release/exe.name,exe,Path(b.cargo_env["CARGO_TARGET_DIR"]))
    emit("PROFILE_FIXTURE_BUILD_PASS",binary=binary)
    output=b.run([b.pwsh,"-NoProfile","-NonInteractive","-File",ROOT/"qa/p4_production_kit/rapid_profile_fixture.ps1",
                  "-Exe",exe,"-Scratch",b.work,"-Witness",ROOT/"qa/p4_production_kit/rapid_responsiveness.ps1"],
                 seconds=140)
    require("RAPID_SMOKE_PROFILE_FIXTURE_PASS" in output,"FIXTURE_RESULT")
    emit("PROFILE_FIXTURE_RESULT",profile=True,physical_click=True,normal_close=True,
         product_ui=False,engine=False,model=False,formal_credit=0)

if __name__=="__main__":
    main()

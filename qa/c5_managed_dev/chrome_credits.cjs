// Generated fixture only. No backend, external page, browser installer or user profile.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const expected = "1.65.1";
for (const name of ["playwright","playwright-core"]) {
  const manifest = JSON.parse(fs.readFileSync(path.join(process.cwd(),"node_modules",name,"package.json"),"utf8"));
  assert.equal(manifest.name,name);
  assert.equal(manifest.version,expected);
}
const { chromium } = require(path.join(process.cwd(),"node_modules","playwright"));
assert.ok(path.isAbsolute(process.env.C5_CHROME || ""));
(async () => {
  let server, browser, context, child;
  try {
    server = await chromium.launchServer({ executablePath:process.env.C5_CHROME, host:"127.0.0.1",
      headless:true, chromiumSandbox:true, timeout:15000 });
    child = server.process();
    assert.ok(Number.isSafeInteger(child.pid) && child.pid>1);
    browser = await chromium.connect(server.wsEndpoint(),{timeout:15000});
    assert.equal(browser.version(),"158.0.8127.88");
    context = await browser.newContext({offline:true,serviceWorkers:"block"});
    await context.route("**/*",route=>route.abort());
    // Publisher-documented local embedded notice, before any fixture interaction.
    const credits = await context.newPage();
    await credits.goto("chrome://credits/",{waitUntil:"domcontentloaded",timeout:15000});
    assert.equal(credits.url(),"chrome://credits/");
    const notice = await credits.evaluate(()=>({title:document.title,text:document.body.textContent,html:document.documentElement.outerHTML}));
    assert.ok(/credits/i.test(notice.title),"Chrome credits title missing");
    assert.ok(notice.text.length>1000 && /copyright/i.test(notice.text) && /license|licence|redistribution|permission is hereby granted/i.test(notice.text),"Chrome embedded attribution content missing");
    assert.ok(Buffer.byteLength(notice.html,"utf8")<=32*1024*1024,"Chrome credits size hold");
    fs.writeFileSync(path.join(process.env.HOME,"chrome-credits.html"),notice.html,{flag:"wx",mode:0o600});
    const digest=require("node:crypto").createHash("sha256").update(notice.html).digest("hex");
    assert.equal(digest,process.env.C5_CHROME_CREDITS_SHA256,"Chrome credits hash mismatch");
    console.log("C5_CHROME_EMBEDDED_CREDITS_PASS",Buffer.byteLength(notice.html,"utf8"),digest);
    await credits.close();
  } finally {
    try { if(context) await context.close(); }
    finally { try { if(browser) await browser.close(); }
      finally { if(server) await server.close(); } }
  }
  assert.ok(child && child.exitCode===0 && child.signalCode===null,"Chrome leader did not exit cleanly");
  // Playwright Linux browser process group may be detached. Refuse any observed residual group.
  try { process.kill(-child.pid,0); assert.fail("browser process group still present"); }
  catch (err) { if(err.code!=="ESRCH") throw err; }
  console.log("C5_CHROME_CREDITS_RETAINED");
})().catch(err=>{console.error("C5_CHROME_CREDITS_FAILED",err.message);process.exitCode=1;});

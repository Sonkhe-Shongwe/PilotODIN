"""Exact conditional Chrome input for the approved disposable Linux profile.

No independent activation or permission. Reuses successful publisher signature,
package and ownership predicates from run 46058183125.
"""
import datetime as dt
import email.utils
import gzip
import hashlib
import os
from pathlib import Path
import re
import stat
import urllib.request
from . import validation_witnesses as w

VERSION = "158.0.8127.88-1"
KEY = "EB4C1BFD4F042F6DDDCCEC917721F63BD38B4796"
BASE = "https://dl.google.com/linux/chrome/deb/"
INDEX = "main/binary-amd64/Packages.gz"
DEB = "pool/main/g/google-chrome-stable/google-chrome-stable_158.0.8127.88-1_amd64.deb"
DEB_BYTES = 152741120
DEB_SHA256 = 'a656b2db00a8cb7f13a1d754f6aad91f84014906452c6dfb7f3ead93035da03b'
CHROME_SHA256 = '4d7a44aee38b1a1aa1f8d52b13b76208c6230098dc9a29b47a65d3f3a9c42998'
CREDITS_SHA256 = '859e6c3a537a2139c2df44245e5ce0c71258aca6003cba357dd61b778a2fe72f'
ROUTE = 'MANAGED_OR_AUTHENTICATED_STANDARD_INSTALL'
MAX_GETS = 4
MAX_BYTES = 155231488
def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RuntimeError("Unexpected redirect")

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
def fetch(url, path, cap, expected=None, *, remaining):
    # Exactly one fixed HTTPS GET; no redirect, proxy, retry, or fallback.
    require(url.startswith("https://"), "HTTPS required")
    h = hashlib.sha256()
    size = 0
    with OPENER.open(urllib.request.Request(url, headers={"Accept-Encoding": "identity"}), timeout=min(20,remaining())) as r:
        require(r.status == 200 and r.geturl() == url, "Unexpected response")
        lengths = r.headers.get_all("Content-Length") or []
        require(len(lengths) == 1 and lengths[0].isdigit(), "Missing/ambiguous length")
        declared = int(lengths[0])
        require(0 < declared <= cap and (expected is None or declared == expected), "Length hold")
        require(r.headers.get("Content-Encoding", "identity") == "identity", "Encoded response")
        with path.open("xb") as f:
            while size < declared:
                remaining()
                data = r.read(min(65536, declared - size))
                require(data, "Truncated response")
                f.write(data)
                h.update(data)
                size += len(data)
            require(not r.read(1), "Extra bytes")
    print("C5_BROWSER_FETCH", path.name, size, h.hexdigest(), flush=True)
    return h.hexdigest(), size

def release_index(text):
    lines = text.splitlines()
    dates = [x[6:] for x in lines if x.startswith("Date: ")]
    require(len(dates) == 1, "Signed release date missing")
    date = email.utils.parsedate_to_datetime(dates[0])
    now = dt.datetime.now(dt.timezone.utc)
    require(date.tzinfo is not None and -300 <= (now-date).total_seconds() <= 7*86400, "Signed release freshness hold")
    validity = [x[13:] for x in lines if x.startswith("Valid-Until: ")]
    require(len(validity) <= 1, "Ambiguous validity")
    if validity:
        require(email.utils.parsedate_to_datetime(validity[0]) >= now, "Expired release")
    start = [i for i,x in enumerate(lines) if x == "SHA256:"]
    require(len(start) == 1, "SHA256 section missing")
    rows = []
    for line in lines[start[0]+1:]:
        if not line.startswith(" "): break
        parts = line.split()
        if len(parts) == 3 and parts[2] == INDEX:
            rows.append(parts)
    require(len(rows) == 1, "Signed index identity missing")
    sha, size, _ = rows[0]
    require(re.fullmatch("[a-fA-F0-9]{64}",sha) and size.isdigit() and 0<int(size)<=2097152, "Invalid signed index")
    return sha.lower(), int(size)

def package_identity(text):
    matches = []
    for paragraph in text.split("\n\n"):
        fields = {}
        for line in paragraph.splitlines():
            if line and not line[0].isspace() and ": " in line:
                k,v = line.split(": ",1)
                require(k not in fields, "Duplicate package field")
                fields[k]=v
        if fields.get("Package") == "google-chrome-stable" and fields.get("Version") == VERSION and fields.get("Architecture") == "amd64":
            matches.append(fields)
    require(len(matches)==1,"Exact signed Chrome row unavailable")
    row=matches[0]
    require(row.get("Filename","").removeprefix("./")==DEB and row.get("Size")==str(DEB_BYTES),"Signed Chrome filename/size mismatch")
    sha=row.get("SHA256","").lower()
    require(re.fullmatch("[a-f0-9]{64}",sha),"Signed Chrome hash missing")
    return sha


def check_decision(browser):
    require(browser['route']==ROUTE and browser['compatibility']=='REVIEWED'
            and browser['use']==browser['security']==browser['licence_use']=='REVIEWED'
            and browser['path']=='/opt/google/chrome/chrome'
            and browser['version']==VERSION.rsplit('-',1)[0]
            and browser['sha256']==CHROME_SHA256 and browser['deb_sha256']==DEB_SHA256
            and browser['credits_sha256']==CREDITS_SHA256
            and browser['historical_run']==46058183125
            and browser['max_gets']==MAX_GETS and browser['max_bytes']==MAX_BYTES,
            'CHROME_DISPOSITION')

def prepare(adapter, browser):
    w.require_live()
    check_decision(browser)
    require(os.name!='nt' and os.getuid()!=0 and os.uname().machine=='x86_64','CHROME_HOST')
    release=Path('/etc/os-release').read_text()
    require(re.search(r'^ID="?ubuntu"?$',release,re.M)
            and re.search(r'^VERSION_ID="?24.04"?$',release,re.M),'CHROME_OS')
    require(os.environ.get('GITHUB_RUN_ATTEMPT')=='1'
            and os.environ.get('ImageOS')=='ubuntu24'
            and os.environ.get('ImageVersion')==adapter.reviewed['runner_image'],'CHROME_IMAGE')
    require(adapter.browser_requests==adapter.browser_reserved_bytes==adapter.browser_accepted_bytes==0,
            'CHROME_ALREADY_STARTED')
    work=adapter.scratch/'chrome-input'
    work.mkdir(mode=0o700)
    (work/'gpg').mkdir(mode=0o700)
    env=dict(adapter.env,GNUPGHOME=str(work/'gpg'),LC_ALL='C')
    def run(argv, env, timeout=20, capture=False):
        raw=adapter.run(tuple(map(str,argv)),cwd=work,env=env,seconds=timeout)
        return raw.decode('utf-8','strict') if capture else None
    def acquire(url,path,cap,expected=None):
        adapter.remaining()
        adapter.browser_requests+=1
        adapter.browser_reserved_bytes+=cap
        require(adapter.browser_requests<=MAX_GETS and adapter.browser_reserved_bytes<=MAX_BYTES,'CHROME_BUDGET')
        digest,size=fetch(url,path,cap,expected,remaining=adapter.remaining)
        adapter.browser_accepted_bytes+=size
        adapter.remaining()
        return digest,size
    # Verify existing provider-managed system tools before any publisher request.
    for name in ('dpkg-query','dpkg-deb','sudo','unshare','true','gpg','gpgv','env','dpkg','sha256sum'):
        p=Path('/usr/bin')/name
        st=p.resolve(strict=True).stat()
        require(stat.S_ISREG(st.st_mode) and st.st_uid==0 and not st.st_mode&0o022
                and os.access(p,os.X_OK),'CHROME_HOST_TOOL')
    chrome=Path("/opt/google/chrome/chrome")
    installed=run(["/usr/bin/dpkg-query","-W","-f="+chr(36)+"{Architecture}|"+chr(36)+"{Version}|"+chr(36)+"{db:Status-Status}","google-chrome-stable"],env,capture=True).strip()
    print("C5_CHROME_INITIAL_PACKAGE",installed,flush=True)
    if installed=="amd64|"+VERSION+"|installed":
        require(chrome.is_file() and not chrome.is_symlink() and chrome.stat().st_uid==0,"Managed Chrome identity")
        require(run(["/usr/bin/dpkg-query","-S",str(chrome)],env,capture=True).strip()=="google-chrome-stable: "+str(chrome),"Managed Chrome ownership")
        print("C5_CHROME_ROUTE MANAGED",flush=True)
    else:
        # Approved standard installation in this disposable hosted VM only.
        # Verify the existing privileged network namespace facility, without changing
        # host security settings; maintainer scripts run without external networking.
        run(["/usr/bin/sudo","-n","--","/usr/bin/unshare","--net","--","/usr/bin/true"],env,timeout=10)
        acquire("https://dl.google.com/linux/linux_signing_key.pub",work/"google.asc",131072)
        run(["/usr/bin/gpg","--batch","--no-options","--import",str(work/"google.asc")],env)
        run(["/usr/bin/gpg","--batch","--no-options","--output",str(work/"google.gpg"),"--export",KEY],env)
        require((work/"google.gpg").stat().st_size>0,"Pinned signing key absent")
        acquire(BASE+"dists/stable/InRelease",work/"InRelease",262144)
        status=run(["/usr/bin/gpgv","--keyring",str(work/"google.gpg"),"--status-fd","1","--output",str(work/"Release"),str(work/"InRelease")],env,capture=True)
        valid=[x.split() for x in status.splitlines() if x.startswith("[GNUPG:] VALIDSIG ")]
        require(len(valid)==1 and (valid[0][2]==KEY or valid[0][-1]==KEY),"Wrong signing primary")
        digest,size=release_index((work/"Release").read_text())
        got,_=acquire(BASE+"dists/stable/"+INDEX,work/"Packages.gz",2097152,size)
        require(got==digest,"Signed index digest mismatch")
        with gzip.open(work/"Packages.gz","rb") as f: raw=f.read(8*1024*1024+1)
        require(len(raw)<=8*1024*1024,"Index expanded cap")
        digest=package_identity(raw.decode("utf-8"))
        require(digest==DEB_SHA256,"CHROME_SIGNED_PIN")
        got,_=acquire(BASE+DEB,work/"chrome.deb",DEB_BYTES,DEB_BYTES)
        require(got==digest,"Signed Chrome digest mismatch")
        require(run(["/usr/bin/dpkg-deb","-f",str(work/"chrome.deb"),"Package"],env,capture=True).strip()=="google-chrome-stable","Chrome package name")
        require(run(["/usr/bin/dpkg-deb","-f",str(work/"chrome.deb"),"Version"],env,capture=True).strip()==VERSION,"Chrome package version")
        require(run(["/usr/bin/dpkg-deb","-f",str(work/"chrome.deb"),"Architecture"],env,capture=True).strip()=="amd64","Chrome package arch")
        # Use the authenticated exact publisher .deb, no dependency resolver,
        # extra downloads, manually relaxed policy, or installation on an owner host.
        with (work/"chrome.deb").open("rb") as f:
            require(hashlib.file_digest(f,"sha256").hexdigest()==digest,"Chrome pre-install hash mismatch")
        run(["/usr/bin/sudo","-n","--","/usr/bin/unshare","--net","--","/usr/bin/env","-i","PATH=/usr/sbin:/usr/bin:/sbin:/bin","HOME=/root","DEBIAN_FRONTEND=noninteractive","/usr/bin/dpkg","--install",str(work/"chrome.deb")],env,timeout=60)
        print("C5_CHROME_ROUTE AUTHENTICATED_STANDARD_INSTALL",flush=True)
    require(run(["/usr/bin/dpkg-query","-W","-f="+chr(36)+"{Architecture}|"+chr(36)+"{Version}|"+chr(36)+"{db:Status-Status}","google-chrome-stable"],env,capture=True).strip()=="amd64|"+VERSION+"|installed","Installed Chrome package identity")
    require(chrome.is_file() and not chrome.is_symlink() and chrome.resolve()==chrome and chrome.stat().st_uid==0 and not chrome.stat().st_mode&0o022,"Installed Chrome file identity")
    require(run(["/usr/bin/dpkg-query","-S",str(chrome)],env,capture=True).strip()=="google-chrome-stable: "+str(chrome),"Installed Chrome ownership")
    # Publisher embeds credits in chrome://credits; verify actual page before fixture use.
    with chrome.open("rb") as stream:
        require(hashlib.file_digest(stream,"sha256").hexdigest()==CHROME_SHA256,"CHROME_EXECUTABLE_PIN")
    require(run([str(chrome),"--version"],env,capture=True).strip()=="Google Chrome 158.0.8127.88","Chrome version hold")
    run(["/usr/bin/sha256sum",str(chrome)],env)
    require(adapter.browser_requests in (0,4) and adapter.browser_reserved_bytes in (0,MAX_BYTES)
            and 0<=adapter.browser_accepted_bytes<=adapter.browser_reserved_bytes,'CHROME_FINAL_BUDGET')
    print('C5_CHROME_BOUND',adapter.browser_requests,adapter.browser_reserved_bytes,
          adapter.browser_accepted_bytes,CHROME_SHA256,flush=True)
    return chrome

if __name__=='__main__':
    raise SystemExit('CHROME_ROUTE_DISARMED')

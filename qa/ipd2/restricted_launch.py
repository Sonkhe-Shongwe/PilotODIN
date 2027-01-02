"""One-use IPD-2 launcher: reduce own Windows token, never elevate a child."""
import ctypes as C
from ctypes import wintypes as W
import hashlib
import msvcrt
import os
from pathlib import Path
import re
import runpy
import stat
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
OP="P4-IPD-2-LOCAL-GRAPHICAL-20261205"
SUPERVISOR="qa/ipd2/local_graphical_execute.py"
SUPERVISOR_BLOB="a3770f4ec0959ba0dd3f62645902f299a32cdcc8"
PY_HASH="e28f5b95e929738774687cd6f9f5a8c1b54b16053e9b0d4381a476bc1ec523ff"
K=C.WinDLL("kernel32",use_last_error=True)
A=C.WinDLL("advapi32",use_last_error=True)

class SA(C.Structure):
    _fields_=[("Sid",C.c_void_p),("Attributes",W.DWORD)]
class LUID(C.Structure):
    _fields_=[("LowPart",W.DWORD),("HighPart",W.LONG)]
class LA(C.Structure):
    _fields_=[("Luid",LUID),("Attributes",W.DWORD)]
class GROUPS(C.Structure):
    _fields_=[("Count",W.DWORD),("First",SA)]
class PRIVS(C.Structure):
    _fields_=[("Count",W.DWORD),("First",LA)]
class START(C.Structure):
    _fields_=[("cb",W.DWORD),("reserved",W.LPWSTR),("desktop",W.LPWSTR),("title",W.LPWSTR),
      ("x",W.DWORD),("y",W.DWORD),("xSize",W.DWORD),("ySize",W.DWORD),
      ("xChars",W.DWORD),("yChars",W.DWORD),("fill",W.DWORD),("flags",W.DWORD),
      ("show",W.WORD),("reserved2",W.WORD),("reservedPtr",C.c_void_p),
      ("stdin",W.HANDLE),("stdout",W.HANDLE),("stderr",W.HANDLE)]
class PROCESS(C.Structure):
    _fields_=[("process",W.HANDLE),("thread",W.HANDLE),("pid",W.DWORD),("tid",W.DWORD)]

def api(lib,name,args,result):
    fn=getattr(lib,name);fn.argtypes=args;fn.restype=result;return fn
P=C.c_void_p;D=W.DWORD;H=W.HANDLE;B=W.BOOL
current=api(K,"GetCurrentProcess",[],H)
close=api(K,"CloseHandle",[H],B)
free=api(K,"LocalFree",[P],P)
open_token=api(A,"OpenProcessToken",[H,D,C.POINTER(H)],B)
info=api(A,"GetTokenInformation",[H,C.c_int,P,D,C.POINTER(D)],B)
restrict=api(A,"CreateRestrictedToken",[H,D,D,C.POINTER(SA),D,C.POINTER(LA),D,C.POINTER(SA),C.POINTER(H)],B)
set_info=api(A,"SetTokenInformation",[H,C.c_int,P,D],B)
str_sid=api(A,"ConvertStringSidToSidW",[W.LPCWSTR,C.POINTER(P)],B)
sid_str=api(A,"ConvertSidToStringSidW",[P,C.POINTER(P)],B)
sid_length=api(A,"GetLengthSid",[P],D)
priv_name=api(A,"LookupPrivilegeNameW",[W.LPCWSTR,C.POINTER(LUID),W.LPWSTR,C.POINTER(D)],B)
create=api(A,"CreateProcessAsUserW",[H,W.LPCWSTR,W.LPWSTR,P,P,B,D,P,W.LPCWSTR,C.POINTER(START),C.POINTER(PROCESS)],B)
resume=api(K,"ResumeThread",[H],D)
wait=api(K,"WaitForSingleObject",[H,D],D)
exitcode=api(K,"GetExitCodeProcess",[H,C.POINTER(D)],B)
terminate=api(K,"TerminateProcess",[H,W.UINT],B)

def need(ok,code):
    if not ok: raise RuntimeError(code)
def win(ok,code):
    if not ok: raise RuntimeError(code+"_WIN32_"+str(C.get_last_error()))
def get(token,kind):
    n=D()
    info(token,kind,None,0,C.byref(n))
    need(0<n.value<=1024*1024,"TOKEN_INFORMATION_SIZE")
    buf=C.create_string_buffer(n.value)
    win(info(token,kind,buf,len(buf),C.byref(n)),"TOKEN_INFORMATION")
    return buf
def number(token,kind):
    return D.from_buffer(get(token,kind)).value
def sid_text(ptr):
    p=P()
    win(sid_str(ptr,C.byref(p)),"SID_CONVERSION")
    try: return C.wstring_at(p)
    finally: free(p)
def user(token):
    buf=get(token,1)
    return sid_text(SA.from_buffer(buf).Sid)
def groups(token):
    buf=get(token,2);n=D.from_buffer(buf).value
    need(n<=4096 and GROUPS.First.offset+n*C.sizeof(SA)<=len(buf),"TOKEN_GROUP_BOUND")
    arr=(SA*n).from_buffer(buf,GROUPS.First.offset)
    return buf,[(sid_text(x.Sid),x.Attributes,x.Sid) for x in arr]
def privileges(token):
    buf=get(token,3);n=D.from_buffer(buf).value
    need(n<=256 and PRIVS.First.offset+n*C.sizeof(LA)<=len(buf),"TOKEN_PRIVILEGE_BOUND")
    rows=[]
    for x in (LA*n).from_buffer(buf,PRIVS.First.offset):
        name=C.create_unicode_buffer(128);size=D(len(name))
        win(priv_name(None,C.byref(x.Luid),name,C.byref(size)),"PRIVILEGE_NAME")
        rows.append(name.value)
    return rows
def admin_group(sid):
    return sid in {"S-1-5-32-544","S-1-5-32-548","S-1-5-32-549","S-1-5-32-550","S-1-5-32-551","S-1-5-32-552","S-1-5-32-578","S-1-5-32-580"} or bool(re.fullmatch(r"S-1-5-21-(?:[0-9]+-){3}(?:512|516|518|519|520|526|527)",sid))
def prove(token,owner):
    need(user(token)==owner,"RESTRICTED_USER_MISMATCH")
    need(number(token,20)==0 and number(token,26)==0,"TOKEN_ELEVATED_OR_UIACCESS")
    need(number(token,21)!=0,"TOKEN_NOT_FILTERED")
    integrity=get(token,25)
    need(sid_text(SA.from_buffer(integrity).Sid)=="S-1-16-8192","TOKEN_NOT_MEDIUM")
    _,rows=groups(token)
    need(any(s=="S-1-5-32-544" and a&0x10 and not a&4 for s,a,p in rows),"ADMIN_NOT_DENY_ONLY")
    need(not any(admin_group(s) and (a&4 or not a&0x10) for s,a,p in rows),"ADMIN_GROUP_ACTIVE")
    need(set(privileges(token))<={"SeChangeNotifyPrivilege"},"TOKEN_PRIVILEGE_NOT_REMOVED")

def plain(p):
    for q in reversed((p,*p.parents)):
        st=q.lstat()
        need(not stat.S_ISLNK(st.st_mode) and not getattr(st,"st_file_attributes",0)&0x400,"REDIRECTED_PATH")
    return p.lstat()
def pinned_supervisor():
    p=ROOT/SUPERVISOR
    st=plain(p)
    need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and 0<st.st_size<128*1024,"SUPERVISOR_FILE")
    raw=p.read_bytes().replace(b"\r\n",b"\n")
    need(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==SUPERVISOR_BLOB,"SUPERVISOR_PIN")
    return p
def check_python():
    p=Path(os.environ["LOCALAPPDATA"])/"PilotODIN-C5"/"venv"/"Scripts"/"python.exe"
    st=plain(p)
    need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and Path(sys.executable)==p and st.st_size==257024 and hashlib.sha256(p.read_bytes()).hexdigest()==PY_HASH,"PYTHON_PIN")
    return p
def attempt_dirs():
    base=Path(os.environ["TEMP"])
    need(stat.S_ISDIR(plain(base).st_mode),"TEMP_IDENTITY")
    return base/"PilotODIN-IPD-2-Restricted-Launch-20261205",base/"PilotODIN-IPD-2-Graphical-20261205"
def child(head,owner):
    token=H()
    win(open_token(current(),8,C.byref(token)),"CHILD_TOKEN")
    try: prove(token,owner)
    finally: close(token)
    check_python()
    launch,graph=attempt_dirs()
    need((launch/"attempt.txt").read_text(encoding="ascii")==OP+"\n"+head+"\n","LAUNCH_RESERVATION")
    need(not os.path.lexists(graph),"GRAPHICAL_ATTEMPT_EXISTS")
    p=pinned_supervisor()
    print("RESTRICTED_TOKEN_ADMISSION=PASS medium_integrity same_user admin_deny_only privileges_removed",flush=True)
    sys.argv=[str(p),"--one-local-journey",head]
    runpy.run_path(str(p),run_name="__main__")

def parent(head):
    python=check_python();pinned_supervisor()
    launch,graph=attempt_dirs()
    need(not os.path.lexists(launch) and not os.path.lexists(graph),"EXISTING_ATTEMPT_RECONCILE_ONLY")
    need(C.windll.shell32.IsUserAnAdmin(),"ADMINISTRATOR_PARENT_REQUIRED")
    launch.mkdir()
    with (launch/"attempt.txt").open("x",encoding="ascii",newline="\n") as f: f.write(OP+"\n"+head+"\n")
    original=H();limited=H();medium=P();pi=PROCESS()
    win(open_token(current(),0x008b,C.byref(original)),"PARENT_TOKEN")
    try:
        owner=user(original)
        buf,rows=groups(original)
        disabled=[SA(ptr,0) for s,a,ptr in rows if admin_group(s)]
        need(any(s=="S-1-5-32-544" for s,a,ptr in rows),"ADMIN_GROUP_MISSING")
        arr=(SA*len(disabled))(*disabled)
        # No foreign token, no enabling a privilege, no policy changes.
        win(restrict(original,1,len(arr),arr,0,None,0,None,C.byref(limited)),"CREATE_RESTRICTED_TOKEN")
        win(str_sid("S-1-16-8192",C.byref(medium)),"MEDIUM_SID")
        label=SA(medium,0x20)
        win(set_info(limited,25,C.byref(label),C.sizeof(label)+sid_length(medium)),"SET_MEDIUM_INTEGRITY")
        prove(limited,owner)
        env={}
        for key in ("SystemRoot","WINDIR","SystemDrive","COMSPEC","PATHEXT","OS","PROCESSOR_ARCHITECTURE","PROCESSOR_IDENTIFIER","NUMBER_OF_PROCESSORS","ProgramFiles","ProgramFiles(x86)","ProgramW6432","ProgramData","ALLUSERSPROFILE","USERPROFILE","LOCALAPPDATA","APPDATA","TEMP","TMP","HOMEDRIVE","HOMEPATH","USERNAME","PATH"):
            if key in os.environ: env[key]=os.environ[key]
        env.update(GIT_TERMINAL_PROMPT="0",GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0",PYTHONDONTWRITEBYTECODE="1")
        environment=C.create_unicode_buffer("\0".join(k+"="+v for k,v in sorted(env.items(),key=lambda x:x[0].upper()))+"\0\0")
        cmd=C.create_unicode_buffer(subprocess.list2cmdline([str(python),"-I","-B","-S","-u",str(Path(__file__).resolve()),"--restricted-child",head,owner]))
        with open(os.devnull,"rb") as stdin,(launch/"child.log").open("xb") as output:
            handles=[msvcrt.get_osfhandle(x.fileno()) for x in (stdin,output)]
            for h in handles: os.set_handle_inheritable(h,True)
            try:
                start=START();start.cb=C.sizeof(start);start.flags=0x100
                start.stdin=handles[0];start.stdout=handles[1];start.stderr=handles[1]
                # Start suspended, inspect actual process token before any code.
                win(create(limited,str(python),cmd,None,None,True,0x404,C.cast(environment,P),str(ROOT),C.byref(start),C.byref(pi)),"CREATE_RESTRICTED_PROCESS")
            finally:
                for h in handles: os.set_handle_inheritable(h,False)
            childtoken=H()
            try:
                win(open_token(pi.process,8,C.byref(childtoken)),"SUSPENDED_CHILD_TOKEN")
                prove(childtoken,owner)
                need(resume(pi.thread)==1,"CHILD_RESUME")
            except BaseException:
                terminate(pi.process,1);wait(pi.process,5000);raise
            finally:
                if childtoken:close(childtoken)
            print("RESTRICTED_PROCESS_STARTED=PASS",flush=True)
            # Supervisor owns its Job object. No speculative retry or unrelated kills.
            result=wait(pi.process,1200000)
            need(result==0,"CHILD_SETTLEMENT_UNKNOWN")
            rc=D();win(exitcode(pi.process,C.byref(rc)),"CHILD_EXIT")
        log=launch/"child.log"
        need(log.stat().st_size<=2*1024*1024,"CHILD_LOG_BOUND")
        lines=log.read_text(encoding="utf-8",errors="replace").splitlines()
        for line in lines:
            if line.startswith("RESTRICTED_TOKEN_ADMISSION=") or line.startswith("IPD2_ADMISSION=") or line.startswith('{"operation":"'+OP+'"'):
                print(line,flush=True)
        if not any(line.startswith('{"operation":"'+OP+'"') for line in lines):
            raise RuntimeError("NO_GRAPHICAL_TERMINAL_RESULT")
        return rc.value
    finally:
        for h in (pi.thread,pi.process,limited,original):
            if h:close(h)
        if medium:free(medium)

if __name__=="__main__":
    try:
        need(os.name=="nt" and C.sizeof(P)==8 and sys.version_info[:3]==(3,11,9),"WINDOWS_PROFILE")
        need(len(sys.argv) in (3,4) and re.fullmatch(r"[0-9a-f]{40}",sys.argv[2]),"EXACT_INVOCATION")
        if sys.argv[1]=="--restricted-child" and len(sys.argv)==4:
            child(sys.argv[2],sys.argv[3])
        elif sys.argv[1]=="--one-restricted-launch" and len(sys.argv)==3:
            sys.exit(parent(sys.argv[2]))
        else: raise RuntimeError("EXACT_INVOCATION")
    except Exception as e:
        reason=str(e)
        if not re.fullmatch(r"[A-Z0-9_]{1,100}",reason):reason=type(e).__name__
        print("RESTRICTED_LAUNCH_STOP="+reason,flush=True)
        sys.exit(1)

import hashlib, os, subprocess, tempfile
from pathlib import Path
root = Path(__file__).resolve().parent
patch = (root / 'openjpeg.diff').read_bytes()
guard = (root / 'guard.cmake').read_text()
assert hashlib.sha1(b'blob '+str(len(patch)).encode()+b'\0'+patch).hexdigest()=='1db1164e84eba072ba9e049502cf5c54dddf7fb0'
assert '514780' in guard and '3d620476b17cb0a16ef8fab769ed4024eed3212109ad06a2aef8134d279a4e49' in guard
hunk=patch.splitlines(keepends=True)[5:]
pre=b''.join(l[1:] for l in hunk if l.startswith((b' ',b'-')))
post=b''.join(l[1:] for l in hunk if l.startswith((b' ',b'+')))
assert hashlib.sha256(post).hexdigest()=='30028ceabb086b44c52e041c4dccd5fbb9b52b96968376fceab2dc0c835af3a4'
count=0
def check(name,ok):
    global count
    assert ok,name
    count+=1
    print('PASS',name)
with tempfile.TemporaryDirectory(dir=root) as t:
    r=Path(t); target=r/'src/lib/openjp2/j2k.c';target.parent.mkdir(parents=True)
    env=dict(os.environ,GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull)
    target.write_bytes(pre)
    proc=subprocess.run(['/usr/bin/git','-c','core.longpaths=true','-c','core.autocrlf=false','-c','core.filemode=true','--work-tree=.','--git-dir=.git','apply',str(root/'openjpeg.diff'),'--ignore-whitespace','--whitespace=nowarn','--verbose'],cwd=r,env=env,capture_output=True)
    check('actual registry git apply arguments on LF hunk fixture',proc.returncode==0 and target.read_bytes()==post)
    old='''execute_process(COMMAND git hash-object --no-filters "${SOURCE_PATH}/src/lib/openjp2/j2k.c" OUTPUT_VARIABLE PILOTODIN_J2K_BLOB OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE PILOTODIN_J2K_RESULT)
if(NOT PILOTODIN_J2K_RESULT EQUAL 0 OR NOT PILOTODIN_J2K_BLOB STREQUAL "EXPECTED")
  message(FATAL_ERROR "PILOTODIN_OPENJPEG_PATCH_IDENTITY")
endif()
'''
    blob=lambda x: hashlib.sha1(b'blob '+str(len(x)).encode()+b'\0'+x).hexdigest()
    (r/'old.cmake').write_text(old.replace('EXPECTED',blob(post)))
    (r/'new.cmake').write_text(guard.replace('514780',str(len(post))).replace('3d620476b17cb0a16ef8fab769ed4024eed3212109ad06a2aef8134d279a4e49',hashlib.sha256(post).hexdigest()))
    (r/'full.cmake').write_text(guard)
    def cmake(script,path='/usr/bin:/bin'):
        p=subprocess.run(['/usr/bin/cmake','-DSOURCE_PATH='+str(r),'-P',str(r/script)],env=dict(env,PATH=path),capture_output=True,text=True)
        return p.returncode,p.stdout+p.stderr
    check('old guard positive with git available',cmake('old.cmake')[0]==0)
    rc,out=cmake('old.cmake','');check('old guard reproduces same refusal with git missing',rc!=0 and 'PILOTODIN_OPENJPEG_PATCH_IDENTITY' in out)
    rc,out=cmake('new.cmake','');check('replacement passes without git on PATH',rc==0 and 'PILOTODIN_OPENJPEG_PATCH_VERIFIED' in out)
    rc,out=cmake('full.cmake','');check('exact production guard rejects fixture of wrong size',rc!=0 and 'PILOTODIN_OPENJPEG_PATCH_SIZE' in out)
    target.write_bytes(post.replace(b'if (',b'ix (',1));rc,out=cmake('new.cmake','');check('same-length mutation refused with observed hash',rc!=0 and 'PILOTODIN_OPENJPEG_PATCH_IDENTITY' in out and hashlib.sha256(target.read_bytes()).hexdigest() in out.replace('\n','').replace(' ','') )
    target.write_bytes(post.replace(b'\n',b'\r\n'));rc,out=cmake('new.cmake','');check('CRLF source refused',rc!=0 and 'PILOTODIN_OPENJPEG_PATCH_SIZE' in out)
    target.unlink();rc,out=cmake('new.cmake','');check('missing source refused',rc!=0 and 'PILOTODIN_OPENJPEG_PATCH_SOURCE_UNAVAILABLE' in out)
    target.mkdir();rc,out=cmake('new.cmake','');check('directory refused',rc!=0 and 'PILOTODIN_OPENJPEG_PATCH_SOURCE_UNAVAILABLE' in out)
    target.rmdir();other=r/'other.c';other.write_bytes(post);target.symlink_to(other);rc,out=cmake('new.cmake','');check('symlink refused',rc!=0 and 'PILOTODIN_OPENJPEG_PATCH_SOURCE_UNAVAILABLE' in out)
print(f'{count}/{count} checks passed')

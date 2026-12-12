// DEV-VM-01 candidate. The runner must independently qualify the managed
// Chrome executable and pass the exact reviewed digest before invoking this.
import {createHash} from 'node:crypto';
import {lstatSync,realpathSync,readFileSync} from 'node:fs';
import {hostedBrowserEnvironment} from './hosted-http-config';

export function c5ManagedLaunchOptions(){
 const env=process.env;
 if(env.C5_DEV_VM_01_BROWSER!=='1'||env.CI!=='true'||env.GITHUB_ACTIONS!=='true'||
    env.GITHUB_RUN_ATTEMPT!=='1'||!/^\d+$/.test(env.GITHUB_RUN_ID??'')||
    process.platform!=='linux'||!env.RUNNER_TEMP) throw Error('C5 managed browser scope refused');
 const executablePath='/opt/google/chrome/chrome';
 const expected=env.C5_CHROME_SHA256??'';
 if(!/^[a-f0-9]{64}$/.test(expected))throw Error('C5 exact browser digest missing');
 const st=lstatSync(executablePath);
 if(!st.isFile()||st.isSymbolicLink()||st.uid!==0||(st.mode&0o022)!==0||
    st.size<=0||st.size>512*1024*1024||realpathSync(executablePath)!==executablePath||
    createHash('sha256').update(readFileSync(executablePath)).digest('hex')!==expected)
   throw Error('C5 managed browser identity mismatch');
 return {executablePath,chromiumSandbox:true,env:hostedBrowserEnvironment()};
}

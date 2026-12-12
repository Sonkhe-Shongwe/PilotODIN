"""Generated offline bridge controls; no GitHub or owner device access."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import dev_bridge as b


def groups():
    return {f'tests/test_generated_{i}.py':[f'tests/test_generated_{i}.py::test_{j}' for j in range(n)]
            for i,n in enumerate(b.SIZES)}


def write(root,name,value):
    p=root/name
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(value),encoding='ascii')


def seed(root,g,count):
    write(root,'attempt.json',{'source':b.TARGET,'tree':b.TREE,'status':'STARTED','attempt':1,'scope':'owner-local Windows synthetic only'})
    write(root,'admission.json',{'prior_stage_a':[19,19],'fresh_archive_and_inventory':'PASS',
          'fresh_native_dependency_identity':'PASS','profile':'windows-x64-cp311-source-test',
          'manifest':'ea4de3f3123bba0f952b76327a3ab8f3d6d8e206','disposition':'a7bf119643b765332410ff7a0474ac051babbf63',
          'lock':'92303177614bf0fa659c51814298e293c4a9edf9','historical_not_fresh_stage_a':True})
    results={}
    for idx,(selector,nodes) in enumerate(g.items(),1):
        if idx>count: break
        prefix=f'group-{idx:02d}'
        for mode in ('COLLECTION','EXECUTION'):
            path=prefix+'/'+mode.lower()+'/'
            write(root,path+'status.json',{'collected':nodes,'passed':[] if mode=='COLLECTION' else nodes,
                  'failed':[],'skipped':[],'xfailed':[],'exitstatus':0,'mode':mode})
            write(root,path+'status.json.subtests.json',{})
            write(root,path+'failure.json',[])
        results[selector]={'collected':nodes,'passed':nodes,'state':'PASS'}
        write(root,prefix+'/verified.json',results[selector])
    if count==6:
        write(root,'summary.json',{'status':'LOCAL_WINDOWS_SYNTHETIC_PASS_NOT_HOSTED_ACCEPTANCE','source':b.TARGET,
              'tree':b.TREE,'binding':b.BLOB,'backend':[53,53],'historical_stage_a':[19,19],
              'fresh_admission':'PASS','results':results,'hosted_linux':'NOT_TESTED','promotion':'HELD','acceptance_credit':0})


class FakeAPI:
    def __init__(self):
        self.comments=[]
        self.posts=0
        self.lose=False
        self.refuse=False
        self.bad_owner=False
        self.bad_issue=False
        self.fail_get=False
        self.issue=f'repos/{b.REPO}/issues/{b.ISSUE}'

    def __call__(self,method,path,data=None):
        if method=='GET' and self.fail_get: raise b.Stop('SIMULATED_GET')
        if method=='GET' and path=='user': return {'id':0 if self.bad_owner else b.OWNER_ID,'login':'Sonkhe-Shongwe'}
        if method=='GET' and path==self.issue:
            return {'id':0 if self.bad_issue else b.ISSUE_ID,'number':b.ISSUE,'state':'open','body':b.ISSUE_MARK,'comments':len(self.comments)}
        if method=='GET' and path==self.issue+'/comments?per_page=100': return self.comments[:]
        if method=='POST' and path==self.issue+'/comments':
            self.posts+=1
            if self.refuse: raise b.Stop('SIMULATED_REFUSAL')
            item={'id':100+self.posts,'body':data['body'],'user':{'id':b.OWNER_ID}}
            self.comments.append(item)
            if self.lose: raise b.Stop('SIMULATED_LOST_RESPONSE')
            return item
        raise AssertionError('unexpected endpoint')


class Controls(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.g=groups()

    def journal(self):
        j=b.Journal(self.root/'journal.sqlite3')
        self.addCleanup(j.db.close)
        return j

    def ready(self):
        j=self.journal()
        j.move('NEW','FETCHED')
        j.move('FETCHED','RUNNING')
        j.move('RUNNING','READY',b.canonical(b.receipt('PASS',self.g,6,True)))
        return j

    def test_binding_scope(self):
        x={'source':b.TARGET,'tree':b.TREE,'exact_test_nodes':self.g}
        self.assertEqual(b.binding_groups(x),self.g)
        for key in ('source','tree'):
            bad=copy.deepcopy(x);bad[key]='wrong'
            with self.assertRaises(b.Stop): b.binding_groups(bad)
        bad=copy.deepcopy(x);next(iter(bad['exact_test_nodes'].values())).pop()
        with self.assertRaises(b.Stop): b.binding_groups(bad)

    def test_exact_authority(self):
        state={'repository':{'name':b.REPO,'branch':b.BRANCH},'operation':{'id':b.OP,'state':'PREPARED','source_sha':b.TARGET,'source_tree':b.TREE,'runner':{'path':b.RUNNER,'blob_sha':b.RUNNER_BLOB}},
               'task':{'id':b.OP,'persistent_owner_local_validation':{'status':'PREPARED_NOT_EXECUTED','attempt':1},'dev_bridge':{'status':'SOURCE_VERIFIED_PENDING_ROUND_TRIP','issue':b.ISSUE}},
               'authority':{'restricted_active':[{'id':b.OP,'state':'APPROVED','source_sha':b.TARGET,'reserved_operation':b.OP,'owner_invoked_only':True,'attempt':1}]},
               'pending_runs':[],'pending_operations':[],'phase':{'active':'P4','installer_frozen':True,'next_phase_authorized':False}}
        b.authority(state)
        for change in (lambda x:x['operation'].update(state='RECONCILED'),lambda x:x['authority']['restricted_active'][0].update(state='CONSUMED'),lambda x:x['task'].update(id='other'),lambda x:x['phase'].update(next_phase_authorized=True),lambda x:x['pending_runs'].append(1)):
            bad=copy.deepcopy(state);change(bad)
            with self.assertRaises(b.Stop): b.authority(bad)

    def test_complete_and_recovered_pass(self):
        seed(self.root,self.g,6)
        for rc in (0,None):
            r=b.collect(self.root,self.g,rc,'NONE')
            self.assertEqual(b.validate_receipt(r,self.g)['verified_backend'],53)
            self.assertEqual(r['status'],'PASS')
            self.assertEqual(r['acceptance_credit'],0)

    def test_partial_failure(self):
        seed(self.root,self.g,1)
        row={'node':list(self.g.values())[1][0],'phase':'call','line':17,'category':'AssertionError'}
        write(self.root,'group-02/execution/failure.json',[row])
        r=b.collect(self.root,self.g,1,'SELECTED_TEST_REFUSED')
        self.assertEqual((r['status'],r['verified_backend'],r['failures']),('FAILED',6,[row]))
        b.validate_receipt(r,self.g)

    def test_preflight_failure(self):
        r=b.collect(self.root/'absent',self.g,1,'C5_PRIOR_DIRECTORY')
        self.assertEqual(r['status'],'PREFLIGHT_REFUSED')
        self.assertIsNone(r['historical_stage_a'])
        b.validate_receipt(r,self.g)

    def test_incomplete_interruption_never_replays(self):
        seed(self.root,self.g,1)
        with self.assertRaisesRegex(b.Stop,'EXECUTION_UNCERTAIN'): b.collect(self.root,self.g,None,'NONE')
        j=self.journal();j.move('NEW','FETCHED');j.move('FETCHED','RUNNING')
        with self.assertRaises(b.Stop): j.move('NEW','FETCHED')
        self.assertEqual(j.row()[0],'RUNNING')

    def test_invalid_summary_refused(self):
        seed(self.root,self.g,6)
        write(self.root,'summary.json',{'status':'PASS','private':'forbidden'})
        r=b.collect(self.root,self.g,0,'NONE')
        self.assertEqual(r['status'],'EVIDENCE_REFUSED')
        self.assertNotIn('forbidden',b.canonical(r))

    def test_invalid_group_cannot_count(self):
        seed(self.root,self.g,1)
        write(self.root,'group-01/execution/status.json',{'passed':['fake']})
        self.assertEqual(b.collect(self.root,self.g,1,'RUNNER_NONZERO')['verified_backend'],0)

    def test_public_fields_strict(self):
        good=b.receipt('PASS',self.g,6,True)
        for key,value in [('raw_log','secret'),('verified_backend',54),('acceptance_credit',1),('source','other'),('failure_code','secret')]:
            bad=dict(good,**{key:value})
            with self.assertRaises(b.Stop): b.validate_receipt(bad,self.g)
        bad=b.receipt('FAILED',self.g,1,True,[{'node':list(self.g.values())[0][0],'phase':'call','line':1,'category':'AssertionError'}],'RUNNER_NONZERO')
        with self.assertRaises(b.Stop): b.validate_receipt(bad,self.g)

    def test_raw_failure_rejected(self):
        seed(self.root,self.g,0)
        write(self.root,'group-01/execution/failure.json',[{'node':'C:/private/path','phase':'call','line':2,'category':'AssertionError','message':'secret'}])
        r=b.collect(self.root,self.g,1,'RUNNER_NONZERO')
        self.assertEqual(r['status'],'EVIDENCE_REFUSED')
        self.assertNotIn('secret',b.canonical(r))

    def test_publish_and_duplicate_prevention(self):
        j=self.ready();api=FakeAPI();p=b.Publisher(api)
        first=b.publish(j,p,self.g)
        self.assertEqual(b.publish(j,p,self.g),first)
        self.assertEqual(api.posts,1)
        self.assertEqual(j.row()[0],'PUBLISHED')

    def test_lost_response_reconciles(self):
        j=self.ready();api=FakeAPI();api.lose=True;p=b.Publisher(api)
        with self.assertRaises(b.Stop): b.publish(j,p,self.g)
        self.assertEqual(j.row()[0],'POSTING')
        self.assertEqual(b.publish(j,p,self.g),101)
        self.assertEqual(api.posts,1)

    def test_no_blind_post_after_refusal(self):
        j=self.ready();api=FakeAPI();api.refuse=True;p=b.Publisher(api)
        with self.assertRaises(b.Stop): b.publish(j,p,self.g)
        with self.assertRaisesRegex(b.Stop,'NO_REPLAY'): b.publish(j,p,self.g)
        self.assertEqual(api.posts,1)

    def test_get_failure_keeps_receipt_ready(self):
        j=self.ready();api=FakeAPI();api.fail_get=True;p=b.Publisher(api)
        with self.assertRaises(b.Stop): b.publish(j,p,self.g)
        self.assertEqual(j.row()[0],'READY')
        self.assertEqual(api.posts,0)
        api.fail_get=False
        self.assertEqual(b.publish(j,p,self.g),101)

    def test_wrong_owner_and_issue(self):
        j=self.ready();api=FakeAPI();api.bad_owner=True;p=b.Publisher(api)
        with self.assertRaises(b.Stop): b.publish(j,p,self.g)
        api.bad_owner=False;api.bad_issue=True
        with self.assertRaises(b.Stop): b.publish(j,p,self.g)
        self.assertEqual(api.posts,0)

    def test_conflicting_existing_marker(self):
        j=self.ready();api=FakeAPI();api.comments=[{'id':1,'body':b.MARK+'\nforeign','user':{'id':b.OWNER_ID}}]
        with self.assertRaises(b.Stop): b.publish(j,b.Publisher(api),self.g)
        self.assertEqual(api.posts,0)

    def test_full_issue_no_post(self):
        j=self.ready();api=FakeAPI();api.comments=[{'body':'unrelated'} for _ in range(100)]
        with self.assertRaisesRegex(b.Stop,'ISSUE_FULL'): b.publish(j,b.Publisher(api),self.g)
        self.assertEqual(api.posts,0)
        self.assertEqual(j.row()[0],'READY')

    def test_candidate_fetch_only_once(self):
        j=self.journal();calls=[]
        def g(*args,check=True):
            calls.append(args)
            if args[0]=='cat-file': return False
            if args[0]=='fetch': raise b.Stop('LOST_FETCH')
            raise AssertionError('unexpected git')
        with self.assertRaises(b.Stop): b.ensure_candidate(g,j)
        with self.assertRaisesRegex(b.Stop,'NO_REPLAY'): b.ensure_candidate(g,j)
        self.assertEqual(sum(x[0]=='fetch' for x in calls),1)

    def test_sync_refuses_unreviewed_code(self):
        def g(*args,check=True):
            if args[0]=='fetch': return b''
            if args[0]=='rev-parse': return b'old' if args[1]=='HEAD' else b'new'
            if args[0]=='merge-base': return True
            if args[0]=='diff': return b'tools/unreviewed.py\0'
            raise AssertionError('unexpected git')
        with patch.object(b,'verify_checkout'):
            with self.assertRaisesRegex(b.Stop,'REVIEWED_PULL_REQUIRED'): b.sync(g)

    def test_sync_refuses_divergence(self):
        def g(*args,check=True):
            if args[0]=='fetch': return b''
            if args[0]=='rev-parse': return b'old' if args[1]=='HEAD' else b'new'
            if args[0]=='merge-base': return False
            raise AssertionError('unexpected git')
        with patch.object(b,'verify_checkout'):
            with self.assertRaisesRegex(b.Stop,'LOCAL_AHEAD_OR_DIVERGED'): b.sync(g)

    def test_sync_document_only(self):
        calls=[]
        def g(*args,check=True):
            calls.append(args)
            if args[0]=='fetch': return b''
            if args[0]=='rev-parse': return b'old' if args[1]=='HEAD' else b'new'
            if args[0]=='merge-base': return True
            if args[0]=='diff': return b'CONTINUATION_STATE.json\0'
            if args[0]=='merge': return b''
            raise AssertionError('unexpected git')
        with patch.object(b,'verify_checkout') as check:
            b.sync(g)
            self.assertEqual(check.call_count,2)
        self.assertIn(('merge','--ff-only','--no-overwrite-ignore','new'),calls)

    def test_existing_admin_and_standard_tokens_reach_same_preflight(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        for elevated, label in ((True, 'Administrator'), (False, 'Standard user')):
            shell = SimpleNamespace(IsUserAnAdmin=Mock(return_value=elevated))
            ctypes = SimpleNamespace(windll=SimpleNamespace(shell32=shell))
            with self.subTest(elevated=elevated), patch.dict(b.sys.modules, {'ctypes':ctypes,'msvcrt':SimpleNamespace()}), patch.object(b.os,'name','nt'), patch.dict(b.os.environ,{},clear=True), patch.object(b.sys,'argv',['bridge']), patch.object(b.shutil,'which',return_value=None), patch('builtins.print') as output:
                with self.assertRaisesRegex(b.Stop,'GIT_AND_AUTHENTICATED_GH_REQUIRED'):
                    b.main()
                output.assert_called_once_with('Bridge privileges:',label,flush=True)
                shell.IsUserAnAdmin.assert_called_once_with()

    def test_secret_environment_removed(self):
        with patch.dict(b.os.environ,{'PILOTODIN_BRIDGE_TOKEN':'secret','GH_TOKEN':'secret','GITHUB_TOKEN':'secret','GIT_CONFIG_COUNT':'1','PYTEST_ADDOPTS':'bad'}):
            e=b.git_env()
            for key in ('PILOTODIN_BRIDGE_TOKEN','GH_TOKEN','GITHUB_TOKEN','GIT_CONFIG_COUNT','PYTEST_ADDOPTS'):
                self.assertNotIn(key,e)


if __name__=='__main__':
    unittest.main()

import unittest
from copy import deepcopy
from rapid_component_inputs import source_identities, blob, STUDIO, CONTROLLER, QA_ONLY


def fixture(corrected=False):
    base = {'commit':'1'*40, 'tree':'2'*40,'complete':True,'files':{STUDIO:'3'*40,'frontend/src/App.tsx':'4'*40}}
    mapping = {'frontend/src/App.tsx':['4'*40,'5'*40]}
    if corrected:
        mapping[STUDIO] = ['3'*40,'6'*40]
    recipe = f"BASELINE = {base['commit']!r}\nPROJECTION = {mapping!r}\nANALYTICS_FRONTEND_PROJECTION = {mapping!r}\n"
    files = {**base['files'], 'frontend/src/App.tsx':'5'*40, CONTROLLER:blob(recipe),'frontend/package-lock.json':'7'*40,'qa/engine.py':'8'*40}
    if corrected:
        files[STUDIO]='6'*40
    files.update({p:'9'*40 for p in QA_ONLY})
    candidate = {'commit':'a'*40,'tree':'b'*40,'complete':True,'files':files}
    request = {'candidate':candidate['commit'],'tree':candidate['tree'],'pins':{p:files[p] for p in [CONTROLLER,'qa/engine.py',*QA_ONLY]},'source_pins':{'frontend/src/App.tsx':'5'*40},'lock_pins':{'frontend/package-lock.json':'7'*40},'journey':'fixture'}
    return dict(request=request, baseline=base,candidate=candidate,controller=recipe)


class FingerprintTests(unittest.TestCase):
    def test_exact_source_plan(self):
        result=source_identities(**fixture())
        self.assertEqual(len(result['sourceFingerprints']),6)
        self.assertFalse(result['componentReuseAdmitted'])
        self.assertFalse(result['runtimeToolchainQualified'])

    def test_qa_only_change(self):
        x=fixture(); old=source_identities(**x)['sourceFingerprints']
        p=sorted(QA_ONLY)[0];x['candidate']['files'][p]='c'*40;x['request']['pins'][p]='c'*40
        x['candidate']['commit']=x['request']['candidate']='d'*40
        x['candidate']['tree']=x['request']['tree']='e'*40
        new=source_identities(**x)['sourceFingerprints']
        self.assertEqual([p for p in old if old[p]!=new[p]],['qa'])

    def test_shared_recipe_change_conservative(self):
        x=fixture();old=source_identities(**x)['sourceFingerprints']
        x['candidate']['files']['qa/engine.py']=x['request']['pins']['qa/engine.py']='c'*40
        new=source_identities(**x)['sourceFingerprints']
        self.assertTrue(all(old[k]!=new[k] for k in old))

    def test_unprojected_studio_refused(self):
        x=fixture();x['candidate']['files'][STUDIO]='6'*40
        with self.assertRaisesRegex(ValueError,'STUDIO_PROJECTION_REQUIRED'):source_identities(**x)

    def test_explicit_studio_projection(self):
        self.assertEqual(source_identities(**fixture(True),require_studio=True)['projectionCounts'],{'PROJECTION':2,'ANALYTICS_FRONTEND_PROJECTION':2})

    def test_projection_before_after_drift(self):
        for which, path in [('baseline',STUDIO),('candidate',STUDIO)]:
            x=fixture(True);x[which]['files'][path]='f'*40
            with self.assertRaisesRegex(ValueError,'PROJECTION_DRIFT'):source_identities(**x)

    def test_incomplete_tree(self):
        x=fixture();x['baseline']['complete']=False
        with self.assertRaisesRegex(ValueError,'TREE_IDENTITY'):source_identities(**x)

    def test_changed_recipe_not_pinned(self):
        x=fixture();x['controller']+='\n# changed\n'
        with self.assertRaisesRegex(ValueError,'CONTROLLER_IDENTITY'):source_identities(**x)

    def test_missing_qa_pin(self):
        x=fixture();del x['request']['pins'][sorted(QA_ONLY)[0]]
        with self.assertRaisesRegex(ValueError,'QA_PIN_SCOPE'):source_identities(**x)

    def test_wrong_lock(self):
        x=fixture();x['request']['lock_pins']['frontend/package-lock.json']='f'*40
        with self.assertRaisesRegex(ValueError,'PIN_DRIFT'):source_identities(**x)

class WarmIdentityTests(unittest.TestCase):
    def setUp(self):
        from rapid_component_inputs import FRONTEND_WARM_CONTROLS, FRONTEND_WARM_CONFIG
        self.source = source_identities(**fixture())
        self.tools = dict.fromkeys(('git','node','python','pwsh','cargo','rustc','linker','cl','rc'), 'a'*64)
        self.host = {'os':'Windows','arch':'X64','image':'20261207.389.1','pythonVersion':'3.11.9'}
        self.recipe = dict.fromkeys(FRONTEND_WARM_CONTROLS, 'b'*64)
        self.frontend = {'curlSha256':'c'*64,'nodeArchiveSha256':'d'*64,'npmVersion':'10.9.9',
                         'buildConfig':FRONTEND_WARM_CONFIG,'environmentOverridesAbsent':True}

    def observed(self, control='e'*64):
        from rapid_component_inputs import bind_observed_inputs
        return bind_observed_inputs(self.source,self.tools,self.host,control)

    def identity(self, control='e'*64):
        from rapid_component_inputs import frontend_warm_identity
        return frontend_warm_identity(self.source,self.observed(control),self.recipe,self.frontend)

    def test_distinct_activation_same_inputs(self):
        self.assertNotEqual(self.observed()['componentFingerprints']['frontend'],
                            self.observed('f'*64)['componentFingerprints']['frontend'])
        self.assertEqual(self.identity(),self.identity('f'*64))
        self.assertFalse(self.identity()['componentReuseAdmitted'])
        self.assertEqual(self.identity()['formalCredit'],0)

    def test_qa_only_change_keeps_frontend_identity(self):
        first=self.identity()['key'];x=fixture();path=sorted(QA_ONLY)[0]
        x['candidate']['files'][path]=x['request']['pins'][path]='c'*40
        self.source=source_identities(**x)
        self.assertEqual(first,self.identity()['key'])

    def test_changed_source_invalidates(self):
        first=self.identity()['key'];x=fixture()
        x['candidate']['files']['qa/engine.py']=x['request']['pins']['qa/engine.py']='c'*40
        self.source=source_identities(**x)
        self.assertNotEqual(first,self.identity()['key'])

    def test_tool_host_recipe_and_lock_changes_invalidate(self):
        first=self.identity()['key']
        for mapping,key,value in ((self.tools,'python','f'*64),(self.host,'image','20261214.1'),
                                  (self.recipe,sorted(self.recipe)[0],'f'*64),
                                  (self.frontend,'nodeArchiveSha256','f'*64),
                                  (self.frontend,'curlSha256','f'*64),
                                  (self.frontend,'npmVersion','10.9.10')):
            with self.subTest(key=key):
                old=mapping[key];mapping[key]=value
                self.assertNotEqual(first,self.identity()['key'])
                mapping[key]=old

    def test_missing_or_extra_recipe_refused(self):
        path=sorted(self.recipe)[0];digest=self.recipe.pop(path)
        with self.assertRaisesRegex(ValueError,'WARM_RECIPE_SCOPE'):self.identity()
        self.recipe[path]=digest;self.recipe['unexpected.py']='b'*64
        with self.assertRaisesRegex(ValueError,'WARM_RECIPE_SCOPE'):self.identity()

    def test_env_override_and_missing_input_refused(self):
        self.frontend['environmentOverridesAbsent']=False
        with self.assertRaisesRegex(ValueError,'WARM_FRONTEND_INPUT_SCOPE'):self.identity()
        self.frontend['environmentOverridesAbsent']=True;del self.frontend['curlSha256']
        with self.assertRaisesRegex(ValueError,'WARM_FRONTEND_INPUT_SCOPE'):self.identity()

    def test_observation_drift_and_claimed_admission_refused(self):
        from rapid_component_inputs import frontend_warm_identity
        for field in ('componentReuseAdmitted','runtimeToolchainQualified'):
            seen=deepcopy(self.observed());seen[field]=True
            with self.assertRaisesRegex(ValueError,'WARM_OBSERVED_DRIFT'):
                frontend_warm_identity(self.source,seen,self.recipe,self.frontend)
        seen=deepcopy(self.observed());seen['componentFingerprints']['frontend']='f'*64
        with self.assertRaisesRegex(ValueError,'WARM_OBSERVED_DRIFT'):
            frontend_warm_identity(self.source,seen,self.recipe,self.frontend)


if __name__=='__main__':unittest.main(verbosity=2)

"""Offline tests including a real APT simulation in isolated fixture state."""
import pathlib
import subprocess
import tempfile
import unittest
from wsl_apt_guard import check_simulation, inventory, expected_after, check_delta, GateError

ROWS = [dict(package='pilotodin-fixture-a', architecture='amd64', version='2', previous='1'),
        dict(package='pilotodin-fixture-b', architecture='all', version='1', previous=None)]
SIM = ('Inst pilotodin-fixture-b (1 local-deb [all])\n'
       'Inst pilotodin-fixture-a [1] (2 local-deb [amd64])\n'
       'Conf pilotodin-fixture-b (1 local-deb [all])\n'
       'Conf pilotodin-fixture-a (2 local-deb [amd64])\n')
BASE = 'pilotodin-fixture-a\tinstalled\t1\tamd64\nunchanged:amd64\tinstalled\t9\tamd64\n'


class Guard(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(check_simulation(SIM, ROWS), {'packages':2,'upgrades':1,'removals':0})

    def test_removal(self):
        with self.assertRaisesRegex(GateError,'REMOVAL_REFUSED'): check_simulation(SIM+'Remv other [1]\n',ROWS)

    def test_unexpected(self):
        with self.assertRaisesRegex(GateError,'UNEXPECTED_OR_DUPLICATE_EVENT'): check_simulation(SIM+'Inst other (1 local-deb [amd64])\n',ROWS)

    def test_version(self):
        with self.assertRaisesRegex(GateError,'SOLVER_IDENTITY_DRIFT'): check_simulation(SIM.replace('(2 ', '(3 '),ROWS)

    def test_prior(self):
        with self.assertRaisesRegex(GateError,'SOLVER_BASELINE_DRIFT'): check_simulation(SIM.replace('[1]', '[3]'),ROWS)

    def test_missing(self):
        with self.assertRaisesRegex(GateError,'INCOMPLETE_TRANSACTION'): check_simulation(SIM.split('Conf')[0],ROWS)

    def test_duplicate(self):
        with self.assertRaisesRegex(GateError,'UNEXPECTED_OR_DUPLICATE_EVENT'): check_simulation(SIM+SIM,ROWS)

    def test_delta(self):
        before=inventory(BASE)
        after=expected_after(before, ROWS)
        self.assertEqual(check_delta(before,after,ROWS)['other_installed_package_changes'],0)
        after['unchanged','amd64']='10'
        with self.assertRaisesRegex(GateError,'UNEXPECTED_INSTALLED_PACKAGE_DELTA'): check_delta(before,after,ROWS)

    def test_dirty_state(self):
        with self.assertRaisesRegex(GateError,'DIRTY_DPKG_STATE'): inventory(BASE.replace('installed','unpacked'))

    def test_alternate_arch(self):
        before=inventory(BASE+'pilotodin-fixture-a:i386\tinstalled\t1\ti386\n')
        with self.assertRaisesRegex(GateError,'UNEXPECTED_PACKAGE_ARCHITECTURE'): expected_after(before,ROWS)

    def test_real_offline_simulation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            status=root/'status'
            status.write_text('Package: pilotodin-fixture-a\nStatus: install ok installed\nPriority: optional\nSection: misc\nInstalled-Size: 1\nMaintainer: Fixture <fixture@example.invalid>\nArchitecture: amd64\nVersion: 1\nDescription: Synthetic test only\n\n')
            paths=[]
            for r in ROWS:
                build=root/r['package']; (build/'DEBIAN').mkdir(parents=True)
                dep='Depends: pilotodin-fixture-b (= 1)\n' if r['package'].endswith('-a') else ''
                (build/'DEBIAN/control').write_text(f'Package: {r["package"]}\nVersion: {r["version"]}\nArchitecture: {r["architecture"]}\nMaintainer: Fixture <fixture@example.invalid>\n{dep}Description: Synthetic test only\n')
                deb=root/(r['package']+'.deb'); paths.append(str(deb))
                subprocess.run(['/usr/bin/dpkg-deb','--build','--root-owner-group',str(build),str(deb)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            for p in ('lists/partial','cache/archives/partial','log'): (root/p).mkdir(parents=True)
            conf=root/'apt.conf'
            conf.write_text('\n'.join(f'{k} "{v}";' for k,v in {'Dir::Etc::parts':'-','Dir::Etc::main':'/dev/null','Dir::Etc::sourcelist':'/dev/null','Dir::Etc::sourceparts':'-','Dir::State::status':str(status),'Dir::State::lists':str(root/'lists'),'Dir::State::extended_states':str(root/'extended_states'),'Dir::Cache':str(root/'cache'),'Dir::Cache::archives':str(root/'cache/archives'),'Dir::Cache::pkgcache':'','Dir::Cache::srcpkgcache':'','Dir::Log':str(root/'log'),'APT::Architecture':'amd64','APT::Install-Recommends':'false'}.items()))
            p=subprocess.run(['/usr/bin/apt-get','-s','--no-download','--no-remove','--no-install-recommends','install',*paths],env={'PATH':'/usr/bin:/bin','LC_ALL':'C','APT_CONFIG':str(conf)},check=True,capture_output=True,text=True)
            self.assertEqual(check_simulation(p.stdout,ROWS)['packages'],2,p.stdout)
            self.assertEqual(list((root/'cache/archives').glob('*.deb')),[])


if __name__=='__main__': unittest.main(verbosity=2)

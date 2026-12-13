"""Opt-in adapter for existing uninstrumented private assembly and native QA.
No dispatch, permission grant, correction transport or deletion. Binding owns guards.
"""
import json
from pathlib import Path


class AssemblyCheckpoint:
    def __init__(self, binding, node, bridge, config):
        if binding.uninstrumented_kit is not True or config.get('syntheticCorrection') is not False:
            raise ValueError('PRIVATE_ASSEMBLY_SCOPE')
        self.binding = binding
        self.node = Path(node)
        self.bridge = Path(bridge)
        self.config = dict(config)
        self.work = Path(binding.work)
        if not self.node.is_absolute() or not self.bridge.is_absolute():
            raise ValueError('EXACT_TOOL_PATHS')

    def command(self, verb):
        # Reuse existing bounded runner, exact pre-admitted Node and bridge.
        return self.binding.run([self.node, self.bridge, self.work, verb],
                                cwd=self.work, seconds=120)

    def preflight(self, candidate, roots):
        self.binding.preflight(candidate, roots)
        with (self.work / 'assembly-recovery-config.json').open('x', encoding='utf-8') as f:
            json.dump(self.config, f, sort_keys=True)
        self.command('begin-kit')

    def __getattr__(self, name):
        return getattr(self.binding, name)

    def assemble(self, assemble, runner, candidate):
        # Existing assemble calls preflight and all existing guard/build/settle methods.
        try:
            result = assemble(runner, candidate, self)
            if (result.get('scope') != 'UNINSTRUMENTED_PRIVATE_KIT_BUILD_ONLY'
                    or result.get('desktop_launched') is not False
                    or result.get('redistribution') is not False):
                raise RuntimeError('PRIVATE_KIT_SCOPE')
            self.command('complete-kit')
            return result
        except Exception:
            # Do not infer settlement or allow native recovery from an unknown failure.
            if (self.work / 'assembly-recovery.json').is_file():
                try:
                    self.command('fail-kit')
                except Exception:
                    pass  # Preserve first failure; interrupted journal stops reuse.
            raise

    def verify(self, native_verification):
        # Callback must include all existing at-use host/rights/resource checks,
        # actual graphical journey, independent endpoints and lifecycle checks.
        self.command('begin-qa')
        try:
            result = native_verification()
            if result is not True:
                raise RuntimeError('NATIVE_VERIFICATION_NOT_PASSED')
            with (self.work / 'qa-receipt.json').open('x', encoding='utf-8') as f:
                json.dump({'scope': 'CALLER_VERIFIED_NATIVE_QA', 'passed': True}, f)
            self.command('complete-qa')
            return result
        except Exception:
            try:
                self.command('fail-qa')
            except Exception:
                pass  # Preserve first failure; never replay on unknown settlement.
            raise

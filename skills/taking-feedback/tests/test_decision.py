"""Decision records tested against disposable repositories, not application code."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import decision


def example_plan(requirements, evidence):
    return {'version': 1, 'status': 'ready', 'requirements': decision.artifact(requirements),
            'goal': 'Return the requested value without changing the neighboring value.',
            'leave_alone': ['Neighboring values keep their existing meaning.'],
            'problem': {'user_action': 'Read the value through the supported operation.',
                        'expected': 'The requested value is returned.', 'observed': 'The old value is returned.',
                        'requirement': requirements.read_text().splitlines()[0], 'cause': 'feature-regression',
                        'evidence': [decision.artifact(evidence)]},
            'choice': 'local-change', 'simpler_option': 'Keep the existing operation and remove extra policy.',
            'reason': 'Correct its existing value without adding state.',
            'why_simpler_is_insufficient': 'The requested value is still wrong without this local correction.',
            'owner': 'The value-producing operation.', 'trigger': 'The existing read request.',
            'allowed_paths': ['state.py'], 'preserve': ['The neighboring value stays unchanged.'],
            'complexity': {'added': [], 'removed': []},
            'tests': {'reuse': ['Named value and neighboring-value checks.'], 'add': [], 'remove': []},
            'validation': 'Run both named checks against the original and corrected operation.'}


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.root = self.directory / 'repo'
        self.root.mkdir()
        for args in (('init', '-q'), ('config', 'user.email', 'fixture@example.invalid'),
                     ('config', 'user.name', 'Fixture')):
            subprocess.run(['git', *args], cwd=self.root, check=True)
        (self.root / 'state.py').write_text('VALUE = 0\n')
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)
        subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'commit', '-qm', 'Fixture'],
                       cwd=self.root, check=True, env={**__import__('os').environ, 'GIT_EDITOR': 'true'})
        self.brief = self.directory / 'brief.md'
        self.brief.write_text('Return the requested value; preserve neighboring values.\n')
        self.notes = self.directory / 'trace.md'
        self.notes.write_text('SYNTHETIC source trace of the supported fixture operation.\n')
        self.plan = example_plan(self.brief, self.notes)
        self.receipt = {'version': 1, 'decision': self.plan, 'before': decision.source(self.root)}

    def test_receipts_predating_comparisons_still_verify(self):
        self.plan['problem']['cause'] = 'user-request'
        self.assertEqual(decision.check(self.receipt, self.root), [])
        with self.assertRaisesRegex(ValueError, 'comparison'):
            decision.check(dict(self.receipt, version=2), self.root)
        self.notes.write_text('Changed source evidence.')
        with self.assertRaisesRegex(ValueError, 'input changed'):
            decision.check(self.receipt, self.root)

    def comparison(self):
        option = dict(design='Adjust the existing read.', benefit='Uses existing state.',
                      cost='Changes all readers.', coverage={'read':'Use the corrected lookup.',
                      'preserve':'Retain the independent neighboring key.'})
        return dict(project_search='Read the public lookup contract.',
            constraints=[dict(kind='required', source=str(self.notes), quote='supported fixture operation',
                              effect='The operation must remain callable.')],
            outcomes=dict(read='Return the requested value', preserve='preserve neighboring values'),
            narrower=option, alternative=dict(option, design='Replace the store.'),
            chosen='narrower', reason='Reuse the existing lookup while keys remain independent.')

    def test_comparison_covers_both_outcomes_and_binds_sources(self):
        comparison = self.comparison()
        self.plan['problem']['cause'] = 'user-request'
        with self.assertRaisesRegex(ValueError, 'comparison'):
            decision.validate(self.plan)
        self.plan['mechanical'] = 'Only correct a spelling error.'
        decision.validate(self.plan)
        path = self.directory/'comparison.json'
        path.write_text(json.dumps(comparison))
        self.plan['comparison'] = decision.artifact(path)
        decision.validate(self.plan)
        path.write_text('{}')
        with self.assertRaisesRegex(ValueError, 'input changed'):
            decision.validate(self.plan)
        def validate():
            decision.check_comparison(comparison, self.brief.read_text(), {str(self.notes)})
        comparison['constraints'][0]['quote'] = 'fabricated policy'
        with self.assertRaisesRegex(ValueError, 'must quote'):
            validate()
        comparison['constraints'] = []
        validate()
        comparison['narrower']['coverage'] = {'read':'Read the right value.'}
        with self.assertRaisesRegex(ValueError, 'same outcomes'):
            validate()

    def test_planned_edit_passes_but_neighboring_edit_does_not(self):
        (self.root / 'state.py').write_text('VALUE = 1\n')
        self.assertEqual(decision.check(self.receipt, self.root), ['state.py'])
        (self.root / 'other.py').write_text('KEEP = 2\n')
        with self.assertRaisesRegex(ValueError, 'unplanned source changes: other.py'):
            decision.check(self.receipt, self.root)

    def test_changed_inputs_invalidate_decision(self):
        for path in (self.brief, self.notes):
            original = path.read_bytes()
            path.write_text('Changed authoritative input.\n')
            with self.assertRaisesRegex(ValueError, 'input changed'):
                decision.check(self.receipt, self.root)
            path.write_bytes(original)

    def test_unverified_or_unrelated_cannot_authorize_repair(self):
        for cause in ('unverified', 'unrelated'):
            self.plan['problem']['cause'] = cause
            with self.assertRaisesRegex(ValueError, 'do not repair'):
                decision.validate(self.plan)
            self.plan['choice'] = 'defer'
            self.plan['allowed_paths'] = []
            decision.validate(self.plan)
            self.assertEqual(decision.check(self.receipt, self.root), [])
            with self.assertRaisesRegex(ValueError, 'deferred decision'):
                decision.check(self.receipt, self.root, delivery=True)
            self.plan['choice'] = 'local-change'
            self.plan['allowed_paths'] = ['state.py']

    def test_missing_simpler_option_and_added_cost_reason_block(self):
        for name in ('simpler_option', 'why_simpler_is_insufficient', 'owner', 'trigger'):
            plan = copy.deepcopy(self.plan)
            plan[name] = 'TODO'
            with self.assertRaisesRegex(ValueError, 'answer'):
                decision.validate(plan)
        self.plan['complexity']['added'] = ['A new synchronization callback.']
        with self.assertRaisesRegex(ValueError, 'supported scenario'):
            decision.validate(self.plan)

    def test_invented_requirement_cannot_authorize_an_edit(self):
        self.plan['problem']['requirement'] = 'Support multiple simultaneous readers.'
        with self.assertRaisesRegex(ValueError, 'requirement must quote'):
            decision.validate(self.plan)

    def test_new_responsibilities_require_comparison_even_for_repairs(self):
        case = dict(scenario='Return the requested value', reason='Avoid changing adjacent keys.',
                    requirement='preserve neighboring values', basis='brief')
        self.plan['complexity']['added'] = [case]
        self.plan['mechanical'] = 'Only reuse the existing lookup.'
        for cause in ('feature-regression', 'required-prerequisite', 'user-request'):
            for choice in ('local-change', 'rewrite', 'reuse', 'remove'):
                with self.subTest(cause=cause, choice=choice):
                    self.plan['problem']['cause'] = cause
                    self.plan['choice'] = choice
                    with self.assertRaisesRegex(ValueError, 'comparison'):
                        decision.validate(self.plan)
        self.plan['problem']['cause'] = 'feature-regression'
        self.plan['choice'] = 'local-change'
        self.plan['complexity']['added'].append(dict(case, requirement='Return'))
        self.assertEqual(decision.check(dict(self.receipt, version=2), self.root), [])
        path = self.directory / 'options.json'
        path.write_text(json.dumps(self.comparison()))
        self.plan['comparison'] = decision.artifact(path)
        with self.assertRaisesRegex(ValueError, 'full comparison outcome'):
            decision.check(dict(self.receipt, version=3), self.root)
        self.plan['complexity']['added'][1]['requirement'] = 'Return the\nrequested value'
        self.assertEqual(decision.check(dict(self.receipt, version=3), self.root), [])

    def test_additions_need_support_beyond_a_test_setup(self):
        for group, field in [('tests', 'add'), ('complexity', 'added')]:
            with self.subTest(group=group):
                plan = copy.deepcopy(self.plan)
                case = dict(scenario='Read the value twice.', reason='The second read would change its neighbor.',
                            requirement='preserve neighboring values', basis='test')
                plan[group][field] = [case]
                with self.assertRaisesRegex(ValueError, 'test or hypothesis'):
                    decision.validate(plan)
                case.update(basis='production', source=str(self.notes), support='An invented caller')
                with self.assertRaisesRegex(ValueError, 'support must quote'):
                    decision.validate(plan)
                case['support'] = 'supported fixture operation'
                if group == 'complexity':
                    path = self.directory / 'options.json'
                    path.write_text(json.dumps(self.comparison()))
                    plan['comparison'] = decision.artifact(path)
                decision.validate(plan)
                case['source'] = str(self.brief)
                with self.assertRaisesRegex(ValueError, 'retained evidence'):
                    decision.validate(plan)

    def test_scope_command_checks_the_proposed_case_before_edits(self):
        cases = self.directory / 'cases.json'
        case = dict(scenario='Return the requested value', reason='Other values must not change.',
                    requirement='preserve neighboring values', basis='brief')
        command = [sys.executable, '-B', decision.__file__, 'scope', '--requirements', str(self.brief),
                   '--cases', str(cases)]
        cases.write_text(json.dumps([case]))
        subprocess.run(command, check=True, capture_output=True)
        case['scenario'] = 'Two simultaneous clients read the value.'
        cases.write_text(json.dumps([case]))
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('scenario must quote', result.stderr)
        case.update(basis='contract', source=str(self.notes), support='supported fixture operation')
        cases.write_text(json.dumps([case]))
        self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
        subprocess.run(command + ['--evidence', str(self.notes)], check=True, capture_output=True)

    def test_product_language_and_no_edit_reuse_are_valid(self):
        self.plan.update(owner='Entity<Workspace>', reason='Guard when count < 1 and max > 0',
                         goal='Fix empty input placeholder text rendering.', choice='reuse', allowed_paths=[])
        self.assertEqual(decision.check(self.receipt, self.root, delivery=True), [])
        for marker in ('TODO', 'TBD', '<fill me>'):
            self.plan['goal'] = marker
            with self.assertRaisesRegex(ValueError, 'answer the user outcome'):
                decision.validate(self.plan)

    def test_test_additions_and_removals_need_scenarios_and_reasons(self):
        for name in ('add', 'remove'):
            plan = copy.deepcopy(self.plan)
            plan['tests'][name] = [{'scenario': 'A distinct supported transition.', 'reason': ''}]
            with self.assertRaisesRegex(ValueError, 'answer'):
                decision.validate(plan)

    def test_file_scope_does_not_accept_patterns_or_parent_paths(self):
        for path in ('../other.py', '/tmp/other.py', '*.py', '.', 'a/../state.py', './state.py'):
            self.plan['allowed_paths'] = [path]
            with self.assertRaisesRegex(ValueError, 'exact repository-relative'):
                decision.validate(self.plan)

    def test_dirty_baseline_is_preserved_not_absorbed(self):
        (self.root / 'other.py').write_text('EXISTING_WIP = 1\n')
        self.receipt['before'] = decision.source(self.root)
        (self.root / 'state.py').write_text('VALUE = 1\n')
        self.assertEqual(decision.check(self.receipt, self.root), ['state.py'])
        (self.root / 'other.py').write_text('EXISTING_WIP = 2\n')
        with self.assertRaisesRegex(ValueError, 'other.py'):
            decision.check(self.receipt, self.root)

    def test_deletion_modes_and_symlinks_are_changes(self):
        path = self.root / 'state.py'
        path.chmod(0o755)
        self.assertEqual(decision.check(self.receipt, self.root), ['state.py'])
        path.unlink()
        self.assertEqual(decision.check(self.receipt, self.root), ['state.py'])
        path.symlink_to('missing-target')
        self.assertEqual(decision.check(self.receipt, self.root), ['state.py'])

    def test_root_and_draft_are_rejected(self):
        self.receipt['before']['root'] = '/another/repository'
        with self.assertRaisesRegex(ValueError, 'another source root'):
            decision.check(self.receipt, self.root)
        self.plan['status'] = 'draft'
        with self.assertRaisesRegex(ValueError, 'still draft'):
            decision.validate(self.plan)

    def test_cli_records_once_and_checks_actual_source(self):
        script = str(Path(decision.__file__))
        subdirectory = self.root / 'subdirectory'
        subdirectory.mkdir()
        leaked = self.root / 'leaked.json'
        invalid = subprocess.run([sys.executable, '-B', script, 'init', '--requirements', str(self.brief),
                                  '--out', str(leaked)], cwd=subdirectory, capture_output=True, text=True)
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn('repository root', invalid.stderr)
        self.assertFalse(leaked.exists())
        draft = self.directory / 'choice.json'
        subprocess.run([sys.executable, '-B', script, 'init', '--root', str(self.root),
                        '--requirements', str(self.brief), '--out', str(draft)], check=True)
        draft.write_text(json.dumps(self.plan))
        receipt = self.directory / 'before.json'
        command = [sys.executable, '-B', script, 'record', str(draft), '--root', str(self.root), '--out', str(receipt)]
        subprocess.run(command, check=True)
        original = receipt.read_bytes()
        self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
        self.assertEqual(receipt.read_bytes(), original)
        (self.root / 'state.py').write_text('VALUE = 1\n')
        result = subprocess.run([sys.executable, '-B', script, 'check', str(receipt), '--root', str(self.root)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('SCOPE CHECKED: state.py', result.stdout)
        with self.assertRaisesRegex(ValueError, 'keep decision records'):
            decision.outside_source(self.root / 'receipt.json', self.root)


if __name__ == '__main__':
    unittest.main()

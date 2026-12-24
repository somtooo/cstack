import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SKILL = Path(__file__).parent
checker = runpy.run_path(str(SKILL / 'check-design-review.py'))
check = checker['check']


class InventoryTests(unittest.TestCase):
    def test_real_git_comparison(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            def git(*args):
                subprocess.run(['git', '--no-pager', *args], cwd=root, check=True)
            git('init', '-q')
            (root/'a.rs').write_text('fn unchanged() {} fn old() {} fn changed() {} struct A(i32);')
            (root/'a.py').write_text('def same(): pass\n')
            git('add', '.')
            import os
            def commit():
                subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                                '-c','core.hooksPath=/dev/null','commit','-qm','fixture'], cwd=root, check=True,
                               env={**os.environ, 'GIT_EDITOR':'true'})
            commit()
            (root/'a.rs').write_text('''fn unchanged() { foo(); } fn renamed() {} fn changed(x: i32) {}
struct A; enum B {} trait T { type Item; fn same(); } union U { x: i32 } type Alias = A;
impl A { pub async fn same(\n &self) {} } impl B { fn same() {} }
#[test] fn case() { struct Nested; let local = 0; }''')
            (root/'a.py').write_text('def same(): return 1\nclass C:\n async def go(self): pass\ntype Alias = C\nOther: TypeAlias = C\n')
            (root/'extra.js').write_text('function extra() {}')
            git('add', '.')
            commit()
            command = ['uv','run','--script',str(SKILL/'inventory.py'),str(root),'HEAD^','HEAD']
            data = json.loads(subprocess.check_output(command))
            self.assertEqual([row['symbol'] for row in data['symbols']], ['C','C::go','Alias','Other','renamed','changed','A','B','T','T::Item','T::same','U','Alias','impl A::same','impl B::same','case','case::Nested'])
            self.assertEqual(data['unparsed'], ['extra.js'])
            git('config', 'color.diff', 'always')
            self.assertEqual(json.loads(subprocess.check_output(command)), data)
            units = {unit['operation']:unit for unit in data['coverage']}
            self.assertEqual(units['unchanged']['kind'], 'function_item')
            self.assertEqual(units['old']['kind'], 'function_item')
            self.assertEqual(units['same']['kind'], 'function_definition')
            self.assertEqual(units['T::same']['kind'], 'function_signature_item')
            self.assertNotIn('after', units['old'])
            self.assertIn('file scope', units)
            self.assertIn('same', units)
            (root/'a.py').rename(root/'other.py')
            (root/'link.rs').symlink_to('a.rs')
            git('add','-A')
            commit()
            moved = json.loads(subprocess.check_output(command))
            self.assertEqual(moved['symbols'], [])
            self.assertEqual(moved['unparsed'], ['link.rs'])
            (root/'a.rs').write_text('fn invalid(')
            git('add','.')
            commit()
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.request = dict(base='old', head='new', prior={}, inventory={'symbols':[{'id':1,'anchor':'a#L1','symbol':'save','kind':'function_item'}]})
        self.report = dict(role='naming', base='old', head='new', before='a#L1', after='a#L1',
                           path='An existing caller now saves.', findings=[], audit=[dict(id=1, anchor='a#L1',
                           assessment='The call saves exactly one row.', verdict='clear')])
        mock = patch('subprocess.check_output', return_value=b'fn save() {}')
        mock.start()
        self.addCleanup(mock.stop)

    def validate(self):
        return check(self.report, self.request, 'naming', '.')

    def test_missing_duplicate_anchor_and_verdict(self):
        self.assertEqual(self.validate(), [])
        row = self.report['audit'][0]
        for audit in ([], [row,row], [dict(row, anchor='a#L2')], [dict(row, verdict='ambiguity', finding='N1')], [dict(row, assessment='TODO')]):
            self.report['audit'] = audit
            with self.assertRaises(ValueError):
                self.validate()

    def test_disputed_and_previous_ids(self):
        self.report['audit'][0].update(verdict='ambiguity', finding='N1')
        self.report['findings'] = [dict(id='N1',status='ambiguity',sources=['a#L1'],evidence='The two names do not distinguish ownership.')]
        self.assertEqual(self.validate(), ['N1'])
        self.request['prior'] = {'naming':['N2']}
        with self.assertRaisesRegex(ValueError, 'earlier IDs'):
            self.validate()

    def test_repeated_answers_and_technical_prose(self):
        self.report['audit'][0]['assessment'] = '<Workspace as Save>::flush changes the file.'
        self.validate()
        self.request['inventory']['symbols'].append(dict(id=2, anchor='a#L1', symbol='load', kind='function_item'))
        self.report['audit'].append(dict(self.report['audit'][0], id=2))
        with self.assertRaisesRegex(ValueError, 'repeated'):
            self.validate()
        self.request['inventory']['symbols'][1]['symbol'] = 'Other::save'
        self.validate()
        self.request['inventory']['symbols'][1]['symbol'] = 'store'
        for row in self.report['audit']:
            row.update(verdict='ambiguity', finding='N1')
        self.report['findings'] = [dict(id='N1', status='ambiguity', sources=['a#L1'],
                                        evidence='The two verbs give no distinction between operations.')]
        self.validate()

    def design(self):
        self.report.pop('audit')
        self.request['inventory']['coverage'] = [dict(id=1, operation='save', kind='function_item', after='a#L1')]
        self.report.update(role='design', coverage=self.request['inventory']['coverage'], principles={k: [] for k in checker['PRINCIPLES']}, investigations={}, concepts=[dict(
            responsibility='The caller saves the file.', obligations='One caller chooses the path.',
            maintenance=[], check='Other writers use the same path.', sources=['a#L1'], caller='b#L1', units=[1],
                        precedent='The base has no writer.', guards=[], concerns=[])])

    def test_project_context_needs_a_source_or_a_search(self):
        self.design()
        self.request['format'] = 'constraints'
        def validate():
            check(self.report, self.request, 'design', '.')
        with self.assertRaisesRegex(ValueError, 'trade-off'):
            validate()
        self.report['context'] = dict(brief='Preserve the public contract.', sources=[],
                                      tradeoff='No extra work for callers.')
        with self.assertRaisesRegex(ValueError, 'project constraints'):
            validate()
        self.report['context']['search'] = 'No other guidance at the base.'
        validate()
        self.report['context']['sources'] = ['base:a#L99']
        with self.assertRaisesRegex(ValueError, 'invalid source'):
            validate()

    def test_grouped_coverage_includes_tests_and_manual_files(self):
        self.design()
        self.report['coverage'].append(dict(id=2, operation='file scope', after='other.ts#L1'))
        with self.assertRaisesRegex(ValueError, 'coverage mismatch'):
            check(self.report, self.request, 'design', '.')
        self.report['concepts'][0]['units'].append(2)
        check(self.report, self.request, 'design', '.')

    def concern(self):
        self.design()
        self.report['concepts'][0]['concerns'] = ['D1']
        self.report['principles']['amplification'] = ['D1']
        self.report['concepts'][0]['maintenance'] = [dict(decision='Who grants permission.', sites=['a#L1','b#L1'], finding='D1')]
        self.report['findings'] = [dict(id='D1', status='problem', sources=['a#L1','b#L1'],
                                        evidence='Both callers independently check the same permission.')]

    def test_path_prefix_is_not_a_question(self):
        checker['observation'](r'The caller strips the \\?\ prefix.')
        with self.assertRaisesRegex(ValueError, 'questions'):
            checker['observation'](r'Why strip the \\?\ prefix?')

    def test_whole_design_assessment(self):
        self.concern()
        self.request['format'] = 'architecture'
        self.report['context'] = dict(brief='Preserve the public contract.', sources=['a#L1'],
                                      tradeoff='Callers must agree on the permission.')
        def validate():
            checker['check_survey'](self.report, self.request, '.')
        with self.assertRaisesRegex(ValueError, 'base lacked'):
            validate()
        self.report['context']['gap'] = 'No permission checks existed.'
        for field in ('loss', 'overhead'):
            with self.assertRaisesRegex(ValueError, field):
                validate()
            self.report['concepts'][0][field] = 'A caller must check permission.'
        self.report['principles']['architecture'] = ['D1']
        validate()
        self.assertIn('Architecture:', checker['render_findings'](self.report, Path('.')))

        self.report['principles']['architecture'] = ['D2']
        with self.assertRaisesRegex(ValueError, 'principle'):
            validate()

    def test_every_completed_design_assesses_this_revision_even_without_findings(self):
        self.design()
        self.request.update(format='paired', prior={'design': []}, prior_architecture=[])
        self.report['context'] = dict(brief='Save the file.', gap='No writer exists.', sources=['a#L1'],
                                      tradeoff='The caller supplies a path.')
        self.report['concepts'][0].update(loss='No file is saved.', overhead='One path argument.')
        checker['check_survey'](self.report, self.request, '.')
        def validate():
            check(self.report, self.request, 'design', '.')
        with self.assertRaisesRegex(ValueError, 'necessity'):
            validate()
        assessment = dict(introduced='Caller chooses a path.', justification='The destination varies.',
                          sources=['a#L1'])
        self.report['necessity'] = assessment
        with self.assertRaisesRegex(ValueError, 'necessity.interface'):
            validate()
        assessment.update(interface='The caller passes the selected path directly to the writer.',
                          sources=['a#L1', 'b#L1'])
        with self.assertRaisesRegex(ValueError, 'necessity.counterargument'):
            validate()
        assessment['counterargument'] = 'The caller might already know the storage location.'
        for change in [dict(introduced=''), dict(justification='TODO'), dict(sources=[]), dict(sources=['a#L99'])]:
            with patch.dict(assessment, change), self.assertRaises(ValueError):
                validate()
        validate()
        self.assertEqual(checker['render_findings'](self.report, Path('.')), 'No open concerns.\n')

    def test_challenge_only_for_published_architecture_objections(self):
        self.concern()
        def render():
            return checker['render_findings'](self.report, Path('.'))
        self.assertNotIn('Architecture challenge', render())
        self.report['principles']['architecture'] = ['D1', 'D2']
        self.report['findings'].append(dict(self.report['findings'][0], id='D2'))
        self.assertEqual(render().count('Architecture challenge'), 1)
        self.assertIn('Architecture challenge (D1, D2)', render())
        self.report['investigations']['D1'] = dict(mistake=dict(contradiction='Only one caller.'))
        self.report['findings'][1]['status'] = 'resolved'
        self.assertNotIn('Architecture challenge', render())

    def test_freeze_concerns_and_links(self):
        self.concern()
        self.report['path'] = 'Move flow: reader to writer.'
        checker['check_survey'](self.report, self.request, '.')
        checker['check_continuity'](self.report, self.report)
        for change in [dict(findings=[]), dict(concepts=[dict(self.report['concepts'][0], maintenance=[])]), dict(concepts=[dict(self.report['concepts'][0], sources=['c#L1'])]), dict(findings=[dict(self.report['findings'][0], evidence='No issue here.')]),
                       dict(principles=dict(self.report['principles'], amplification=[])),
                       dict(concepts=[dict(self.report['concepts'][0], concerns=[])])]:
            with self.assertRaises(ValueError):
                checker['check_continuity'](self.report, dict(self.report, **change))
        concept = self.report['concepts'][0]
        with patch.dict(concept, maintenance=concept['maintenance']*2), self.assertRaisesRegex(ValueError, 'separate observations'):
            checker['check_survey'](self.report, self.request, '.')
        with patch.dict(concept, maintenance=[]), self.assertRaisesRegex(ValueError, 'every repeated decision'):
            checker['check_survey'](self.report, self.request, '.')
        for value in [None, [], ['D2']]:
            with patch.dict(self.report['principles'], amplification=value), self.assertRaises(ValueError):
                checker['check_survey'](self.report, self.request, '.')
        decision = concept['maintenance'][0]
        for sites in [['a#L1'] * 2, ['a#L1', 'b#L2']]:
            with patch.dict(decision, sites=sites), self.assertRaises(ValueError):
                checker['check_survey'](self.report, self.request, '.')

    def test_architecture_closure_needs_current_evidence_even_with_an_older_draft(self):
        self.concern()
        self.request['prior_architecture'] = ['D1']
        checker['check_survey'](self.report, self.request, '.')
        self.report['findings'][0]['status'] = 'resolved'
        row = dict(sources=['base:b#L1'], evidence='The caller no longer checks eligibility.')
        self.report['investigations']['D1'] = row
        validate = checker['check_investigations']
        with self.assertRaisesRegex(ValueError, 'still carry'):
            validate(self.report, self.request, '.')
        row.update(removed='The second check is gone.', remaining='Only the store decides eligibility.')
        with self.assertRaisesRegex(ValueError, 'cite the current'):
            validate(self.report, self.request, '.')
        row['sources'].append('a#L1')
        validate(self.report, self.request, '.')

    def test_local_detail_stays_private_but_cannot_erase_a_prior_finding(self):
        self.concern()
        self.request.update(format='paired', prior={'design': []})
        row = dict(sources=['a#L1'], evidence='Both paths ask the same policy owner.',
                   local_detail='Only the formatting of the returned label is repeated.')
        self.report['investigations']['D1'] = row
        validate = checker['check_investigations']
        validate(self.report, self.request, '.')
        self.assertEqual(checker['render_findings'](self.report, Path('.')), 'No open concerns.\n')
        self.request['prior']['design'] = ['D1']
        with self.assertRaisesRegex(ValueError, 'local detail'):
            validate(self.report, self.request, '.')

    def test_public_challenge_requires_direct_answer_on_recheck(self):
        self.concern()
        self.request.update(format='paired', prior={'design': []})
        row = dict(sources=['a#L1'], evidence='Private verification notes.')
        self.report['investigations']['D1'] = row
        validate = checker['check_investigations']
        for question in [None, 'Why not use one helper?', 'What should we change?',
                                 'What prevents routing both through one helper?',
                         'Why two checks? Why here?', 'What is the reason']:
            with patch.dict(row, question=question), self.assertRaises(ValueError):
                validate(self.report, self.request, '.')
        row['question'] = 'Why does each caller decide eligibility?'
        for status, label in [('risk', 'Conditional risk'), ('ambiguity', 'Open question')]:
            with patch.dict(self.report['findings'][0], status=status):
                with self.assertRaisesRegex(ValueError, 'share the condition'):
                    validate(self.report, self.request, '.')
                with patch.dict(row, detail='The callers agree today.'):
                    validate(self.report, self.request, '.')
                    public = checker['render_findings'](self.report, Path('.'))
                    self.assertIn(label + ':', public)
                    self.assertIn('The callers agree today.', public)
                    self.assertNotIn(row['evidence'], public)
        row['detail'] = 'The callers agree today.'
        validate(self.report, self.request, '.')
        self.request['prior']['design'] = ['D1']
        with self.assertRaisesRegex(ValueError, 'prior argument'):
            validate(self.report, self.request, '.')
        row['reply'] = 'Move the check to the caller.'
        with self.assertRaisesRegex(ValueError, 'recommendations'):
            validate(self.report, self.request, '.')
        row['reply'] = 'The tests cover outcomes, not the duplicated rule.'
        validate(self.report, self.request, '.')
        public = checker['render_findings'](self.report, Path('.'))
        self.assertIn(row['reply'] + ' ' + row['question'], public)
        self.assertNotIn(row['evidence'], public)

    def test_investigation_preserves_observation_but_not_private_notes(self):
        self.concern()
        with self.assertRaisesRegex(ValueError, 'every concern'):
            check(self.report, self.request, 'design', '.')
        row = dict(sources=['base:b#L1','c#L1'], evidence='Private explanation of the timing constraint.')
        self.report['investigations']['D1'] = row
        self.report['findings'][0]['sources'] = ['d#L1']
        with self.assertRaisesRegex(ValueError, 'after the first'):
            checker['check_survey'](self.report, self.request, '.')
        for change in [dict(sources=[]), dict(evidence='TODO'), dict(mistake='The original concern is worth its cost.'),
                       dict(detail='Use a shared policy.'), dict(detail='I would move this check.'),
                                              dict(detail='I propose moving this check.'), dict(detail='a'*201),
                       dict(detail='The work runs twice.', mistake='The premise was wrong.')]:
            with patch.dict(row, change), self.assertRaises(ValueError):
                check(self.report, self.request, 'design', '.')
        for extra in [{}, dict(detail='The second call runs before initialization.'),
                      dict(detail='The error says “we could not restore the file” before restore runs.')]:
            with patch.dict(row, extra):
                check(self.report, self.request, 'design', '.')
                public = checker['render_findings'](self.report, Path('.'))
                self.assertIn('Both callers', public)
                for source in ('a', 'b', 'd'):
                    self.assertIn(f'[{source}#L1]', public)
                self.assertNotIn('Private', public)
                self.assertEqual('[c#L1]' in public, bool(extra))
                self.assertEqual('`base:b#L1`' in public, bool(extra))
                self.assertNotIn('](base:', public)
                self.assertIn(extra.get('detail', 'Both callers'), public)
        row['mistake'] = dict(premise='independently check', contradiction='Both callers delegate the check to the same operation.')
        check(self.report, self.request, 'design', '.')
        self.assertEqual(list(checker['published_rows'](self.report, [])), [])
        self.assertEqual(list(checker['published_rows'](self.report, ['D1']))[0]['status'], 'withdrawn')
        self.assertNotIn('D1', checker['render_findings'](self.report, Path('.')))

    def test_caller_is_not_the_definition_at_the_base(self):
        self.design()
        concept = self.report['concepts'][0]
        for caller in ('base:a#L1', 'b#L2', None):
            with patch.dict(concept, caller=caller), self.assertRaises(ValueError):
                check(self.report, self.request, 'design', '.')
        with patch.dict(concept, caller=None, no_caller='Public callback with no callers in the repository.'):
            check(self.report, self.request, 'design', '.')

    def test_concept_map(self):
        self.design()
        concept = self.report['concepts'][0]
        check(self.report, self.request, 'design', '.')
        for change in [dict(units=[]), dict(maintenance='TODO'), dict(check='TODO'), dict(sources=['a#L2']), dict(concerns=['D1']),
                               dict(guards=[dict(guard='a#L1', skipped='base:a#L2', effect='Skips the second write.')])]:
            with patch.dict(concept, change), self.assertRaises(ValueError):
                check(self.report, self.request, 'design', '.')
        self.report['concepts'].append(concept.copy())
        with self.assertRaisesRegex(ValueError, 'repeated concept'):
            check(self.report, self.request, 'design', '.')

    def test_no_recommendations(self):
        for text in ['Move transfers a stored thread to folders.',
                     '`load()?` returns before the edit log transfers.',
                     'Each caller decides which loader it should use.',
                     'Move notification leaves the running view searchable.',
                     'The child case isolates both signals. A defect could be masked by the external flag.',
                     'The sidebar row should stay at the destination.',
                     'The menu offers Stop. Move eviction can remove the only active view.']:
            checker['observation'](text)
        for text in ['Should this helper be named as an operation instead?',
                     'Use a shared rule for all callers.', 'The type should be renamed.',
                     'Rename the operation to store_item.', 'Consider moving this logic.']:
            self.report['audit'][0]['assessment'] = text
            with self.assertRaisesRegex(ValueError, 'observations only'):
                self.validate()
        self.concern()
        self.report['investigations']['D1'] = dict(sources=['a#L1'], evidence='Both callers still need the rule.')
        finding = dict(id='D1', status='problem', sources=['a#L1','b#L1'], evidence='Two callers disagree about ownership.')
        self.report.update(role='design', findings=[finding])
        for extra in [dict(question='Should this helper be renamed?'), dict(recommendation='Move it.'),
                      dict(evidence='Replace the duplicated ownership checks.'), dict(evidence='I would move the check.'),
                      dict(evidence='The two calls differ.\nA second paragraph.'), dict(evidence='x' * 301)]:
            with patch.dict(finding, extra), self.assertRaises(ValueError):
                check(self.report, self.request, 'design', '.')

    def test_design_closure(self):
        self.design()
        self.request['prior'] = {'design':['D1']}
        self.report.update(role='design', path='TodoList::add stores the item.', findings=[dict(
            id='D1', status='withdrawn', sources=['a#L1'], evidence='Placeholder text is cleared during reload.')])
        reopened = dict(self.report, findings=[dict(self.report['findings'][0], status='problem')])
        with self.assertRaisesRegex(ValueError, 'original observations'):
            checker['check_continuity'](self.report, reopened)
        reopened['findings'][0]['evidence'] = 'Reload still leaves the previous placeholder.'
        checker['check_continuity'](self.report, reopened)
        with self.assertRaisesRegex(ValueError, 'including closures'):
            check(self.report, self.request, 'design', '.')
        self.report['investigations']['D1'] = dict(sources=['a#L1'], evidence='Reload now clears the placeholder.')
        self.assertEqual(check(self.report, self.request, 'design', '.'), ['D1'])

    def test_invalid_sources_and_identity(self):
        self.report.pop('audit')
        with patch.dict(self.report, role='design', before='a#L3'), self.assertRaises(ValueError):
            check(self.report, self.request, 'design', '.')
        for field, value in [('role','design'), ('head','stale'), ('base','other')]:
            with patch.dict(self.report, {field:value}), self.assertRaises(ValueError):
                self.validate()

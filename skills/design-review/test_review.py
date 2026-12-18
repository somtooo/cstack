import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

runner = runpy.run_path(str(Path(__file__).with_name('review.py')))


def fake_cli(folder):
    cli = folder / 'agy'
    cli.write_text('''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
if sys.argv[1] == 'models':
    print('gemini-4-neon-high')
    sys.exit()
root = Path.cwd()
investigation = root / 'investigation.json'
if investigation.exists():
    assert sys.argv[sys.argv.index('--conversation')+1] == root.name
    assert (root/'source/.git').is_dir() and not (root/'blind.json').exists()
    rows = json.loads(investigation.read_text())
    for row in rows:
        row.update(sources=[row['anchor']], no_caller='No caller in this fixture.', evidence='Private ownership details.', smell=not bool(os.getenv('CLEAR')))
    if os.getenv('ACCESSOR'):
        rows[0]['stored_read'] = bool(os.getenv('CLEAR'))
        if rows[0]['stored_read'] and not os.getenv('OMIT_READ'):
            rows[0]['sources'].append('source.rs#L2')
            rows[0].update(read_at='source.rs#L2', expression='self.value', evidence='Returns the stored value field directly.')
    investigation.write_text(json.dumps([] if os.getenv('OMIT') else rows))
    if os.getenv('STRAY'):
        (root/'extra').touch()
    session = 'other' if os.getenv('SWAP') else root.name
    print(json.dumps(dict(event='init', conversation_id=session)))
    print(json.dumps(dict(event='result', result=dict(status='SUCCESS', conversation_id=session))))
    sys.exit()
file = next(root.glob('.launch-*.json'))
report = json.loads(file.read_text())
role = report['role']
if role == 'naming':
    assert list(root.iterdir()) == [file]
    assert set(report) == {'role','audit','findings'}
    assert all(set(row) == {'id','kind','symbol'} for row in report['audit'])
    assert 'git diff' not in sys.argv[-1] and 'Complete an operation' not in sys.argv[-1]
session = root.name
if '--conversation' in sys.argv:
    assert sys.argv[sys.argv.index('--conversation')+1] == session
if os.getenv('SHARED'):
    session = 'shared'
if os.getenv('DIRTY') == role:
    (root/'.git/info/exclude').write_text('ignored.bin')
    (root/'ignored.bin').write_text('residue')
if os.getenv('SWAP_SECOND') and 'Assess the design' in sys.argv[-1]:
    session = 'other'
if os.getenv('WRONG') == role:
    session = 'wrong'
print(json.dumps(dict(event='init', conversation_id=session)))
if os.getenv('FAIL') == role:
    sys.exit(1)
report.update(path='The caller now logs completion.', before='source.rs#L1', after='source.rs#L1')
for row in report.get('audit', []):
    row.update(verdict='clear', assessment='Defines the named operation '+row['symbol'])
if os.getenv('ISSUE') == role:
    if role == 'naming':
        report['audit'][0].update(verdict='ambiguity', finding='N1')
    report['findings'] = [dict(id=role[0].upper()+'1', status='ambiguity',
        evidence='The caller repeats this rule.')]
if role == 'naming' and os.getenv('ACCESSOR'):
    report['audit'][0]['verdict'] = 'accessor'
if os.getenv('RESOLVE') == role:
    report['findings'] = [dict(id=role[0].upper()+'1', status='resolved',
        evidence='The responsibility is now clear at the call.')]
if role == 'design':
    if 'Assess the design' in sys.argv[-1]:
        assert '--conversation' in sys.argv and report['concepts']
        if os.getenv('FAIL_SECOND'):
            sys.exit(2)
        report['investigations'] = {item['id']:dict(sources=['source.rs#L1'], evidence='The caller still repeats the rule.') for item in report['findings']}
        if os.getenv('MISTAKE'):
            report['investigations']['D1']['mistake'] = dict(premise='The caller repeats', contradiction='The caller delegates the entire check.')
    report['context'] = dict(brief='Complete the operation.', sources=['source.rs#L1'], gap='No completion signal.', tradeoff='The caller owns completion.')
    concerns = [item['id'] for item in report['findings'] if item['status']=='ambiguity']
    report['principles'] = {key: concerns if key==('architecture' if os.getenv('ARCH') else 'scope') else [] for key in report['principles']}
    report['concepts'] = [dict(responsibility='The caller owns completion.', obligations='One caller logs completion.',
        loss='The user sees no completion.', overhead='Only a log message.', maintenance=[], check='Other paths are unchanged.', sources=['source.rs#L1'], no_caller='This fixture has no callers.', units=[unit['id'] for unit in report['coverage']],
        guards=[], precedent='The base logs nothing.',
        concerns=concerns)]
    for finding in report['findings']:
        finding['sources'] = ['source.rs#L1']
else:
    for field in ('before','after','path'):
        report.pop(field)
file.write_text(json.dumps(report))
print(json.dumps(dict(event='result', result=dict(status='SUCCESS', conversation_id=session))))
''')
    cli.chmod(0o755)
    return {'PATH': str(folder) + os.pathsep + os.environ['PATH']}


class RunnerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        parent = Path(temp.name)
        env = patch.dict(os.environ, fake_cli(parent))
        env.start()
        self.addCleanup(env.stop)
        self.root = parent / 'repo'
        self.root.mkdir()
        self.history = parent / 'reviews'
        self.git = lambda *args: runner['git'](self.root, *args)
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Test')
        self.base = self.commit('fn operation() {}')
        self.head = self.commit('fn changed() {}')

    def commit(self, text):
        (self.root / 'source.rs').write_text(text)
        self.git('add', 'source.rs')
        subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'commit', '-qm', 'fixture'],
                       cwd=self.root, check=True, env={**os.environ, 'GIT_EDITOR':'true'})
        return self.git('rev-parse', 'HEAD')

    def launch(self, mode='full', **options):
        return runner['launch_review'](self.history, mode, 'Review ownership', root=self.root,
            base=self.base, head=self.head, brief='Complete an operation', **options)

    def test_reopened_architecture_question_requires_a_fresh_answer(self):
        with patch.dict(os.environ, ISSUE='design', ARCH='1'):
            self.launch()
        with patch.dict(os.environ, RESOLVE='design'):
            self.launch()
        with patch.dict(os.environ, ISSUE='design', ARCH='1'):
            self.launch(reassessment='New evidence from the second caller.')
        objections = {}
        runner['records'](self.history, architecture=objections)
        self.assertEqual(set(objections), {'final.D1@0001', 'final.D1@0003'})

    def test_standalone_cannot_resume_plan_history(self):
        self.launch(binding={'plan': 'original'})
        with self.assertRaisesRegex(ValueError, 'history advanced'):
            self.launch(binding={'plan': 'original'}, reviewed_count=0)
        with self.assertRaisesRegex(ValueError, 'plan-bound'):
            self.launch()

    def test_pair_resume_and_fresh_final(self):
        self.launch('focused', role='design')
        self.launch()
        self.head = self.commit('fn corrected() {}')
        self.launch(reassessment='Reconsider the original owner', responses={'design':'Revised ownership'})
        history, sessions, _ = runner['records'](self.history)
        self.assertEqual(len(sessions), 3)
        self.assertEqual(history[-1]['resume'], {'naming':'final-naming', 'design':'final-design'})
        self.assertIn('consequences of each repair', (self.history/'launch-0003/design/prompt').read_text())
        self.assertNotIn('Revised ownership', (self.history/'launch-0003/naming/prompt').read_text())
        self.assertEqual(history[-1]['head'], self.head)

    def test_interrupted_sibling_survives_and_wrong_session_rejected(self):
        with patch.dict(os.environ, FAIL='design'), self.assertRaisesRegex(ValueError, 'exited'):
            self.launch()
        _, sessions, findings = runner['records'](self.history)
        self.assertEqual(len(sessions), 2)
        self.assertEqual(set(findings), {('final','naming')})
        with patch.dict(os.environ, WRONG='design'), self.assertRaisesRegex(ValueError, 'unexpected conversation'):
            self.launch()
        self.assertEqual(len(runner['records'](self.history)[0]), 2)

    def test_dirty_clone_retained_and_replaced(self):
        with patch.dict(os.environ, DIRTY='design'), self.assertRaisesRegex(ValueError, 'clean committed'):
            self.launch()
        self.assertTrue((self.history/'launch-0001/design/draft.json').is_file())
        self.launch(role='design')
        self.assertEqual(len(list(self.history.glob('final-design-retained-*/ignored.bin'))), 1)
        self.assertFalse((self.history/'final-design/ignored.bin').exists())

    def test_name_inventory_only_and_locations_restored(self):
        with patch.dict(os.environ, ISSUE='naming'):
            self.launch('focused', role='naming')
        report = json.loads((self.history/'launch-0001/naming/report.json').read_text())
        self.assertEqual(report['findings'][0]['sources'], ['source.rs#L1'])
        self.assertEqual(report['head'], self.head)
        note = self.history/'launch-0001/naming/concerns.md'
        self.assertEqual(note.read_text(), f'N1 · [source.rs#L1]({self.root}/source.rs#L1)\n\nThe caller repeats this rule. I think there\'s a design smell here.\n')
        note.write_text('Replace the implementation.')
        with self.assertRaisesRegex(ValueError, 'changed naming evidence'):
            runner['records'](self.history)
        note.write_text(runner['checker']['render_findings'](report, self.root))
        with self.assertRaisesRegex(ValueError, 'only receive'):
            self.launch('focused', role='naming', responses={'naming':'Here is the implementation'})

    def test_unverified_accessor_cannot_disappear_on_recheck(self):
        self.head = self.commit('impl Reader { fn price(&self) -> i32 {\nself.value * 2\n} }')
        with patch.dict(os.environ, ISSUE='naming', ACCESSOR='1'):
            self.launch('focused', role='naming')
        self.git('mv', 'source.rs', 'prices.rs')
        self.head = self.commit('')
        with patch.dict(os.environ, RESOLVE='naming'), self.assertRaisesRegex(ValueError, 'same possible accessor'):
            self.launch('focused', role='naming')

    def test_stored_read_requires_matching_source(self):
        self.head = self.commit('impl Reader { fn price(&self) -> i32 {\nself.value * 2\n} }')
        with patch.dict(os.environ, ISSUE='naming', ACCESSOR='1', CLEAR='1'):
            with patch.dict(os.environ, OMIT_READ='1'), self.assertRaisesRegex(ValueError, 'cite the read'):
                self.launch('focused', role='naming')
            with self.assertRaisesRegex(ValueError, 'quote the stored read'):
                self.launch('focused', role='naming')

    def test_only_verified_reads_clear_provisional_objections(self):
        self.head = self.commit('impl Reader { fn price(&self) -> i32 {\nself.value\n} }')
        with patch.dict(os.environ, ISSUE='naming', ACCESSOR='1', CLEAR='1'):
            self.launch('focused', role='naming')
        self.assertEqual(runner['records'](self.history)[2]['iterative','naming'], {})
        self.head = self.commit('impl Reader { fn price(&self) -> i32 {\nself.value * 2\n} }')
        with patch.dict(os.environ, ISSUE='naming', ACCESSOR='1'):
            self.launch('focused', role='naming')
        self.assertEqual(runner['records'](self.history)[2]['iterative','naming']['N1'][0], 'ambiguity')
        self.head = self.commit('impl Reader { fn price(&self) -> i32 {\nself.value\n} }')
        with patch.dict(os.environ, ISSUE='naming', ACCESSOR='1', CLEAR='1'):
            self.launch('focused', role='naming', reassessment='Recheck the revised property.')
        self.assertEqual(runner['records'](self.history)[2]['iterative','naming']['N1'][0], 'resolved')

    def test_actual_calls_and_private_verdict(self):
        self.launch(call_limit=5)
        self.assertFalse((self.history/'launch-0001/naming/investigate.jsonl').exists())
        with patch.dict(os.environ, ISSUE='naming', CLEAR='1'):
            self.launch(role='naming')
        self.assertEqual([r['calls'] for r in runner['records'](self.history)[0]], [3, 2])
        folder = self.history/'launch-0002/naming'
        self.assertTrue((folder/'concerns.md').read_text().endswith('The caller repeats this rule.\n'))
        (folder/'blind.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'changed naming evidence'):
            runner['records'](self.history)

    def test_investigation_rejects_stray_output(self):
        with patch.dict(os.environ, ISSUE='naming', STRAY='1'), self.assertRaisesRegex(ValueError, 'unexpected files'):
            self.launch('focused', role='naming')
        self.assertFalse(runner['records'](self.history)[2])

    def test_failed_investigation_is_not_a_review(self):
        for flag, message in [('SWAP', 'wrong investigation session'), ('OMIT', 'uninvestigated')]:
            with patch.dict(os.environ, ISSUE='naming', **{flag:'1'}), self.assertRaisesRegex(ValueError, message):
                self.launch('focused', role='naming')
            history, sessions, findings = runner['records'](self.history)
            self.assertEqual(history[-1]['calls'], 2)
            self.assertEqual(sessions['iterative','naming'], 'iterative-naming')
            self.assertFalse(findings)

    def test_recovery_preserves_original_session(self):
        self.launch()
        with patch.dict(os.environ, WRONG='design'), self.assertRaisesRegex(ValueError, 'unexpected'):
            self.launch()
        (self.history/'reply-0002.json').unlink()
        (self.history/'launch-0002/design/turn.json').unlink()
        import sys
        command = [sys.executable, str(Path(__file__).with_name('review.py')), '--recover='+str(self.history)]
        subprocess.run(command, check=True)
        self.assertIn('BLOCKED:', subprocess.run(command, capture_output=True, text=True).stderr)
        self.assertEqual(runner['records'](self.history)[1]['final','design'], 'final-design')

    def test_standalone_partial_and_shared_sessions(self):
        import sys
        brief = self.root.parent/'brief'
        brief.write_text('Complete the operation')
        command = [sys.executable, str(Path(__file__).with_name('review.py')), '--brief', str(brief),
                   '--history',str(self.history),'--root',str(self.root),'--base',self.base,
                   '--role','design','--reason','Verify source']
        reply = json.loads(subprocess.check_output(command))
        self.assertEqual(set(json.loads(Path(reply['path']).read_text())['roles']), {'design'})
        with patch.dict(os.environ, SHARED='yes'), self.assertRaisesRegex(ValueError, 'shared conversation'):
            self.launch()
        self.assertEqual(len(runner['records'](self.history)[1]), 1)

    def test_old_pair_counts_but_cannot_supply_a_new_sibling(self):
        with patch.dict(runner['launch_review'].__globals__, FORMAT='interfaces'):
            self.launch(call_limit=4)
        history, sessions, _ = runner['records'](self.history)
        self.assertEqual(history[0]['calls'], 2)
        self.assertEqual(len(sessions), 2)
        with self.assertRaisesRegex(ValueError, 'review both roles'):
            self.launch(role='design')
        with self.assertRaisesRegex(ValueError, 'call_limit'):
            self.launch()

    def test_design_reconsiders_before_publishing(self):
        with patch.dict(os.environ, ISSUE='design'):
            self.launch()
        folder = self.history/'launch-0001/design'
        self.assertEqual(json.loads((folder/'draft.json').read_text())['findings'][0]['id'], 'D1')
        self.assertIn('D1', (folder/'concerns.md').read_text())
        self.assertIn('D1', runner['records'](self.history)[2]['final','design'])
        (folder/'draft.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'changed design evidence'):
            runner['records'](self.history)

    def test_mistake_is_private_unless_previously_published(self):
        with patch.dict(os.environ, ISSUE='design'):
            self.launch()
            with patch.dict(os.environ, MISTAKE='1'):
                self.launch()
        folder = self.history/'launch-0002/design'
        report = json.loads((folder/'report.json').read_text())
        request = json.loads((self.history/'launch-0002.json').read_text())
        runner['checker']['check'](report, request, 'design', self.root)
        self.assertEqual(list(runner['checker']['published_rows'](report, ['D1']))[0]['status'], 'withdrawn')
        self.assertEqual(runner['records'](self.history)[2]['final','design']['D1'][0], 'withdrawn')
        self.assertNotIn('D1', (folder/'concerns.md').read_text())

    def test_failed_design_recheck_keeps_private_draft_and_sibling(self):
        with patch.dict(os.environ, FAIL_SECOND='1'), self.assertRaisesRegex(ValueError, 'recheck exited'):
            self.launch(call_limit=5)
        history, sessions, findings = runner['records'](self.history)
        self.assertEqual(history[-1]['calls'], 3)
        self.assertEqual(sessions['final','design'], 'final-design')
        self.assertEqual(set(findings), {('final','naming')})
        self.assertFalse((self.history/'launch-0001/design/concerns.md').exists())
        with patch.dict(os.environ, SWAP_SECOND='1'), self.assertRaisesRegex(ValueError, 'wrong design recheck'):
            self.launch(role='design')
        with self.assertRaisesRegex(ValueError, 'call_limit'):
            self.launch(role='design')

    def test_changed_report_rejected(self):
        self.launch()
        (self.history/'launch-0001/design/report.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'changed design evidence'):
            runner['records'](self.history)

    def test_preflight_and_budget(self):
        with self.assertRaisesRegex(ValueError, 'call_limit'):
            self.launch(call_limit=1)
        self.assertFalse(self.history.exists())
        self.launch('challenge', limit=3, call_limit=5)
        self.launch()
        with self.assertRaisesRegex(ValueError, 'call_limit'):
            self.launch()
        with self.assertRaisesRegex(ValueError, 'cannot raise'):
            self.launch(call_limit=10)

    def test_rounds_across_scopes(self):
        budget = runner['budget']
        history = [{'mode':'focused','calls':1}]*2
        def reserve(**extra):
            return budget(history, 'full', 2, None, None, **dict(dict(reassessment=None, progress=None, preservation=None), **extra))
        with self.assertRaisesRegex(ValueError, 'reassessment'):
            reserve()
        history.append(reserve(reassessment='We had the wrong owner'))
        with self.assertRaisesRegex(ValueError, 'preservation'):
            reserve(progress='The first case passes')
        history.append(reserve(progress='The first case passes', preservation='Previous behavior still works'))
        with self.assertRaisesRegex(ValueError, 'fifth'):
            reserve()

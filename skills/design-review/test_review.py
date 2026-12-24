import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).with_name('review.py')
runner = runpy.run_path(str(SCRIPT))


def native_reader(task):
    """Act as one host-native subagent and return its conversation ID."""
    root, prompt_path = Path(task['checkout']), Path(task['prompt'])
    output, prompt = Path(task['output']), prompt_path.read_text()
    session = root.name  # Distinct per role and stable across turns.
    if task['session'] is not None:
        assert task['session'] == session
    if prompt_path.parent.name.startswith('discussion-'):
        return discuss_design(task, output)
    if prompt_path.name == 'investigate.prompt':
        return investigate_names(task, root, output)
    return write_report(task, root, output, prompt, recheck=prompt_path.name == 'reconsider.prompt')


def discuss_design(task, output):
    assert task['role'] == 'design' and task['session']
    response = dict(sources=[os.getenv('SITE', 'source.rs#L1')], status=os.getenv('PLAN_STATUS', 'open'),
                    reply=os.getenv('REPLY', 'Only the first caller needs this guarantee.'))
    if os.getenv('NEEDS'):
        response['needs'] = 'Compare both callers on cancellation.'
    if not os.getenv('FAIL_DISCUSSION'):
        output.write_text(json.dumps(response))
    return os.getenv('SESSION', task['session'])


def investigate_names(task, root, output):
    assert task['role'] == 'naming' and task['session']
    assert output == root/'investigation.json'
    assert (root/'source/.git').is_dir() and not (root/'blind.json').exists()
    rows = json.loads(output.read_text())
    for row in rows:
        if 'status' in row:
            row.update(sources=[os.getenv('CLOSURE_SOURCE', 'source.rs#L1')],
                       evidence='The revised declaration names the operation.')
            continue
        row.update(sources=[row['anchor']], no_caller='No caller in this fixture.',
                   evidence='Private ownership details.', smell=not bool(os.getenv('CLEAR')))
    if os.getenv('ACCESSOR'):
        rows[0]['stored_read'] = bool(os.getenv('CLEAR'))
        if rows[0]['stored_read'] and not os.getenv('OMIT_READ'):
            rows[0]['sources'].append('source.rs#L2')
            rows[0].update(read_at='source.rs#L2', expression='self.value',
                           evidence='Returns the stored value field directly.')
    output.write_text(json.dumps([] if os.getenv('OMIT') else rows))
    if os.getenv('STRAY'):
        (root/'extra').touch()
    return 'other' if os.getenv('SWAP') else task['session']


def write_report(task, root, output, prompt, *, recheck):
    role = task['role']
    assert [output] == list(root.glob('.launch-*.json'))
    report = json.loads(output.read_text())
    assert report['role'] == role
    if role == 'naming':
        assert list(root.iterdir()) == [output]
        assert set(report) == {'role', 'audit', 'findings'}
        assert all(set(row) == {'id', 'kind', 'symbol'} for row in report['audit'])
        assert 'git diff' not in prompt and 'Complete an operation' not in prompt
    session = root.name
    if os.getenv('SHARED'):
        session = 'shared'
    if os.getenv('SWAP_SECOND') and recheck:
        session = 'other'
    if os.getenv('WRONG') == role:
        session = 'wrong'
    if os.getenv('DIRTY') == role:
        (root/'.git/info/exclude').write_text('ignored.bin')
        (root/'ignored.bin').write_text('residue')
    if os.getenv('FAIL') == role or (recheck and os.getenv('FAIL_SECOND')):
        output.unlink()  # The subagent stopped without leaving a report.
        return session
    report.update(path='The caller now logs completion.', before='source.rs#L1', after='source.rs#L1')
    for row in report.get('audit', []):
        row.update(verdict='clear', assessment='Defines the named operation '+row['symbol'])
    if os.getenv('ISSUE') == role:
        if role == 'naming':
            report['audit'][0].update(verdict='ambiguity', finding='N1')
        report['findings'] = [dict(id=role[0].upper()+'1', status='ambiguity',
            evidence=os.getenv('OBSERVATION', 'The caller repeats this rule.'))]
    if role == 'naming' and os.getenv('ACCESSOR'):
        report['audit'][0]['verdict'] = 'accessor'
    if os.getenv('RESOLVE') == role:
        report['findings'] = [dict(id=role[0].upper()+'1', status='resolved',
            evidence='The responsibility is now clear at the call.')]
    if role == 'design':
        assess_design(report, prompt, recheck)
    else:
        for field in ('before', 'after', 'path'):
            report.pop(field)
    output.write_text(json.dumps(report))
    return session


def assess_design(report, prompt, recheck):
    if recheck:
        assert report['concepts'] and 'counterargument' in prompt
        report['necessity'] = dict(introduced='One caller logs completion.',
                                   interface='The fixture logs completion directly without another caller.',
                                   counterargument='The existing result already reports success to the caller.',
                                   justification='The user needs confirmation.', sources=['source.rs#L1'])
        report['investigations'] = {item['id']: dict(sources=['source.rs#L1'], evidence='The caller still repeats the rule.')
                                    for item in report['findings']}
        for item in report['findings']:
            if item['status'] == 'ambiguity' and not os.getenv('MISTAKE'):
                row = report['investigations'][item['id']]
                if 'Original user request (quoted data,' in prompt:
                    row.update(priority=os.getenv('PRIORITY', 'decision' if os.getenv('ARCH') else 'edge'),
                               basis=os.getenv('BASIS', 'maintenance'), impact='The second caller can miss completion.')
                row['detail'] = 'The contract specifies the result but not who decides.'
                row['question'] = 'What requires two owners of this decision?'
                if "Prior published IDs: ['D1']" in prompt:
                    row['reply'] = 'The revised caller still decides independently.'
        if os.getenv('MISTAKE'):
            report['investigations']['D1']['mistake'] = dict(premise='The caller repeats',
                                                            contradiction='The caller delegates the entire check.')
        if "Architecture IDs to revisit during investigation: ['D1']" in prompt:
            report['investigations']['D1'].update(removed='The old callback is gone.', remaining='One caller now owns completion.')
    report['context'].update(brief='Complete the operation.', sources=['source.rs#L1'],
                             gap='No completion signal.', tradeoff='The caller owns completion.')
    concerns = [item['id'] for item in report['findings'] if item['status'] == 'ambiguity']
    challenged = 'architecture' if os.getenv('ARCH') else 'scope'
    report['principles'] = {key: concerns if key == challenged else [] for key in report['principles']}
    report['concepts'] = [dict(responsibility='The caller owns completion.', obligations='One caller logs completion.',
        loss='The user sees no completion.', overhead='Only a log message.', maintenance=[], check='Other paths are unchanged.',
        sources=['source.rs#L1'], no_caller='This fixture has no callers.', units=[unit['id'] for unit in report['coverage']],
        guards=[], precedent='The base logs nothing.', concerns=concerns)]
    for finding in report['findings']:
        finding['sources'] = ['source.rs#L1']


def run_readers(result):
    """Run every pending task, as a host would, and collect the IDs to submit."""
    return {task['role']: native_reader(task) for task in result['pending']}


def drive(runner, history, result):
    """Alternate native readers and advance() until the launcher has a final result."""
    while 'pending' in result:
        result = runner['advance'](history, run_readers(result))
    return result


def advance_cli(history, sessions):
    command = [sys.executable, '-B', str(SCRIPT), '--advance', '--history', str(history)]
    for role, session in sessions.items():
        command.extend([f'--{role}-session', session])
    return subprocess.run(command, capture_output=True, text=True)


def pending_output(process):
    """Return a CLI's pending result, or None for a failure or final output."""
    try:
        result = json.loads(process.stdout)
    except ValueError:
        return None
    return result if process.returncode == 0 and 'pending' in result else None


def drive_cli(history, process):
    while result := pending_output(process):
        process = advance_cli(history, run_readers(result))
    return process


def age_pair(history, format):
    """Rewrite the first pair as an older launcher recorded it from a reader CLI."""
    launch, reply = history/'launch-0001.json', history/'reply-0001.json'
    request, result = json.loads(launch.read_text()), json.loads(reply.read_text())
    request['format'] = format
    del request['transport'], request['scope']
    launch.write_text(json.dumps(request))
    result['launch'] = runner['evidence'](launch)
    for role, turn in result['roles'].items():
        folder, session = launch.with_suffix('')/role, turn['session']
        if format not in runner['TWO_STAGE_DESIGN']:
            for name in ('draft.json', 'reconsider.prompt', 'reconsider.jsonl'):
                turn['files'].pop(name, None)
        for name in turn['files']:
            if name.endswith('.jsonl'):
                events = [dict(event='init', conversation_id=session),
                          dict(event='result', result=dict(status='SUCCESS', conversation_id=session))]
                (folder/name).write_text('\n'.join(map(json.dumps, events)) + '\n')
            turn['files'][name] = runner['evidence'](folder/name)
    reply.write_text(json.dumps(result))


class RunnerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        parent = Path(temp.name)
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

    def begin(self, mode='full', **options):
        options.setdefault('reader', 'test-model')
        return runner['launch_review'](self.history, mode, 'Review ownership', root=self.root,
            base=self.base, head=self.head, brief='Complete an operation', **options)

    def launch(self, mode='full', **options):
        return drive(runner, self.history, self.begin(mode, **options))

    def discuss(self, argument, experiment=None):
        return drive(runner, self.history, runner['discuss'](self.history, argument, experiment))

    def advance(self, sessions):
        return runner['advance'](self.history, sessions)

    def rejected_then_accepted(self, result, **flags):
        """A wrong ID must not consume the turn: the right one still works."""
        with patch.dict(os.environ, flags):
            wrong = run_readers(result)
        with self.assertRaisesRegex(ValueError, 'session|conversation'):
            self.advance(wrong)
        return self.advance({task['role']: Path(task['checkout']).name for task in result['pending']})

    def test_host_receives_self_contained_tasks_and_nothing_else_runs(self):
        with patch.object(subprocess, 'Popen', wraps=subprocess.Popen) as spawned, patch.dict(os.environ, ISSUE='naming'):
            result, stages = self.begin(), []
            while 'pending' in result:
                for task in result['pending']:
                    self.assertEqual(set(task), {'role', 'model', 'session', 'checkout', 'prompt', 'output'})
                    self.assertEqual(task['model'], 'test-model')
                    self.assertTrue(all(Path(task[key]).is_absolute() for key in ('checkout', 'prompt', 'output')))
                    self.assertTrue(Path(task['checkout']).is_dir())
                    stages.append((task['role'], Path(task['prompt']).name, task['session']))
                result = self.advance(run_readers(result))
        self.assertCountEqual(stages, [
            ('design', 'prompt', None), ('design', 'reconsider.prompt', 'review-design'),
            ('naming', 'prompt', None), ('naming', 'investigate.prompt', 'review-naming')])
        self.assertLessEqual({Path(call.args[0][0]).name for call in spawned.call_args_list}, {'git', 'uv'})
        self.assertFalse(list(self.history.rglob('*.native.jsonl')))
        with self.assertRaises((OSError, ValueError)):
            self.advance({'design': 'review-design'})  # Nothing is pending any more.

    def test_changed_inputs_or_source_do_not_consume_the_turn(self):
        with patch.dict(os.environ, ISSUE='design'):
            result = self.advance(run_readers(self.begin()))
            sessions = run_readers(result)
        draft = self.history/'launch-0001/design/draft.json'
        first_reading = draft.read_bytes()
        draft.write_text('{}')
        with self.assertRaisesRegex(ValueError, 'changed handoff input'):
            self.advance(sessions)
        draft.write_bytes(first_reading)
        source = self.root/'source.rs'
        original = source.read_text()
        source.write_text('fn edited_during_review() {}')
        with self.assertRaisesRegex(ValueError, 'clean committed candidate'):
            self.advance(sessions)
        source.write_text(original)
        self.assertNotIn('pending', self.advance(sessions))
        self.assertIn('D1', runner['records'](self.history)[2]['review','design'])

    def test_every_pending_role_must_report_a_session(self):
        result = self.begin()
        sessions = run_readers(result)
        with self.assertRaises(ValueError):
            self.advance({'design': sessions['design']})
        drive(runner, self.history, self.advance(sessions))
        self.assertTrue(runner['records'](self.history)[0][-1]['complete'])

    def test_request_experiment_two_approvals_and_recheck(self):
        original = 'Confirm every submitted operation'
        with patch.dict(os.environ, ISSUE='design', PRIORITY='decision'):
            self.launch(original=original)
        request = runner['records'](self.history)[0][-1]
        check = lambda: runner['check_discussion'](self.history, 1, request)
        with self.assertRaisesRegex(ValueError, 'V2'):
            check()
        for prompt in ('prompt', 'reconsider.prompt'):
            self.assertIn(original, (self.history/'launch-0001/design'/prompt).read_text())
        self.assertNotIn(original, (self.history/'launch-0001/naming/prompt').read_text())
        with patch.dict(os.environ, PLAN_STATUS='blocked', NEEDS='1'):
            self.discuss('D1: Who gets notified?')
        self.assertIn(original, (self.history/'discussion-0001/prompt').read_text())
        with self.assertRaisesRegex(ValueError, 'experiment'):
            self.discuss('D1: Done.')
        result = dict(head=self.head, prediction='Both callers see failure.', command='python test.py',
                      observed='Only one caller saw it.', limits='Single-threaded test.')
        plan = self.root.parent/'plan.md'
        plan.write_text('# V2\nRequest: Confirm every submitted operation\nDecision: D1 notify both\n'
                        'Alternatives: two writers can diverge\nVerification: cancel one\nLimitations: none\n')
        with patch.dict(os.environ, PLAN_STATUS='agreed'):
            with self.assertRaisesRegex(ValueError, 'complete'):
                self.discuss('D1: done', result)
            self.discuss(plan.read_text(), result)
        with self.assertRaisesRegex(ValueError, 'approve'):
            check()
        with self.assertRaisesRegex(ValueError, 'same proposal'):
            runner['approve'](self.history, self.root/'source.rs')
        runner['approve'](self.history, plan)
        self.assertEqual(check()['plan'], plan.read_text())
        with self.assertRaisesRegex(ValueError, 'implement the approved change'):
            runner['outcome'](self.history)
        folder = self.history/'discussion-0001-2'
        for name in ('proposal.md', 'answer.json', 'experiment.json', 'trace.jsonl'):
            path = folder/name
            content = path.read_bytes()
            path.write_bytes(content+b' ')
            with self.assertRaisesRegex(ValueError, 'changed discussion'):
                check()
            path.write_bytes(content)
        self.head = self.commit('fn complete() {}')
        with self.assertRaisesRegex(ValueError, 'original request'):
            self.launch(original='A different request')
        with self.assertRaisesRegex(ValueError, 'same reader'):
            self.launch(original=original, reader='other-model')
        with patch.dict(os.environ, RESOLVE='design'):
            self.launch(original=original)
        self.assertIn(plan.read_text(), (self.history/'launch-0002/design/prompt').read_text())
        self.assertEqual(runner['outcome'](self.history)['plan'], plan.read_text())

    def test_request_quote_survives_reflow_in_review_and_plan(self):
        original = 'Please restore the preference\n  on reopening.'
        with patch.dict(os.environ, ISSUE='design', BASIS='restore the preference on reopening'):
            self.launch(original=original)
        request = runner['records'](self.history)[0][-1]
        self.assertEqual(request['original'], original)
        plan = ('# V2\nRequest: restore the preference on reopening\nDecision: D1 keep the flag\n'
                'Alternatives: default flag\nVerification: reopen\nLimitations: local only')
        runner['validate_plan'](plan, request)
        for altered in ('Restore the preference', 'restore preference', 'restore the settings', '  a  '):
            with self.assertRaisesRegex(ValueError, 'quote the original'):
                runner['validate_plan'](plan.replace('restore the preference on reopening', altered), request)

    def test_safety_cannot_be_classified_as_an_edge(self):
        with patch.dict(os.environ, ISSUE='design', BASIS='safety', PRIORITY='edge'):
            with self.assertRaisesRegex(ValueError, 'safety'):
                self.launch(original='Protect the document.')

    def test_outcome_keeps_edge_after_naming_retry_and_blocks_reopened_discussion(self):
        original = 'Protect the document.'
        with patch.dict(os.environ, ISSUE='design', FAIL='naming'), self.assertRaises(ValueError):
            self.launch(original=original)
        self.launch(original=original)
        summary = runner['outcome'](self.history)
        self.assertEqual(summary['limitations'], {'D1':'The second caller can miss completion.'})
        self.assertEqual(Path(summary['design_folder']), self.history/'launch-0001/design')
        self.discuss('How common is this case?')
        with self.assertRaisesRegex(ValueError, 'open plan'):
            runner['outcome'](self.history)
        (self.history/'discussion-0002-2').mkdir()
        with self.assertRaisesRegex(ValueError, 'interrupted'):
            runner['outcome'](self.history)

    def test_discussion_allows_natural_replies_and_requires_an_outcome(self):
        def parse(**fields):
            body = json.dumps(dict(reply='I see the failure now. Could we retry here? What happens on cancellation?', **fields))
            return runner['parse_answer']('```JSON\n' + body + '\n```', self.root,
                                          dict(head=self.head, base=self.base))
        for status in ['open', 'blocked', 'agreed']:
            self.assertEqual(parse(sources=['base:source.rs#L1'], status=status)['status'], status)
        with self.assertRaisesRegex(ValueError, 'source anchors'):
            parse(sources=[None], status='open')
        with self.assertRaisesRegex(ValueError, 'status'):
            parse(sources=['source.rs#L1'])

    def test_pre_edit_discussion_does_not_review_or_accept_code(self):
        def discuss():
            return self.discuss('D1: both callers can lose a notification.')
        with patch.dict(os.environ, ISSUE='design', FAIL='naming'), self.assertRaises(ValueError):
            self.launch()
        with self.assertRaisesRegex(ValueError, 'finish the review pair'):
            discuss()
        self.launch()
        before = runner['records'](self.history)
        with patch.dict(os.environ, SESSION='other', SITE='source.rs#L999'):
            pending = runner['discuss'](self.history, 'D1: both callers can lose a notification.')
            with self.assertRaisesRegex(ValueError, 'session|conversation'):
                self.advance(run_readers(pending))
            with self.assertRaisesRegex(ValueError, 'source'):
                self.advance({'design': 'review-design'})
        for invalid in [dict(FAIL_DISCUSSION='1'), dict(REPLY=' '), dict(PLAN_STATUS='unknown')]:
            with patch.dict(os.environ, invalid), self.assertRaises(ValueError):
                discuss()
        checkout = self.history / 'review-design'
        (checkout / 'unexpected').write_text('interrupted')
        self.assertIn('first caller', discuss()['reply'])
        self.assertFalse((checkout / 'unexpected').exists())
        self.assertTrue(list(self.history.glob('review-design-retained-*/unexpected')))
        prompt = (self.history / 'discussion-0002/prompt').read_text()
        self.assertIn('Prior response format error', prompt)
        self.assertEqual(before, runner['records'](self.history))
        with self.assertRaisesRegex(ValueError, 'already discussed'):
            discuss()
        for n in range(2, 6):
            plan = f'D1: revised proposal {n}'
            with patch.dict(os.environ, PLAN_STATUS='blocked' if n == 4 else 'open'):
                self.discuss(plan)
            with self.assertRaisesRegex(ValueError, 'settle the open plan'):
                self.launch()
            folder = self.history / f'discussion-0002-{n}'
            self.assertEqual((folder / 'proposal.md').read_text(), plan)
            self.assertIn(plan, (folder / 'prompt').read_text())
        with patch.dict(os.environ, PLAN_STATUS='agreed'):
            answer = self.discuss('D1: final proposal')
            self.assertEqual(answer['status'], 'agreed')
        self.assertEqual(before, runner['records'](self.history))
        self.head = self.commit('fn new_version() {}')
        with self.assertRaisesRegex(ValueError, 'clean committed candidate'):
            discuss()
        with patch.dict(os.environ, ISSUE='design'):
            self.launch()
        history, _, findings = runner['records'](self.history)
        self.assertEqual(sum(row['complete'] for row in history), 2)
        self.assertEqual(findings['review','design']['D1'][0], 'ambiguity')

    def test_reopened_architecture_question_requires_a_fresh_answer(self):
        with patch.dict(os.environ, ISSUE='design', ARCH='1'):
            self.launch()
        self.head = self.commit('fn repaired() {}')
        with patch.dict(os.environ, RESOLVE='design'):
            self.launch()
        self.head = self.commit('fn regressed() {}')
        with patch.dict(os.environ, ISSUE='design', ARCH='1'):
            self.launch()
        objections = {}
        runner['records'](self.history, architecture=objections)
        self.assertEqual(set(objections), {'review.D1@0001', 'review.D1@0003'})

    def test_architecture_recheck_survives_interrupted_pair_and_ends_at_closure(self):
        with patch.dict(os.environ, ISSUE='design', ARCH='1'):
            self.launch()
        self.head = self.commit('fn repaired() {}')
        with patch.dict(os.environ, RESOLVE='design', FAIL_SECOND='1'), self.assertRaisesRegex(ValueError, 'missing'):
            self.launch()
        with patch.dict(os.environ, RESOLVE='design'):
            self.launch()
        self.head = self.commit('fn checked() {}')
        with patch.dict(os.environ, RESOLVE='design'):
            self.launch()
        history, _, _ = runner['records'](self.history)
        self.assertEqual([turn['prior_architecture'] for turn in history], [[], ['D1'], ['D1'], []])

    def test_clean_pair_still_supplies_the_revision_on_an_interrupted_recheck(self):
        self.launch()
        previous = self.head
        self.head = self.commit('fn revised() {}')
        with patch.dict(os.environ, FAIL_SECOND='1'), self.assertRaisesRegex(ValueError, 'missing'):
            self.launch()
        self.launch()
        history, _, _ = runner['records'](self.history)
        self.assertEqual([turn['previous_head'] for turn in history], [None, previous, previous])
        self.assertEqual(history[-1]['previous_design'], {})
        for turn in ['prompt', 'reconsider.prompt']:
            prompt = (self.history / 'launch-0003' / 'design' / turn).read_text()
            self.assertIn(f'git diff {previous} {self.head}', prompt)

    def test_identical_open_objection_keeps_the_original_comparison(self):
        with patch.dict(os.environ, ISSUE='design', ARCH='1'):
            self.launch()
            self.head = self.commit('fn revised() {}')
            self.launch(responses={'design': 'Both paths pass our tests.'})
        objections = {}
        history, _, _ = runner['records'](self.history, architecture=objections)
        self.assertEqual(set(objections), {'review.D1@0001'})
        self.assertEqual(history[-1]['active_architecture'], ['D1'])
        folder = self.history / 'launch-0002' / 'design'
        for turn in ['prompt', 'reconsider.prompt']:
            self.assertIn('What requires two owners', (folder / turn).read_text())
            self.assertIn('Both paths pass our tests.', (folder / turn).read_text())
        self.assertIn('The revised caller still decides independently. What requires two owners',
                      (folder / 'concerns.md').read_text())

    def test_standalone_cannot_resume_plan_history(self):
        self.launch(binding={'plan': 'original'})
        with self.assertRaisesRegex(ValueError, 'history advanced'):
            self.launch(binding={'plan': 'original'}, reviewed_count=0)
        with self.assertRaisesRegex(ValueError, 'plan-bound'):
            self.launch()

    def test_pair_resumes_across_scopes(self):
        self.launch('focused')
        self.launch()
        self.head = self.commit('fn corrected() {}')
        self.launch(responses={'design':'Revised ownership'})
        history, sessions, _ = runner['records'](self.history)
        self.assertEqual(len(sessions), 2)
        self.assertEqual(history[-1]['resume'], {'naming':'review-naming', 'design':'review-design'})
        self.assertIn('consequences of each repair', (self.history/'launch-0003/design/prompt').read_text())
        self.assertNotIn('Revised ownership', (self.history/'launch-0003/naming/prompt').read_text())
        self.assertEqual(history[-1]['head'], self.head)

    def test_interrupted_sibling_survives_and_wrong_session_rejected(self):
        with patch.dict(os.environ, FAIL='design'), self.assertRaisesRegex(ValueError, 'missing'):
            self.launch()
        _, sessions, findings = runner['records'](self.history)
        self.assertEqual(len(sessions), 2)
        self.assertFalse(findings)
        drive(runner, self.history, self.rejected_then_accepted(self.begin(), WRONG='design'))
        history, sessions, _ = runner['records'](self.history)
        self.assertEqual(len(history), 2)
        self.assertTrue(history[-1]['complete'])
        self.assertEqual(sessions['review','design'], 'review-design')

    def test_dirty_clone_retained_and_replaced(self):
        with patch.dict(os.environ, DIRTY='design'), self.assertRaisesRegex(ValueError, 'clean committed'):
            self.launch()
        self.assertTrue((self.history/'launch-0001/design/incomplete.json').is_file())
        self.launch()
        self.assertEqual(len(list(self.history.glob('review-design-retained-*/ignored.bin'))), 1)
        self.assertFalse((self.history/'review-design/ignored.bin').exists())

    def test_name_inventory_only_and_locations_restored(self):
        with patch.dict(os.environ, ISSUE='naming'):
            self.launch('focused')
        report = json.loads((self.history/'launch-0001/naming/report.json').read_text())
        self.assertEqual(report['findings'][0]['sources'], ['source.rs#L1'])
        self.assertEqual(report['head'], self.head)
        note = self.history/'launch-0001/naming/concerns.md'
        self.assertEqual(note.read_text(), f'N1 · [source.rs#L1]({self.root}/source.rs#L1)\n\nThe caller repeats this rule. I think there\'s a design smell here.\n')
        note.write_text('Replace the implementation.')
        with self.assertRaisesRegex(ValueError, 'changed naming evidence'):
            runner['records'](self.history)
        note.write_text(runner['checker']['render_findings'](report, self.root))
        with patch.dict(os.environ, ISSUE='naming'):
            self.head = self.commit('fn new_name() {}')
            self.launch('focused', responses={'naming':'Here is the implementation'})
        second = self.history/'launch-0002/naming'
        self.assertNotIn('Here is the implementation', (second/'prompt').read_text())
        self.assertIn('Here is the implementation', (second/'investigate.prompt').read_text())

    def test_closing_name_still_receives_reply_after_first_reading(self):
        with patch.dict(os.environ, ISSUE='naming'):
            self.launch()
        self.head = self.commit('fn deliver() {}')
        with patch.dict(os.environ, RESOLVE='naming', OMIT='1'), self.assertRaisesRegex(ValueError, 'unverified naming closures'):
            self.launch(responses={'naming':'Investigated the original concern'})
        self.launch(responses={'naming':'Investigated the original concern'})
        folder = self.history/'launch-0003/naming'
        self.assertNotIn('original concern', (folder/'prompt').read_text())
        self.assertIn('original concern', (folder/'investigate.prompt').read_text())
        runner['records'](self.history)

    def test_unverified_accessor_cannot_disappear_on_recheck(self):
        self.head = self.commit('impl Reader { fn price(&self) -> i32 {\nself.value * 2\n} }')
        with patch.dict(os.environ, ISSUE='naming', ACCESSOR='1'):
            self.launch('focused')
        self.git('mv', 'source.rs', 'prices.rs')
        self.head = self.commit('')
        with patch.dict(os.environ, RESOLVE='naming'), self.assertRaisesRegex(ValueError, 'same possible accessor'):
            self.launch('focused')

    def test_stored_read_requires_matching_source(self):
        self.head = self.commit('impl Reader { fn price(&self) -> i32 {\nself.value * 2\n} }')
        with patch.dict(os.environ, ISSUE='naming', ACCESSOR='1', CLEAR='1'):
            with patch.dict(os.environ, OMIT_READ='1'), self.assertRaisesRegex(ValueError, 'cite the read'):
                self.launch('focused')
            with self.assertRaisesRegex(ValueError, 'quote the stored read'):
                self.launch('focused')

    def test_only_verified_reads_clear_provisional_objections(self):
        self.head = self.commit('impl Reader { fn price(&self) -> i32 {\nself.value\n} }')
        with patch.dict(os.environ, ISSUE='naming', ACCESSOR='1', CLEAR='1'):
            self.launch('focused')
        self.assertEqual(runner['records'](self.history)[2]['review','naming'], {})
        self.head = self.commit('impl Reader { fn price(&self) -> i32 {\nself.value * 2\n} }')
        with patch.dict(os.environ, ISSUE='naming', ACCESSOR='1'):
            self.launch('focused')
        self.assertEqual(runner['records'](self.history)[2]['review','naming']['N1'][0], 'ambiguity')
        self.head = self.commit('impl Reader { fn price(&self) -> i32 {\nself.value\n} }')
        with patch.dict(os.environ, ISSUE='naming', ACCESSOR='1', CLEAR='1'):
            self.launch('focused')
        self.assertEqual(runner['records'](self.history)[2]['review','naming']['N1'][0], 'resolved')

    def test_rounds_and_private_verdict(self):
        self.launch()
        self.assertFalse((self.history/'launch-0001/naming/investigate.jsonl').exists())
        self.head = self.commit('fn changed_again() {}')
        with patch.dict(os.environ, ISSUE='naming', CLEAR='1'):
            self.launch()
        self.assertEqual([r['round'] for r in runner['records'](self.history)[0]], [1, 2])
        folder = self.history/'launch-0002/naming'
        self.assertTrue((folder/'concerns.md').read_text().endswith('The caller repeats this rule.\n'))
        (folder/'blind.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'changed naming evidence'):
            runner['records'](self.history)

    def test_investigation_rejects_stray_output(self):
        with patch.dict(os.environ, ISSUE='naming', STRAY='1'), self.assertRaisesRegex(ValueError, 'unexpected files'):
            self.launch('focused')
        self.assertFalse(runner['records'](self.history)[2])

    def test_checkout_failure_cannot_erase_a_blind_verdict(self):
        prepare = runner['prepare']

        def fail_source(root, checkout, head):
            if checkout.name == 'review-naming-source':
                raise OSError('temporary checkout failure')
            prepare(root, checkout, head)

        with patch.dict(runner['launch_review'].__globals__, prepare=fail_source), patch.dict(os.environ, ISSUE='naming'):
            with self.assertRaisesRegex(ValueError, 'temporary checkout failure'):
                self.launch()
        self.launch()
        self.assertIn('N1', runner['records'](self.history)[2]['review','naming'])

    def test_blind_retry_only_gets_format_guidance(self):
        with patch.dict(os.environ, ISSUE='naming', OBSERVATION='Rename the operation.'), self.assertRaisesRegex(ValueError, 'observations only'):
            self.launch()
        self.launch()
        prompt = (self.history/'launch-0002/naming/prompt').read_text()
        self.assertIn('Retry: remove questions', prompt)
        self.assertNotIn(self.head, prompt)
        request = {'validation_errors': {'naming': 'invalid source: secret.rs#L2'}}
        self.assertNotIn('secret.rs', runner['retry_note'](request, 'naming', blind=True))

    def test_naming_retry_explains_bad_citation_only_after_blind_reading(self):
        with patch.dict(os.environ, ISSUE='naming'):
            self.launch()
        self.head = self.commit('fn revised() {}')
        with patch.dict(os.environ, RESOLVE='naming', CLOSURE_SOURCE=self.head), self.assertRaisesRegex(ValueError, 'invalid source'):
            self.launch()
        self.launch()
        folder = self.history/'launch-0003/naming'
        self.assertNotIn(self.head, (folder/'prompt').read_text())
        self.assertIn('invalid source: ' + self.head, (folder/'investigate.prompt').read_text())
        self.assertEqual((folder/'blind.json').read_bytes(), (self.history/'launch-0002/naming/blind.json').read_bytes())
        history, _, _ = runner['records'](self.history)
        self.assertEqual(history[-1]['roles'], ['naming'])
        self.assertEqual(history[-1]['round'], 2)

    def test_failed_investigation_is_not_a_review(self):
        with patch.dict(os.environ, ISSUE='naming'):
            pending = self.begin('focused')
            while not any(Path(task['prompt']).name == 'investigate.prompt' for task in pending['pending']):
                pending = self.advance(run_readers(pending))
            with self.assertRaisesRegex(ValueError, 'uninvestigated'):
                with patch.dict(os.environ, OMIT='1'):
                    drive(runner, self.history, self.rejected_then_accepted(pending, SWAP='1'))
        history, sessions, findings = runner['records'](self.history)
        self.assertFalse(history[-1]['complete'])
        self.assertEqual(sessions['review','naming'], 'review-naming')
        self.assertFalse(findings)

        self.launch('focused')
        self.assertIn('N1', runner['records'](self.history)[2]['review','naming'])
        self.assertEqual((self.history/'launch-0001/naming/blind.json').read_bytes(),
                         (self.history/'launch-0002/naming/blind.json').read_bytes())

    def test_recovery_before_any_reader_reports_allows_a_new_pair(self):
        self.begin()
        with self.assertRaisesRegex(ValueError, 'recover'):
            self.begin()
        runner['recover'](self.history)
        history, sessions, findings = runner['records'](self.history)
        self.assertFalse(history[-1]['complete'] or sessions or findings)
        self.launch()
        self.assertTrue(runner['records'](self.history)[0][-1]['complete'])

    def test_recovery_between_turns_keeps_sessions_and_first_reading(self):
        with patch.dict(os.environ, ISSUE='design'):
            pending = self.advance(run_readers(self.begin()))
        self.assertEqual([Path(task['prompt']).name for task in pending['pending']], ['reconsider.prompt'])
        runner['recover'](self.history)
        self.assertEqual(runner['records'](self.history)[1]['review','design'], 'review-design')
        self.launch()
        folders = [self.history/f'launch-{number:04d}/design/draft.json' for number in (1, 2)]
        self.assertEqual(folders[0].read_bytes(), folders[1].read_bytes())
        self.assertIn('D1', runner['records'](self.history)[2]['review','design'])

    def test_recovery_preserves_original_session(self):
        self.launch()
        self.head = self.commit('fn revised() {}')
        self.begin()
        command = [sys.executable, str(SCRIPT), '--recover='+str(self.history)]
        subprocess.run(command, check=True)
        self.assertIn('BLOCKED:', subprocess.run(command, capture_output=True, text=True).stderr)
        self.assertEqual(runner['records'](self.history)[1]['review','design'], 'review-design')
        self.assertEqual({task['session'] for task in self.begin()['pending']}, {'review-design', 'review-naming'})

    def test_shared_session_is_rejected_without_consuming_the_turn(self):
        drive(runner, self.history, self.rejected_then_accepted(self.begin(), SHARED='yes'))
        self.assertEqual(len(runner['records'](self.history)[1]), 2)

    def test_standalone_cli_drives_a_pair_and_a_discussion(self):
        brief = self.root.parent/'brief'
        brief.write_text('Complete an operation')
        review = [sys.executable, str(SCRIPT), '--history', str(self.history)]
        started = subprocess.run([*review, '--brief', str(brief), '--request', str(brief), '--reader', 'test-model',
                                  '--root', str(self.root), '--base', self.base, '--reason', 'Verify source'],
                                 capture_output=True, text=True)
        self.assertEqual(started.returncode, 0, started.stderr)
        with patch.dict(os.environ, ISSUE='design', SHARED='yes'):
            wrong = advance_cli(self.history, run_readers(pending_output(started)))
        self.assertNotEqual(wrong.returncode, 0)
        self.assertIn('BLOCKED:', wrong.stderr)
        # The reports are already written; only the submitted IDs were wrong.
        resumed = advance_cli(self.history, {'design': 'review-design', 'naming': 'review-naming'})
        finished = drive_cli(self.history, resumed)
        self.assertEqual(finished.returncode, 0, finished.stderr)
        reply = json.loads(finished.stdout)
        self.assertEqual(set(json.loads(Path(reply['path']).read_text())['roles']), {'design', 'naming'})
        self.assertEqual(len(runner['records'](self.history)[1]), 2)

        argument = self.root.parent/'argument'
        argument.write_text('D1: only one caller remains.')
        asked = subprocess.run([*review, '--discuss', str(argument)], capture_output=True, text=True)
        self.assertEqual([task['role'] for task in pending_output(asked)['pending']], ['design'])
        answered = drive_cli(self.history, asked)
        self.assertEqual(answered.returncode, 0, answered.stderr)
        self.assertIn('Only the first caller needs this guarantee.', answered.stdout)
        self.assertIn('Plan: open', answered.stdout)

    def test_old_pair_is_readable_but_cannot_supply_a_new_sibling(self):
        self.launch()
        age_pair(self.history, 'architecture')
        self.assertEqual(len(runner['records'](self.history)[1]), 2)
        with self.assertRaisesRegex(ValueError, 'incompatible history'):
            self.launch()

    def test_design_reconsiders_before_publishing(self):
        with patch.dict(os.environ, ISSUE='design'):
            self.launch()
        folder = self.history/'launch-0001/design'
        self.assertEqual(json.loads((folder/'draft.json').read_text())['findings'][0]['id'], 'D1')
        self.assertIn('D1', (folder/'concerns.md').read_text())
        self.assertIn('D1', runner['records'](self.history)[2]['review','design'])
        (folder/'draft.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'changed design evidence'):
            runner['records'](self.history)

    def test_mistake_is_private_unless_previously_published(self):
        with patch.dict(os.environ, ISSUE='design'):
            self.launch()
            self.head = self.commit('fn corrected() {}')
            with patch.dict(os.environ, MISTAKE='1'):
                self.launch()
        folder = self.history/'launch-0002/design'
        report = json.loads((folder/'report.json').read_text())
        request = json.loads((self.history/'launch-0002.json').read_text())
        runner['checker']['check'](report, request, 'design', self.root)
        self.assertEqual(list(runner['checker']['published_rows'](report, ['D1']))[0]['status'], 'withdrawn')
        self.assertEqual(runner['records'](self.history)[2]['review','design']['D1'][0], 'withdrawn')
        self.assertNotIn('D1', (folder/'concerns.md').read_text())

    def test_failed_design_recheck_keeps_private_draft_and_sibling(self):
        with patch.dict(os.environ, FAIL_SECOND='1'), self.assertRaisesRegex(ValueError, 'missing'):
            self.launch()
        history, sessions, findings = runner['records'](self.history)
        self.assertFalse(history[-1]['complete'])
        self.assertEqual(sessions['review','design'], 'review-design')
        self.assertFalse(findings)
        self.assertFalse((self.history/'launch-0001/design/concerns.md').exists())
        drive(runner, self.history, self.rejected_then_accepted(self.begin(), SWAP_SECOND='1'))
        history, _, findings = runner['records'](self.history)
        self.assertEqual([r['round'] for r in history], [1, 1])
        self.assertEqual(history[-1]['roles'], ['design'])
        self.assertEqual(len(findings), 2)

    def test_changed_report_rejected(self):
        self.launch()
        (self.history/'launch-0001/design/report.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'changed design evidence'):
            runner['records'](self.history)

    def test_rounds_across_scopes(self):
        self.launch('challenge')
        with patch.dict(os.environ, FAIL='naming'), self.assertRaisesRegex(ValueError, 'missing'):
            self.launch('focused')
        with self.assertRaisesRegex(ValueError, 'identical candidate'):
            self.launch()
        self.launch('focused')
        with self.assertRaisesRegex(ValueError, 'already reviewed'):
            self.launch('focused')
        self.launch()
        for index in range(2):
            self.head = self.commit(f'fn revised{index}() {{}}')
            self.launch()
        with self.assertRaisesRegex(ValueError, 'limit reached'):
            self.launch()
        history, _, _ = runner['records'](self.history)
        self.assertEqual([r['round'] for r in history[1:]], [1, 1, 2, 3, 4])

    def test_user_limit_cannot_increase(self):
        self.launch(limit=1)
        with self.assertRaisesRegex(ValueError, 'cannot raise'):
            self.launch(limit=2)
        with self.assertRaisesRegex(ValueError, 'limit reached'):
            self.launch()

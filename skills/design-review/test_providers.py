"""Exercise the CLI boundary without contacting any provider."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


providers = runpy.run_path(str(Path(__file__).with_name('providers.py')))
check_model = providers['check_model']
invoke = providers['invoke']

FAKE = r'''
import json, os, pathlib, sys
args = sys.argv[1:]
data = sys.stdin.read()
with open(os.environ['CALLS'], 'a') as calls:
    print(json.dumps([pathlib.Path(sys.argv[0]).name, args, data, os.getcwd()]), file=calls)
if args == ['models'] or args == ['--version']:
    print(os.environ.get('PROBE', 'gemini-4-neon-high available'))
else:
    print(os.environ['STREAM'])
    print('diagnostic', file=sys.stderr)
sys.exit(int(os.environ.get('EXIT', '0')))
'''

OPUS = [
    dict(type='system', subtype='init', session_id='id', model='claude-opus-5-6'),
    dict(type='result', subtype='success', session_id='id', is_error=False, result='answer'),
]
ASTRA = [
    dict(type='thread.started', thread_id='id'),
    dict(type='item.completed', item=dict(type='agent_message', text='earlier')),
    dict(type='item.completed', item=dict(type='agent_message', text='answer')),
    dict(type='turn.completed'),
]
NEON = [
    dict(event='init', conversation_id='id', init=dict(model='gemini-4-neon-high')),
    dict(event='result', result=dict(conversation_id='id', status='SUCCESS', response='answer')),
]


class ProviderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.checkout = self.root / 'review-design'
        self.checkout.mkdir()
        self.prompt = self.root / 'prompt'
        self.prompt.write_text('review\nthis')
        self.calls = self.root / 'calls'
        for name in ('codex', 'claude', 'agy'):
            script = self.root / name
            script.write_text(f'#!{sys.executable}\n' + FAKE)
            script.chmod(0o700)
        env = patch.dict(os.environ, PATH=f'{self.root}:/usr/bin', CALLS=str(self.calls), EXIT='0')
        env.start()
        self.addCleanup(env.stop)
        self.number = 0

    def launch(self, reader, events, session=None, code=0):
        self.number += 1
        self.trace = self.root / f'{self.number}.jsonl'
        stream = '\n'.join(json.dumps(e) if isinstance(e, dict) else e for e in events)
        with patch.dict(os.environ, STREAM=stream, EXIT=str(code)):
            return invoke(reader, self.checkout, self.prompt, self.trace, session)

    def test_explicit_preflight_only(self):
        for reader in (None, '', 'other'):
            with self.assertRaises(ValueError):
                check_model(reader)
            with self.assertRaises(ValueError):
                self.launch(reader, [])
        self.assertFalse(self.calls.exists())
        for reader in ('opus', 'astra', 'neon'):
            check_model(reader)
        self.assertEqual([json.loads(line)[:2] for line in self.calls.read_text().splitlines()],
                         [['claude', ['--version']], ['codex', ['--version']], ['agy', ['models']]])
        with patch.dict(os.environ, PROBE='gemini-4-neon-high-other'), self.assertRaises(ValueError):
            check_model('neon')
        with patch.dict(os.environ, EXIT='1'), self.assertRaises(ValueError):
            check_model('opus')

    def test_commands_and_normalized_traces(self):
        for reader, events, cli, model, resume in [
            ('opus', OPUS, 'claude', 'claude-opus-5-6', '--resume'),
            ('astra', ASTRA, 'codex', 'gpt-6.3-astra', 'resume'),
            ('neon', NEON, 'agy', 'gemini-4-neon-high', '--conversation'),
        ]:
            for session in (None, 'id'):
                with self.subTest(reader=reader, session=session):
                    process = self.launch(reader, events, session)
                    self.assertEqual(process.returncode, 0)
                    self.assertEqual(process.args[:4], ['timeout', '-k', '30s', '30m'])
                    name, args, data, cwd = json.loads(self.calls.read_text().splitlines()[-1])
                    self.assertEqual((name, cwd), (cli, str(self.checkout)))
                    self.assertIn(model, args)
                    self.assertEqual(args[args.index('--effort')+1], 'high' if reader == 'neon' else 'medium')
                    self.assertEqual(resume in args, bool(session))
                    if session:
                        self.assertEqual(args[args.index(resume)+1], session)
                    if reader == 'neon':
                        self.assertIn('--sandbox', args)
                        self.assertEqual(args[-2:], ['-p', self.prompt.read_text()])
                    else:
                        self.assertEqual(data, self.prompt.read_text())
                        self.assertNotIn(data, args)
                    if reader == 'astra':
                        self.assertIn('workspace-write', args)
                        self.assertIn('--ignore-user-config', args)
                        self.assertEqual(args[args.index('--web-search')+1], 'disabled')
                        if not session:
                            self.assertIn('--no-subagents', args)
                    if reader == 'opus':
                        self.assertIn('--strict-mcp-config', args)
                        self.assertIn('--restricted', args)
                        self.assertIn('Bash(git diff:*)', args)
                    init, last = map(json.loads, self.trace.read_text().splitlines())
                    self.assertEqual((init['event'], init['conversation_id'], init['model']), ('init', 'id', model))
                    self.assertEqual(last, dict(event='result', result=dict(
                        conversation_id='id', status='SUCCESS', response='answer')))
                    self.assertEqual(list(map(json.loads, (self.root / init['native']).read_text().splitlines())), events)
                    self.assertEqual(self.trace.with_suffix('.stderr').read_text(), 'diagnostic\n')
                    with self.assertRaises(FileExistsError):
                        invoke(reader, self.checkout, self.prompt, self.trace)

    def test_blind_opus_has_no_shell_or_search(self):
        self.checkout = self.root / 'review-naming'
        self.checkout.mkdir()
        self.launch('opus', OPUS)
        self.assertNotIn('Bash', self.calls.read_text())
        self.assertIn('Read,Edit,Write"', self.calls.read_text())
        (self.checkout / 'source').mkdir()
        self.launch('opus', OPUS, 'id')
        self.assertIn('Bash(git show:*)', self.calls.read_text())

    def test_reject_mixed_sessions_and_bad_evidence(self):
        for reader, events in [
            ('opus', [dict(OPUS[0], model='other'), OPUS[1]]),
            ('opus', [OPUS[0], dict(OPUS[1], session_id='other')]),
            ('opus', [OPUS[0], dict(OPUS[1], is_error=True)]),
            ('opus', [OPUS[0], dict(OPUS[1], modelUsage={'other': {}})]),
            ('opus', [dict(OPUS[0], effortLevel='high'), OPUS[1]]),
            ('opus', [OPUS[0], dict(type='assistant', message=dict(model='other')), OPUS[1]]),
            ('astra', [dict(ASTRA[0], reasoning_effort='high'), ASTRA[-1]]),
            ('astra', [ASTRA[0], dict(type='turn.started', turn=dict(model='other')), ASTRA[-1]]),
            ('astra', [ASTRA[0], dict(ASTRA[-1], thread_id='other')]),
            ('astra', [ASTRA[0], dict(type='turn.failed'), ASTRA[-1]]),
            ('astra', ASTRA + ASTRA),
            ('neon', [dict(NEON[0], init=dict(model='other')), NEON[1]]),
            ('neon', [NEON[0], dict(event='result', result=dict(status='SUCCESS', conversation_id='other'))]),
            ('astra', []), ('astra', ['null']), ('astra', [ASTRA[0], '{']),
        ]:
            with self.subTest(events=events), self.assertRaisesRegex(ValueError, 'stderr'):
                self.launch(reader, events)
            self.assertNotIn('SUCCESS', self.trace.read_text())
        for reader, events in [('opus', OPUS), ('astra', ASTRA), ('neon', NEON)]:
            with self.assertRaisesRegex(ValueError, 'unexpected conversation'):
                self.launch(reader, events, 'other')
            self.assertEqual(self.trace.read_text(), '')

    def test_invalid_session_never_reaches_cli(self):
        for session in ('', '--last', '../path', 42):
            with self.assertRaises(ValueError):
                self.launch('astra', ASTRA, session)
        self.assertFalse(self.calls.exists())

    def test_interruption_retains_init_without_success(self):
        for code, events in [(124, [ASTRA[0], '{']), (1, ASTRA), (130, [ASTRA[0]])]:
            process = self.launch('astra', events, code=code)
            self.assertEqual(process.returncode, code)
            lines = self.trace.read_text().splitlines()
            self.assertEqual(json.loads(lines[0])['conversation_id'], 'id')
            self.assertNotIn('SUCCESS', lines[-1])

    def test_keyboard_interrupt_propagates_after_saving_session(self):
        def interrupt(command, **kwargs):
            os.write(kwargs['stdout'].fileno(), json.dumps(ASTRA[0]).encode() + b'\n{')
            raise KeyboardInterrupt

        with patch.object(subprocess, 'run', interrupt), self.assertRaises(KeyboardInterrupt):
            self.launch('astra', ASTRA)
        self.assertEqual(json.loads(self.trace.read_text())['conversation_id'], 'id')


if __name__ == '__main__':
    unittest.main()

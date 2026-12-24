"""The host owns delegation. Review preparation must work without a model client."""
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

review = runpy.run_path(str(Path(__file__).with_name('review.py')))


class HandoffTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / 'source'
        root.mkdir()
        git = lambda *args: review['git'](root, *args)
        git('init', '-q')
        git('config', 'user.name', 'Test')
        git('config', 'user.email', 'test@example.invalid')
        for name in ('base', 'edited'):
            (root/'module.py').write_text(f'def {name}(): pass\n')
            git('add', '.')
            git('-c', 'core.hooksPath=/dev/null', 'commit', '-qm', name)
        self.history = root.parent/'history'
        self.sessions = dict(naming='id-a', design='id-b')
        self.reader = 'host-defined model (medium)'
        self.args = dict(root=root, base=git('rev-parse', 'HEAD^'), head=git('rev-parse', 'HEAD'),
                         original='Keep the existing behavior.', brief='The feature scope.')

    def launch(self):
        return review['launch_review'](self.history, 'full', 'Complete assessment',
                                       reader=self.reader, **self.args)

    def test_prepare_without_a_client(self):
        original = subprocess.run
        def local_only(argv, *args, **kwargs):
            self.assertIn(argv[0], ('git', 'uv'))
            return original(argv, *args, **kwargs)
        with patch.object(subprocess, 'run', local_only):
            jobs = self.launch()['pending']
        self.assertEqual({j['role'] for j in jobs}, {'naming', 'design'})
        for job in jobs:
            self.assertIsNone(job['session'])
            self.assertEqual(job['model'], self.reader)
            text = Path(job['prompt']).read_text()
            if job['role'] == 'naming':
                self.assertNotIn(self.args['original'], text)
                self.assertEqual(list(Path(job['checkout']).iterdir()), [Path(job['output'])])
            else:
                self.assertIn(self.args['original'], text)

    def test_misrouted_or_changed_task_stays_pending(self):
        jobs = self.launch()['pending']
        for sessions in ({}, {'design':'id-b'}, dict(self.sessions, naming='id-b')):
            with self.assertRaises(ValueError):
                review['advance'](self.history, sessions)
        path = self.history/'pending.json'
        batch = json.loads(path.read_text())
        batch['tasks'][0]['model'] = 'other'
        path.write_text(json.dumps(batch))
        with self.assertRaisesRegex(ValueError, 'model'):
            review['advance'](self.history, self.sessions)
        Path(jobs[0]['prompt']).write_text('changed')
        with self.assertRaisesRegex(ValueError, 'changed handoff input'):
            review['advance'](self.history, self.sessions)
        self.assertTrue(path.exists())
        self.assertFalse((self.history/'reply-0001.json').exists())

    def test_missing_reader_never_selects_a_default(self):
        with self.assertRaisesRegex(ValueError, '--reader'):
            review['launch_review'](self.history, 'full', 'Read', **self.args)
        self.assertFalse(self.history.exists())

    def test_recover_one_started_child(self):
        self.launch()
        review['recover'](self.history, {'design':'id-b'})
        self.assertEqual({j['role']:j['session'] for j in self.launch()['pending']},
                         {'design':'id-b', 'naming':None})

    def test_recover_both_children_via_cli(self):
        self.launch()
        subprocess.run(['python3', str(Path(__file__).with_name('review.py')), '--recover',
                        self.history, '--design-session', 'id-b', '--naming-session', 'id-a'], check=True)
        self.assertEqual({j['role']:j['session'] for j in self.launch()['pending']}, self.sessions)

    def test_crash_after_accepting_ids(self):
        self.launch()
        with patch.dict(review['advance'].__globals__, progress=unittest.mock.Mock(side_effect=KeyboardInterrupt)):
            with self.assertRaises(KeyboardInterrupt):
                review['advance'](self.history, self.sessions)
        self.assertFalse((self.history/'pending.json').exists())
        with self.assertRaisesRegex(ValueError, 'unexpected recovery'):
            review['recover'](self.history, {'design':'other'})
        review['recover'](self.history)
        self.assertEqual({j['role']:j['session'] for j in self.launch()['pending']}, self.sessions)

import json
import os
import sys
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import review


class LauncherTests(unittest.TestCase):
    def test_reject_invalid_launches_before_spending_and_resolve_base(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(['git', '--no-pager', *args], cwd=root, text=True,
                                               env=dict(os.environ, GIT_EDITOR='true')).strip()

            git('init', '-q')
            brief = root / 'brief.txt'
            brief.write_text('Check ownership')
            git('add', brief)
            git('-c', 'user.email=test@example.invalid', '-c', 'user.name=Fixture',
                '-c', 'core.hooksPath=/dev/null', 'commit', '-qm', 'Fixture')
            launcher = root / 'agy'
            launcher.write_text('''#!/usr/bin/env python3
from pathlib import Path
Path('.design-review/draft.md').write_text('## Findings\\nNo findings.\\n## Prior findings\\n- F1: resolved')
print('{"event":"init","conversation_id":"reviewer"}')
print('{"event":"result","result":{"status":"SUCCESS","conversation_id":"reviewer"}}')
''')
            launcher.chmod(0o755)

            def launch(*args):
                return subprocess.run([sys.executable, review.__file__, '--root', root, '--brief', brief,
                                       '--mode', 'focused', '--request', brief, *args], capture_output=True,
                                      env=dict(os.environ, PATH=directory + os.pathsep + os.environ['PATH']))

            self.assertNotEqual(launch().returncode, 0)
            self.assertNotEqual(launch('--base', 'missing').returncode, 0)
            self.assertNotEqual(launch('--base', 'HEAD', '--conversation', 'a', '--independent-of', 'a').returncode, 0)
            brief.write_text('Uncommitted change')
            self.assertNotEqual(launch('--base', 'HEAD').returncode, 0)
            self.assertFalse((root / '.design-review').exists())
            brief.write_text('Check ownership')
            run = launch('--base', 'HEAD', '--conversation', 'reviewer')
            self.assertEqual(run.returncode, 0, run.stderr)
            result = json.loads((root / '.design-review/completed.json').read_text())
            self.assertEqual(result['base'], git('rev-parse', 'HEAD'))
            self.assertEqual(result['findings'], [])
            self.assertFalse((root / '.design-review/defense.jsonl').exists())


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.draft = '### F1 Missing owner\n'
        self.final = '### F1 Withdrawn: the caller already owns cleanup.\n'
        self.sessions = ['reviewer', 'reviewer']
        self.calls = []
        process = patch.object(review.subprocess, 'run', side_effect=self.turn)
        process.start()
        self.addCleanup(process.stop)

    def turn(self, command, cwd, stdin, stdout, check):
        self.calls.append(command)
        self.assertEqual(cwd, self.root)
        self.assertTrue(check)
        self.assertEqual(stdin, subprocess.DEVNULL)
        session = self.sessions.pop(0)
        stdout.write(json.dumps(dict(event='init', conversation_id=session)) + '\n')
        if len(self.calls) == 1:
            (cwd / '.design-review/draft.md').write_text(self.draft)
        elif self.final is None:
            raise subprocess.CalledProcessError(1, command)
        else:
            (cwd / 'design-review.md').write_text(self.final)
        stdout.write(json.dumps(dict(event='result', result=dict(conversation_id=session, status='SUCCESS'))) + '\n')

    def test_finding_is_challenged_once_in_same_session(self):
        self.assertEqual(review.review(self.root, 'Check ownership', 'focused'), 'reviewer')
        first, second = self.calls
        self.assertNotIn('--conversation', first)
        self.assertEqual(second[second.index('--conversation') + 1], 'reviewer')
        self.assertIn('Defend each finding', second[-1])
        self.assertEqual((self.root / '.design-review/draft.md').read_text(), self.draft)
        self.assertEqual((self.root / 'design-review.md').read_text(), self.final)

    def test_no_findings_uses_only_one_turn(self):
        self.draft = 'No findings.\n'
        review.review(self.root, 'Verify correction', 'focused', session='reviewer')
        self.assertEqual(len(self.calls), 1)
        self.assertIn('--conversation', self.calls[0])
        self.assertEqual((self.root / 'design-review.md').read_text(), self.draft)

    def test_failed_correction_does_not_deliver_draft(self):
        self.final = None
        with self.assertRaises(subprocess.CalledProcessError):
            review.review(self.root, 'Review', 'full')
        self.assertFalse((self.root / 'design-review.md').exists())

    def test_different_session_rejected(self):
        self.sessions[1] = 'another'
        with self.assertRaisesRegex(ValueError, 'unexpected session'):
            review.review(self.root, 'Review', 'focused')

    def test_finding_cannot_disappear(self):
        self.final = 'No findings.\n'
        with self.assertRaisesRegex(ValueError, 'added or lost'):
            review.review(self.root, 'Review', 'focused')

    def test_no_overwriting_existing_review(self):
        (self.root / 'design-review.md').write_text('Previous review')
        with self.assertRaisesRegex(ValueError, 'separate checkout'):
            review.review(self.root, 'Review', 'full')
        self.assertFalse(self.calls)

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import replay
else:
    import replay


class ReplayTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / 'run'
        source = patch.object(replay, 'source', side_effect=lambda repo, revision, *args: revision)
        source.start()
        self.addCleanup(source.stop)
        replay.prepare(None, replay.HERE.parents[1] / 'skills', self.output, [1, 2, 3, 4])

    def test_blind_then_defense_then_recheck(self):
        with patch.object(replay, 'turn', return_value='one') as turn:
            replay.run(self.output, 'review')
            _, _, first = turn.call_args.args
            self.assertIn(replay.BASE, first)
            self.assertIn(replay.REVISIONS[0], first)
            for later in replay.REVISIONS[1:]:
                self.assertNotIn(later, first)
            self.assertNotIn('Proposed decision:', first)
            self.assertNotIn('Grader only', first)
            replay.run(self.output, 'discuss')
            self.assertIn('Proposed decision:', turn.call_args.args[2])
            with self.assertRaisesRegex(ValueError, 'incomplete discussion'):
                replay.run(self.output, 'discuss')
            self.save_answer('02-discuss', 'open')
            with self.assertRaisesRegex(ValueError, 'already discussed'):
                replay.run(self.output, 'discuss')
            argument = self.output / 'proposal-v2.md'
            argument.write_text('Another argument')
            replay.run(self.output, 'discuss', argument)
            self.assertIn('Another argument', turn.call_args.args[2])
            self.save_answer('03-discuss', 'agreed')
            replay.run(self.output, 'review', argument)
            self.assertIn(replay.REVISIONS[1], turn.call_args.args[2])
            self.assertIn('Another argument', turn.call_args.args[2])
            turns = json.loads((self.output / 'turns.json').read_text())
            self.assertEqual([t['round'] for t in turns], [1, 1, 1, 2])

    def test_diagnosis_ends_trial(self):
        with patch.object(replay, 'turn', return_value='one') as turn:
            with self.assertRaises(ValueError):
                replay.run(self.output, 'discuss')
            replay.run(self.output, 'review')
            replay.run(self.output, 'diagnose')
            for action in ['review', 'discuss', 'diagnose']:
                with self.assertRaises(ValueError):
                    replay.run(self.output, action)
            self.assertEqual(turn.call_count, 2)

    def test_changed_material_rejected_before_launch(self):
        (self.output / 'round-1.txt').write_text('Leaked notes')
        with self.assertRaisesRegex(ValueError, 'changed input'):
            replay.run(self.output, 'review')

    def save_answer(self, folder, status):
        path = self.output / folder
        path.mkdir(exist_ok=True)
        (path / 'answer.json').write_text(json.dumps(dict(status=status,
            sources=['caller.rs#L42'], reply='The caller still owns cancellation.')))

    def test_replay_rejects_range_citations_like_the_launcher(self):
        with patch('builtins.print'):
            replay.run(self.output, 'review')
            replay.run(self.output, 'discuss')
            self.save_answer('02-discuss', 'agreed')
            answer = self.output / '02-discuss/answer.json'
            answer.write_text(answer.read_text().replace('#L42', '#L42-L45'))
            with self.assertRaisesRegex(ValueError, 'invalid source'):
                replay.run(self.output, 'review', self.output / 'author.md')

    def test_third_exchange_exposes_a_new_objection_before_agreement(self):
        with patch('builtins.print'):
            replay.run(self.output, 'review')
            for n, status in enumerate(['open', 'open', 'open', 'blocked', 'agreed']):
                plan = self.output / f'argument-{n}.md'
                plan.write_text(f'Updated evidence {n}')
                replay.run(self.output, 'discuss', plan)
                with self.assertRaisesRegex(ValueError, 'incomplete discussion'):
                    replay.run(self.output, 'review', plan)
                self.save_answer(f'{n+2:02}-discuss', status)
                if status != 'agreed':
                    with self.assertRaisesRegex(ValueError, 'unsettled discussion'):
                        replay.run(self.output, 'review', plan)
            with self.assertRaisesRegex(ValueError, 'exact agreed proposal'):
                replay.run(self.output, 'review', self.output / 'argument-2.md')
            replay.run(self.output, 'review', plan)
            replay.run(self.output, 'discuss')
            with self.assertRaisesRegex(ValueError, 'incomplete discussion'):
                replay.run(self.output, 'review', plan)
        turns = json.loads((self.output / 'turns.json').read_text())
        self.assertEqual([t['round'] for t in turns], [1]*6 + [2, 2])
        self.assertTrue(turns[5]['confirmed'])
        self.assertEqual([t['status'] for t in turns[1:6]], ['open']*3 + ['blocked', 'agreed'])
        self.assertIn('Proposed decision:', (self.output / '08-discuss/prompt.txt').read_text())

    def test_source_includes_contract_and_actual_numbers(self):
        text = replay.functions('x.rs', ['ignored', '    /// contract', '    fn open() {',
                                         '        if ok {}', '    }', 'future'], 'open')
        self.assertIn('2:     /// contract', text)
        self.assertIn('5:     }', text)
        self.assertNotIn('future', text)

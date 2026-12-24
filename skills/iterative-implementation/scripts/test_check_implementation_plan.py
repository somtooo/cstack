import copy
import importlib.util
import json
import os
import runpy
import sys
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location("implementation_plan", Path(__file__).with_name("check_implementation_plan.py"))
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)
host = runpy.run_path(str(Path(gate.__file__).resolve().parents[2]/'design-review/test_review.py'))


class PlanGateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "repo"
        self.root.mkdir()
        for arguments in (("init", "-q"), ("config", "user.email", "fixture@example.invalid"), ("config", "user.name", "Fixture")):
            subprocess.run(["git", *arguments], cwd=self.root, check=True)
        (self.root / "source.rs").write_text("fn operation() {}\n")
        subprocess.run(["git", "add", "source.rs"], cwd=self.root, check=True)
        subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "commit", "-qm", "Fixture"], cwd=self.root, check=True, env={**__import__('os').environ, "GIT_EDITOR": "true"})
        self.design = Path(self.temporary.name) / "design.md"
        self.design.write_text("## D1. Complete owner\nBody.\n## N1. Honest names\nBody.\n")
        self.proof = Path(self.temporary.name) / "proof.md"
        self.proof.write_text("Observed defining source and executable evidence.\n")
        self.manifest_path = Path(self.temporary.name) / "ledger.json"
        self.manifest = {
            "version": 1,
            "sources": [gate.descriptor(self.design)],
            "review_history": str(self.proof.parent / "reviews"),
            "declared_slices": ["A", "B", "C"],
            "completed_slices": [],
            "snapshot": gate.snapshot(self.root),
            "items": [{"id": identifier, "title": title, "source": location, "owner_slice": "A", "status": "implemented", "summary": "One complete operation owns this responsibility.", "code": [f"[operation]({self.root / 'source.rs'}#L1)"], "evidence": [f"[inspection]({self.proof}#L1)"]} for identifier, title, location in gate.headings(self.design)],
        }
        self.manifest['feature_base'] = self.manifest['snapshot']['head']
        self.manifest["evidence_runs"] = [{"artifact": gate.descriptor(self.proof), "snapshot": self.manifest["snapshot"]}]
        self.seal()

    def seal(self):
        self.manifest["self_review"] = {"artifact": gate.descriptor(self.proof), "snapshot": self.manifest["snapshot"], "candidate_digest": gate.candidate_digest(self.manifest, self.manifest_path.parent)}

    def previous(self):
        previous = self.proof.parent / "previous.json"
        previous.write_text(json.dumps({"status": "accepted", "declared_slices": self.manifest["declared_slices"], "completed_slices": ["A"], "owners": {item["id"]: "A" for item in self.manifest["items"]}}))
        self.manifest["previous"] = gate.descriptor(previous)

    def check(self, stage="ready", selected="A"):
        gate.check(self.manifest, self.manifest_path, self.root, stage, selected)

    def rejected(self, message):
        return self.assertRaisesRegex(ValueError, message)

    def test_final_readiness_rejects_untracked_plans_before_review(self):
        self.commit_feature()
        for number in range(5):
            (self.root / f'plan{number}.md').write_text('not part of the feature')
        self.capture()
        for stage in ('ready', 'accepted'):
            with self.rejected('clean committed candidate'):
                gate.check(self.manifest, self.manifest_path, self.root, stage, 'A', True)
        self.assertEqual(len(list(self.root.glob('plan*.md'))), 5)

    def capture(self):
        self.manifest['snapshot'] = gate.snapshot(self.root)
        self.manifest['evidence_runs'][0]['snapshot'] = self.manifest['snapshot']
        self.seal()

    def commit_feature(self, message="done"):
        (self.root/'source.rs').write_text('fn operation() { println!("done"); }\n'.replace("done", message))
        subprocess.run(['git','-c','core.hooksPath=/dev/null','commit','-qam','Feature'],
                       cwd=self.root, check=True, env={**os.environ,'GIT_EDITOR':'true'})
        self.capture()

    def review(self, mode, selected):
        history = Path(self.manifest['review_history'])
        return host['drive'](gate.runner, history, gate.runner['launch_review'](history, mode, 'Review',
            root=self.root, base=self.manifest['feature_base'], head=self.manifest['snapshot']['head'],
            brief='Complete the operation', reader='test-model',
            binding=gate.binding(self.manifest, self.proof.parent, selected)))

    def record_review(self, mode='focused', message='done'):
        self.commit_feature(message)
        result = self.review(mode, 'A')
        self.manifest['review'] = dict(reply=result, triage=gate.descriptor(self.proof), disposition='no-blocking-findings')

    def test_focused_design_checkpoint_retains_prior_naming_resolution(self):
        notes = self.proof.parent / 'triage.md'
        notes.write_text('N1: verified The call now identifies the owner.')
        for index, (role, selected, flags) in enumerate([
                ('naming', 'A', {'ISSUE':'naming'}), ('naming', 'A', {'RESOLVE':'naming'}), ('design', 'B', {'RESOLVE':'naming'})]):
            if selected == 'B':
                self.previous()
                self.manifest['completed_slices'] = ['A']
            (self.root/'source.rs').write_text(f'fn operation{index}() {{}}')
            subprocess.run(['git','-c','core.hooksPath=/dev/null','commit','-qam','Slice'],
                           cwd=self.root, check=True, env={**os.environ, 'GIT_EDITOR':'true'})
            self.capture()
            with patch.dict(os.environ, flags):
                reply = self.review('focused', selected)
            self.manifest['review'] = dict(reply=reply, triage=gate.descriptor(notes), disposition='no-blocking-findings')
            if index == 0:
                with self.rejected('not resolved'):
                    self.check('accepted', selected)
            else:
                self.check('accepted', selected)

    def proposal(self, choice='retain', number=1):
        proposal = self.proof.parent / f'design-{number}.md'
        proposal.write_text(f'## R{number}. Emit completion at the owner\nUse the existing completion event.\n')
        decision = dict(evidence=gate.descriptor(self.proof), proposal=gate.descriptor(proposal),
                        learned='One writer owns completion.', replacement='Keep one writer.',
                        repair='Keep one writer.', choice=choice, rationale='No second path is needed.',
                        counterargument='Notification duplicates the completion signal.',
                        responsibilities={'The caller owns completion.': dict(base=['source.rs#L1'],
                            lost='No completion would be shown.', existing='The caller already logs.',
                            eliminated='No duplicate log remains.')})
        self.manifest['review'].setdefault('reconsiderations', {})[f'review.D1@{number:04d}'] = decision
        return decision

    def test_replacement_requires_new_source_but_retaining_does_not(self):
        with patch.dict(os.environ, ISSUE='design', ARCH='1'):
            self.record_review()
        with self.rejected('review.D1'):
            self.check()
        decision = self.proposal()
        part = next(iter(decision['responsibilities'].values()))
        with patch.dict(part, base=['source.rs#L99']), self.rejected('invalid source'):
            gate.reviewed_history(self.manifest, replan_from=self.proof.parent)
        with patch.dict(decision, proposal=self.manifest['sources'][0]), self.rejected('new proposal'):
            gate.reviewed_history(self.manifest, replan_from=self.proof.parent)
        copied = self.proof.parent / 'copied.md'
        copied.write_bytes(self.design.read_bytes())
        with patch.dict(decision, proposal=gate.descriptor(copied)), self.rejected('new proposal'):
            gate.reviewed_history(self.manifest, replan_from=self.proof.parent)
        with self.rejected('run replan'):
            self.check()
        gate.reviewed_history(self.manifest, replan_from=self.proof.parent)
        self.check()
        with patch.dict(decision, learned='A different conclusion.'), self.rejected('retain replan'):
            self.check()
        decision.pop('evidence')
        with self.rejected('artifact'):
            self.check()

    def test_architecture_objection_survives_closure(self):
        with patch.dict(os.environ, ISSUE='design', ARCH='1'):
            self.record_review()
        decision = self.proposal('replace')
        gate.reviewed_history(self.manifest, replan_from=self.proof.parent)
        with self.rejected('inventory the replacement'):
            gate.reviewed_history(self.manifest)
        self.manifest['sources'].append(decision['proposal'])
        with self.rejected('changed candidate'):
            gate.reviewed_history(self.manifest)
        self.manifest['items'].append(dict(self.manifest['items'][0], id='R1', title='Emit completion at the owner',
                                           source=decision['proposal']['path']+'#L1'))
        with patch.dict(os.environ, RESOLVE='design'):
            self.record_review('focused', 'complete')
        notes = self.proof.parent / 'triage.md'
        notes.write_text('D1: verified The caller no longer repeats the rule.')
        self.manifest['review']['triage'] = gate.descriptor(notes)
        with self.rejected('review.D1'):
            self.check('accepted','A')
        self.manifest['review']['reconsiderations'] = {'review.D1@0001': decision}
        self.check('accepted', 'A')
        self.commit_feature()
        gate.reviewed_history(self.manifest)

    def test_second_replacement_can_delete_the_first_owner(self):
        with patch.dict(os.environ, ISSUE='design', ARCH='1'):
            self.record_review()
        first = self.proposal('replace')
        gate.reviewed_history(self.manifest, replan_from=self.proof.parent)
        owner = self.root/'owner.rs'
        owner.write_text('fn handle_completion() {}')
        subprocess.run(['git', 'add', 'owner.rs'], cwd=self.root, check=True)
        item = dict(self.manifest['items'][0], id='R1', title='Emit completion at the owner',
                    source=first['proposal']['path']+'#L1', code=[f'[owner]({owner}#L1)'])
        self.manifest['items'].append(item)
        self.manifest['sources'].append(first['proposal'])
        with patch.dict(os.environ, ISSUE='design', ARCH='1', OBSERVATION='The extra owner adds no behavior.'):
            self.record_review()
        self.manifest['review']['reconsiderations'] = {'review.D1@0001': first}
        second = self.proposal('replace', 2)
        gate.reviewed_history(self.manifest, replan_from=self.proof.parent)
        owner.unlink()
        item.update(status='removed', code=self.manifest['items'][0]['code'],
                    departure={field:'The original owner suffices.' for field in gate.DEPARTURE_FIELDS})
        self.manifest['sources'].append(second['proposal'])
        self.manifest['items'].append(dict(self.manifest['items'][0], id='R2', title='Emit completion at the owner',
                                           source=second['proposal']['path']+'#L1'))
        self.commit_feature()
        self.check()

    def test_false_premise_is_not_an_architecture_objection(self):
        with patch.dict(os.environ, ISSUE='design', ARCH='1', MISTAKE='1'):
            self.record_review()
        gate.reviewed_history(self.manifest)

    def test_cannot_accept_focused_as_full(self):
        self.record_review()
        with self.rejected('wrong review scope'):
            gate.check(self.manifest, self.manifest_path, self.root, 'accepted', 'A', True)

    def test_old_pair_does_not_certify_interface_review(self):
        self.record_review('full')
        history = Path(self.manifest['review_history'])
        host['age_pair'](history, 'investigation')
        self.manifest['review']['reply'] = gate.descriptor(history/'reply-0001.json')
        with self.rejected('predates required design assessment'):
            gate.check(self.manifest, self.manifest_path, self.root, 'accepted', 'A', True)

    def test_full_pair_bound_to_exact_plan_and_slice(self):
        self.record_review('full')
        gate.check(self.manifest, self.manifest_path, self.root, 'accepted', 'A', True)
        self.manifest['items'][0]['summary'] = 'Changed after review and re-sealed.'
        self.seal()
        with self.rejected('stale review'):
            gate.check(self.manifest, self.manifest_path, self.root, 'accepted', 'A', True)

    def test_ready_requires_pinned_base(self):
        for base in (None, 'HEAD'):
            self.manifest['feature_base'] = base
            self.seal()
            with self.rejected('feature_base'):
                self.check()

    def test_ready_and_accepted(self):
        self.check()
        self.record_review()
        self.check("accepted")
        self.manifest["items"][0]["summary"] = "Changed decision after the independent review."
        with self.rejected("self-review decisions"):
            self.check("accepted")

    def test_missing_duplicate_and_stale_source_inventory(self):
        original = copy.deepcopy(self.manifest)
        self.manifest["items"].pop()
        with self.rejected("inventory mismatch"):
            self.check()
        self.manifest = copy.deepcopy(original)
        self.manifest["items"].append(self.manifest["items"][0])
        with self.rejected("duplicate ledger"):
            self.check()
        self.manifest = original
        self.design.write_text(self.design.read_text() + "## D2. Newly agreed responsibility\n")
        with self.rejected("changed artifact"):
            self.check()
        self.manifest["sources"] = [gate.descriptor(self.design)]
        with self.rejected("inventory mismatch"):
            self.check()

    def test_previous_slice_cannot_hide_pending_work(self):
        self.manifest["items"][0]["status"] = "pending"
        self.manifest["completed_slices"] = ["A"]
        self.previous()
        with self.rejected("unfinished"):
            self.check(selected="B")
        self.manifest["completed_slices"] = []
        self.manifest["replanning"] = {"reopen:A": {"reason": "Reopened the earlier incomplete responsibility.", "validation": "The next C slice now owns its complete verification."}, "owner:D1:A->C": {"reason": "Move incomplete work explicitly to planned C.", "validation": "No behavior changed; explicit pending closure at C."}}
        self.manifest["items"][0]["owner_slice"] = "C"
        self.seal()
        self.check(selected="B")
        self.manifest["items"][0]["owner_slice"] = "A"
        with self.rejected("unexplained replanning|self-review decisions"):
            self.check(selected="B")
        self.manifest["items"][0]["owner_slice"] = "C"
        self.check(stage="inventory")

    def test_reuse_can_replace_a_planned_mechanism(self):
        original = self.design.read_bytes()
        item = self.manifest['items'][0]
        item.update(status='removed', summary='The existing operation already handles the requested input.',
                    departure=dict(reason='The proposed second operation duplicates the existing one.',
                                   alternatives='Pass the new input to the existing operation instead.',
                                   caller_burden='Callers keep the same public interface.',
                                   maintenance='One implementation owns the rule for all inputs.',
                                   validation='Checked the new and existing inputs through the public interface.',
                                   authority='The product requires the result, not a second operation.'))
        self.seal()
        self.check()
        self.assertEqual(self.design.read_bytes(), original)

    def test_departure_needs_actual_reason_and_costs(self):
        item = self.manifest["items"][0]
        item["status"] = "revised"
        with self.rejected("departure needs reason"):
            self.check()
        item["departure"] = {field: "Concrete decision and supporting evidence." for field in gate.DEPARTURE_FIELDS}
        self.seal()
        self.check()
        item["departure"]["authority"] = "TBD owner approval"
        with self.rejected("authority"):
            self.check()

    def test_snapshot_detects_tracked_untracked_deleted_and_mode_changes(self):
        source = self.root / "source.rs"
        original = gate.snapshot(self.root)
        source.write_text("fn replacement() {}\n")
        with self.rejected("snapshot is stale"):
            self.check()
        source.write_text("fn operation() {}\n")
        self.assertEqual(original, gate.snapshot(self.root))
        extra = self.root / "untracked.rs"
        extra.write_text("new source\n")
        self.assertNotEqual(original, gate.snapshot(self.root))
        extra.unlink()
        source.chmod(0o755)
        self.assertNotEqual(original, gate.snapshot(self.root))
        source.chmod(0o644)
        source.unlink()
        self.assertNotEqual(original, gate.snapshot(self.root))
        source.symlink_to("missing-target")
        self.assertNotEqual(original, gate.snapshot(self.root))

    def test_bad_links_naming_and_self_review_block(self):
        self.manifest["items"][0]["code"] = [f"[bad]({self.root / 'source.rs'}#L200)"]
        with self.rejected("invalid line range"):
            self.check()
        self.manifest["items"][0]["code"] = [f"[good]({self.root / 'source.rs'}#L1)"]
        self.manifest["self_review"]["snapshot"] = {}
        with self.rejected("self-review is stale"):
            self.check()

    def test_accepted_requires_real_artifacts_and_matching_source(self):
        with self.rejected("missing independent review"):
            self.check("accepted")
        self.proof.write_text("Changed evidence after the self-review.\n")
        with self.rejected("changed artifact"):
            self.check()

    def test_unassigned_owner_and_changed_linked_evidence_block(self):
        self.manifest["items"][0]["owner_slice"] = "unassigned"
        with self.rejected("undeclared slice"): 
            self.check()
        self.manifest["items"][0]["owner_slice"] = "A"
        original = gate.plan_digest(self.manifest, self.manifest_path.parent)
        self.proof.write_text("Different executable evidence after review.\n")
        self.assertNotEqual(original, gate.plan_digest(self.manifest, self.manifest_path.parent))

    def test_removed_requires_departure(self):
        self.manifest["items"][0]["status"] = "removed"
        with self.rejected("departure needs"):
            self.check()

    def test_fenced_examples_are_not_inventory(self):
        self.design.write_text("## D1. Real decision\n```md\n## X9. Example heading\n```\n")
        self.assertEqual([row[0] for row in gate.headings(self.design)], ["D1"])

    def test_null_self_review_is_actionable(self):
        self.manifest["self_review"] = None
        with self.rejected("self-review"):
            self.check()

    def test_empty_review_artifacts_rejected(self):
        self.proof.write_text("   \n")
        with self.rejected("empty artifact"):
            gate.artifact(gate.descriptor(self.proof))

    def test_revision_continuity(self):
        self.manifest["declared_slices"] = ["A", "B", "C"]
        self.manifest["items"][0]["owner_slice"] = "unknown-later"
        with self.rejected("undeclared slice"):
            self.check()

    def test_naming_evidence_and_self_review_bind_decisions(self):
        proof = self.proof.parent / "names.md"
        proof.write_text("Independent naming evidence before review.\n")
        self.manifest["items"][0]["evidence"].append(f"[names]({proof}#L1)")
        self.seal()
        source_before = gate.snapshot(self.root)
        ledger_before = json.dumps(self.manifest, sort_keys=True)
        hashes_before = gate.linked_files(self.manifest, self.manifest_path.parent)
        first = gate.plan_digest(self.manifest, self.manifest_path.parent)
        proof.write_text("Independent naming evidence changed later.\n")
        self.assertEqual(source_before, gate.snapshot(self.root))
        self.assertEqual(ledger_before, json.dumps(self.manifest, sort_keys=True))
        self.assertNotEqual(hashes_before, gate.linked_files(self.manifest, self.manifest_path.parent))
        self.assertNotEqual(first, gate.plan_digest(self.manifest, self.manifest_path.parent))
        with self.rejected("self-review decisions"):
            self.check()

    def test_silent_replanning_and_final_pending_are_blocked(self):
        self.previous()
        self.manifest["completed_slices"] = ["A"]
        self.manifest["items"][0]["owner_slice"] = "C"
        self.manifest["items"][0]["status"] = "pending"
        with self.rejected("unexplained replanning"):
            self.check(selected="B")
        self.manifest["items"][0]["owner_slice"] = "A"
        self.manifest["completed_slices"] = []
        with self.rejected("reopen:A"):
            self.check(selected="B")
        self.manifest["replanning"] = {"reopen:A": {"reason": "Explicitly reopen missing design implementation.", "validation": "Original work must be verified before final delivery."}}
        with self.rejected("final gate has pending"):
            gate.check(self.manifest, self.manifest_path, self.root, "ready", "B", final=True)

    def test_changed_decisions_and_older_runs_require_renewal(self):
        self.manifest["items"][0]["summary"] = "A different design responsibility after self-review."
        with self.rejected("self-review decisions"):
            self.check()
        self.manifest["evidence_runs"][0]["snapshot"] = {"root": str(self.root), "head": "a" * 40, "tree": "b" * 64}
        with self.rejected("justified reuse"):
            self.check()
        self.manifest["evidence_runs"][0]["reuse_reason"] = "Production is unchanged; only ledger wording changed."
        self.seal()
        self.check()

    def test_markdown_closing_fences_and_reused_identity(self):
        for marker in ("```", "~~~"):
            self.design.write_text(f"## D1. Real before\n{marker}\n{marker}not-a-close\n## D2. Example only\n{marker}\n## D3. Real after\n")
            self.assertEqual([row[0] for row in gate.headings(self.design)], ["D1", "D3"])
        for identity in ({"root": None, "head": None, "tree": None}, {"root": [], "head": {}, "tree": False}):
            with self.rejected("snapshot"):
                gate.validate_snapshot(identity)

    def test_malformed_containers_and_blank_names(self):
        self.assertTrue(gate.substantive("Fix empty input placeholder text rendering."))
        self.assertTrue(gate.substantive("Entity<Workspace> when count < 1 and max > 0"))
        for marker in ("TODO", "TBD", "placeholder", "<fill this field>"):
            self.assertFalse(gate.substantive(marker))
        for field in ("items", "evidence_runs", "sources"):
            original = self.manifest[field]
            self.manifest[field] = [None]
            with self.rejected("must contain objects"):
                self.check()
            self.manifest[field] = original

    def prepare_decision(self, *additional_paths):
        bundled_decision = Path(__file__).resolve().parents[2] / "taking-feedback/scripts/decision.py"
        decision_script = Path(os.environ.get("DECISION_SCRIPT", str(bundled_decision)))
        spec = importlib.util.spec_from_file_location("shared_decision", decision_script)
        decision = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(decision)
        helper_spec = importlib.util.spec_from_file_location("shared_decision_tests", decision_script.parent.parent / "tests/test_decision.py")
        helper = importlib.util.module_from_spec(helper_spec)
        helper_spec.loader.exec_module(helper)
        plan = helper.example_plan(self.design, self.proof)
        plan["allowed_paths"] = ["source.rs", *additional_paths]
        receipt = self.proof.parent / "choice.json"
        before = decision.source(self.root)
        (self.root / "source.rs").write_text("fn operation() { /* corrected fixture */ }\n")
        receipt.write_text(json.dumps({"version": 1, "decision": plan, "before": before}))
        self.manifest["snapshot"] = gate.snapshot(self.root)
        self.manifest["evidence_runs"][0]["snapshot"] = self.manifest["snapshot"]
        self.manifest["decision"] = gate.descriptor(receipt)
        self.seal()
        self.manifest_path.write_text(json.dumps(self.manifest))
        return decision_script, receipt, decision

    def test_cli_replans_after_partial_pair_and_again_after_replacement(self):
        self.check_replanning('decision')

    def test_retained_essential_requires_another_pair_on_the_same_commit(self):
        self.check_replanning('essential')

    def check_replanning(self, priority):
        self.prepare_decision('README.md')
        self.commit_feature()
        history = Path(self.manifest['review_history'])

        def run(command, *args, error=None, **flags):
            self.manifest_path.write_text(json.dumps(self.manifest))
            with patch.dict(os.environ, flags):
                result = host['drive_cli'](history, subprocess.run(
                    [sys.executable, '-B', gate.__file__, command, str(self.manifest_path),
                     '--root', str(self.root), *args], capture_output=True, text=True))
            self.assertEqual(result.returncode == 0, error is None, result.stderr)
            if error:
                self.assertIn(error, result.stderr)
            return result.stdout

        review = ['--slice', 'A', '--brief', str(self.design), '--reason', 'Verify', '--final','--reader','test-model']
        def approve(decision):
            proposal = Path(decision['proposal']['path'])
            action = 'retain' if decision['choice']=='retain' else 'change'
            proposal.write_text(proposal.read_text() + f'# V2\nAction: {action}\nRequest: Complete owner\nDecision: D1 emit once\n'
                                'Alternatives: duplicated calls\nVerification: check delivery\nLimitations: none\n')
            decision['proposal'] = gate.descriptor(proposal)
            with patch.dict(os.environ, PLAN_STATUS='agreed'):
                host['drive'](gate.runner, history, gate.runner['discuss'](history, proposal.read_text()))
            gate.runner['approve'](history, proposal)
        run('review', *review, ISSUE='design', ARCH='1', FAIL='naming', error='missing or unsafe evidence')
        run('replan', error='finish the review pair')
        self.manifest['review'] = dict(reply=json.loads(run('review', *review)))
        first = self.proposal('replace', 2)
        with patch.dict(self.manifest['items'][0], summary='Changed the reviewed decision.'):
            run('replan', error='reviewed ledger')
        run('replan', error='discuss a complete V2')
        approve(first)
        with patch.dict(first, proposal=gate.descriptor(self.proof)):
            run('replan', error='exact proposal')
        run('replan')
        self.manifest['sources'].append(first['proposal'])
        self.manifest['items'].append(dict(self.manifest['items'][0], id='R2', title='Emit completion at the owner',
                                           source=first['proposal']['path']+'#L1'))
        (self.root/'README.md').write_text('Documentation only.')
        subprocess.run(['git', 'add', 'README.md'], cwd=self.root, check=True)
        self.commit_feature('done')
        run('check', '--slice', 'A', error='touching the cited code')
        self.commit_feature('complete')
        self.manifest['review']['reply'] = json.loads(run('review', *review, ISSUE='design', ARCH='1',
                                                          PRIORITY=priority,
                                                          OBSERVATION='The second caller also repeats the rule.'))
        self.assertIn('Notification duplicates', (history/'launch-0003/design/prompt').read_text())
        run('check', '--slice', 'A', error='review.D1@0003')
        second = self.proposal('retain', 3)
        approve(second)
        run('replan')
        notes = self.proof.parent / 'triage.md'
        notes.write_text('D1: rejected The two calls have different owners.')
        self.manifest['review'].update(triage=gate.descriptor(notes), disposition='no-blocking-findings')
        if priority == 'essential':
            run('check', '--slice', 'A', '--final', '--stage', 'accepted', error='outstanding essential')
            self.manifest['review']['reply'] = json.loads(run('review', *review, ISSUE='design', MISTAKE='1'))
            notes.write_text('D1: withdrawn The caller delegates the entire check.')
            self.manifest['review']['triage'] = gate.descriptor(notes)
            launches = gate.runner['records'](history)[0]
            self.assertEqual(launches[-1]['head'], launches[-2]['head'])
        run('check', '--slice', 'A', '--final', '--stage', 'accepted')
        with patch.dict(first, learned='Retroactively changed comparison.'):
            run('check', '--slice', 'A', error='previously reviewed comparisons')
        Path(second['proposal']['path']).write_text('Overwritten proposal.')
        run('check', '--slice', 'A', error='changed artifact')

    def test_review_cli_retries_only_failed_final_role_and_binds_triage(self):
        self.prepare_decision()
        self.commit_feature()
        self.manifest_path.write_text(json.dumps(self.manifest))
        cli = [sys.executable, '-B', gate.__file__]
        common = [str(self.manifest_path), '--root', str(self.root), '--slice', 'A', '--final']
        launch = cli + ['review', *common, '--brief', str(self.design), '--reason', 'Verify','--reader','test-model']
        history = Path(self.manifest['review_history'])

        def review(**flags):
            with patch.dict(os.environ, flags):
                return host['drive_cli'](history, subprocess.run(launch, capture_output=True, text=True))

        failed = review(FAIL='design')
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn('missing or unsafe evidence', failed.stderr)
        folder = history/'launch-0001'
        self.assertIn('Original requirements:\n' + self.design.read_text(), (folder/'design/prompt').read_text())
        self.assertNotIn('Original requirements:', (folder/'naming/prompt').read_text())
        # Only the failed role is handed back to the host.
        retry = subprocess.run(launch, capture_output=True, text=True)
        self.assertEqual({task['role'] for task in json.loads(retry.stdout)['pending']}, {'design'}, retry.stderr)
        with patch.dict(os.environ, ISSUE='design'):
            reply = host['drive_cli'](history, retry)
        self.assertEqual(reply.returncode, 0, reply.stderr)
        triage = self.proof.parent / 'triage.md'
        for verdict, allowed in [('verified', False), ('withdrawn', False), ('mechanical', False), ('rejected', False), ('rejected', True)]:
            triage.write_text(f'D1: {verdict} The cited call already owns this operation.')
            self.manifest['review'] = dict(reply=json.loads(reply.stdout), triage=gate.descriptor(triage), disposition='no-blocking-findings')
            if allowed:
                self.manifest['review']['disagreements'] = {'D1': dict(launch=2, objection='The caller repeats this rule. The contract specifies the result but not who decides. What requires two owners of this decision?',
                    counterargument='Both sites could diverge.', checked='Read both call paths.',
                    decision='Both delegate to the same owner.', evidence=gate.descriptor(self.proof))}
            self.manifest_path.write_text(json.dumps(self.manifest))
            result = subprocess.run(cli + ['check', *common, '--stage', 'accepted'], capture_output=True, text=True)
            self.assertEqual(result.returncode == 0, allowed, result.stderr)
        self.manifest['review']['disagreements']['D1']['objection'] = 'Earlier, unrelated concern.'
        with self.rejected('document the disagreement'):
            gate.check(self.manifest, self.manifest_path, self.root, 'accepted', 'A', True)

    def test_cli_checks_decision_and_binds_it_to_self_review(self):
        decision_script, receipt, decision = self.prepare_decision()
        command = [sys.executable, "-B", str(Path(gate.__file__)), "check", str(self.manifest_path),
                   "--root", str(self.root), "--slice", "A"]
        result = subprocess.run(command, capture_output=True, text=True,
                                env={**os.environ, "HOME": str(self.root / "unconfigured-home")})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        progress = self.proof.parent / 'ready.json'
        result = subprocess.run(command + ['--receipt', str(progress)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(progress.read_text())['status'], 'ready')
        self.manifest.update(previous=gate.descriptor(progress), completed_slices=['A'])
        self.seal()
        self.check(selected='B')
        with self.rejected('missing independent review'):
            self.check('accepted', 'B')
        command.extend(["--decision-script", str(decision_script)])
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        original = receipt.read_text()
        receipt.write_text(original + "\n")
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("changed artifact", result.stderr)
        deferred = json.loads(original)
        deferred["decision"].update(choice="defer", allowed_paths=[])
        deferred["decision"]["problem"]["cause"] = "unrelated"
        deferred["before"] = decision.source(self.root)
        receipt.write_text(json.dumps(deferred))
        self.manifest["decision"] = gate.descriptor(receipt)
        self.seal()
        self.manifest_path.write_text(json.dumps(self.manifest))
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("deferred decision cannot authorize delivery", result.stderr)

    def test_cli_init_snapshot_and_write_once(self):
        script = str(Path(gate.__file__))
        initialize = ["python3", script, "init", "--source", str(self.design), "--out", str(self.manifest_path)]
        subprocess.run(initialize, check=True, capture_output=True)
        contents = self.manifest_path.read_bytes()
        self.assertEqual(len(json.loads(contents)["items"]), 2)
        self.assertEqual(json.loads(contents)["review_history"], str(self.manifest_path.parent / "reviews"))
        self.assertNotEqual(subprocess.run(initialize, capture_output=True).returncode, 0)
        self.assertEqual(self.manifest_path.read_bytes(), contents)
        result = subprocess.run(["python3", script, "check", str(self.manifest_path), "--root", str(self.root), "--stage", "ready", "--slice", "A"], capture_output=True)
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()

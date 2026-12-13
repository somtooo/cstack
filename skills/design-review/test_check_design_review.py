"""Regression tests for the project-research and feature-review gates."""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from textwrap import dedent

sys.dont_write_bytecode = True
CHECKER = Path(__file__).with_name("check-design-review.py")
SPEC = importlib.util.spec_from_file_location("design_review_gate", CHECKER)
GATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATE)


class DesignReviewGateTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="design-review-gate-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "src").mkdir()
        (self.root / "src/definition.txt").write_text("value = 1\nmode = active\n")
        (self.root / "src/helper.txt").write_text("helper = 1\n")
        (self.root / ".design-review").mkdir()
        self.project_path = self.root / "project-understanding.md"
        self.log_path = self.root / ".design-review/log.md"
        self.design_path = self.root / ".design-review/design.md"
        self.final_path = self.root / "design-review.md"
        self.project_path.write_text(dedent("""\
            # Project understanding
            Status: complete
            Source commit: working-tree
            ## Project structure
            The state owner and its consumer are separate [modules](src/definition.txt#L1-L2).
            ## Existing patterns
            State mutations use the owner's [entry point](src/definition.txt#L1).
            ## Execution and lifecycle
            The [mode](src/definition.txt#L2) lives with its owner until deletion.
            ## Validation workflow
            Run the project's targeted state tests using its test dispatcher.
            ## Constraints and unknowns
            No unresolved structural questions for this fixture.
            """))
        self.log_path.write_text(dedent("""\
            # Log
            Status: complete
            ## Scope
            Pinned feature commit and base; explicit product requirements.
            ## Coverage
            | Area or requirement | Linked code | Verdict |
            | --- | --- | --- |
            | `src/definition.txt` | [definition](../src/definition.txt#L1-L2) | F1 |
            | `src/helper.txt` | [helper](../src/helper.txt#L1) | Clean — one constant |
            | Requirement: preserve state | [owner](../src/definition.txt#L1) | F1 |
            ## Concept map
            | Concept | Sibling fields and entry points | Verdict |
            | --- | --- | --- |
            | Active mode | [mode](../src/definition.txt#L2) and its writers | F1 |
            ## Name audit
            | Name | Honest description | Gap | What the gap reveals | Fix |
            | --- | --- | --- | --- | --- |
            | mode | Tracks active mode | None | Clear responsibility | Keep |
            ## Findings
            ### F1
            Split ownership across callers.
            ## Checks
            Targeted counterexamples and replacements ran.
            """))
        self.design_path.write_text(dedent("""\
            # Design
            Status: complete
            ## Precedents
            Read existing state-owner contracts.
            ## Alternatives
            ### Existing owner
            Keep scattered updates for F1.
            ### Single owner
            Move F1 into one complete operation.
            ## Design
            ### Clean-slate responsibilities
            | Responsibility | Owner | Trigger / boundary | Candidate disposition |
            | --- | --- | --- | --- |
            | Preserve state | StateOwner | Mutation entry point | Replace caller coordination |
            [F1] Select one owner. [T1] Accept a bounded tradeoff.
            ### Design critique
            - **Caller burden:** The owner enforces the rule for all mutation callers.
            - **Dependency direction:** Consumers subscribe to the owner.
            - **Module depth:** The module owns state, rules, and transitions.
            - **Lifecycle & invariants:** Creation, mutation, failure, and deletion have one owner.
            - **Consistency & scope:** Sibling entry points use the same policy.
            - **Eliminated obligations:** Callers no longer trigger synchronization.
            - **Surviving obligations:** Register the owner once during initialization.
            - **Hardest transition:** A second write before the first completes uses one queue.
            - **Finding closure:** F1 replaces the defining caller coordination.
            ## Design stress-test
            | Rule claimed | Main path | Riskiest other caller / timing | Result |
            | --- | --- | --- | --- |
            | Writes preserve order | toggle | open followed by immediate write | Held with one queue |
            ## Refutations
            """) + self.record("F1") + self.record("T1") + "## Remaining checks\nNone.\n")
        self.final_path.write_text(dedent("""\
            # Review
            ## Findings
            ### F1
            Split ownership across callers.
            ## Recommended design
            [F1] One owner with [T1] tradeoff; see the [definition](src/definition.txt#L1-L2).
            ## Validation
            Reproduced the failure and checked the replacement.
            """))

    def record(self, identifier):
        return (
            f"### {identifier}\n"
            "#### Defining evidence\n[Definition](../src/definition.txt#L1-L2).\n"
            "#### Attempted counterexample\nDelete parent and reuse ID.\n"
            "#### Observed result\n**reproduced & fixed**: failed on candidate, passed on replacement.\n"
            "#### Verdict\n**Decision:** retain.\n**Preconditions & uncovered cases:** None.\n"
        )

    def replace(self, path, old, new):
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1))

    def assert_failure(self, fragment, **kwargs):
        errors = GATE.check(self.root, **kwargs)
        self.assertTrue(any(fragment in error for error in errors), errors)

    def git(self, *args):
        result = subprocess.run(
            ["git", "--no-pager", "-C", str(self.root), *args],
            env=dict(os.environ, GIT_EDITOR="true"), capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def git_feature(self):
        self.git("init", "--quiet")
        self.git("config", "user.email", "fixture@example.com")
        self.git("config", "user.name", "Fixture")
        self.git("config", "core.hooksPath", "/dev/null")
        self.git("add", "src")
        self.git("commit", "--no-gpg-sign", "-m", "base")
        base = self.git("rev-parse", "HEAD")
        (self.root / "src/helper.txt").write_text("helper = 2\n")
        self.git("add", "src/helper.txt")
        self.git("commit", "--no-gpg-sign", "-m", "feature")
        commit = self.git("rev-parse", "HEAD")
        self.replace(self.project_path, "Source commit: working-tree", f"Source commit: {base}")
        self.capture_check(base, commit)
        return base, commit

    def capture_check(self, base, commit):
        result = self.cli('--commit', commit, '--base', base, '--run-check', sys.executable,
                          '-c', "from pathlib import Path; assert Path('src/helper.txt').read_text() == 'helper = 2\\n'; print('new value verified')")
        self.assertEqual(result.returncode, 0, result.stderr)
        name = result.stdout.split('Review check: ')[-1].strip()
        self.log_path.write_text(self.log_path.read_text().split('## Checks')[0] + '## Checks\n' + name)
        return self.log_path.parent / name

    def test_no_review_from_prose_or_changed_output(self):
        base, commit = self.git_feature()
        self.log_path.write_text(self.log_path.read_text().split('## Checks')[0] + '## Checks\nAll tests passed')
        self.assert_failure('successful --run-check', commit=commit)
        path = self.capture_check(base, commit)
        path.with_suffix('.log').write_text('different output')
        self.assert_failure('stale check', commit=commit)

    def test_successful_run_does_not_hide_another_missing_record(self):
        base, commit = self.git_feature()
        with self.log_path.open('a') as log:
            log.write('\ncheck-zzzz-missing.json\n')
        self.assert_failure('missing check record', commit=commit, base=base)

    def test_failed_run_cannot_accept_review(self):
        base, commit = self.git_feature()
        result = self.cli('--commit', commit, '--base', base, '--run-check', sys.executable,
                          '-c', "print('failed'); raise SystemExit(1)")
        self.assertEqual(result.returncode, 1)
        self.log_path.write_text(self.log_path.read_text().split('## Checks')[0] + '## Checks\n' + result.stdout)
        self.assert_failure('successful --run-check', commit=commit)

    def test_grouped_name_does_not_cover_both_operations(self):
        base, _ = self.git_feature()
        (self.root / 'src/api.rs').write_text('pub(crate) fn register() {}\nfn unregister() {}\n')
        self.git('add', 'src/api.rs')
        self.git('commit', '-m', 'Add operations')
        self.replace(self.log_path, '| mode |', '| register, unregister |')
        self.assert_failure('separate name audit row: register, unregister', commit='HEAD', base=base)

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, str(CHECKER), "--root", str(self.root), *args],
            capture_output=True, text=True,
        )

    def test_complete_review_passes(self):
        self.assertEqual(GATE.check(self.root), [])

    def test_cli_requires_pinned_final_review(self):
        result = self.cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn('requires --commit', result.stderr)

    def test_legacy_one_round_flag_is_accepted(self):
        base, commit = self.git_feature()
        self.assertEqual(self.cli('--one-round', '--commit', commit, '--base', base).returncode, 0)

    def test_missing_project_understanding_blocks_delivery(self):
        self.project_path.unlink()
        self.assert_failure("missing regular project research file")
        self.assertEqual(self.cli('--project-only').returncode, 1)

    def test_empty_project_understanding_blocks_delivery(self):
        self.project_path.write_text("")
        self.assert_failure("requires one Status: complete")
        self.assert_failure("Project structure")

    def test_blocked_or_duplicate_research_status_is_rejected(self):
        original = self.project_path.read_text()
        for replacement in ["Status: blocked", "Status: complete\nStatus: complete"]:
            with self.subTest(status=replacement):
                self.project_path.write_text(original.replace("Status: complete", replacement))
                self.assert_failure("requires one Status: complete")

    def test_each_research_section_is_required_and_populated(self):
        original = self.project_path.read_text()
        for name in GATE.PROJECT_SECTIONS:
            with self.subTest(section=name):
                body = dict(GATE.sections(original, 2))[name]
                self.project_path.write_text(original.replace(body, "", 1))
                self.assert_failure(f"requires one populated ## {name}")
        self.project_path.write_text(original)

    def test_research_requires_defining_links_not_just_headings(self):
        original = self.project_path.read_text()
        for name in GATE.PROJECT_SECTIONS[:3]:
            with self.subTest(section=name):
                body = dict(GATE.sections(original, 2))[name]
                self.project_path.write_text(original.replace(body, "Uncited assertion.", 1))
                self.assert_failure(f"{name}: requires a local defining file/line link")

    def test_research_checks_line_ranges(self):
        self.replace(self.project_path, "#L1-L2", "#L1-L999")
        self.assert_failure("citation line range is outside")

    def test_research_source_revision_is_required(self):
        self.replace(self.project_path, "Source commit: working-tree\n", "")
        self.assert_failure("requires one Source commit")

    def test_research_symlink_is_rejected(self):
        target = self.root / "other-research.md"
        self.project_path.rename(target)
        self.project_path.symlink_to(target)
        self.assert_failure("missing regular project research file")

    def test_fenced_research_does_not_satisfy_gate(self):
        self.project_path.write_text("```md\n" + self.project_path.read_text() + "```\n")
        self.assert_failure("requires one Status: complete")

    def test_project_only_is_a_separate_first_stage_gate(self):
        for path in [self.log_path, self.design_path, self.final_path]:
            path.unlink()
        self.assertEqual(GATE.check(self.root, project_only=True), [])
        result = self.cli("--project-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Project research gate passed", result.stdout)
        self.assert_failure("missing regular artifact file")

    def test_base_revision_must_match_project_understanding(self):
        base, commit = self.git_feature()
        self.assertEqual(GATE.check(self.root, commit=commit), [])
        self.replace(self.project_path, f"Source commit: {base}", f"Source commit: {commit}")
        self.assert_failure("Source commit must match pinned base", commit=commit)

    def test_research_links_are_validated_against_base_not_candidate(self):
        _, commit = self.git_feature()
        (self.root / "src/definition.txt").write_text("only one candidate line\n")
        self.git("add", "src/definition.txt")
        self.git("commit", "--amend", "--no-gpg-sign", "--no-edit")
        commit = self.git("rev-parse", "HEAD")
        self.assertEqual(GATE.check(self.root, commit=commit, project_only=True), [])
        self.assert_failure("citation line range is outside", commit=commit)

    def test_research_can_cite_a_file_deleted_by_feature(self):
        _, commit = self.git_feature()
        self.git("rm", "src/definition.txt")
        self.git("commit", "--amend", "--no-gpg-sign", "--no-edit")
        commit = self.git("rev-parse", "HEAD")
        self.assertEqual(GATE.check(self.root, commit=commit, project_only=True), [])

    def test_explicit_base_controls_research_and_coverage(self):
        base, _ = self.git_feature()
        (self.root / "src/intermediate.txt").write_text("intermediate\n")
        self.git("add", "src/intermediate.txt")
        self.git("commit", "--no-gpg-sign", "-m", "second feature step")
        commit = self.git("rev-parse", "HEAD")
        self.assert_failure("Source commit must match pinned base", commit=commit)
        errors = GATE.check(self.root, commit=commit, base=base)
        self.assertTrue(any("missing changed file" in error and "src/intermediate.txt" in error for error in errors), errors)
        self.replace(self.log_path, "## Concept map", "| src/intermediate.txt | [code](../src/intermediate.txt#L1) | Clean — independent constant |\n## Concept map")
        self.assert_failure('stale check', commit=commit, base=base)
        self.capture_check(base, commit)
        self.assertEqual(GATE.check(self.root, commit=commit, base=base), [])
        self.assertEqual(self.cli("--commit", commit, "--base", base).returncode, 0)

    def test_invalid_base_is_rejected(self):
        _, commit = self.git_feature()
        self.assert_failure("unable to resolve review base", commit=commit, base="missing-base")

    def test_cli_base_requires_commit(self):
        self.assertEqual(self.cli("--base", "HEAD").returncode, 2)

    def test_changed_files_are_not_exempted_by_draft_names(self):
        _, _ = self.git_feature()
        (self.root / "design-refactoring-example.md").write_text("example\n")
        self.git("add", "design-refactoring-example.md")
        self.git("commit", "--amend", "--no-gpg-sign", "--no-edit")
        commit = self.git("rev-parse", "HEAD")
        self.assert_failure("missing changed file from", commit=commit)
        self.assertTrue(any("design-refactoring-example.md" in error for error in GATE.check(self.root, commit=commit)))

    def test_dirty_tracked_tree_is_rejected_without_modifying_it(self):
        _, commit = self.git_feature()
        path = self.root / "src/helper.txt"
        path.write_text("user work\n")
        self.assert_failure("tracked files are modified", commit=commit)
        self.assertEqual(path.read_text(), "user work\n")

    def test_mismatched_head_is_rejected(self):
        base, commit = self.git_feature()
        self.git("checkout", "--detach", base)
        self.assert_failure("does not match reviewed commit", commit=commit)

    def test_review_sections_and_tables_are_required(self):
        originals = {path: path.read_text() for path in [self.log_path, self.design_path, self.final_path]}
        for path, names in [(self.log_path, GATE.REVIEW_FILES["log"]), (self.design_path, GATE.REVIEW_FILES["design"]), (self.final_path, GATE.FINAL_SECTIONS)]:
            for name in names:
                with self.subTest(file=path.name, section=name):
                    path.write_text(originals[path].replace(f"## {name}\n", f"## Missing {name}\n", 1))
                    self.assert_failure(f"requires one populated ## {name}")
                    path.write_text(originals[path])

    def test_coverage_and_concept_clean_verdicts_need_proof(self):
        self.replace(self.log_path, "Clean — one constant", "Clean")
        self.assert_failure("must cite an F# finding or 'Clean' with a brief justification")
        self.replace(self.log_path, "and its writers | F1", "and its writers | Clean")
        self.assert_failure("## Concept map row 1 verdict")

    def test_all_design_critique_axes_are_required(self):
        original = self.design_path.read_text()
        for axis in GATE.CRITIQUE_AXES:
            with self.subTest(axis=axis):
                self.design_path.write_text("\n".join(line for line in original.splitlines() if f"**{axis}:**" not in line))
                self.assert_failure(f"missing populated '{axis}' check")

    def test_clean_slate_table_is_required(self):
        self.replace(self.design_path, "| Preserve state | StateOwner | Mutation entry point | Replace caller coordination |", "No responsibility table.")
        self.assert_failure("requires a populated markdown table")

    def test_stress_test_must_use_another_caller_or_timing(self):
        self.replace(self.design_path, "open followed by immediate write", "toggle")
        self.assert_failure("must test a different caller or timing")

    def test_alternatives_must_cover_multiple_findings(self):
        self.replace(self.log_path, "### F1\nSplit ownership across callers.", "### F1\nSplit ownership.\n### F2\nScattered guards.\n### F3\nStale cache.")
        self.replace(self.design_path, "**Finding closure:** F1", "**Finding closure:** F1, F2, F3")
        self.replace(self.design_path, "## Remaining checks", self.record("F2") + self.record("F3") + "## Remaining checks")
        self.assert_failure("compare genuine alternatives for at least 2 major findings")
        self.replace(self.design_path, "Keep scattered updates for F1.", "Keep scattered updates for F1 and F2.")
        self.replace(self.design_path, "Move F1 into one complete operation.", "Move F1 and F2 into one complete operation.")
        self.assertEqual(GATE.check(self.root), [])

    def test_critique_must_account_for_each_finding(self):
        self.replace(self.log_path, "### F1\nSplit ownership across callers.", "### F1\nSplit ownership.\n### F2\nInverted dependency.")
        self.replace(self.design_path, "## Remaining checks", self.record("F2") + "## Remaining checks")
        self.assert_failure("missing finding-closure accounting")

    def test_refutations_require_observed_classification_and_preconditions(self):
        self.replace(self.design_path, "**reproduced & fixed**: failed on candidate, passed on replacement.", "Passed.")
        self.assert_failure("must classify evidence")
        self.replace(self.design_path, "**Preconditions & uncovered cases:** None.\n", "")
        self.assert_failure("must include Preconditions & uncovered cases")

    def test_final_claims_require_matching_refutations(self):
        self.replace(self.final_path, "[F1] One owner", "[F2] One owner")
        self.assert_failure("IDs lack refutations")

    def test_final_citation_ranges_are_checked(self):
        self.replace(self.final_path, "#L1-L2", "#L1-L999")
        self.assert_failure("citation line range is outside")

    def test_outside_root_and_remote_host_file_citations_are_rejected(self):
        for link in ["file://remote-host/src/definition.txt#L1", "../outside.txt#L1"]:
            with self.subTest(link=link):
                errors = []
                GATE.check_citations(f"[code]({link})", self.project_path, self.root, "research", errors)
                self.assertTrue(any("invalid citation file" in error for error in errors), errors)

    def test_final_sections_must_be_in_order(self):
        self.replace(self.final_path, "## Findings", "## Validation")
        self.assert_failure("specified order")

    def test_draft_checked_before_delivery_with_root_relative_citations(self):
        base, commit = self.git_feature()
        draft = self.log_path.parent / 'draft.md'
        self.final_path.rename(draft)
        args = ['--base', base, '--commit', commit]
        good = self.cli(*args, '--draft')
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertNotEqual(self.cli(*args).returncode, 0)
        draft.write_text(draft.read_text() + '\n[helper](src/helper.txt#L2)\n')
        self.assertIn('citation line range', self.cli(*args, '--draft').stderr)

    def test_no_findings_can_retain_existing_design(self):
        self.replace(self.log_path, "### F1\nSplit ownership across callers.", "No findings.")
        self.replace(self.log_path, "| F1 |", "| Clean — one owner |")
        self.design_path.write_text(dedent("""\
            Status: complete
            ## Precedents
            Existing design inspected.
            ## Alternatives
            No structural redesign required.
            ## Design
            Retain the existing complete owner.
            ## Design stress-test
            No structural redesign required.
            ## Refutations
            No surviving claims.
            ## Remaining checks
            None.
            """))
        self.final_path.write_text("## Findings\nNo findings.\n## Recommended design\nRetain existing design.\n## Validation\nTargeted checks passed.\n")
        self.assertEqual(GATE.check(self.root), [])


if __name__ == "__main__":
    unittest.main()

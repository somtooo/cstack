import importlib.util
from pathlib import Path
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location(
    "check_skills", Path(__file__).resolve().parents[1] / "scripts/check-skills.py"
)
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


class SkillLayoutTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "README.md").write_text("# Test collection\n")
        for name in checker.REQUIRED_SKILLS:
            folder = self.root / "skills" / name
            folder.mkdir(parents=True)
            (folder / "SKILL.md").write_text(
                f"---\nname: {name}\ndescription: A concrete skill for this operation.\n---\n\n# {name}\n"
            )
        self.entry = self.root / "skills/cstack/SKILL.md"
        self.installed = self.root / "SKILL.md"
        self.installed.write_text(self.entry.read_text() + "\n[Guide](skills/cstack/SKILL.md)\n")
        with self.entry.open("a") as output:
            for name in checker.ENTRY_SKILLS[1:]:
                output.write(f"\n[{name}](../{name}/SKILL.md)\n")
        plan = self.root / "skills/plan-feature/SKILL.md"
        with plan.open("a") as output:
            for name in checker.PLANNING_SKILLS:
                output.write(f"\n[{name}](../{name}/SKILL.md)\n")
        implementation = self.root / "skills/iterative-implementation/SKILL.md"
        with implementation.open("a") as output:
            for name in checker.IMPLEMENTATION_SKILLS:
                output.write(f"\n[{name}](../{name}/SKILL.md)\n")
        playbooks = self.root / "skills/cstack/playbooks"
        playbooks.mkdir()
        with self.entry.open("a") as output:
            for name in checker.PLAYBOOKS:
                (playbooks / name).write_text(f"# {name}\n")
                output.write(f"\n[{name}](playbooks/{name})\n")

    def errors(self):
        return checker.check(self.root)

    def test_complete_collection(self):
        self.assertEqual(self.errors(), [])

    def test_review_launch_preserves_the_conversations_and_separates_roles(self):
        skills = Path(__file__).resolve().parents[1] / 'skills'
        guide = (skills / 'iterative-implementation/references/slice-review.md').read_text()
        for option in ('--reader', '--advance', '--request', '--discuss', '--approve', '--outcome'):
            self.assertIn(option, guide)
        self.assertIn('Retries and rechecks inherit that choice', guide)
        review = (skills / 'design-review/SKILL.md').read_text()
        for role in ('naming', 'software-design', 'report'):
            self.assertIn(f'references/{role}.md', review)
        self.assertIn('both roles', review)
        self.assertIn('verified', (skills / 'iterative-implementation/references/implementation-record.md').read_text())
        for path in (skills / 'iterative-implementation/SKILL.md',
                     skills / 'taking-feedback/references/repair-review-prompt.md',
                     skills / 'iterative-implementation/references/slice-review.md'):
            self.assertNotIn('--mode plan', path.read_text())
            self.assertNotIn('--dangerously-skip-permissions', path.read_text())

    def test_global_install_loads_the_bundled_guide(self):
        self.installed.write_text(self.installed.read_text().replace('skills/cstack/', 'skills/how/'))
        self.assertIn('SKILL.md: link to the bundled Cstack guide', self.errors())

    def test_entry_is_discoverable_by_name(self):
        self.entry.write_text(self.entry.read_text().replace('name: cstack', 'name: cstack\ndisable-model-invocation: true'))
        self.assertIn('cstack: allow agents to discover the entry skill by name', self.errors())

    def test_missing_package(self):
        (self.root / "skills/plan-feature/SKILL.md").unlink()
        self.assertTrue(any("required skill package is missing" in error for error in self.errors()))

    def test_name_must_match_package(self):
        text = self.entry.read_text().replace("name: cstack", "name: another-name")
        self.entry.write_text(text)
        self.assertTrue(any("name must match" in error for error in self.errors()))

    def test_folded_description(self):
        text = self.entry.read_text().replace(
            "description: A concrete skill for this operation.",
            "description: >-\n  A concrete operation\n  with a folded description.",
        )
        self.entry.write_text(text)
        self.assertEqual(self.errors(), [])

    def test_missing_local_link(self):
        with self.entry.open("a") as output:
            output.write("\n[Missing](missing.md)\n")
        self.assertTrue(any("broken local link" in error for error in self.errors()))

    def test_global_checker_in_command_is_rejected(self):
        with self.entry.open("a") as output:
            output.write("\n```sh\npython3 ~/.agents/skills/design-review/check-design-review.py\n```\n")
        self.assertTrue(any("bundled script" in error for error in self.errors()))

    def test_external_local_path_is_rejected(self):
        with self.entry.open("a") as output:
            output.write("\n[Outside](../../../outside.md)\n")
        self.assertTrue(any("escapes the collection" in error for error in self.errors()))

    def test_code_examples_do_not_create_links(self):
        with self.entry.open("a") as output:
            output.write("\n```markdown\n[Example](missing-example.md)\n```\n")
        self.assertEqual(self.errors(), [])

    def test_inline_code_examples_do_not_create_links(self):
        with self.entry.open("a") as output:
            output.write("\n`[Example](missing-inline.md)` and ``[Example](missing-wide.md) with `a tick` ``\n")
        self.assertEqual(self.errors(), [])
        with self.entry.open("a") as output:
            output.write("\n`[Example](missing-inline.md)` and [Missing](missing-real.md)\n")
        errors = self.errors()
        self.assertTrue(any("missing-real.md" in error for error in errors))
        self.assertFalse(any("missing-inline.md" in error for error in errors))

    def test_missing_declared_route(self):
        self.entry.write_text(self.entry.read_text().replace("[plan-feature](../plan-feature/SKILL.md)", ""))
        self.assertTrue(any("no declared route to plan-feature" in error for error in self.errors()))

    def test_missing_supporting_package(self):
        (self.root / "skills/architect/SKILL.md").unlink()
        self.assertTrue(any("architect: required skill package is missing" in error for error in self.errors()))

    def test_unlinked_supporting_package(self):
        plan = self.root / "skills/plan-feature/SKILL.md"
        plan.write_text(plan.read_text().replace("[architect](../architect/SKILL.md)", ""))
        self.assertTrue(any("no linked path to supporting skill architect" in error for error in self.errors()))

    def test_supporting_skill_linked_through_reference(self):
        plan = self.root / "skills/plan-feature/SKILL.md"
        reference = plan.parent / "references/planning.md"
        reference.parent.mkdir()
        reference.write_text("[Architect](../../architect/SKILL.md)\n")
        plan.write_text(plan.read_text().replace(
            "[architect](../architect/SKILL.md)",
            "[Guide](references/planning.md)",
        ))
        self.assertEqual(self.errors(), [])

    def test_broken_link_in_shared_design_principles(self):
        references = self.root / "skills/design-review/references"
        references.mkdir()
        (references / "design-principles.md").write_text("[Missing](missing.md)\n")
        self.assertTrue(any("broken local link" in error for error in self.errors()))

    def test_unlinked_implementation_support(self):
        skill = self.root / "skills/iterative-implementation/SKILL.md"
        name = "principle-test-behavior-not-implementation"
        skill.write_text(skill.read_text().replace(f"[{name}](../{name}/SKILL.md)", ""))
        self.assertTrue(any(f"no linked path to supporting skill {name}" in error for error in self.errors()))

    def test_broken_link_in_implementation_reference(self):
        references = self.root / "skills/iterative-implementation/references"
        references.mkdir()
        (references / "implementation-record.md").write_text("[Missing](missing.md)\n")
        self.assertTrue(any("broken local link" in error for error in self.errors()))

    def test_missing_evaluation_playbook(self):
        (self.entry.parent / "playbooks/evaluation.md").unlink()
        self.assertIn("cstack: missing playbook evaluation.md", self.errors())

    def test_unlinked_evaluation_playbook(self):
        self.entry.write_text(self.entry.read_text().replace(
            "[evaluation.md](playbooks/evaluation.md)", "evaluation.md"
        ))
        self.assertIn("cstack: no link to playbook evaluation.md", self.errors())

    def test_unexpected_playbook(self):
        (self.root / "skills/cstack/playbooks/another-workflow.md").write_text("# Not requested\n")
        self.assertIn("cstack: unexpected playbook another-workflow.md", self.errors())


if __name__ == "__main__":
    unittest.main()

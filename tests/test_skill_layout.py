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
        with self.entry.open("a") as output:
            for name in checker.ENTRY_SKILLS[1:]:
                output.write(f"\n[{name}](../{name}/SKILL.md)\n")
        plan = self.root / "skills/plan-feature/SKILL.md"
        with plan.open("a") as output:
            for name in checker.PLANNING_SKILLS:
                output.write(f"\n[{name}](../{name}/SKILL.md)\n")
        playbooks = self.root / "skills/cstack/playbooks"
        playbooks.mkdir()
        (playbooks / "feature-delivery.md").write_text("# Feature delivery\n")

    def errors(self):
        return checker.check(self.root)

    def test_complete_collection(self):
        self.assertEqual(self.errors(), [])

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

    def test_external_local_path_is_rejected(self):
        with self.entry.open("a") as output:
            output.write("\n[Outside](../../../outside.md)\n")
        self.assertTrue(any("escapes the collection" in error for error in self.errors()))

    def test_code_examples_do_not_create_links(self):
        with self.entry.open("a") as output:
            output.write("\n```markdown\n[Example](missing-example.md)\n```\n")
        self.assertEqual(self.errors(), [])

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

    def test_only_requested_playbook(self):
        (self.root / "skills/cstack/playbooks/another-workflow.md").write_text("# Not requested\n")
        self.assertTrue(any("exactly the feature-delivery" in error for error in self.errors()))


if __name__ == "__main__":
    unittest.main()

"""Regression checks for authoritative workflows and bounded projections."""

import importlib.util
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "sync_agent_workflows", ROOT / "scripts/sync_agent_workflows.py"
)
workflows = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflows)


class WorkflowProjectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        shutil.copytree(ROOT / ".agents/skills", self.root / ".agents/skills")
        shutil.copytree(ROOT / ".cursor", self.root / ".cursor")

    def test_existing_projections_and_all_entry_links(self):
        self.assertEqual(workflows.sync(self.root), [])
        for action, name in workflows.WORKFLOWS.items():
            source = self.root / ".agents/skills" / name / "SKILL.md"
            for entry, link in [
                (
                    self.root / ".cursor/commands" / f"opsx-{action}.md",
                    f"../../.agents/skills/{name}/SKILL.md",
                ),
                (
                    self.root
                    / ".agents/skills"
                    / f"source-command-opsx-{action}/SKILL.md",
                    f"../{name}/SKILL.md",
                ),
            ]:
                self.assertIn(f"]({link})", entry.read_text())
                self.assertEqual((entry.parent / link).resolve(), source.resolve())

    def test_detects_drift_and_missing_entry_then_repairs(self):
        altered = self.root / ".cursor/skills/openspec-explore/SKILL.md"
        altered.write_text(altered.read_text() + "drift\n")
        missing = self.root / ".cursor/commands/opsx-apply.md"
        missing.unlink()
        self.assertEqual(len(workflows.sync(self.root)), 2)
        checked = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/sync_agent_workflows.py"),
                "--root",
                str(self.root),
                "--check",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(checked.returncode, 1)
        self.assertIn("drift", checked.stderr)
        self.assertFalse(missing.exists())
        self.assertEqual(len(workflows.sync(self.root, write=True)), 2)
        self.assertEqual(workflows.sync(self.root), [])

    def test_one_source_change_updates_copy_without_rewriting_source_or_product(self):
        source = self.root / ".agents/skills/openspec-explore/SKILL.md"
        content = source.read_text() + "\nNew canonical acceptance instruction.\n"
        source.write_text(content)
        product = self.root / "openspec/specs/fixture/spec.md"
        product.parent.mkdir(parents=True)
        product.write_text("product evidence must stay unchanged\n")
        self.assertEqual(
            workflows.sync(self.root), [".cursor/skills/openspec-explore/SKILL.md"]
        )
        workflows.sync(self.root, write=True)
        self.assertEqual(source.read_text(), content)
        self.assertEqual(product.read_text(), "product evidence must stay unchanged\n")
        copy = self.root / ".cursor/skills/openspec-explore/SKILL.md"
        self.assertIn("New canonical acceptance instruction.", copy.read_text())
        self.assertEqual(workflows.sync(self.root, write=True), [])

    def test_unknown_legacy_command_is_not_silently_removed(self):
        extra = self.root / ".cursor/commands/opsx-new.md"
        extra.write_text("unmanaged\n")
        with self.assertRaisesRegex(ValueError, "unmanaged"):
            workflows.sync(self.root, write=True)
        self.assertEqual(extra.read_text(), "unmanaged\n")

    def test_missing_canonical_and_wrong_name_fail_closed(self):
        source = self.root / ".agents/skills/openspec-explore/SKILL.md"
        original = source.read_text()
        source.write_text(original.replace("name: openspec-explore", "name: wrong"))
        with self.assertRaisesRegex(ValueError, "canonical name"):
            workflows.sync(self.root)
        source.unlink()
        with self.assertRaisesRegex(ValueError, "canonical skill set"):
            workflows.sync(self.root)

    def test_symlink_projection_cannot_escape_repository(self):
        target = self.root / ".cursor/commands/opsx-explore.md"
        target.unlink()
        outside = self.root / "outside.txt"
        outside.write_text("untouched")
        target.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "symlink"):
            workflows.sync(self.root, write=True)
        self.assertEqual(outside.read_text(), "untouched")


if __name__ == "__main__":
    unittest.main()

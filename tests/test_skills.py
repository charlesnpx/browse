from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from browse.skills import bundle_dir, delegated_result, install_skills


class SkillInstallTest(unittest.TestCase):
    @mock.patch("browse.skills.Path.home")
    def test_install_skills_copies_claude_codex_and_agy_assets(self, mock_home):
        with tempfile.TemporaryDirectory() as tmpdir:
            home = Path(tmpdir) / "home"
            codex_home = Path(tmpdir) / "codex"
            home.mkdir(parents=True, exist_ok=True)
            codex_home.mkdir(parents=True, exist_ok=True)

            mock_home.return_value = home

            with mock.patch.dict(os.environ, {"CODEX_HOME": str(codex_home)}, clear=False):
                installed = install_skills()

            self.assertEqual(len(installed), 3)
            self.assertTrue((home / ".claude" / "skills" / "browse" / "SKILL.md").exists())
            self.assertTrue((codex_home / "skills" / "browse" / "SKILL.md").exists())
            self.assertTrue((home / ".gemini" / "config" / "skills" / "browse" / "SKILL.md").exists())

    def test_install_root_stages_under_supplied_home(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            stage = Path(tmpdir) / "stage"

            installed = install_skills(install_root=str(stage))

            self.assertEqual(len(installed), 3)
            self.assertTrue((stage / ".claude" / "skills" / "browse" / "SKILL.md").exists())
            self.assertTrue((stage / ".codex" / "skills" / "browse" / "SKILL.md").exists())
            self.assertTrue((stage / ".gemini" / "config" / "skills" / "browse" / "SKILL.md").exists())

    def test_agy_skill_frontmatter_has_only_name_and_description(self):
        text = (bundle_dir() / "agy" / "SKILL.md").read_text(encoding="utf-8")
        parts = text.split("---\n", 2)
        self.assertEqual(len(parts), 3)
        self.assertEqual(parts[0], "")
        meta = {}
        for line in parts[1].splitlines():
            if line and not line[0].isspace():
                key, _, value = line.partition(":")
                meta[key] = value.strip()
        self.assertEqual(sorted(meta), ["description", "name"])
        self.assertEqual(meta["name"], "browse")
        self.assertTrue(meta["description"])

    def test_plan_lists_the_same_files_install_reports(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            stage = str(Path(tmpdir) / "stage")
            planned = delegated_result("plan", install_root=stage)
            installed = delegated_result("install", perform=True, install_root=stage)
            for target in ("claude", "codex", "agy"):
                self.assertEqual(
                    [f["path"] for f in planned["targets"][target]["files"]],
                    [f["path"] for f in installed["targets"][target]["files"]],
                )

    def test_uninstall_lists_the_files_install_reported(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            stage = str(Path(tmpdir) / "stage")
            installed = delegated_result("install", perform=True, install_root=stage)
            uninstalled = delegated_result("uninstall", perform=True, install_root=stage)
            repeated = delegated_result("uninstall", perform=True, install_root=stage)
            for target in ("claude", "codex", "agy"):
                expected = [f["path"] for f in installed["targets"][target]["files"]]
                self.assertEqual([f["path"] for f in uninstalled["targets"][target]["files"]], expected)
                self.assertEqual([f["path"] for f in repeated["targets"][target]["files"]], expected)
                for path in expected:
                    self.assertFalse(Path(path).exists())

    def test_delegated_result_accepts_tools_target_without_files(self):
        result = delegated_result("plan", "tools")

        self.assertEqual(result["targets"], {"tools": {"files": []}})


if __name__ == "__main__":
    unittest.main()

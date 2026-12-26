"""All mutation tests run on disposable copies of the fictional data."""
from contextlib import redirect_stdout
from datetime import date
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import brain


class StarterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / "offline demo"
        shutil.copytree(brain.HOME / "examples", self.root)
        # A real offline install also has entry points outside the demo tree.
        for name in ("AGENTS.md", "README.md", "shared/start-here.md", "shared/recovery.md",
                     "shared/activity-log.md", "docs/AI-DEPLOY.md", "shared/project-template.md",
                     "shared/handoff-template.md", "shared/lesson-template.md", "tools/brain.py", "tools/queries.py",
                     "tools/distill.py", "tools/assessment.py", "tools/audit.py"):
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("# Test entry\n", encoding="utf-8")
        self.card = self.root / "shared/projects/paper-boats.md"
        self.task = next(self.root.glob("ai/*/work/handoffs/*.md"))
        self.note = next(self.root.glob("ai/*/memory/entries/*.md"))
        self.source = self.root / "shared/notes/second.md"

    def replace(self, path, old, new):
        data = brain.text(path)
        self.assertIn(old, data)
        path.write_text(data.replace(old, new), encoding="utf-8")

    def invoke(self, *args, expected=0):
        buf = io.StringIO()
        with patch.object(sys, "argv", ["brain", "--root", str(self.root), *args]), redirect_stdout(buf):
            result = brain.cli()
        self.assertEqual(expected, result, buf.getvalue())
        return json.loads(buf.getvalue())

    def test_install_and_missing_guide(self):
        self.assertEqual(self.invoke("check")["projects"], 1)
        (self.root / "AGENTS.md").unlink()
        self.assertEqual(self.invoke("check", expected=1)["error"], "incomplete_install")

    def test_aliases_and_fullwidth(self):
        for q in ("纸船展第2版", "Paper Boats VERSION 2", "纸船 v２", "PAPER-BOATS v2"):
            self.assertEqual(self.invoke("find", q)["path"], "shared/notes/second.md")

    def test_scope(self):
        for q in ("another project v2", "not paper boats", "不要纸船展第2版", "boats", "第2版"):
            self.assertEqual(self.invoke("find", q)["status"], "clarify_project")

    def test_material_and_exclusion(self):
        self.assertEqual(self.invoke("find", "纸船", "--material", "清单", "--exclude", "1")["version"], 2)
        self.assertEqual(self.invoke("find", "纸船 v1")["status"], "unverified")
        self.assertEqual(self.invoke("find", "纸船 v2", "--material", "地图")["status"], "unverified")
        self.assertNotIn("path", self.invoke("find", "纸船 v2", "--exclude", "2"))
        self.assertNotIn("path", self.invoke("find", "纸船", "--exclude", "2"))

    def test_ambiguous_alias(self):
        other = self.card.with_name("other.md")
        shutil.copyfile(self.card, other)
        self.replace(other, "项目ID：paper-boats", "项目ID：other")
        self.assertEqual(self.invoke("check", expected=1)["error"], "ambiguous_alias")

    def test_due_today(self):
        self.replace(self.card, "2099-02-01", date.today().isoformat())
        self.assertEqual(self.invoke("find", "Paper Boats")["status"], "review_due")
        self.assertIsNone(self.invoke("resume")["selected"])
        self.assertEqual(self.invoke("review")["projects_due"], 1)

    def test_bad_date(self):
        self.replace(self.card, "2099-02-01", "2027-02-30")
        self.invoke("check", expected=1)

    def test_archived(self):
        self.replace(self.card, "active", "archived")
        self.assertNotIn("path", self.invoke("find", "纸船 v2"))
        self.invoke("resume", expected=1)

    def test_tasks(self):
        self.assertEqual(self.invoke("resume")["selected"], self.task.relative_to(self.root).as_posix())
        other = self.task.with_name("other.md")
        shutil.copyfile(self.task, other)
        self.replace(other, self.task.stem, other.stem)
        self.assertIsNone(self.invoke("resume")["selected"])
        self.assertTrue(self.invoke("resume", "--task", other.stem)["selected"])
        self.replace(other, "状态：阻塞", "状态：已完成")
        self.replace(self.task, "状态：阻塞", "状态：已移交")
        for command in ("check", "resume"):
            self.assertEqual(self.invoke(command, expected=1)["error"], "handoff_missing_successor")
        self.replace(self.task, "状态：已移交", "状态：已完成")
        self.assertFalse(self.invoke("resume")["options"])

    def test_wrong_owner(self):
        self.replace(self.task, "负责人：demo", "负责人：another")
        self.invoke("resume", expected=1)

    def test_missing_source(self):
        self.source.unlink()
        self.invoke("resume", expected=1)
        self.invoke("check", expected=1)

    def test_scope_escape(self):
        self.replace(self.card, "../notes/second.md", "../../../outside.md")
        outside = self.base / "outside.md"
        outside.write_text("outside", encoding="utf-8")
        self.assertEqual(self.invoke("find", "纸船 v2", expected=1)["error"], "outside_root")

    def test_conflict_changed_source_and_archive(self):
        digest = brain.sha256(self.source.read_bytes()).hexdigest()
        self.replace(self.note, "状态：候选", "状态：已确认\n- 复核日期：2025-02-01\n"
                     "- 下次审查：2099-02-01\n- 复核者：demo\n- 来源摘要：" + digest)
        self.assertFalse(self.invoke("review")["pending"])
        other = self.note.with_name("other.md")
        shutil.copyfile(self.note, other)
        self.replace(other, "记录ID：spacing", "记录ID：other")
        self.replace(other, "先测量再决定间距", "直接布置")
        self.assertEqual(self.invoke("review")["review_counts"], {"conflict": 2})
        self.replace(other, "状态：已确认", "状态：已替代")
        self.source.write_text("new", encoding="utf-8")
        self.assertEqual(self.invoke("review")["review_counts"], {"source_changed": 1})

    def test_pending_across_weeks(self):
        for when in ("2025-02-02", "2025-02-09", "2025-02-16"):
            self.assertEqual(self.invoke("--as-of", when, "review")["review_counts"], {"候选": 1})

    def test_restore(self):
        manifest = self.base / "manifest.json"
        manifest.write_text(json.dumps(self.invoke("manifest")), encoding="utf-8")
        self.invoke("verify", str(manifest))
        extra = self.root / "unexpected"
        extra.write_bytes(b"x")
        self.invoke("verify", str(manifest), expected=1)
        extra.unlink()
        self.source.write_bytes(self.source.read_bytes()+b"\r\n")
        self.invoke("verify", str(manifest), expected=1)
        self.source.unlink()
        self.invoke("verify", str(manifest), expected=1)

    def test_blank_guard(self):
        p = self.base / "empty"
        p.write_bytes(b"")
        with patch.object(brain, "FILES", {"a"}), patch.object(brain, "BLANK", {"a": brain.sha256(b"").hexdigest()}):
            brain.check_blank({"a": p})
            with self.assertRaises(ValueError):
                brain.check_blank({"a": p, "extra": p})
            p.write_bytes(b"not blank")
            with self.assertRaises(ValueError):
                brain.check_blank({"a": p})


if __name__ == "__main__":
    unittest.main()

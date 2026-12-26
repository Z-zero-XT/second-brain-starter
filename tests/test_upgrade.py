"""Synthetic scenarios. All user-like data is confined to temporary test copies."""
from datetime import date
from hashlib import sha256
import json
import unittest

import test_brain
import audit
import brain
import distill


class UpgradeTests(unittest.TestCase):
    setUp = test_brain.StarterTests.setUp
    invoke = test_brain.StarterTests.invoke
    replace = test_brain.StarterTests.replace

    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value.encode())

    def append(self, path, line):
        self.write(path, brain.text(path) + "\n" + line + "\n")

    def successor(self, owner="relay"):
        self.append(self.root/"ai/README.md", f"| Relay | ai/{owner}/ | 交接 |")
        path = self.root/f"ai/{owner}/work/handoffs"/self.task.name
        self.write(path, brain.text(self.task).replace("负责人：demo", "负责人："+owner))
        self.append(path, f"- 上一份：[接手](../../../demo/work/handoffs/{self.task.name})")
        return path

    def test_interrupted_transfer(self):
        self.replace(self.task, "状态：阻塞", "状态：已移交")
        for args in (("check",), ("resume",), ("resume", "--task", self.task.stem), ("review",)):
            self.assertEqual(self.invoke(*args, expected=1)["error"], "handoff_missing_successor")

    def test_chain_and_pointer(self):
        path = self.successor()
        self.invoke("check", expected=1)
        self.replace(self.task, "状态：阻塞", "状态：已移交")
        rel = path.relative_to(self.root).as_posix()
        self.append(self.card, f"- 在办任务：[{path.stem}](../../{rel})")
        self.assertEqual(self.invoke("resume")["selected"], rel)
        self.replace(self.card, "/relay/", "/demo/")
        self.assertEqual(self.invoke("check", expected=1)["error"], "stale_task_pointer")

    def test_fork_and_cycle(self):
        path = self.successor()
        self.replace(self.task, "状态：阻塞", "状态：已移交")
        other = self.successor("branch")
        self.assertEqual(self.invoke("resume", expected=1)["error"], "handoff_fork")
        other.unlink()
        self.replace(path, "状态：阻塞", "状态：已移交")
        self.append(self.task, f"- 上一份：[前任](../../../relay/work/handoffs/{path.name})")
        self.assertEqual(self.invoke("resume", expected=1)["error"], "handoff_cycle")

    def test_disconnected_duplicate_and_wrong_id(self):
        path = self.successor()
        self.write(path, brain.text(path).split("- 上一份：")[0])
        self.assertEqual(self.invoke("check", expected=1)["error"], "duplicate_task")
        new = path.with_name("different.md")
        self.write(new, brain.text(path).replace(self.task.stem, new.stem))
        path.unlink()
        self.append(new, f"- 上一份：[前任](../../../demo/work/handoffs/{self.task.name})")
        self.assertEqual(self.invoke("resume", expected=1)["error"], "handoff_mismatch")

    def test_chinese_versions_and_scoped_negation(self):
        for q in ("纸船展第二版", "只要纸船展第2版清单，不要第1版", "不要第一版，只看纸船展第二版清单",
                  "纸船展第二版清单就行，第一版不要", "只看纸船第２版，别给我第1版",
                  "Paper Boats v2, exclude v1", "只要纸船展第2版清单不要第一版",
                  "我想要纸船展第二版的清单", "Paper Boats version 2 checklist"):
            with self.subTest(q=q):
                self.assertEqual(self.invoke("find", q).get("path"), "shared/notes/second.md")
        for q in ("纸船展第二版，不要第二版", "不要纸船展，我要第二版", "其他项目纸船展第2版",
                  "纸船展第2版，别给我清单", "不要纸船展第一版，第二版", "Paper Boats version 2 not v2"):
            self.assertNotIn("path", self.invoke("find", q))

    def test_multiversion_without_unverified_links(self):
        q = "除了纸船展第一版清单，我还要第二版清单"
        partial = self.invoke("find", q)
        self.assertEqual(partial["status"], "partial")
        self.assertNotIn("first.md", str(partial))
        self.replace(self.card, "待核验", "已核实")
        self.assertEqual([r["version"] for r in self.invoke("find", q)["items"]], [1, 2])
        self.assertEqual(self.invoke("find", "纸船展第二版，但改查第一版")["version"], 1)
        for n, label in ((10, "十"), (11, "十一"), (23, "二十三"), (102, "一百零二")):
            self.assertEqual(brain.parse(f"蓝帆第{label}版", {"蓝帆":"blue"}, set())[1], [(n, None)])

    def test_other_project_denial(self):
        other = self.card.with_name("kites.md")
        self.write(other, "# 风筝\n- 项目ID：kites\n- 状态：active\n- 更新时间：2025-02-01\n- 下次审查：2099-01-01")
        self.append(self.root/"shared/README.md", "| 风筝 | [卡片](projects/kites.md) |")
        for q in ("风筝第2版清单", "不要纸船展，查风筝第二版", "纸船展和风筝第2版"):
            self.assertNotIn("path", self.invoke("find", q))

    def test_priority_markers_ignore_quotes_and_logs(self):
        self.append(self.card, "- 纠错：改用短杆\n- 用户决定：换底座\n- 重要阻塞：缺少纸张\n"
                    "- 纠错：改用短杆\n> 纠错：引用\n~~~\n纠错：代码\n~~~")
        self.write(self.root/"ai/demo/work/draft.md", "纠错：未批准的材料")
        self.write(self.root/"shared/ai-context/private.md", "纠错：不可用")
        report = self.invoke("review")
        self.assertEqual(report["unprocessed_candidates"], 4)
        self.assertEqual(report["queue"][0]["kind"], "纠错")
        self.assertNotIn("底座", str(report))
        self.assertNotIn("queue", self.invoke("review", "--summary"))

    def decide(self, item, decision):
        path = self.root/"shared/decisions.json"
        rows = json.loads(brain.text(path)) if path.exists() else []
        rows.append(dict(id=item["id"], revision=item["revision"], decision=decision, reason="原件复核"))
        self.write(path, json.dumps(rows))

    def test_versioned_marker_and_reopening(self):
        self.append(self.card, "- 纠错：改用短杆")
        first = self.invoke("review")["queue"][0]
        self.decide(first, "deferred")
        self.assertTrue(self.invoke("--as-of", "2025-03-01", "review")["queue"][0]["deferred"])
        self.decide(first, "linked")
        self.assertEqual(self.invoke("review")["processed_candidates"], 1)
        self.append(self.card, "补充来源")
        again = self.invoke("review")["queue"][0]
        self.assertEqual(first["id"], again["id"])
        self.assertNotEqual(first["revision"], again["revision"])
        self.decide(first, "completed")
        self.assertEqual(self.invoke("review", expected=1)["error"], "duplicate_decision")

    def test_candidate_origin_also_invalidates_decision(self):
        candidate, = self.invoke("review")["queue"]
        self.decide(candidate, "rejected")
        self.assertFalse(self.invoke("review")["pending"])
        self.append(self.source, "材料已修正")
        self.assertTrue(self.invoke("review")["pending"])

    def test_long_paragraph_at_each_offset(self):
        for n in (1001, 1500, 3000, 10000):
            for i in (0, n//2, n-6):
                value = "帆"*i+"重要阻塞：暂停"+"浪"*(n-i-6)
                self.assertEqual(len(distill.compact(value)), n)
                self.write(self.root/"shared/memories/event.md", value)
                report = self.invoke("review")
                marker = report["queue"][0]
                self.assertEqual((marker["kind"], marker["sources"][0]["start"]), ("重要阻塞", i))
                self.assertEqual(report["scan"]["split"], 1)
                self.assertEqual(report["scan"]["unchecked"], 0)

    def test_cross_batch_similarity_and_pagination(self):
        words = [sha256(str(i).encode()).hexdigest() for i in range(805)]
        self.write(self.root/"shared/memories/first.md", "\n".join(words))
        self.write(self.root/"shared/memories/next.md", words[0]+"\n"+words[804])
        self.append(self.card, "\n".join(f"用户决定：方案{i}" for i in range(14)))
        r = self.invoke("review")
        self.assertEqual(r["scan"]["batches"], 2)
        self.assertEqual(r["queue_counts"]["similar"], 2)
        rows = r["queue"] + self.invoke("review", "--page", "2")["queue"]
        self.assertEqual(len({row["id"] for row in rows}), r["unprocessed_candidates"])
        self.invoke("review", "--page", "0", expected=1)

    def confirm(self):
        self.replace(self.note, "状态：候选", "状态：已确认")
        self.append(self.note, "- 复核日期：2025-03-02\n- 下次审查：2099-02-01\n- 复核者：demo\n"
                    "- 来源摘要："+distill.fingerprint(self.source))

    def test_recall_and_correction_evidence(self):
        query = ("recall", "间距", "--owner", "demo", "--project", "纸船展")
        self.assertFalse(self.invoke(*query)["matches"])
        self.confirm()
        self.assertEqual(len(self.invoke(*query)["matches"]), 1)
        self.append(self.note, "- 类型：纠错")
        self.assertFalse(self.invoke(*query)["matches"])
        issue, = self.invoke("review")["queue"]
        self.assertEqual(issue["kind"], "retest_needed")
        self.decide(issue, "completed")
        self.assertEqual(self.invoke("review")["unprocessed_candidates"], 1)
        proof = self.source.with_name("retest.md")
        self.write(proof, "测试两组长度，间距符合约束")
        self.append(self.note, "- 复测日期：2025-03-01\n- 复测结果：通过\n"
                    "- 复测依据：[结果](../../../../shared/notes/retest.md)\n- 复测摘要："+distill.fingerprint(proof))
        self.assertTrue(self.invoke(*query)["matches"])
        self.append(proof, "新结果")
        self.assertFalse(self.invoke(*query)["matches"])
        self.invoke("recall", "间距", "--owner", "unknown", "--project", "纸船", expected=1)

    def test_recall_does_not_select_expired_or_changed(self):
        query = ("recall", "展桌", "--owner", "demo", "--project", "Paper Boats")
        self.confirm()
        self.assertTrue(self.invoke(*query)["matches"])
        self.assertFalse(self.invoke("--as-of", "2099-02-01", *query)["matches"])
        self.append(self.source, "新原件")
        self.assertFalse(self.invoke(*query)["matches"])
        self.assertIn("source_changed", self.invoke("review")["queue_counts"])

    def test_quality_requires_current_evidence(self):
        report = self.invoke("quality", "--items")
        self.assertIsNone(report["total"])
        self.assertNotIn("sample", self.invoke("quality"))
        self.assertEqual(report["sample"], self.invoke("quality", "--items")["sample"])
        self.decide(self.invoke("review")["queue"][0], "linked")
        report = self.invoke("quality", "--items")
        observed = self.base/"proof.jsonl"
        pointers = self.base/"review.json"
        rows = [dict(item=k, observed="test fixture "+k, date=date.today().isoformat(), reviewer="tester",
                     result="pass", session="one", mode="offline", exercise="round", model="fictional",
                     snapshot=report["snapshot"]) for k in report["missing"]]

        def save():
            self.write(observed, "\n".join(map(json.dumps, rows)))
            self.write(pointers, json.dumps([dict(file=observed.name, line=i+1, sha256=distill.fingerprint(observed))
                                           for i in range(len(rows))]))
        save()
        args = ("quality", "--evidence", str(pointers))
        self.assertEqual(self.invoke(*args)["total"], 100)
        rows[10]["session"] = "other"
        save()
        self.assertEqual(self.invoke(*args, expected=1)["error"], "mixed_handoff_sessions")
        rows[10]["session"] = "one"
        rows.append(rows[0])
        save()
        self.assertEqual(self.invoke(*args, expected=1)["error"], "stale_or_duplicate_evidence")
        rows.pop()
        save()
        self.append(observed, "changed")
        self.invoke(*args, expected=1)
        save()
        self.append(self.card, "新版本")
        self.invoke(*args, expected=1)

    def test_roundtrip_without_running_restored_scripts(self):
        self.write(self.root/"tools/brain.py", "raise RuntimeError('must not run')")
        data = self.invoke("manifest", "--functional")
        manifest = self.base/"proof.json"
        self.write(manifest, json.dumps(data))
        self.assertEqual(self.invoke("verify", str(manifest))["functional"], data["functional"])
        self.assertEqual(self.invoke("rehearse")["functional"]["tasks"], 1)
        self.assertGreaterEqual(data["functional"]["queries"], 3)
        data["functional"]["queries"] += 1
        self.write(manifest, json.dumps(data))
        self.invoke("verify", str(manifest), expected=1)

    def test_privacy_check_redacts_findings(self):
        for token in ("api_"+"key="+("Z"*19), "user"+"@"+"example.net", "K"+":/local/file", "ghp_"+"Q"*24):
            self.write(self.card, token)
            with self.assertRaisesRegex(ValueError, "^possible_private_material$"):
                audit.privacy({"guide.md": self.card})

    def test_activity_diff_and_owner(self):
        path = "ai/demo/activity/2025-02-01.md"
        row = "| 09:30 | SB-20250201-demo-01 | demo | 修改 | AGENTS.md | 已核对 | PR |\n"
        old = {path:"# log\n", "AGENTS.md":""}
        new = {path:old[path]+row, "AGENTS.md":""}
        self.assertEqual(audit.check_changes(old, new, {"demo"})["important_changes"], 1)
        with self.assertRaisesRegex(ValueError, "missing_activity_coverage"):
            audit.check_changes(old, dict(new, **{"README.md":""}), {"demo"})
        with self.assertRaisesRegex(ValueError, "activity_not_append_only"):
            audit.check_changes(old, {path:row}, {"demo"})
        with self.assertRaisesRegex(ValueError, "invalid_activity_row"):
            audit.check_changes(old, {path:old[path]+row.replace("| demo |", "| other |")}, {"demo"})
        with self.assertRaisesRegex(ValueError, "missing_activity_coverage"):
            audit.check_changes({"ai/other/draft.md":""}, {path:row.replace("修改", "删除")
                                .replace("AGENTS.md", "ai/other/draft.md")}, {"demo", "other"})


if __name__ == "__main__":
    unittest.main()

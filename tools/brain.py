"""Read-only, offline checks for the Markdown starter. Python 3.10+."""
import argparse
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import shutil
import tempfile
import unicodedata
from urllib.parse import unquote, urlsplit

from queries import normal, parse
from distill import READS, digest, fingerprint, payload, queue
from audit import privacy, compare_git, entries
from assessment import quality

HOME = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\[[^\]]*\]\(([^)\n]+)\)")
KEY = re.compile(r"^- ([^:：\n]+)[:：][ \t]*(.*)$", re.M)
SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
# Normalised fingerprints of the published, blank forms. Never regenerate on user data.
BLANK = {'ai/README.md': '514bdf52bfccd958509f40ea9d6aebfc38c64cc0cbb80052bb7e80bdfee5dfa5',
 'ai/activity-log-template.md': '73759c8ee7c3e645fcfd58ea86d38876913644368e68dc20cbdf7a3243c38041',
 'ai/agent-template.md': 'b5ae23facbb45c24a8ce080dc1b87e97185f116258501c6ba954da7acc8eed8f',
 'examples/ai/README.md': '2ded7e78e0d7eec29e37c1f60829d43663b74d4c5edd000300de3b2a2244eacb',
 'examples/ai/demo/memory/entries/spacing.md': 'fc5a24d3ff1fb04b10db07790fb9cd2025f99afba0e360eff88162d66c6c6f5d',
 'examples/ai/demo/work/handoffs/SB-20250201-demo-01.md': 'af6b523272c9d0a39234ea76b6b7ac0f7b17617a3d0c574fe312408d0ac2b12d',
 'examples/shared/README.md': 'bb6df17d592fbd286faf40e2eb95cb6b0625c4c2e00cdbc991783edd9ee00fb6',
 'examples/shared/notes/first.md': '48a55fce40d224ff877edd835dfc2edd3f84382a5648d1bb34d35e6fba746c13',
 'examples/shared/notes/second.md': 'ccfe613da255f5cab522e4376aa152e8735f74fc4f28d4d8aa60064b1025dbdf',
 'examples/shared/projects/paper-boats.md': '6c4ef4f16ab3c0fd5c06e5748b77d5b2777cb53ff5c34f46f8fcb5b526f1fa84',
 'shared/README.md': 'cfb8bc6b6a5a488bb4f1af95a38babe66e273ecaa87a8b052267a2a596be4546',
 'shared/activity-log.md': '74ddc6a0a555c27e4eab0c660766f8d594e6dc9d84b601ad2ade684086f9be26',
 'shared/ai-context/00-profile.md': 'a117a240102e46f4ae465c3f425eaa5e57e1ab6af5c13f9745a43e3a506aab5d',
 'shared/ai-context/01-current-focus.md': '3ba703a542348d4bd94e4c845a8985daf643fb3b19c79d6a5c0f2e72adace0b4',
 'shared/ai-context/02-preferences.md': '5263d142e11477be515ed56d4276fe160d0769423ed4e2655477de3ced2a8678',
 'shared/ai-context/README.md': 'e1b8e07e0940935a2dbbdefb70fe6d8c9a5ace39b3250e13aa243bce1fdfb1e9',
 'shared/ai-context/prompt-header.md': '7d50c2c481ee193878d827184a8c958c609dbfa580ffbc35d46bfc63cbdbde98',
 'shared/decisions.json': '37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570',
 'shared/handoff-template.md': '5b330dea81547543627bca4c245ede1f69c006bacac78f89ffc9274ae5e0c5b1',
 'shared/lesson-template.md': '5cdf514d3f6648bf0e5bff4a22c6b0c98f67f651420ac3dfabe9c02da1150a28',
 'shared/project-template.md': 'df008042f0dda22d7f68e138625665b16a2d89c93cd3c2567bde68247e256ceb',
 'shared/projects/README.md': '94634c59d3f5312fff12a37a254b0fd19fa7c28b5d254a9354800481e3c0f7f3'}
FILES = ['.github/workflows/starter-check.yml',
 '.gitignore',
 'AGENTS.md',
 'LICENSE',
 'README.md',
 'ai/README.md',
 'ai/activity-log-template.md',
 'ai/agent-template.md',
 'docs/AI-DEPLOY.md',
 'docs/BUILD-STORY.md',
 'docs/GOVERNANCE.md',
 'docs/SETUP.md',
 'docs/TOOLS.md',
 'docs/weekly.yml',
 'examples/ai/README.md',
 'examples/ai/demo/memory/entries/spacing.md',
 'examples/ai/demo/work/handoffs/SB-20250201-demo-01.md',
 'examples/shared/README.md',
 'examples/shared/notes/first.md',
 'examples/shared/notes/second.md',
 'examples/shared/projects/paper-boats.md',
 'shared/README.md',
 'shared/activity-log.md',
 'shared/ai-context/00-profile.md',
 'shared/ai-context/01-current-focus.md',
 'shared/ai-context/02-preferences.md',
 'shared/ai-context/README.md',
 'shared/ai-context/prompt-header.md',
 'shared/decisions.json',
 'shared/handoff-template.md',
 'shared/lesson-template.md',
 'shared/project-template.md',
 'shared/projects/README.md',
 'shared/recovery.md',
 'shared/start-here.md',
 'tests/test_brain.py',
 'tests/test_upgrade.py',
 'tools/assessment.py',
 'tools/audit.py',
 'tools/brain.py',
 'tools/distill.py',
 'tools/queries.py']


def require(condition, code):
    if not condition:
        raise ValueError(code)


def text(p):
    return payload(p).decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")


def fields(p, required):
    pairs = [(k, v) for k, v in KEY.findall(text(p))
             if k.strip() not in {"在办任务", "用户决定", "重要决定", "纠错", "重要阻塞"}]
    data = {k.strip(): v.strip() for k, v in pairs}
    require(len(pairs) == len(data), "duplicate_field")
    require(all(data.get(k) for k in required.split()), "missing_field")
    return data


def local(root, base, href):
    url = urlsplit(href)
    require(not (url.scheme or url.netloc or url.query), "local_link_required")
    raw = unquote(url.path)
    require(raw and not raw.startswith("/") and "\\" not in raw and ":" not in raw, "unsafe_path")
    parts = list(base.relative_to(root).parts)
    for part in raw.split("/"):
        if part == "..":
            require(parts, "outside_root")
            parts.pop()
        elif part not in ("", "."):
            require(part.casefold() != ".git", "unsafe_path")
            parts.append(part)
    dest = root.joinpath(*parts)
    require(dest.resolve().is_relative_to(root) and dest.resolve() == dest, "unsafe_path")
    require(dest.is_file(), "missing_file")
    return dest


def target(root, page, link):
    m = LINK.fullmatch(link)
    require(m, "expected_markdown_link")
    return local(root, page.parent, m[1])


def inventory(root):
    # Never follow directory links, including Windows junctions.
    todo = [root]
    paths = {}
    seen = set()
    while todo:
        folder = todo.pop()
        for p in folder.iterdir():
            if p.name == ".git" and folder == root:
                continue
            require(not p.is_symlink() and not getattr(p, "is_junction", lambda: False)()
                    and p.resolve(strict=True) == p, "unsafe_link")
            rel = p.relative_to(root).as_posix()
            key = unicodedata.normalize("NFC", rel).casefold()
            require(key not in seen, "case_collision")
            seen.add(key)
            if p.is_dir():
                todo.append(p)
            else:
                require(p.is_file(), "non_regular_file")
                paths[rel] = p
    return paths


def check_blank(paths):
    require(set(paths) == set(FILES), "unexpected_or_missing_template_file")
    for path, expected in BLANK.items():
        require(sha256(text(paths[path]).encode()).hexdigest() == expected, "nonblank_template")


def check_links(root, files):
    for name, page in files.items():
        if not name.endswith(".md"):
            continue
        for href in LINK.findall(text(page)):
            if href.startswith(("#", "https://", "http://", "mailto:")):
                continue
            p = local(root, page.parent, href)
            require(p.relative_to(root).as_posix() in files, "broken_link_or_case")


def day(value):
    require(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value), "invalid_date")
    return date.fromisoformat(value)


def table(page, title):
    in_section = False
    for line in text(page).splitlines():
        if line.startswith("## "):
            in_section = line.strip() == "## " + title
        elif in_section and line.strip().startswith("|"):
            row = [s.strip() for s in line.strip().strip("|").split("|")]
            if row in (["项目", "项目卡"], ["材料", "位置或入口", "版本／日期", "核验状态"]) or re.fullmatch("[-:]+", row[0]):
                continue
            yield row


def project_index(root, files, today):
    cards, names, pending, inactive = {}, {}, [], set()
    for name, page in files.items():
        if not re.fullmatch(r"shared/projects/[^/]+\.md", name) or page.name == "README.md":
            continue
        f = fields(page, "项目ID 状态 更新时间 下次审查")
        pid = f["项目ID"]
        require(SLUG.fullmatch(pid) and page.stem == pid, "project_id_filename")
        require(f["状态"] in ("active", "archived"), "bad_project_state")
        updated, due = day(f["更新时间"]), day(f["下次审查"])
        require(updated <= today and updated <= due, "invalid_project_dates")
        title = text(page).splitlines()[0]
        require(title.startswith("# ") and title[2:].strip(), "missing_title")
        for alias in [pid, title[2:]] + re.split("[,，;；]", f.get("别名", "")):
            key = normal(alias)
            if key:
                require(names.setdefault(key, pid) == pid, "ambiguous_alias")
        if f["状态"] == "archived":
            inactive.add(pid)
        elif due <= today:
            pending.append(pid)
        cards[pid] = page
    return cards, names, pending, inactive


def find(root, index, query, version=None, material=None, exclude=()):
    cards, names, due, inactive = index
    def kinds(pid):
        page = cards[pid]
        values = {normal(row[0]): normal(row[0]) for row in table(page, "材料入口") if row}
        canonical = set(values)
        aliases = fields(page, "项目ID").get("材料别名", "")
        for pair in filter(str.strip, re.split("[,，;；]", aliases)):
            alias, _, label = normal(pair).partition("=")
            alias, label = alias.strip(), label.strip()
            require(alias and label in canonical and values.setdefault(alias, label) == label,
                    "ambiguous_material_alias")
        return values

    parsed = parse(query, names, kinds)
    if not parsed or parsed[0] in inactive:
        return {"status": "clarify_project"}
    pid, wanted, negative = parsed
    page = cards[pid]
    if pid in due:
        return {"status": "review_due", "id": pid}
    if material:
        material = kinds(pid).get(normal(material), material)
    negative.extend((n, None) for n in exclude)
    requested = []
    for n, kind in wanted:
        if version is not None and n not in (None, version):
            return {"status": "conflicting_version"}
        if material and kind not in (None, normal(material)):
            return {"status": "conflicting_material"}
        pair = (version if version is not None else n, normal(material) if material else kind)
        if pair not in requested:
            requested.append(pair)
    if requested == [(None, None)] and not negative:
        return {"status": "project", "path": page.relative_to(root).as_posix()}

    def excluded(n, kind):
        return any(v in (None, n) and k in (None, kind) for v, k in negative)

    if any(excluded(n, kind) for n, kind in requested):
        return {"status": "conflicting_version"}
    rows = []
    for row in table(page, "材料入口"):
        require(len(row) == 4, "bad_material_row")
        kind, link, ver, state = row
        if state == "已核实" and re.fullmatch("[0-9]+", ver) and not excluded(int(ver), normal(kind)):
            rows.append((kind, int(ver), link))
    results = []
    for v, k in requested:
        matches = [(kind, n, link) for kind, n, link in rows
                   if v in (None, n) and k in (None, normal(kind))]
        if len(matches) != 1:
            results.append(dict(status="ambiguous_material" if matches else "unverified", version=v))
            continue
        kind, n, link = matches[0]
        path = target(root, page, link).relative_to(root).as_posix()
        results.append(dict(status="found", material=kind, version=n, path=path))
    if len(results) == 1:
        return results[0]
    return dict(status="multiple" if all(r["status"] == "found" for r in results) else "partial",
                items=results)


def handoffs(root, files, index, agents, today):
    cards, _, due, inactive = index
    nodes, successors = {}, {}
    for path, p in sorted(files.items()):
        m = re.fullmatch(r"ai/([^/]+)/work/handoffs/([^/]+)\.md", path)
        if not m:
            continue
        owner, task = m.groups()
        require(owner in agents and SLUG.fullmatch(task), "unknown_owner_or_task")
        f = fields(p, "任务ID 项目ID 负责人 状态 更新时间 目标 已完成 下一步 阻塞 权限 依据")
        require(f["任务ID"] == task and f["负责人"] == owner, "task_owner_mismatch")
        pid = f["项目ID"]
        require(pid in cards and day(f["更新时间"]) <= today, "invalid_handoff")
        require(target(root, p, f["依据"]) != p, "bad_handoff_evidence")
        require(f["状态"] in ("进行中", "阻塞", "待验收", "已完成", "已移交"), "bad_task_status")
        nodes[path] = f
        prior = f.get("上一份", "无")
        if prior and prior != "无":
            prev = target(root, p, prior).relative_to(root).as_posix()
            require(prev not in successors, "handoff_fork")
            successors[prev] = path

    for prev, nxt in successors.items():
        require(prev in nodes, "invalid_predecessor")
        a, b = nodes[prev], nodes[nxt]
        require(a["任务ID"] == b["任务ID"] and a["项目ID"] == b["项目ID"], "handoff_mismatch")
        require(a["状态"] == "已移交" and a["更新时间"] <= b["更新时间"], "bad_transfer_order")

    # Each ID must have a single connected chain with one terminal snapshot.
    active, reached, ids = {}, set(), set()
    children = set(successors.values())
    for first in sorted(nodes.keys() - children):
        path = first
        while path in successors:
            reached.add(path)
            path = successors[path]
        reached.add(path)
        f = nodes[path]
        task, pid = f["任务ID"], f["项目ID"]
        require(normal(task) not in ids, "duplicate_task")
        ids.add(normal(task))
        require(f["状态"] != "已移交", "handoff_missing_successor")
        if f["状态"] != "已完成":
            require(pid not in inactive, "archived_task")
            active[task] = dict(project=pid, task=task, path=path, state=f["状态"],
                                review_due=pid in due)
    require(len(reached) == len(nodes), "handoff_cycle")
    for pid, card in cards.items():
        pointers = set()
        for line in text(card).splitlines():
            if not re.match(r"^-\s*在办任务[：:]", line):
                continue
            link = re.split("[：:]", line, maxsplit=1)[1].strip()
            path = target(root, card, link).relative_to(root).as_posix()
            task = nodes.get(path, {}).get("任务ID")
            require(task in active and active[task]["project"] == pid and
                    active[task]["path"] == path and task not in pointers and
                    link.startswith("[" + task + "]("), "stale_task_pointer")
            pointers.add(task)
        if pointers:
            require(pointers == {t for t in active if active[t]["project"] == pid},
                    "missing_task_pointer")
    return [active[k] for k in sorted(active)]


def resume(tasks, task):
    choices = [t for t in tasks if not task or task == t["task"]]
    out = dict(read_only=True, options=choices, selected=None)
    if len(choices) == 1 and not choices[0]["review_due"]:
        out["selected"] = choices[0]["path"]
    return out


def review_entries(root, files, cards, agents, today, owner_filter=None):
    pending, values, origins, records = {}, defaultdict(list), {}, {}
    for name, p in sorted(files.items()):
        m = re.fullmatch(r"ai/([^/]+)/memory/entries/([^/]+)\.md", name)
        if not m:
            continue
        owner, rid = m.groups()
        if owner_filter is not None and owner != owner_filter:
            continue
        require(owner in agents and SLUG.fullmatch(rid), "unknown_memory_owner")
        f = fields(p, "记录ID 项目ID 主题 条件 结论 状态")
        pid, state = f["项目ID"], f["状态"]
        require(pid in cards and f["记录ID"] == rid, "bad_memory_id")
        require(state in ("候选", "待核验", "已确认", "已替代", "已归档"), "bad_memory_state")
        require(f.get("类型", "经验") in ("经验", "纠错"), "bad_record_kind")
        if state in ("已替代", "已归档"):
            continue
        records[name] = f
        origins[name] = []
        for label in ("来源", "复测依据"):
            if not f.get(label):
                continue
            src = target(root, p, f[label]).relative_to(root).as_posix()
            require(src in files and src != name and
                    (src.startswith("shared/") or src.startswith(f"ai/{owner}/")), "invalid_lesson_scope")
            origins[name].append(src)
        if state != "已确认":
            pending[name] = state
            continue
        if not all(f.get(k) for k in ("复核者", "复核日期", "下次审查", "来源")):
            pending[name] = "missing_review"
            continue
        verified, due = day(f["复核日期"]), day(f["下次审查"])
        if verified > today or due <= today or due < verified:
            pending[name] = "review_due"
            continue
        evidence = origins[name]
        if fingerprint(files[evidence[0]]) != f.get("来源摘要"):
            pending[name] = "source_changed"
            continue
        if f.get("类型") == "纠错":
            if (len(set(evidence)) != 2 or f.get("复测结果") != "通过" or
                    not f.get("复测日期") or not verified >= day(f["复测日期"]) or
                    fingerprint(files[evidence[1]]) != f.get("复测摘要")):
                pending[name] = "retest_needed"
                continue
        key = pid, normal(f["主题"]), normal(f["条件"])
        values[key].append((name, normal(f["结论"])))
    for group in values.values():
        if len({v for _, v in group}) > 1:
            for name, _ in group:
                pending[name] = "conflict"
    return pending, origins, records


def recall(args, root, files, index, agents, today):
    cards, names, due, inactive = index
    require(args.owner in agents, "unregistered_agent")
    pid = names.get(normal(args.project))
    if pid is None or pid in inactive:
        return dict(status="clarify_project", matches=[])
    if pid in due:
        return dict(status="review_due", matches=[])
    issues, origins, records = review_entries(root, files, cards, agents, today, args.owner)
    matches = []
    key = normal(args.query)
    require(key, "empty_query")
    for path, fields_ in records.items():
        if path in issues or fields_["项目ID"] != pid:
            continue
        if any(key in normal(fields_[k]) for k in ("主题", "条件", "结论", "记录ID")):
            matches.append(dict(path=path, sources=origins[path]))
    return dict(status="found" if matches else "no_verified_lesson", matches=matches)


def validate_index(root, paths, cards, demo):
    required = {"ai/README.md", "shared/README.md"}
    if not demo:
        required.update(("AGENTS.md", "README.md", "shared/start-here.md",
                         "shared/recovery.md", "shared/activity-log.md", "docs/AI-DEPLOY.md",
                         "shared/project-template.md", "shared/handoff-template.md",
                         "shared/lesson-template.md", "tools/brain.py", "tools/queries.py",
                         "tools/distill.py", "tools/assessment.py", "tools/audit.py"))
    require(required <= set(paths), "incomplete_install")
    require(not any(rel.startswith("shared/projects/") and rel.count("/") != 2
                    for rel in paths if rel.endswith(".md")), "nested_project_card")
    agents = set()
    for row in text(paths["ai/README.md"]).splitlines():
        if not row.startswith("|"):
            continue
        parts = [p.strip() for p in row.strip().strip("|").split("|")]
        if parts == ["助手", "目录", "用途"] or re.fullmatch("[-:]+", parts[0]):
            continue
        require(len(parts) == 3, "invalid_registry_row")
        m = re.fullmatch(r"ai/([a-z][a-z0-9-]*)/", parts[1].strip(chr(96)))
        require(m and m[1] not in agents, "invalid_agent_directory")
        agents.add(m[1])
    actual = {s.split("/")[1] for s in paths if s.startswith("ai/") and s.count("/") >= 2}
    require(actual <= agents, "unregistered_agent")
    indexed = []
    page = paths["shared/README.md"]
    for row in table(page, "项目索引"):
        require(len(row) == 2, "invalid_index_row")
        indexed.append(target(root, page, row[1]))
    require(len(set(indexed)) == len(indexed) and set(indexed) == set(cards.values()), "project_index_mismatch")
    return agents


def functional(root, files, demo, today):
    """Run trusted code against data only. No code is loaded from a restored tree."""
    index = project_index(root, files, today)
    cards, _, due, inactive = index
    agents = validate_index(root, files, cards, demo)
    check_links(root, files)
    tasks = handoffs(root, files, index, agents, today)
    answers = []
    for pid, page in sorted(cards.items()):
        if pid in inactive or pid in due:
            continue
        expected = page.relative_to(root).as_posix()
        aliases = [pid, text(page).splitlines()[0][2:]]
        aliases += re.split("[,，;；]", fields(page, "项目ID").get("别名", ""))
        for alias in filter(str.strip, aliases):
            result = find(root, index, alias)
            require(result.get("path") == expected, "restore_project_lookup_failed")
            answers.append(result)
        for row in table(page, "材料入口"):
            require(len(row) == 4, "bad_material_row")
            kind, link, ver, state = row
            if state != "已核实" or not re.fullmatch("[0-9]+", ver):
                continue
            result = find(root, index, pid, version=int(ver), material=kind)
            require(result.get("path") == target(root, page, link).relative_to(root).as_posix(),
                    "restore_material_lookup_failed")
            answers.append(result)
    selection = [resume(tasks, t["task"]) for t in tasks]
    for task, result in zip(tasks, selection):
        require(result["selected"] == (None if task["review_due"] else task["path"]),
                "restore_resume_failed")
    issues, origins, _ = review_entries(root, files, cards, agents, today)
    opened, stats, _ = queue(files, [p.relative_to(root).as_posix()
                                  for pid, p in cards.items() if pid not in inactive],
                             [cards[p].relative_to(root).as_posix() for p in sorted(due)], issues, origins)
    return dict(queries=len(answers), tasks=len(tasks), due=len(due),
                result_digest=digest([answers, selection, opened, stats]))


def check_copy(root, files, args, today):
    hashes = {k: fingerprint(v) for k, v in sorted(files.items())}
    manifest = {"format": 1, "files": hashes}
    if args.command == "manifest":
        if args.functional:
            manifest.update(as_of=today.isoformat(), functional=functional(root, files, args.demo, today))
        return manifest
    if args.command == "verify":
        expected = json.loads(Path(args.manifest).read_text(encoding="utf-8-sig"))
        require(isinstance(expected, dict) and expected.get("files") == hashes, "file_set_or_content_changed")
        if "functional" in expected:
            stamp = day(expected.get("as_of", ""))
            manifest.update(as_of=stamp.isoformat(), functional=functional(root, files, args.demo, stamp))
        require(expected == manifest, "manifest_mismatch")
        return dict(matched=len(hashes), functional=manifest.get("functional"))
    # Disposable rehearsal. Neither the manifest nor any copy is published.
    before = functional(root, files, args.demo, today)
    with tempfile.TemporaryDirectory() as tmp:
        restored = Path(tmp).resolve(strict=True)
        for name, path in files.items():
            dest = restored / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
        other = inventory(restored)
        require({k: fingerprint(p) for k, p in other.items()} == hashes, "restore_bytes_changed")
        require(functional(restored, other, args.demo, today) == before, "restore_answers_changed")
    return dict(matched=len(files), functional=before, temporary=True, history=False)


def run(args):
    candidate = HOME / "examples" if args.demo else Path(args.root or HOME)
    require(not candidate.is_symlink() and not getattr(candidate, "is_junction", lambda: False)(), "unsafe_root")
    root = candidate.resolve(strict=True)
    require(root.is_dir(), "root_not_directory")
    files = inventory(root)
    today = day(args.as_of)
    if args.command in ("manifest", "verify", "rehearse"):
        require(not args.stats, "stats_not_for_manifests")
        return check_copy(root, files, args, today)
    if args.command == "check" and args.blank:
        require(not args.demo, "demo_not_blank")
        check_blank(files)
        privacy(files)
    index = project_index(root, files, today)
    cards, _, due, inactive = index
    agents = validate_index(root, files, cards, args.demo)
    if args.command == "find":
        return find(root, index, args.query, args.version, args.material, args.exclude)
    if args.command == "audit":
        require(not args.demo and not args.root, "trusted_checkout_required")
        return compare_git(root, args.base, agents)
    if args.command == "recall":
        return recall(args, root, files, index, agents, today)
    tasks = handoffs(root, files, index, agents, today)
    if args.command == "resume":
        return resume(tasks, args.task)
    def paths(ids):
        return [cards[pid].relative_to(root).as_posix() for pid in sorted(ids)]

    issues, origins, _ = review_entries(root, files, cards, agents, today)
    opened, stats, closed = queue(files, paths(cards.keys() - inactive), paths(due), issues, origins)
    remaining = {row["sources"][0]["path"] for row in opened}
    pending = {path: kind for path, kind in issues.items() if path in remaining}
    if args.command == "check":
        check_links(root, files)
        for name, path in files.items():
            if re.fullmatch(r"ai/[^/]+/activity/[^/]+\.md", name):
                entries(name, text(path))
    out = dict(projects=len(cards), archived=len(inactive), open_tasks=len(tasks),
               projects_due=len(due), review_counts=dict(Counter(pending.values())),
               scan=stats, unprocessed_candidates=len(opened), processed_candidates=closed,
               queue_counts=dict(Counter(row["kind"] for row in opened)))
    if args.command == "quality":
        check_links(root, files)
        out.update(quality(root, files, paths(cards.keys() - inactive), today,
                           args.evidence, args.items, len(opened)))
    if args.command == "review" and not args.summary:
        require(args.page > 0, "invalid_page")
        offset = (args.page-1)*10
        out.update(as_of=args.as_of, due=sorted(due), pending=pending,
                   page=args.page, pages=max(1, (len(opened)+9)//10), queue=opened[offset:offset+10])
    return out


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--root", help="offline copy root")
    source.add_argument("--demo", action="store_true", help="use fictional records only")
    parser.add_argument("--as-of", default=date.today().isoformat())
    parser.add_argument("--stats", action="store_true", help="Count unique input files and bytes")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check").add_argument("--blank", action="store_true")
    review = sub.add_parser("review")
    review.add_argument("--page", type=int, default=1)
    review.add_argument("--summary", action="store_true")
    memories = sub.add_parser("recall")
    memories.add_argument("query")
    memories.add_argument("--project", required=True)
    memories.add_argument("--owner", required=True)
    sub.add_parser("resume").add_argument("--task")
    sub.add_parser("manifest").add_argument("--functional", action="store_true")
    sub.add_parser("rehearse")
    sub.add_parser("audit").add_argument("--base", required=True)
    month = sub.add_parser("quality")
    month.add_argument("--items", action="store_true")
    month.add_argument("--evidence")
    sub.add_parser("verify").add_argument("manifest")
    search = sub.add_parser("find")
    search.add_argument("query")
    search.add_argument("--material")
    search.add_argument("--version", type=int)
    search.add_argument("--exclude", type=int, action="append", default=[])
    if not sys.stdout.isatty() and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = parser.parse_args()
    stats = {}
    token = READS.set(stats)
    try:
        result = run(args)
        if args.stats:
            result["stats"] = dict(files_read=len(stats), bytes_read=sum(size for _, size in stats.values()))
    except (OSError, RuntimeError, ValueError, UnicodeError, TypeError) as exc:
        # Do not expose user text, file names or arbitrary strings to CI.
        code = str(exc) if re.fullmatch("[a-z_]+", str(exc)) else "invalid_input_or_unreadable_file"
        print(json.dumps({"error": code}))
        return 1
    finally:
        READS.reset(token)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(cli())

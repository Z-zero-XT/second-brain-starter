"""Read-only, offline checks for the Markdown starter. Python 3.10+."""
import argparse
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unicodedata
from urllib.parse import unquote, urlsplit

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
 'examples/shared/projects/paper-boats.md': '5169069eb3b357ee53f57e8bd7b852c3d9819126f041cf21c4c1c8028a26512f',
 'shared/README.md': 'cfb8bc6b6a5a488bb4f1af95a38babe66e273ecaa87a8b052267a2a596be4546',
 'shared/activity-log.md': 'db84a32cecdbb61eccebdfb034277f1f6b4f636ce76c8f180c3f470c3c6725d2',
 'shared/ai-context/00-profile.md': 'a117a240102e46f4ae465c3f425eaa5e57e1ab6af5c13f9745a43e3a506aab5d',
 'shared/ai-context/01-current-focus.md': '3ba703a542348d4bd94e4c845a8985daf643fb3b19c79d6a5c0f2e72adace0b4',
 'shared/ai-context/02-preferences.md': '5263d142e11477be515ed56d4276fe160d0769423ed4e2655477de3ced2a8678',
 'shared/ai-context/README.md': 'e1b8e07e0940935a2dbbdefb70fe6d8c9a5ace39b3250e13aa243bce1fdfb1e9',
 'shared/ai-context/prompt-header.md': '7d50c2c481ee193878d827184a8c958c609dbfa580ffbc35d46bfc63cbdbde98',
 'shared/handoff-template.md': 'da2929d751634c73dc067be5fd2f9165a0a57a009df29bcbe4cf4e7bc25ab69c',
 'shared/lesson-template.md': '860795639f5228f7f98b38b477cd9a343a3f19e9ab75bac9e88575fa9d262663',
 'shared/project-template.md': '43f07252508cc3a15e83ace537f40f48b341a6af093a957a8c7410044e3a3f9e',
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
 'docs/SETUP.md',
 'docs/TOOLS.md',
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
 'shared/handoff-template.md',
 'shared/lesson-template.md',
 'shared/project-template.md',
 'shared/projects/README.md',
 'shared/recovery.md',
 'shared/start-here.md',
 'tests/test_brain.py',
 'tools/brain.py']


def require(condition, code):
    if not condition:
        raise ValueError(code)


def normal(s):
    return " ".join(unicodedata.normalize("NFKC", s).casefold().split())


def text(p):
    return p.read_text(encoding="utf-8-sig")


def fields(p, required):
    pairs = KEY.findall(text(p))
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
    # Exact aliases only. A negative sentence must never fall back to a partial match.
    key = normal(query)
    m = re.fullmatch(r"(.+?)\s*(?:第\s*([0-9]+)\s*版|\s+v(?:ersion)?\s*([0-9]+))", key)
    if m:
        key = m[1].strip()
        n = int(m[2] or m[3])
        require(version is None or n == version, "conflicting_version")
        version = n
    if key not in names or names[key] in inactive:
        return {"status": "clarify_project"}
    pid = names[key]
    page = cards[pid]
    if pid in due:
        return {"status": "review_due", "id": pid}
    if version is None and material is None and not exclude:
        return {"status": "project", "path": page.relative_to(root).as_posix()}
    if version in exclude:
        return {"status": "conflicting_version"}
    rows = []
    for row in table(page, "材料入口"):
        require(len(row) == 4, "bad_material_row")
        kind, link, ver, state = row
        if state != "已核实" or not re.fullmatch("[0-9]+", ver):
            continue
        n = int(ver)
        if n in exclude or (version is not None and n != version):
            continue
        if material is not None and normal(material) != normal(kind):
            continue
        path = target(root, page, link)
        rows.append({"material": kind, "version": n, "path": path.relative_to(root).as_posix()})
    if len(rows) != 1:
        return {"status": "ambiguous_material" if rows else "unverified"}
    return {"status": "found", **rows[0]}


def handoffs(root, files, index, agents, today):
    cards, _, due, inactive = index
    active = {}
    seen = set()
    for path, p in files.items():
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
        if f["状态"] in ("已完成", "已移交"):
            continue
        require(pid not in inactive and normal(task) not in seen, "duplicate_or_archived_task")
        seen.add(normal(task))
        active[task] = dict(project=pid, task=task, path=path, state=f["状态"],
                            review_due=pid in due)
    return [active[k] for k in sorted(active)]


def resume(tasks, task):
    choices = [t for t in tasks if not task or task == t["task"]]
    out = dict(read_only=True, options=choices, selected=None)
    if len(choices) == 1 and not choices[0]["review_due"]:
        out["selected"] = choices[0]["path"]
    return out


def review_entries(root, files, cards, agents, today):
    pending, values = {}, defaultdict(list)
    for name, p in files.items():
        m = re.fullmatch(r"ai/([^/]+)/memory/entries/([^/]+)\.md", name)
        if not m:
            continue
        owner, rid = m.groups()
        require(owner in agents and SLUG.fullmatch(rid), "unknown_memory_owner")
        f = fields(p, "记录ID 项目ID 主题 条件 结论 状态")
        pid, state = f["项目ID"], f["状态"]
        require(pid in cards and f["记录ID"] == rid, "bad_memory_id")
        require(state in ("候选", "待核验", "已确认", "已替代", "已归档"), "bad_memory_state")
        if state in ("已替代", "已归档"):
            continue
        if state != "已确认":
            pending[name] = state
            continue
        if not f.get("复核者") or not f.get("复核日期") or not f.get("下次审查"):
            pending[name] = "missing_review"
            continue
        verified, due = day(f["复核日期"]), day(f["下次审查"])
        if verified > today or due <= today or due < verified:
            pending[name] = "review_due"
            continue
        source = target(root, p, f.get("来源", ""))
        if source == p or sha256(source.read_bytes()).hexdigest() != f.get("来源摘要"):
            pending[name] = "source_changed"
            continue
        key = (pid, normal(f["主题"]), normal(f["条件"]))
        values[key].append((name, f["结论"].strip()))
    for group in values.values():
        if len({v for _, v in group}) > 1:
            for name, _ in group:
                pending[name] = "conflict"
    return dict(sorted(pending.items()))


def validate_index(root, paths, cards, demo):
    required = {"ai/README.md", "shared/README.md"}
    if not demo:
        required.update(("AGENTS.md", "README.md", "shared/start-here.md",
                         "shared/recovery.md", "shared/activity-log.md", "docs/AI-DEPLOY.md",
                         "shared/project-template.md", "shared/handoff-template.md",
                         "shared/lesson-template.md", "tools/brain.py"))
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


def run(args):
    candidate = HOME / "examples" if args.demo else Path(args.root or HOME)
    require(not candidate.is_symlink() and not getattr(candidate, "is_junction", lambda: False)(), "unsafe_root")
    root = candidate.resolve(strict=True)
    require(root.is_dir(), "root_not_directory")
    files = inventory(root)
    if args.command in ("manifest", "verify"):
        hashes = {k: sha256(v.read_bytes()).hexdigest() for k, v in sorted(files.items())}
        if args.command == "manifest":
            return {"format": 1, "files": hashes}
        expected = json.loads(Path(args.manifest).read_text(encoding="utf-8-sig"))
        require(expected == {"format": 1, "files": hashes}, "file_set_or_content_changed")
        return {"matched": len(hashes)}
    if args.command == "check" and args.blank:
        require(not args.demo, "demo_not_blank")
        check_blank(files)
    index = project_index(root, files, day(args.as_of))
    cards, _, due, inactive = index
    agents = validate_index(root, files, cards, args.demo)
    if args.command == "find":
        return find(root, index, args.query, args.version, args.material, args.exclude)
    tasks = handoffs(root, files, index, agents, day(args.as_of))
    if args.command == "resume":
        return resume(tasks, args.task)
    issues = review_entries(root, files, cards, agents, day(args.as_of))
    if args.command == "check":
        check_links(root, files)
    out = dict(projects=len(cards), archived=len(inactive), open_tasks=len(tasks),
               projects_due=len(due), review_counts=dict(Counter(issues.values())))
    if args.command == "review":
        out.update(as_of=args.as_of, due=sorted(due), pending=issues)
    return out


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--root", help="offline copy root")
    source.add_argument("--demo", action="store_true", help="use fictional records only")
    parser.add_argument("--as-of", default=date.today().isoformat())
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check").add_argument("--blank", action="store_true")
    sub.add_parser("review")
    sub.add_parser("resume").add_argument("--task")
    sub.add_parser("manifest")
    sub.add_parser("verify").add_argument("manifest")
    search = sub.add_parser("find")
    search.add_argument("query")
    search.add_argument("--material")
    search.add_argument("--version", type=int)
    search.add_argument("--exclude", type=int, action="append", default=[])
    if not sys.stdout.isatty() and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        result = run(parser.parse_args())
    except (OSError, RuntimeError, ValueError, UnicodeError) as exc:
        # Do not expose user text, file names or arbitrary strings to CI.
        code = str(exc) if re.fullmatch("[a-z_]+", str(exc)) else "invalid_input_or_unreadable_file"
        print(json.dumps({"error": code}))
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(cli())

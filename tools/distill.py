"""Review queues contain locations and fingerprints, never the source sentences."""
from collections import Counter, defaultdict
from contextvars import ContextVar
from hashlib import sha256
from itertools import islice
import json
import re
import unicodedata

MARK = re.compile(r"(用户决定|重要决定|纠错|重要阻塞)[：:]\s*(?=\S)")
PRIORITY = ("source_changed", "retest_needed", "conflict", "纠错", "重要阻塞",
            "用户决定", "重要决定", "review_due")
LEDGER = "shared/decisions.json"


def digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, separators=(",", ":"),
                             sort_keys=True).encode()).hexdigest()


# A cache lives for one CLI invocation only. Large evidence files are not retained.
READS = ContextVar("reads", default=None)


def payload(path):
    cache = READS.get()
    if cache is None:
        return path.read_bytes()
    if path not in cache or cache[path][0] is None:
        data = path.read_bytes()
        cache[path] = (data if len(data) <= 262144 else None, len(data))
        return data
    return cache[path][0]


def fingerprint(path):
    return sha256(payload(path)).hexdigest()


def candidate(kind, identity, sources):
    return dict(kind=kind, id="C-" + digest([kind, identity])[:20], sources=sources,
                revision=digest([(s["path"], s["revision"]) for s in sources]))


def decisions(files):
    if LEDGER not in files:
        return {}
    rows = json.loads(payload(files[LEDGER]).decode("utf-8-sig"))
    result = {}
    if not isinstance(rows, list):
        raise ValueError("invalid_ledger")
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {"id", "revision", "decision", "reason"}
                or not all(isinstance(v, str) and v.strip() for v in row.values())
                or not re.fullmatch("C-[0-9a-f]{20}", row["id"])
                or not re.fullmatch("[0-9a-f]{64}", row["revision"])
                or row["decision"] not in ("linked", "completed", "rejected", "deferred")):
            raise ValueError("invalid_decision")
        key = row["id"], row["revision"]
        if key in result and (result[key] != "deferred" or row["decision"] == "deferred"):
            raise ValueError("duplicate_decision")
        result[key] = row["decision"]
    return result


def body(path):
    fence = False
    for n, line in enumerate(payload(path).decode("utf-8-sig").splitlines(), 1):
        if line.lstrip().startswith(("~~~", chr(96)*3)):
            fence = not fence
            continue
        if fence or not line.strip() or line.lstrip().startswith(("#", "|", ">", "<!--")):
            continue
        if re.match(r"^-\s*(项目ID|别名|材料别名|状态|更新时间|下次审查|维护者|当前阶段|在办任务)[：:]", line):
            continue
        yield n, line


def compact(line):
    return re.sub(r"\W", "", unicodedata.normalize("NFKC", line).casefold())


def chunks(line):
    """Offsets are relative to the original line. Do not split on UTF-8 bytes."""
    positions = [i for i, c in enumerate(line) for _ in compact(c)]
    index = start = 0
    while len(positions) - index > 800:
        stop = min(index + 800, len(positions) - 300)
        cut = next((j for j in range(stop, index + 299, -1)
                    if re.search(r"[。；！？!?;.]",
                                 line[positions[j-1]:positions[j]])), None)
        yield start, positions[cut or stop]
        index = cut or stop - 48
        start = positions[index]
    yield start, len(line)


def batches(items):
    it = iter(items)
    while page := list(islice(it, 800)):
        yield page


def scan(files, projects):
    # Never discover text by walking profiles, chat exports or assistants' working trees.
    names = sorted(set(projects) | {p for p in files if re.fullmatch(r"shared/memories/[^/]+\.md", p)})
    blocks, findings = {}, {}
    lines = split = pieces = 0
    for name in names:
        revision = fingerprint(files[name])
        for n, line in body(files[name]):
            lines += 1
            location = dict(path=name, line=n, revision=revision)
            # Detect all annotations before chunking so a boundary cannot cut a marker.
            markers = list(MARK.finditer(line))
            for i, mark in enumerate(markers):
                end = markers[i+1].start() if i+1 < len(markers) else len(line)
                stop = re.search(r"[。！？；!?;]", line[mark.end():end])
                if stop:
                    end = mark.end() + stop.end()
                src = dict(location, start=mark.start(), end=end)
                c = candidate(mark[1], [name, line[mark.start():end].strip()], [src])
                findings.setdefault(c["id"], c)
            spans = list(chunks(line))
            split += len(spans) > 1
            pieces += len(spans)
            for lo, hi in spans:
                value = compact(line[lo:hi])
                if len(value) >= 24:
                    blocks.setdefault((name, value), dict(location, start=lo, end=hi))

    # Index prior batches too. The size ratio bounds possible Jaccard similarity.
    postings, prior, pairs = defaultdict(list), [], set()
    batch_count = 0
    for page in batches(blocks.items()):
        batch_count += 1
        for (name, value), loc in page:
            grams = {value[i:i+3] for i in range(len(value)-2)}
            shared = Counter(j for gram in grams for j in postings[gram])
            for j, hits in sorted(shared.items()):
                other, before, width = prior[j]
                score = hits / (len(grams) + width - hits)
                if score < .8 or min(len(other), len(value)) < .7 * max(len(other), len(value)):
                    continue
                pair = before["path"], before["line"], name, loc["line"]
                if pair[:2] == pair[2:] or pair in pairs:
                    continue
                pairs.add(pair)
                c = candidate("similar", [before["path"], other, name, value], [before, loc])
                findings[c["id"]] = dict(c, score=round(score, 3))
            for gram in grams:
                postings[gram].append(len(prior))
            prior.append((value, loc, len(grams)))
    # Errors abort the scan. Never emit a partial pass for an unreadable file.
    stats = dict(documents=len(names), expected=lines, checked=lines, split=split,
                 segments=pieces, batches=batch_count, unchecked=0, reasons={},
                 coverage=1.0 if lines else None)
    return list(findings.values()), stats


def queue(files, projects, due, issues, origins):
    found, stats = scan(files, projects)
    for name, kind in issues.items():
        paths = [name] + origins.get(name, [])
        found.append(candidate(kind, name, [dict(path=p, revision=fingerprint(files[p])) for p in paths]))
    for name in due:
        found.append(candidate("project_due", name, [dict(path=name, revision=fingerprint(files[name]))]))
    history = decisions(files)
    opened, closed = [], 0
    for row in found:
        decision = history.get((row["id"], row["revision"]))
        # A ledger note cannot override a failed evidence check or an active conflict.
        actionable = row["kind"] in ("候选", "待核验", "similar", "用户决定", "重要决定", "纠错", "重要阻塞")
        if actionable and decision and decision != "deferred":
            closed += 1
            continue
        if decision == "deferred":
            row["deferred"] = True
        opened.append(row)
    opened.sort(key=lambda r: (PRIORITY.index(r["kind"]) if r["kind"] in PRIORITY
                               else len(PRIORITY), r["id"]))
    return opened, stats, closed

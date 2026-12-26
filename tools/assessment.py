"""Month-specific checks of a local snapshot. No automatic grading of human judgments."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

from distill import body, digest, fingerprint

HANDOFF = ("identity", "role", "progress", "reuse", "history", "sources", "permission")
MANUAL = [f"{kind}-{i}" for kind in ("fact", "decision", "source") for i in range(1, 4)]
MANUAL += ["handoff-" + criterion for criterion in HANDOFF]


def relative_file(base, name):
    if not isinstance(name, str) or not name or "\\" in name or ":" in name:
        raise ValueError("invalid_proof_path")
    path = base / name
    if Path(name).is_absolute() or ".." in Path(name).parts or path.resolve(strict=True) != path:
        raise ValueError("invalid_proof_path")
    return path


def grade(proof, root, month, snapshot, expected, today):
    if not proof:
        return {}
    proof = Path(proof).resolve(strict=True)
    if proof.is_relative_to(root):
        raise ValueError("keep_proof_separate")
    seen, groups, results = set(), set(), {}
    rows = json.loads(proof.read_text(encoding="utf-8-sig"))
    if not isinstance(rows, list):
        raise ValueError("invalid_observations")
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("invalid_observation")
        src = relative_file(proof.parent, row.get("file"))
        if src.is_relative_to(root):
            raise ValueError("keep_proof_separate")
        data = src.read_bytes()
        lines = data.decode("utf-8-sig").splitlines()
        n = row.get("line")
        if (sha256(data).hexdigest() != row.get("sha256") or type(n) != int or not 1 <= n <= len(lines)):
            raise ValueError("invalid_proof_locator")
        record = json.loads(lines[n-1])
        if not isinstance(record, dict) or not all(isinstance(record.get(k), str) and record[k].strip()
                for k in ("item", "result", "reviewer", "observed", "date")):
            raise ValueError("incomplete_evidence")
        key = record["item"]
        fact = " ".join(record["observed"].casefold().split())
        if (key not in expected or key in results or fact in seen or record["result"] not in ("pass", "fail")
                or record.get("snapshot") != snapshot or record["date"][:7] != month
                or date.fromisoformat(record["date"]) > today):
            raise ValueError("stale_or_duplicate_evidence")
        if key.startswith("handoff-"):
            group = tuple(record.get(k) for k in ("model", "session", "exercise", "mode", "reviewer"))
            if not all(isinstance(x, str) and x.strip() for x in group):
                raise ValueError("missing_session")
            groups.add(group)
        seen.add(fact)
        results[key] = record["result"] == "pass"
    if len(groups) > 1:
        raise ValueError("mixed_handoff_sessions")
    return results


def quality(root, files, projects, today, proof, items, pending):
    month = today.isoformat()[:7]
    snapshot = digest({name: fingerprint(p) for name, p in files.items()})
    pool = []
    for name in sorted(projects):
        for n, line in body(files[name]):
            sid = "sample-" + digest([month, name, n, line])[:16]
            pool.append(dict(item=sid, path=name, line=n))
    sample = sorted(pool, key=lambda row: row["item"])[:(len(pool)+9)//10]
    expected = MANUAL + [r["item"] for r in sample]
    grades = grade(proof, root, month, snapshot, expected, today)
    passed = sum(grades.values())
    complete = len(grades) == len(expected) and bool(sample)
    report = dict(month=month, snapshot=snapshot, planned=len(expected), tested=len(grades),
                  passed=passed, sample_count=len(sample), population=len(pool),
                  total=round(100 * passed / len(expected), 2) if complete and not pending else None,
                  status="remediate" if passed != len(grades) else
                  "pending_review" if pending or not complete else "reviewed")
    if items:
        report.update(sample=sample, missing=[k for k in expected if k not in grades])
    return report

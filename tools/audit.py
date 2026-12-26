"""Local release hygiene and append-only activity checks. Never print matched text."""
from datetime import date
import re
import subprocess

from distill import payload

SECRET = re.compile(
    r"(?i)(?:\b(?:gh[pousr]_|github_pat_|sk-)[a-z0-9_-]{16,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"\b(?:password|access_token|api_key|secret|密码|密钥)\s*[:=：]\s*['\"]?[\w+/=-]{8,}|"
    r"https?://[^/\s:]+:[^/\s]+@|\b[A-Z]:[\\/]|/(?:Users|home|mnt)/[^/\s]+/|"
    r"[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|(?<!\d)1[3-9]\d{9}(?!\d))")
LOG = re.compile(r"ai/([a-z][a-z0-9-]*)/activity/(\d{4}-\d\d-\d\d)\.md")
IMPORTANT = re.compile(
    r"(?:AGENTS\.md|README\.md|\.gitignore|ai/README\.md|shared/[^/]+|"
    r"tools/.+|\.github/.+|ai/[^/]+/work/handoffs/.+)")


def privacy(files):
    for name, path in files.items():
        if (re.search(r"(?i)(?:^|/)(?:\.env(?:\..*)?|id_rsa|.*\.(?:pfx|key|pem|kdbx|p12))$", name)
                or SECRET.search(name) or SECRET.search(payload(path).decode("utf-8-sig"))):
            raise ValueError("possible_private_material")


def entries(name, body):
    match = LOG.fullmatch(name)
    if not match:
        return []
    owner, when = match.groups()
    date.fromisoformat(when)
    records = []
    for line in body.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [s.strip() for s in line.strip().strip("|").split("|")]
        if cells[0] == "时间" or re.fullmatch(r"[-:]+", cells[0]):
            continue
        if (len(cells) != 7 or not all(cells) or cells[2] != owner
                or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", cells[0])
                or not re.fullmatch(r"SB-\d{8}-[a-z][a-z0-9-]*-\d{2,}", cells[1])):
            raise ValueError("invalid_activity_row")
        records.append((owner, cells[3], cells[4].split("、")))
    return records


def check_changes(old, new, agents):
    """old/new contain changed file names only. Other than journals, content is optional."""
    rows, required = [], []
    for path in sorted(old.keys() | new.keys()):
        if LOG.fullmatch(path):
            before = old.get(path, "")
            after = new.get(path, "")
            if path not in new or not after.startswith(before):
                raise ValueError("activity_not_append_only")
            additions = entries(path, after[len(before):])
            if any(owner not in agents for owner, _, _ in additions):
                raise ValueError("unregistered_agent")
            rows.extend(additions)
        elif path not in new or IMPORTANT.fullmatch(path):
            required.append(path)
    for path in required:
        actions = {"修改", "新增", "写入", "移动"} if path in new else {"删除", "移动"}
        if not any(action in actions and (not path.startswith("ai/") or path.count("/") < 2
                   or path.split("/")[1] == owner)
                   and path in [s.strip().strip(chr(96)) for s in targets]
                   for owner, action, targets in rows):
            raise ValueError("missing_activity_coverage")
    return dict(important_changes=len(required), new_entries=len(rows))


def compare_git(root, base, agents):
    if not re.fullmatch("[0-9a-f]{40}", base):
        raise ValueError("full_base_sha_required")

    def git(*args):
        try:
            return subprocess.check_output(["git", *args], cwd=root,
                                           stderr=subprocess.DEVNULL).decode("utf8")
        except (OSError, subprocess.CalledProcessError):
            raise ValueError("git_comparison_failed") from None

    git("merge-base", "--is-ancestor", base, "HEAD")
    old, new = {}, {}
    changes = git("diff", "--no-ext-diff", "--no-renames", "--name-status", "-z", base, "HEAD", "--")
    tokens = iter(changes.rstrip("\0").split("\0") if changes else [])
    for status, path in zip(tokens, tokens):
        for target, ref, skip in ((old, base, "A"), (new, "HEAD", "D")):
            if status != skip:
                target[path] = git("show", f"{ref}:{path}") if LOG.fullmatch(path) else ""
    return check_changes(old, new, agents)

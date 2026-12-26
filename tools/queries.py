"""Small deterministic query grammar. Never infer a project from a version."""
import re
import unicodedata

NUM = r"(?:[0-9]+|[零〇一二三四五六七八九十百千两]+)"
VERSION = re.compile(rf"第\s*({NUM})\s*版|(?<![a-z])v(?:ersion)?\s*([0-9]+)")
NEG = r"(?:不要给我|不要|不用|不看|别给我|别给|排除|不需要|不想要|不查|不找|exclude\b|not\b|except\b)"
VERB = r"(?:只需要|只要|只看|只找|还需要|还要|也要|再要|需要|想要|要|改查|改成|给我|查找|查看|找|看|请查|查|show\b|only\b|find\b|include\b|also\b)"
SPLIT = re.compile(r"\s*(?:[,;、。]|但是|但|而是|以及|还有|和|与|\band\b|\bbut\b)\s*")


def normal(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def number(value):
    if value.isascii():
        return int(value)
    s = value.replace("两", "二").replace("〇", "零")
    digits = "零一二三四五六七八九"
    if not any(c in "十百千" for c in s):
        return int("".join(str(digits.index(c)) for c in s))
    total, last, digit = 0, 10000, None
    for i, c in enumerate(s):
        if c in digits:
            if digit not in (None, 0):
                raise ValueError("invalid_version")
            digit = digits.index(c)
        else:
            unit = {"十": 10, "百": 100, "千": 1000}[c]
            if unit >= last or (not digit and not (i == 0 and unit == 10)):
                raise ValueError("invalid_version")
            total += unit * (digit or 1)
            last, digit = unit, None
    return total + (digit or 0)


def parse(query, names, kinds):
    """Return a single explicit project, then positive and negative (version, kind) pairs."""
    query = normal(query).strip("。!? ")
    if query in names:
        return names[query], [(None, None)], []
    # Protect exact aliases containing conjunctions before splitting into clauses.
    if not query or "\x00" in query or len(query) > 2000:
        return None
    aliases = sorted(names, key=len, reverse=True)
    if not aliases:
        return None
    alias_re = re.compile("|".join(map(re.escape, aliases)))
    named = []

    def token(m):
        named.append(names[m[0]])
        return "\x00"

    query = alias_re.sub(token, query)
    if len(set(named)) != 1:
        return None
    if callable(kinds):
        kinds = kinds(named[0])
    # Adjacent positive and negative clauses can omit a comma.
    query = re.sub(r"(?<=[\w\x00])(?=(?:不要|别给我|排除)(?:第|\x00))", ",", query)
    parts = [s for s in SPLIT.split(query) if s]
    positive, negative = [], []
    for i, part in enumerate(parts):
        part = re.sub(r"^(?:我|请|帮我|麻烦|please\b)\s*", "", part).strip()
        if part.startswith(("改查", "改成")):
            positive.clear()
        extra = part.startswith("除了")
        if extra:
            part = part[2:].strip()
            if i + 1 >= len(parts) or not re.match(r"^(?:我)?(?:还要|也要|还需要|只要|只看|只需要)", parts[i+1]):
                return None
        neg = bool(re.match(NEG, part) or re.search(NEG + r"$", part))
        if extra:
            neg = "只" in parts[i+1]
        part = re.sub("^" + NEG + "|" + NEG + "$", "", part).strip()
        part = re.sub(r"^(?:请|我)?\s*" + VERB, "", part).strip()
        part = re.sub(r"(?:就行|即可|就好|就可以)$", "", part).strip()
        if part.count("\x00") > 1:
            return None
        has_name = "\x00" in part
        if has_name:
            part = part.replace("\x00", "").strip()
        # A second bare version after an exclusion needs a positive verb.
        if negative and not positive and not neg and not re.search(VERB, parts[i]):
            return None
        versions = list(VERSION.finditer(part))
        if len(versions) > 1:
            return None
        version = None
        if versions:
            match = versions[0]
            version = number(match[1] or match[2])
            part = (part[:match.start()] + part[match.end():]).strip()
        kind = re.sub(r"^的\s*|\s*的$", "", part).strip() or None
        if kind and kind not in kinds:
            return None
        if kind and isinstance(kinds, dict):
            kind = kinds[kind]
        if not has_name and version is None and kind is None:
            return None
        dest = negative if neg else positive
        if (version, kind) not in dest:
            dest.append((version, kind))
    return (named[0], positive, negative) if positive else None

#!/usr/bin/env python3
"""Check a post against the house style. Exits 1 if anything fails.

Style: long sentences, long paragraphs, em dashes, semicolons, exclamation marks.
Structure: front matter `keyDesign` names the heading of the section that shows
the key design decision. It must be one of the first MAX_POSITION sections
(a section about working with an AI doesn't count) and show it with a figure, table, code block or
numbered steps, unless the opening already has an .svg diagram. A post with no design decision says
keyDesign = "none: <reason>". References: a section that names a part (C2, Q4) shows or links a schematic, and
one that mentions a schematic, plot or screenshot shows or links it.
Title: names the subject, with no hooks, and is listed in approved-titles.txt.
Repo: the post links https://github.com/jescarri/<repo>, or the front matter says
repo = "none: <reason>".
Pages with robots = noindex are skipped.
A quotation counts as one word, because quotes stay verbatim.
"""
import os
import re
import sys

MAX_WORDS = 25
MAX_SENTENCES = 4
MAX_POSITION = 2
AI_SECTION = re.compile(r"\b(Claude|ChatGPT|Gemini|Copilot|AI)\b")
# Phrases Jesus rejected. Add to this list whenever they reject another one.
BANNED = ["who did what", "can itself be tested", "on paper", "earn their keep",
          "usual ratio", "story for another day", "third wheel", "rolled the dice"]


PART = re.compile(r"\b(?:R|C|Q|D|U|J|L|FL|SW|LED)\d{1,2}\b")
FIGURE_WORD = re.compile(r"\b(schematic|diagram|screenshot|plot|drawing|datasheet)s?\b", re.I)


def check_references(text):
    """Every section that names a part or a figure must show it or link to it."""
    problems = []
    for heading, body in split_sections(text)[1]:
        code = "```" in body
        body = re.sub(r"^```.*?^```", "", body, flags=re.M | re.S)
        targets = re.findall(r'src="([^"]+)"|\]\(([^)\s]+)', body)
        targets = [a or b for a, b in targets]
        prose = re.sub(r"\{\{<.*?>\}\}|\]\([^)]*\)|`[^`]*`", " ", body)
        where = heading or "(opening)"
        parts = sorted(set(PART.findall(prose)))
        if parts and not any("schematic" in t.lower() for t in targets):
            problems.append(f'"{where}" names {", ".join(parts)} without showing '
                            "or linking a schematic (file name must contain 'schematic')")
        word = FIGURE_WORD.search(prose)
        if word and not targets and not code:
            problems.append(f'"{where}" mentions a {word[0].lower()} without showing or linking it')
    return problems


TITLE_RULES = [
    ("first or second person", re.compile(r"\b(I|[Mm]e|[Mm]y|[Ww]e|[Oo]ur|[Yy]ou|[Yy]our)\b")),
    ("story clause", re.compile(r",\s+(and|so|but|then)\b|\b(until|then|turns out|finally|why|meets)\b", re.I)),
    ("before/after numbers", re.compile(r"\bfrom\b.*\d.*\bto\b.*\d", re.I)),
]
TEASER_RULES = [
    ("count used as a hook", re.compile(
        r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(\w+\s+)?"
        r"(bugs?|mistakes?|lessons?|reasons?|things?|ways?|tips?|tricks?|parts?|problems?|"
        r"surprises?|good ideas?)\b", re.I)),
    ("question, exclamation or ellipsis", re.compile(r"[?!\u2026]|\.\.\.")),
    ("teaser word", re.compile(
        r"\b(secrets?|sneaky|surprising\w*|shocking\w*|journey|chasing|deep dive|ultimate|"
        r"nobody|gone wrong|game.chang\w*|unlock\w*|the truth|you need to know)\b", re.I)),
]
APPROVED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "approved-titles.txt")


def check_title(text):
    """Titles and summaries name the subject. Jesus approves every title."""
    front, problems = split_sections(text)[0], []
    with open(APPROVED) as f:
        approved = {x.strip() for x in f if x.strip() and not x.startswith("#")}
    for key in ("title", "seoTitle", "summary"):
        m = re.search(rf"""^{key}\s*[:=]\s*(["'])(.*)\1\s*$""", front, re.M)
        if not m:
            continue
        rules = TEASER_RULES if key == "summary" else TITLE_RULES + TEASER_RULES
        problems += [f"{key}: {name}: {m[2]}" for name, rule in rules if rule.search(m[2])]
        if key != "summary" and m[2] not in approved:
            problems.append(f"{key} not approved by Jesus: {m[2]}")
    return problems


def check_repo(text):
    """A post links the project's public repo, or says why there isn't one."""
    front, sections = split_sections(text)
    if re.search(r"""^repo\s*[:=]\s*["']none:\s*\S+""", front, re.M):
        return []
    if any("https://github.com/jescarri/" in body for _, body in sections):
        return []
    return ['no link to the project repo. Add it, or set repo = "none: <reason>"']


def check_banned(path, text):
    found = 0
    for n, line in enumerate(text.split("\n"), 1):
        for phrase in BANNED:
            if phrase in line.lower():
                found += 1
                print(f'{path}:{n}: rejected phrase "{phrase}"')
    return found


def review(path):
    """Print the title, headings and short sentences, to be read one by one."""
    with open(path) as f:
        front, sections = split_sections(f.read())
    print("\n".join(x for x in front.split("\n") if re.match(r"(title|seoTitle|summary)", x)))
    for heading, body in sections:
        print(f"\n## {heading or '(opening)'}")
        body = re.sub(r"^```.*?^```", "", body, flags=re.M | re.S)
        for para in body.split("\n\n"):
            if para.strip()[:1] in ("|", "{", "!", "<", ""):
                continue
            for x in re.split(r"(?<=[.?!])\s+", para.strip()):
                if heading is None or x.startswith("###") or 2 < len(x.split()) <= 12:
                    print("  " + x)


def split_sections(text):
    """Return (front matter, [(heading, body)]); the opening has heading None."""
    lines = text.split("\n")
    mark = lines[0].strip()
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == mark), 0)
    sections, fence = [(None, [])], False
    for line in lines[end + 1:]:
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        if line.startswith("## ") and not fence:
            sections.append((line[3:].strip(), []))
        else:
            sections[-1][1].append(line)
    return "\n".join(lines[1:end]), [(h, "\n".join(b)) for h, b in sections]


def check_key_design(text):
    """Return a list of problems with the placement of the key design decision."""
    front, sections = split_sections(text)
    m = re.search(r"""^keyDesign\s*[:=]\s*(["'])(.*)\1\s*$""", front, re.M)
    if not m:
        return ["no keyDesign in the front matter: name the key design section"]
    want = m[2].strip()
    if want.lower().startswith("none"):
        ok = re.match(r"none:\s*\S+", want, re.I)
        return [] if ok else ['keyDesign "none" needs a reason: "none: <reason>"']
    counted = [h for h, _ in sections if h and not AI_SECTION.search(h)]
    if want not in counted:
        return [f'keyDesign "{want}" is not a "##" heading in this post']
    problems = []
    position = counted.index(want) + 1
    if position > MAX_POSITION:
        problems.append(f'BURIED: key design "{want}" is section {position} of '
                        f"{len(counted)}, must be in the first {MAX_POSITION}")
    shown = re.search(r"\{\{<\s*figure|!\[|^\s*```|^\||^1\. ", dict(sections)[want], re.M)
    if not shown and ".svg" not in sections[0][1]:
        problems.append(f'key design "{want}" has no figure, table, code or numbered steps')
    return problems


def prose_blocks(text):
    """Yield (line number, kind, text) for paragraphs, list items and headings."""
    lines = text.split("\n")
    fence = None
    start = 0
    if lines and lines[0].strip() in ("+++", "---"):
        mark = lines[0].strip()
        start = next((i for i in range(1, len(lines)) if lines[i].strip() == mark), 0) + 1
    block, first = [], 0

    def flush():
        if block:
            yield first, "text", " ".join(block)
            block.clear()

    for i in range(start, len(lines)):
        s = lines[i].strip()
        if fence:
            if s.startswith(fence):
                fence = None
            continue
        if s.startswith(("```", "~~~")):
            yield from flush()
            fence = s[:3]
        elif not s or s.startswith(("{{", "|", "![", "<")):
            yield from flush()
        elif s.startswith("#"):
            yield from flush()
            yield i + 1, "heading", s.lstrip("# ")
        else:
            item = re.match(r"([-*]|\d+\.)\s+", s)
            if item:
                yield from flush()
                s = s[item.end():]
            if not block:
                first = i + 1
            block.append(s)
    yield from flush()


def plain(s):
    s = re.sub(r"\[([^\]]*)\]\((?:[^()]|\([^)]*\))*\)", r"\1", s)
    s = re.sub(r"`[^`]*`", "CODE", s)
    return s.replace("**", "").replace("*", "")


def main(path):
    count = found = 0
    with open(path, encoding="utf-8") as f:
        source = f.read()
    if re.search(r"^robots\s*[:=].*noindex", split_sections(source)[0], re.M):
        print(f"{path}: noindex page, skipped")
        return 0
    blocks = list(prose_blocks(source))
    found += check_banned(path, source)
    for p in check_key_design(source) + check_references(source) + check_repo(source) + check_title(source):
        found += 1
        print(f"{path}: {p}")
    for line, kind, raw in blocks:
        text = plain(raw)
        problems = []
        count += len(text.split())
        if re.search(r"[\u2014;]|\s--\s", text):
            problems.append("em dash or semicolon")
        if "!" in text:
            problems.append("exclamation mark")
        if kind == "text":
            sentences = [x for x in re.split(r"(?<=[.?!:])\s+", text) if x]
            if len([x for x in sentences if not x.endswith(":")]) > MAX_SENTENCES:
                problems.append(f"{len(sentences)} sentences in one paragraph")
            for x in sentences:
                words = len(re.sub(r"[\"\u201c][^\"\u201d]+[\"\u201d]", "QUOTE", x).split())
                if words > MAX_WORDS:
                    problems.append(f"{words}-word sentence: {x[:70]}...")
        for p in problems:
            found += 1
            print(f"{path}:{line}: {p}")
    print(f"{count} words of prose, {found} findings")
    return 1 if found else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: check.py [--review] POST.md [POST.md ...]")
    if sys.argv[1] == "--review":
        for p in sys.argv[2:]:
            review(p)
        sys.exit(0)
    sys.exit(max([main(p) for p in sys.argv[1:]]))

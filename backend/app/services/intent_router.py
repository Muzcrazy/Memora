from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List
from urllib.parse import urlparse

URL_REGEX = re.compile(r"https?://[^\s<>()\"'\]]+", re.IGNORECASE)

BOILERPLATE_PREFIXES = [
    r"^(?:i\s+want\s+to\s+)?(?:please\s+)?(?:save|add|bookmark|store|capture|remember)\s+(?:all\s+)?(?:these|this|the\s+following|\w+\s+)?(?:websites?|links?|urls?|resources?|pages?|items?)?\s*(?:separately\s*)?(?:(?:in|to)\s+(?:my\s+)?(?:vault|collection))?\s*(?:separately)?[:\s\-—.]*$",
]


@dataclass
class ExtractedURLEntry:
    url: str
    note: str
    suggested_title: str


def _clean_url_trailing_punct(raw: str) -> str:
    while raw and raw[-1] in ".,;!?":
        raw = raw[:-1]
    return raw


def _clean_note_fragment(text: str) -> str:
    s = text.strip()
    # Strip trailing list marker belonging to the NEXT URL item (e.g. "\n2. " or "\n- ")
    s = re.sub(r"\n\s*(?:\d+[.)]|[-*•])\s*$", "", s).strip()
    # Collapse internal newlines/spaces into clean single spaces
    s = re.sub(r"\s+", " ", s).strip()
    # Strip leading list markers or separators
    s = re.sub(r"^(?:\d+[.)]\s*|[-*•]+\s*|[—–\-:|]+\s*)", "", s).strip()
    s = re.sub(r"[\s—–\-:|]+$", "", s).strip()
    if not s:
        return ""
    low = s.lower()
    for pat in BOILERPLATE_PREFIXES:
        if re.match(pat, low):
            return ""
    s = re.sub(
        r"^(?:i\s+want\s+to\s+)?(?:please\s+)?(?:save|add|bookmark|store|capture)\s+(?:all\s+)?(?:these|this)?\s*(?:websites?|links?|urls?|resources?)?\s*(?:(?:in|to)\s+(?:my\s+)?(?:vault|collection))?\s*(?:separately)?\s*[:\-—]+\s*",
        "",
        s,
        flags=re.IGNORECASE,
    ).strip()
    return s


def _suggested_title_from_url(url: str) -> str:
    parsed = urlparse(url)
    host = (parsed.hostname or "").replace("www.", "")
    path = parsed.path.strip("/")
    if path:
        tail = path.split("/")[-1].replace("-", " ").replace("_", " ")
        if tail:
            return f"{host} — {tail[:80]}"
    return host or url


def extract_urls_with_descriptions(message: str) -> List[ExtractedURLEntry]:
    """
    Extract distinct URLs and associate each URL with its nearest personal description.
    Supports numbered lists, bullets, paragraphs, multi-line descriptions, multi-URL sentences, and before/after notes.
    """
    matches = list(URL_REGEX.finditer(message))
    if not matches:
        return []

    seen_urls: set[str] = set()
    entries: List[ExtractedURLEntry] = []

    for idx, match in enumerate(matches):
        url = _clean_url_trailing_punct(match.group(0))
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)

        prev_end = matches[idx - 1].end() if idx > 0 else 0
        next_start = matches[idx + 1].start() if idx + 1 < len(matches) else len(message)

        before_raw = message[prev_end : match.start()]
        after_raw = message[match.end() : next_start]

        # Take the paragraph immediately following the URL (handles same-line AND next-line descriptions)
        after_block = after_raw.split("\n\n")[0]
        after_clean = _clean_note_fragment(after_block)

        # If multiple URLs in same sentence without newlines, split around ' and ' or ';'
        if idx + 1 < len(matches) and "\n" not in after_raw:
            after_clean = _clean_note_fragment(re.split(r"\s+(?:and|&)\s+|;\s*", after_raw)[0])

        note = after_clean
        if not note:
            before_block = before_raw.split("\n\n")[-1].split("\n")[-1]
            note = _clean_note_fragment(before_block)

        entries.append(
            ExtractedURLEntry(
                url=url,
                note=note,
                suggested_title=_suggested_title_from_url(url),
            )
        )

    return entries


def classify_intent(message: str) -> str:
    """
    Deterministic intent router:
    RECALL | CAPTURE | CAPTURE_SINGLE | MANAGE | UPDATE | DELETE | GENERAL
    """
    low = message.strip().lower()
    urls = extract_urls_with_descriptions(message)

    # 1. Explicit recall questions asking whether something already exists (always RECALL even with URLs)
    explicit_recall_questions = [
        r"\bdid i save\b",
        r"\bwhat did i save\b",
        r"\bwhat websites have i saved\b",
        r"\bwhat resources have i saved\b",
        r"\bhave i saved\b",
        r"\bdo i have\b",
        r"\bfind my previously saved\b",
        r"\bshow me (?:resources|items|websites|links|projects)\b",
    ]
    if any(re.search(pat, low) for pat in explicit_recall_questions):
        if "find related" in low:
            return "MANAGE"
        return "RECALL"

    # 2. Explicit general questions without save intent
    general_markers = [
        r"^explain\b",
        r"^what does\b",
        r"^what is\b",
        r"^how does\b",
        r"^summarize\b",
        r"^tell me about\b",
    ]
    if any(re.search(pat, low) for pat in general_markers) and not re.search(
        r"\b(save|add to my vault|add to my collection|bookmark|store)\b", low
    ):
        return "GENERAL"

    # 3. Explicit capture instructions with URLs take precedence over general keywords in descriptions
    save_markers = [
        r"\bsave\b",
        r"\badd\b.*\b(?:vault|collection)\b",
        r"\badd\s+(?:this|these|all|it|them)\b",
        r"\bstore\b.*\b(?:websites?|links?|urls?|resources?|separately|vault)\b",
        r"\bbookmark\b",
        r"\bcapture\b",
        r"\bcreate\b.*\bresources?\b",
    ]
    if urls and any(re.search(pat, low) for pat in save_markers):
        return "CAPTURE" if len(urls) > 1 else "CAPTURE_SINGLE"

    # Multiple URLs pasted directly with descriptions (not a question)
    if len(urls) >= 2 and not low.rstrip().endswith("?"):
        return "CAPTURE"

    # 4. General recall keywords (when not a capture command)
    recall_markers = [
        r"\bshow me\b",
        r"\bfind\b",
        r"\bsearch\b",
        r"\brelated to\b",
    ]
    if any(re.search(pat, low) for pat in recall_markers):
        if "find related" in low:
            return "MANAGE"
        return "RECALL"

    # 5. Delete intent
    if re.search(r"\b(remove|delete)\b", low):
        return "DELETE"

    # 6. Update / note intent
    if re.search(r"\b(add (?:a |another )?(?:personal )?note|update note|append note)\b", low):
        return "UPDATE"

    # 7. Management actions (collections, mark completed, find related)
    if re.search(
        r"\b(create (?:a )?collection|new collection|add (?:these|this|resources?) to|mark .* (?:completed|finished|done)|find related)\b",
        low,
    ):
        return "MANAGE"

    return "RECALL"

"""Trace repeated wording in a private Studio writer JSONL without running a model.

Use one intact writer log. Supply the opening separately if known, since it is
absent from the writer rows. A silent stop and any note on it can be absent too.
First observed means first in this material. A match or a quotation mark alone
cannot establish authorship, memory access or a speaker's intention.

Run python -m probes.scope_page_sources RECORD TERM [TERM ...]. The default
report omits source prose. Use --include-text only for private reading.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

_WORD = re.compile(r"[^\W_]+(?:['’_][^\W_]+)*")
# These are visible marks in a field. Apostrophes inside words do not open
# or close a quotation. Markdown block quotes are considered one line at a time.
_QUOTES = (
    re.compile(r'“([^“”\n]+)”'),
    re.compile(r'"([^"\n]+)"'),
    re.compile(r"(?<!\w)‘([^‘\n]+?)’(?!\w)"),
    re.compile(r"(?<!\w)'((?:[^'\n]|(?<=\w)'(?=\w))+)'(?!\w)"),
    re.compile(r"^[ \t]*>[ \t]*(.+)$", re.MULTILINE),
)


def _sources(rows, opening):
    if opening is not None:
        if not isinstance(opening, str) or not opening.strip():
            raise ValueError("Expected a nonempty opening")
        yield None, "opening", opening
    identity = None
    for turn, row in enumerate(rows, 1):
        if not isinstance(row, dict) or type(row.get("turn")) is not int or row["turn"] != turn:
            raise ValueError(f"Expected consecutive writer turns starting at 1, found a gap at {turn}")
        current = (row.get("model"), row.get("served_name"))
        if identity is None:
            identity = current
        text = row.get("text")
        if (not all(isinstance(s, str) and s for s in current) or current != identity
                or not isinstance(text, str)
                or hashlib.sha256(text.encode()).hexdigest() != row.get("reply_sha256")):
            raise ValueError(f"Invalid writer identity or reply receipt on turn {turn}")
        geometry = row.get("geometry")
        underneath = row.get("underneath")
        if (not isinstance(geometry, dict) or "custom_note_injected" not in geometry
                or not isinstance(underneath, dict)):
            raise ValueError(f"Incomplete note evidence on turn {turn}")
        note = geometry["custom_note_injected"]
        if ((note is not None and (not isinstance(note, str) or not note.strip()))
                or (underneath.get("transition_bridge") == "human_note") != (note is not None)):
            raise ValueError(f"Inconsistent note evidence on turn {turn}")
        if note is not None:
            yield turn, "note", note
        yield turn, "writer", text
    if identity is None:
        raise ValueError("No writer rows")


def _fold(word):
    return word.casefold().replace("’", "'")


def _quote_sources(prior, quote, offset):
    """Link the whole marked passage, not just one word inside it."""
    target = tuple(map(_fold, _WORD.findall(quote)))
    skip = len(_WORD.findall(quote, 0, offset))
    first = None
    for number, (text, pos, words, index) in enumerate(prior, 1):
        start = index - skip
        if start < 0 or words[start:start + len(target)] != target:
            continue
        if first is None:
            first = number
        if pos >= offset and text.startswith(quote, pos - offset):
            return first, number
    return first, None


def trace_sources(rows, terms, *, opening=None, include_text=False):
    """Return JSON-ready evidence in writer order, then source character order.

    Each query matches consecutive whole words within one field, ignoring case,
    punctuation between words and emphasis. Offsets are zero-based Python slices
    in that unmodified field. Links are one-based occurrence numbers within a
    term. quoted_words_of compares the whole marked passage to earlier fields
    using the same word rules. verbatim_quote_of also requires the exact text
    inside the marks, case and punctuation included.
    """
    if isinstance(terms, str):
        raise ValueError("Pass a sequence of search terms")
    queries = []
    for term in terms:
        if not isinstance(term, str) or not _WORD.search(term):
            raise ValueError("Each term must contain at least one word")
        queries.append((term, tuple(map(_fold, _WORD.findall(term)))))
    if not queries:
        raise ValueError("Supply at least one term")

    fields = []
    for turn, role, text in _sources(rows, opening):
        spans = list(_WORD.finditer(text))
        words = tuple(_fold(m[0]) for m in spans)
        marks = [m.span(1) for pattern in _QUOTES for m in pattern.finditer(text)]
        fields.append((turn, role, text, spans, words, marks))

    results = []
    for term, target in queries:
        prior = []
        last = {}
        hits = []
        for turn, role, text, spans, words, marks in fields:
            field_hits = []
            for i in range(len(words) - len(target) + 1):
                if words[i:i + len(target)] != target:
                    continue
                start, end = spans[i].start(), spans[i + len(target) - 1].end()
                bounds = min(((a, b) for a, b in marks if a <= start and end <= b),
                             key=lambda pair: pair[1] - pair[0], default=None)
                quote = same_words = exact = None
                if bounds:
                    left, right = bounds
                    quote = text[left:right]
                    same_words, exact = _quote_sources(prior, quote, start - left)
                hit = dict(occurrence=len(hits) + 1, turn=turn, role=role, start=start, end=end,
                           first_observed=not hits,
                           previous_same_role=last.get(role),
                           previous_other_role=max((n for r, n in last.items() if r != role), default=None),
                           quoted=bool(bounds), quoted_words_of=same_words, verbatim_quote_of=exact)
                if include_text:
                    hit.update(text=text[start:end], quote_text=quote,
                               context=text[max(0, start - 72):end + 72])
                hits.append(hit)
                field_hits.append((text, start, words, i))
                last[role] = len(hits)
            prior.extend(field_hits)
        results.append(dict(term=term, occurrences=hits))
    return dict(writer_turns=fields[-1][0], opening_supplied=opening is not None,
                notes=sum(role == "note" for _, role, *_ in fields),
                scope="Writer turns can differ from journal entries. Silent turns can be missing. "
                      "First observed wording does not establish authorship or recall.",
                terms=results)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("record", type=Path)
    parser.add_argument("terms", nargs="+")
    parser.add_argument("--opening-file", type=Path, help="Exact opening supplied separately from the trace")
    parser.add_argument("--include-text", action="store_true", help="Include private wording and nearby context")
    args = parser.parse_args(argv)
    opening = args.opening_file.read_bytes().decode("utf-8") if args.opening_file else None
    with args.record.open(encoding="utf-8") as f:
        report = trace_sources((json.loads(line) for line in f), args.terms,
                               opening=opening, include_text=args.include_text)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

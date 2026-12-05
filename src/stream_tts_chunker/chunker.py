"""Turn a stream of LLM token deltas into chunks a TTS engine can speak.

Goals:
  * start speaking early (the first chunk may end at a comma),
  * never cut inside "Dr.", "3.14", "e.g." and similar,
  * understand Hindi/Indic sentence ends (the danda, U+0964 and U+0965),
  * drop markdown that would be read aloud ("**bold**", "# heading", links).

Pure Python, no dependencies.
"""

from __future__ import annotations

import re
from typing import Iterable, Iterator

SENTENCE_END = ".!?\u0964\u0965"  # . ! ? and the Devanagari danda / double danda
CLAUSE_END = ",;:\u2014"  # comma, semicolon, colon, em dash
CLOSERS = "\"')]\u201d\u2019"

ABBREVIATIONS = {
    "dr", "mr", "mrs", "ms", "prof", "sr", "jr", "st", "vs", "etc",
    "e.g", "i.e", "no", "rs", "approx", "inc", "ltd", "co",
}

_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_URL = re.compile(r"https?://\S+")
_MD_MARKS = re.compile(r"[*_`#>~]+")
_SPACES = re.compile(r"\s+")


def clean_for_speech(text: str) -> str:
    """Remove markdown and URLs, collapse whitespace."""
    text = _LINK.sub(r"\1", text)
    text = _URL.sub("", text)
    text = _MD_MARKS.sub("", text)
    return _SPACES.sub(" ", text).strip()


def _is_sentence_boundary(buf: str, i: int) -> bool:
    """True if buf[i] (a sentence-end char) really ends a sentence.

    A boundary needs lookahead, so the caller only asks when a following
    character exists in the buffer.
    """
    ch = buf[i]
    j = i + 1
    while j < len(buf) and buf[j] in CLOSERS:
        j += 1
    if j >= len(buf):
        return False  # need more text to decide
    if ch in "\u0964\u0965!?":
        return buf[j].isspace()
    # ch == "."
    if buf[j] == ".":
        return False  # ellipsis in progress
    if not buf[j].isspace():
        return False  # "3.14", "file.py", "a.b"
    k = i
    while k > 0 and (buf[k - 1].isalnum() or buf[k - 1] == "."):
        k -= 1
    word = buf[k:i].lower()
    if word in ABBREVIATIONS:
        return False
    if len(word) == 1 and word.isalpha():
        return False  # initials: "J. K. Rowling"
    return True


class Chunker:
    """Incremental chunker. Feed deltas, collect ready chunks, then flush()."""

    def __init__(self, first_chunk_min: int = 12, min_chars: int = 24, max_chars: int = 160):
        if not 0 < first_chunk_min <= min_chars <= max_chars:
            raise ValueError("need 0 < first_chunk_min <= min_chars <= max_chars")
        self.first_chunk_min = first_chunk_min
        self.min_chars = min_chars
        self.max_chars = max_chars
        self._buf = ""
        self._emitted = 0

    def feed(self, delta: str) -> list[str]:
        self._buf += delta
        out: list[str] = []
        while True:
            cut = self._find_cut()
            if cut is None:
                break
            raw, self._buf = self._buf[:cut], self._buf[cut:]
            chunk = clean_for_speech(raw)
            if chunk:
                out.append(chunk)
                self._emitted += 1
        return out

    def flush(self) -> list[str]:
        chunk = clean_for_speech(self._buf)
        self._buf = ""
        if chunk:
            self._emitted += 1
            return [chunk]
        return []

    def _threshold(self) -> int:
        return self.first_chunk_min if self._emitted == 0 else self.min_chars

    def _find_cut(self) -> int | None:
        buf = self._buf
        need = self._threshold()
        for i, ch in enumerate(buf):
            if ch in SENTENCE_END:
                if len(clean_for_speech(buf[: i + 1])) >= need and _is_sentence_boundary(buf, i):
                    return self._consume_closers(i + 1)
            elif ch in CLAUSE_END and self._emitted == 0:
                # only the very first chunk may stop at a clause, to cut time-to-first-audio
                if (
                    i + 1 < len(buf)
                    and buf[i + 1].isspace()
                    and len(clean_for_speech(buf[: i + 1])) >= need
                ):
                    return i + 1
        if len(buf) >= self.max_chars:
            space = buf.rfind(" ", 0, self.max_chars)
            return space + 1 if space > 0 else self.max_chars
        return None

    def _consume_closers(self, pos: int) -> int:
        while pos < len(self._buf) and self._buf[pos] in CLOSERS:
            pos += 1
        return pos


def chunk_stream(deltas: Iterable[str], **kwargs) -> Iterator[str]:
    """Wrap an iterable of token deltas; yield speakable chunks."""
    c = Chunker(**kwargs)
    for d in deltas:
        yield from c.feed(d)
    yield from c.flush()

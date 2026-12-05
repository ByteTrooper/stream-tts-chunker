# stream-tts-chunker

Turns a stream of LLM token deltas into chunks a TTS engine can speak, so a voice agent starts talking before the LLM has finished its answer.

Pure Python, no dependencies.

## Why

In a real-time STT -> LLM -> TTS pipeline, time to first audio depends on how soon you can hand TTS something it can say cleanly. Splitting naively on "." breaks on "Dr. Rao", "3.14" and "J. K. Rowling", and misses the Hindi danda. This is a small, tested piece that handles those cases.

## What it does

- Sentence boundaries on `. ! ?` and the Devanagari danda / double danda (`।`, `॥`).
- Does not split after common abbreviations (Dr., Mr., Rs., e.g., ...), single-letter initials, or inside decimals and file names.
- The first chunk may end at a comma, semicolon or colon so audio starts sooner. Later chunks only end at sentence boundaries.
- Hard length cap: splits at the last space before `max_chars`.
- Strips markdown marks and URLs so the TTS does not read them out.
- Result does not depend on how the stream is cut into deltas (tested at 1, 7 and 500 characters per delta).

## Use

```python
from stream_tts_chunker import chunk_stream

deltas = ["Sure thing, ", "let me check. ", "Your order ", "ships Monday."]
for chunk in chunk_stream(deltas):
    print(chunk)   # send each chunk to your TTS
```

Incremental form:

```python
from stream_tts_chunker import Chunker

c = Chunker(first_chunk_min=12, min_chars=24, max_chars=160)
for delta in llm_stream:
    for chunk in c.feed(delta):
        tts.say(chunk)
for chunk in c.flush():
    tts.say(chunk)
```

## Run the tests

```
pip install pytest
pytest -q
```

## Limits (not tested or not handled)

- English and Hindi punctuation only. Other scripts and their sentence marks are untested.
- The abbreviation list is short and English-centric. Extend `ABBREVIATIONS` for your domain.
- It does not normalise numbers, dates or currency for speech ("Rs. 500" is passed through as text).
- Not benchmarked against a real TTS engine. Chunk sizes are defaults, tune them for yours.
- Markdown handling is a simple character strip, not a parser.

All examples and tests use synthetic text.

License: MIT

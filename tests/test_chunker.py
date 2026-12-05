import pytest

from stream_tts_chunker import Chunker, chunk_stream, clean_for_speech


def run(text, step=3, **kw):
    deltas = [text[i : i + step] for i in range(0, len(text), step)]
    return list(chunk_stream(deltas, **kw))


def test_basic_sentences():
    out = run("Your order is confirmed. It will arrive on Monday. Anything else?", first_chunk_min=12, min_chars=14)
    assert out == ["Your order is confirmed.", "It will arrive on Monday.", "Anything else?"]


def test_split_size_does_not_change_result():
    text = "Hello there, how can I help you today? I can check your balance. Just ask."
    assert run(text, step=1) == run(text, step=7) == run(text, step=500)
    assert len(run(text, step=1)) >= 2


def test_abbreviation_and_decimal_not_split():
    out = run("Dr. Rao quoted 3.14 as pi. Then he left.")
    assert out == ["Dr. Rao quoted 3.14 as pi.", "Then he left."]


def test_initials_not_split():
    out = run("The author J. K. Rowling wrote it. Good book.")
    assert out[0] == "The author J. K. Rowling wrote it."


def test_hindi_danda():
    out = run("आपका ऑर्डर कन्फर्म हो गया है। यह सोमवार को पहुँचेगा। और कुछ?", first_chunk_min=7, min_chars=7)
    assert out == ["आपका ऑर्डर कन्फर्म हो गया है।", "यह सोमवार को पहुँचेगा।", "और कुछ?"]


def test_first_chunk_may_end_at_comma():
    c = Chunker(first_chunk_min=10)
    out = c.feed("Sure thing, let me look that up for you right now. ")
    assert out[0] == "Sure thing,"


def test_later_chunks_do_not_split_on_commas():
    c = Chunker(first_chunk_min=10)
    out = c.feed("Okay, sure. Well, this is a long one, with commas, and it keeps going until the end. ")
    assert out[-1].startswith("Well, this is a long one, with commas")
    assert len(out) == 2


def test_markdown_and_links_removed():
    assert clean_for_speech("**Total:** see [the docs](https://x.io/a) now `ok`") == "Total: see the docs now ok"


def test_url_removed():
    assert clean_for_speech("Visit https://example.com/path today") == "Visit today"


def test_max_chars_forces_split_on_space():
    text = "word " * 100
    out = run(text, max_chars=40)
    assert all(len(x) <= 40 for x in out)
    assert " ".join(out).split() == text.split()


def test_flush_emits_tail_without_punctuation():
    assert run("No punctuation at the end") == ["No punctuation at the end"]


def test_empty_and_whitespace():
    assert run("") == []
    assert run("   \n  ") == []


def test_bad_params():
    with pytest.raises(ValueError):
        Chunker(first_chunk_min=50, min_chars=10)


def test_no_text_lost():
    text = "Hi! I am a bot. I can't do 2.5 things, but I can do 3. Really. Ok?"
    out = run(text, step=2)
    assert " ".join(out).replace(" ", "") == text.replace(" ", "")

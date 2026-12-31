from io import BytesIO

import pytest

from punched_media_format import Metadata, PunchedMedia, validate


def reparse(entries):
    media = PunchedMedia(bits_per_frame=5, metadata=entries)
    return PunchedMedia.from_bytes(media.to_bytes()).metadata


def test_lookup_keeps_order_and_repeats():
    meta = Metadata([("notes", "a"), ("title", "t"), ("notes", "b")])
    assert meta.get("notes") == "a"
    assert meta.get_all("notes") == ("a", "b")
    assert meta.get("missing") is None
    assert meta.get("missing", "x") == "x"
    assert meta.get_all("missing") == ()
    assert list(meta) == [("notes", "a"), ("title", "t"), ("notes", "b")]
    assert len(meta) == 3 and meta[1] == ("title", "t")


def test_accepts_mapping_and_compares_by_content():
    assert Metadata({"title": "x"}) == Metadata([("title", "x")])
    assert hash(Metadata({"title": "x"})) == hash(Metadata([("title", "x")]))
    assert Metadata({"title": "x"}) != Metadata()


def test_immutable():
    with pytest.raises(AttributeError):
        Metadata().entries = ()


@pytest.mark.parametrize("value", [
    "", " padded ", "a: b", "line\nbreak", "C:\\new", "\\\\n\n\\", "Caf\u00e9 \u6253\u5b54",
    "\u2028 is not a line feed", "\U0001f39e",
])
def test_values_survive_a_round_trip(value):
    assert reparse([("notes", value)]) == Metadata([("notes", value)])


def test_stored_form(build):
    media = PunchedMedia(bits_per_frame=5, metadata=[("notes", "a\nb\\c")])
    assert media.to_bytes() == build(meta=b"notes: a\\nb\\\\c\n")


@pytest.mark.parametrize("key", ["", "Title", "a b", "a_b", "caf\u00e9", "a\n", "\u0661"])
def test_bad_keys(key):
    with pytest.raises(ValueError, match="key"):
        Metadata([(key, "x")])


@pytest.mark.parametrize("value", ["\0", "\t", "a\r\nb", "\x7f", "\x85", "\x9f", "\ud800"])
def test_bad_values(value):
    with pytest.raises(ValueError, match="notes"):
        Metadata([("notes", value)])


def test_wrong_python_types():
    for entries in ([("notes", 1)], [(1, "x")], "ab", ["ab"], [("a", "b", "c")]):
        with pytest.raises(TypeError):
            Metadata(entries)


@pytest.mark.parametrize("raw", [
    b"note: x", b"Note: x\n", b": x\n", b"note:x\n", b"note\n", b"\n", b"note: \\t\n",
    b"note: \\\n", b"note: \xff\n", b"\xef\xbb\xbfnote: x\n", b"note: x\r\n",
    b"note: a\x00\n", b"note: a\tb\n", b"note: \xc2\x85\n", b"title: a\n\nnote: b\n",
])
def test_malformed_metadata_is_invalid(build, raw):
    assert [e.code for e in validate(BytesIO(build(meta=raw))).errors] == ["bad-metadata"]


def test_every_bad_line_is_reported(build):
    errors = validate(BytesIO(build(meta=b"A: x\nok: x\nb\n"))).errors
    assert ["line 1" in errors[0].message, "line 3" in errors[1].message] == [True, True]


@pytest.mark.parametrize("value", [
    "2026-12-31T09:30:00Z", "2026-12-31T09:30:00+10:00", "2026-12-31t09:30:00.123456789z",
    "2016-12-31T23:59:60Z", "2024-02-29T00:00:00-00:00",
])
def test_good_dates(build, value):
    assert validate(BytesIO(build(meta=f"capture-date: {value}\n".encode()))).warnings == ()


@pytest.mark.parametrize("line", [
    "capture-date: ", "capture-date: 2026-12-31", "capture-date: 2026-02-30T09:30:00Z",
    "capture-date: 2026-12-31T09:30:00", "capture-date: 2026-12-31 09:30:00Z",
    "capture-date: 2026-12-31T25:00:00Z", "capture-date: 2026-12-31T09:30:00+1000",
    "capture-date: 2026-12-31T09:30:00+24:00", "title: a\\nb", "medium: a\\nb",
    "identifier: a\\nb", "capture-device: a\\nb", "capture-software: a\\nb",
])
def test_wrong_type_is_a_warning_not_an_error(build, line):
    report = validate(BytesIO(build(meta=f"{line}\n".encode())))
    assert report.is_valid
    assert [w.code for w in report.warnings] == ["wrong-type"]


@pytest.mark.parametrize("key", ["source", "position-1", "frame-order", "card-order", "notes", "x"])
def test_text_keys_may_hold_line_breaks(build, key):
    assert validate(BytesIO(build(meta=f"{key}: a\\nb\n".encode()))).warnings == ()


def test_text_not_in_nfc_is_a_warning(build):
    report = validate(BytesIO(build(meta="notes: Cafe\u0301\n".encode())))
    assert report.is_valid
    assert [w.code for w in report.warnings] == ["not-nfc"]

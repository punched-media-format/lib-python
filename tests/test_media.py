import dataclasses
import pickle
import warnings
from io import BytesIO, StringIO

import pytest

import punched_media_format as pmf
from punched_media_format import InvalidFileError, PMFWarning, PunchedMedia


def test_example_tape(examples):
    tape = pmf.read(examples / "tape.pmf")
    assert (tape.bits_per_frame, tape.columns_per_card) == (5, 0)
    assert tape.frames == (0, 0, 0x1F, 0x14, 0x06, 0, 0)
    assert list(tape.metadata) == [("title", "Example tape"), ("medium", "5-track paper tape")]


def test_example_cards(examples):
    deck = pmf.read(str(examples / "cards.pmf"))
    assert (deck.bits_per_frame, deck.columns_per_card) == (12, 3)
    assert deck.cards == ((0x009, 0x011, 0x021), (0x800, 0, 0x002))


@pytest.mark.parametrize("name", ["tape.pmf", "cards.pmf"])
def test_examples_write_back_byte_for_byte(examples, tmp_path, name):
    pmf.read(examples / name).write(tmp_path / name)
    assert (tmp_path / name).read_bytes() == (examples / name).read_bytes()


@pytest.mark.parametrize("bits", [1, 7, 8, 9, 12, 16, 18, 65535])
def test_round_trip_at_every_kind_of_width(bits):
    media = PunchedMedia(bits_per_frame=bits, frames=[0, 1, 1 << (bits - 1), (1 << bits) - 1])
    data = media.to_bytes()
    assert len(data) == 32 + 4 * -(-bits // 8)
    assert PunchedMedia.from_bytes(data) == media


def test_empty_media():
    assert PunchedMedia.from_bytes(PunchedMedia(bits_per_frame=5).to_bytes()).frames == ()
    deck = PunchedMedia(bits_per_frame=12, columns_per_card=80)
    assert PunchedMedia.from_bytes(deck.to_bytes()).cards == ()


def test_file_objects(examples):
    out = BytesIO()
    with open(examples / "tape.pmf", "rb") as file:
        pmf.read(file).write(out)
    assert out.getvalue() == (examples / "tape.pmf").read_bytes()


def test_later_minor_version_is_read(build):
    assert PunchedMedia.from_bytes(build(minor=2, frames=1, data=b"\x03")).frames == (3,)


def test_from_cards():
    deck = PunchedMedia.from_cards(bits_per_frame=12, cards=[[1, 2], [3, 4]])
    assert deck.columns_per_card == 2 and deck.frames == (1, 2, 3, 4)
    empty = PunchedMedia.from_cards(bits_per_frame=12, cards=[], columns_per_card=80)
    assert empty.columns_per_card == 80 and empty.cards == ()


@pytest.mark.parametrize("cards, columns", [
    ([[1, 2], [3]], None), ([], None), ([[]], None), ([], 0), ([[1, 2]], 80),
])
def test_from_cards_rejects(cards, columns):
    with pytest.raises(ValueError, match="column"):
        PunchedMedia.from_cards(bits_per_frame=12, cards=cards, columns_per_card=columns)


def test_continuous_media_has_no_cards():
    with pytest.raises(ValueError, match="continuous"):
        PunchedMedia(bits_per_frame=5, frames=[1]).cards


@pytest.mark.parametrize("arguments, reason", [
    ({"bits_per_frame": 0}, "bits_per_frame"),
    ({"bits_per_frame": 65536}, "bits_per_frame"),
    ({"bits_per_frame": 5, "columns_per_card": -1}, "columns_per_card"),
    ({"bits_per_frame": 5, "columns_per_card": 65536}, "columns_per_card"),
    ({"bits_per_frame": 5, "columns_per_card": 2, "frames": [0]}, "multiple"),
    ({"bits_per_frame": 5, "frames": [0, 32]}, "frame 2"),
    ({"bits_per_frame": 5, "frames": [-1]}, "frame 1"),
    ({"bits_per_frame": 5, "frames": [1 << 65535]}, "frame 1"),
])
def test_invalid_media_cannot_be_built(arguments, reason):
    with pytest.raises(ValueError, match=reason):
        PunchedMedia(**arguments)


def test_wrong_python_types():
    for arguments in ({"bits_per_frame": 5.0}, {"bits_per_frame": True},
                      {"bits_per_frame": 5, "frames": [True]},
                      {"bits_per_frame": 5, "frames": [(1, 2)]}):
        with pytest.raises(TypeError):
            PunchedMedia(**arguments)


def test_immutable_but_replaceable(examples):
    tape = pmf.read(examples / "tape.pmf")
    with pytest.raises(dataclasses.FrozenInstanceError):
        tape.frames = ()
    changed = dataclasses.replace(tape, metadata=[*tape.metadata, ("notes", "x")])
    assert changed.metadata.get("notes") == "x" and changed.frames == tape.frames
    assert tape.metadata.get("notes") is None
    with pytest.raises(ValueError):
        dataclasses.replace(tape, bits_per_frame=1)


def test_equal_media_hash_and_pickle(examples):
    tape = pmf.read(examples / "tape.pmf")
    assert pickle.loads(pickle.dumps(tape)) == tape
    assert len({tape, pmf.read(examples / "tape.pmf")}) == 1


def test_repr_is_short_even_for_the_widest_frame():
    assert repr(PunchedMedia(bits_per_frame=65535, frames=[1 << 65534])) == (
        "<PunchedMedia: 1 frame of 65535 bits, 0 metadata entries>")
    assert repr(PunchedMedia(bits_per_frame=12, columns_per_card=80)) == (
        "<PunchedMedia: 0 cards of 80 columns, 12 bits per frame, 0 metadata entries>")


# Invalid files

@pytest.mark.parametrize("parts, codes", [
    ({"major": 1}, ["unsupported-version"]),
    ({"reserved": 1}, ["reserved-not-zero"]),
    ({"reserved": 0x8000}, ["reserved-not-zero"]),
    ({"bits": 0}, ["zero-bits-per-frame"]),
    ({"frames": 3, "columns": 2, "data": bytes(3)}, ["partial-card"]),
    ({"frames": 2**63}, ["wrong-size"]),
    ({"frames": 2, "data": b"\0"}, ["wrong-size"]),
    ({"frames": 1, "data": b"\0\0"}, ["wrong-size"]),
    ({"frames": 1, "data": b"\x20"}, ["padding-not-zero"]),
    ({"bits": 12, "frames": 1, "data": b"\x00\x10"}, ["padding-not-zero"]),
    ({"reserved": 1, "frames": 1, "data": b"\x20", "meta": b"X\n"},
     ["reserved-not-zero", "bad-metadata", "padding-not-zero"]),
])
def test_invalid_files(build, parts, codes):
    data = build(**parts)
    report = pmf.validate(BytesIO(data))
    assert not report.is_valid
    assert [error.code for error in report.errors] == codes
    with pytest.raises(InvalidFileError) as raised:
        PunchedMedia.from_bytes(data)
    assert raised.value.errors == report.errors
    assert report.errors[0].message in str(raised.value)
    assert pickle.loads(pickle.dumps(raised.value)).errors == report.errors


def test_truncated_and_unrelated_files(build):
    def codes(data):
        return [error.code for error in pmf.validate(BytesIO(data)).errors]
    assert codes(b"") == codes(build()[:31]) == ["truncated-header"]
    assert codes(b"\x09" + build()[1:]) == ["bad-signature"]


def test_every_flipped_bit_is_detected(examples):
    good = (examples / "cards.pmf").read_bytes()
    for i in range(len(good) * 8):
        if i // 8 == 9:
            continue  # The minor version is still covered by the CRC; checked below.
        bad = bytearray(good)
        bad[i // 8] ^= 1 << i % 8
        assert not pmf.validate(BytesIO(bad)).is_valid, i
    bad = bytearray(good)
    bad[9] ^= 2
    assert [e.code for e in pmf.validate(BytesIO(bad)).errors] == ["crc-mismatch"]


def test_padding_message_names_the_frame(build):
    report = pmf.validate(BytesIO(build(frames=3, data=b"\0\0\x20")))
    assert "frame 3" in report.errors[0].message


def test_valid_report(examples):
    report = pmf.validate(examples / "cards.pmf")
    assert report.is_valid and report.errors == () and report.warnings == ()


# Warnings

def test_read_and_write_warn_but_keep_the_value(build, tmp_path):
    data = build(meta=b"capture-date: 1964\n")
    with pytest.warns(PMFWarning, match="capture-date") as caught:
        media = PunchedMedia.from_bytes(data)
    assert caught[0].filename == __file__
    assert media.metadata.get("capture-date") == "1964"
    path = tmp_path / "x.pmf"
    with pytest.warns(PMFWarning) as caught:
        media.write(path)
    assert len(caught) == 1 and caught[0].filename == __file__
    assert path.read_bytes() == data
    with pytest.warns(PMFWarning) as caught:
        pmf.read(path)
    assert caught[0].filename == __file__


def test_warnings_as_errors_leave_an_existing_file_alone(tmp_path):
    path = tmp_path / "x.pmf"
    path.write_bytes(b"precious")
    media = PunchedMedia(bits_per_frame=5, metadata={"capture-date": "1964"})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(PMFWarning):
            media.write(path)
    assert path.read_bytes() == b"precious"


# Sources

def test_missing_file_is_an_ordinary_os_error(tmp_path):
    for function in (pmf.read, pmf.validate):
        with pytest.raises(FileNotFoundError):
            function(tmp_path / "missing.pmf")


def test_wrong_sources(examples):
    data = (examples / "tape.pmf").read_bytes()
    for source in (data, 0, StringIO("x")):
        with pytest.raises(TypeError):
            pmf.read(source)
    with pytest.raises(TypeError):
        PunchedMedia.from_bytes(40)
    with pytest.raises(TypeError):
        PunchedMedia(bits_per_frame=5).write(1)


def test_short_write_is_an_error():
    class Full(BytesIO):
        def write(self, data):
            return super().write(data[:10])
    with pytest.raises(OSError, match="10 of 32"):
        PunchedMedia(bits_per_frame=5).write(Full())

import pytest

from punched_media_format import from_positions, to_positions


@pytest.mark.parametrize("frame, positions", [
    (0, ()), (0x009, (1, 4)), (0x800, (12,)), (1 << 65534, (65535,)),
    ((1 << 65535) - 1, tuple(range(1, 65536))),
], ids=["none", "1 and 4", "12", "widest, last", "widest, full"])  # pytest cannot print these ints
def test_conversion(frame, positions):
    assert to_positions(frame) == positions
    assert from_positions(positions) == frame


def test_order_and_repeats_do_not_matter():
    assert from_positions([4, 1, 4]) == 0x009


@pytest.mark.parametrize("position", [0, -1, 65536])
def test_position_out_of_range(position):
    with pytest.raises(ValueError, match="position"):
        from_positions([position])


def test_bad_frames():
    with pytest.raises(ValueError, match="negative"):
        to_positions(-1)
    for value in (True, 1.0, "1"):
        with pytest.raises(TypeError):
            to_positions(value)
        with pytest.raises(TypeError):
            from_positions([value])

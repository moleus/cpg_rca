"""What is read from the text of one method."""

from src.javagraph.reading import parse


def test_right_side_of_an_assignment_is_read_once():
    """Every change and every lambda counts: the number of them decides how far they are."""
    source = b"class A { int a, b; Runnable r; void put(int c) { a = b = c; r = () -> put(1); } }"
    values = next(v for v in parse(source)[1] if v.writes)
    assert sorted(w.name for w in values.writes) == ["a", "b", "r"]
    assert len(values.functions) == 1

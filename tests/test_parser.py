import pytest

from codematch.parser import ParseError, parse_python


def test_extracts_functions_parameters_bodies_and_counts():
    parsed = parse_python("""\
def outer(a):
    for x in a:
        if x:
            return x
    def inner(b):
        return b
""")
    assert [f.identifier for f in parsed.functions] == ["outer", "outer.inner"]
    outer = parsed.functions[0]
    assert outer.parameters == ("a",)
    assert "for x in a" in outer.body
    assert (outer.loops, outer.conditionals, outer.returns) == (1, 1, 2)
    assert "return_statement" in outer.node_types


def test_duplicate_nested_identifiers_are_unique():
    parsed = parse_python("def f():\n pass\ndef f():\n pass\n")
    assert [f.identifier for f in parsed.functions] == ["f", "f#2"]


def test_parse_errors_raise_clear_exception():
    with pytest.raises(ParseError, match="parse error"):
        parse_python("def broken(:\n  return 1")

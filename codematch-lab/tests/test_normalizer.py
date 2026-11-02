from codematch.normalizer import normalized_ast
from codematch.parser import parse_python


def representation(code):
    parsed = parse_python(code)
    return normalized_ast(parsed.functions[0], parsed.source)


def test_parameter_and_local_renaming_is_stable():
    left = representation("def total(a, b):\n result = a + b\n return result\n")
    right = representation("def add(x, y):\n answer = x + y\n return answer\n")
    assert left == right


def test_operator_differences_are_preserved():
    plus = representation("def f(a, b):\n return a + b\n")
    minus = representation("def f(a, b):\n return a - b\n")
    assert plus != minus


def test_external_call_names_and_literals_are_preserved():
    use_sum = representation("def f(xs):\n return sum(xs, 1)\n")
    use_max = representation("def f(xs):\n return max(xs, 2)\n")
    assert use_sum != use_max

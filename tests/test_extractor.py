from codematch.extractor import extract_features
from codematch.parser import parse_python


def test_features_are_extracted():
    function = parse_python("def f(xs):\n for x in xs:\n  print(x)\n return 1\n").functions[0]
    features = extract_features(function)
    assert features["parameters"] == 1
    assert features["loops"] == 1
    assert features["calls"] == 1
    assert features["returns"] == 1

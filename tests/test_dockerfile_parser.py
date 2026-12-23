from compliance_copilot.parsers.dockerfile import instructions, parse


def test_joins_continuations_and_keeps_the_first_line():
    text = "FROM alpine\n# note\nRUN apk add \\\n  # inline comment\n  curl\n"
    assert instructions(text)[1] == {"op": "RUN", "args": "apk add curl", "line": 3}


def test_requires_a_base_image():
    assert parse("Dockerfile", "just some text\n") == []

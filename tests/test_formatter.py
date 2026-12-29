"""Differential and boundary tests for regex2dfa formatter and parser."""

import random

import pytest

from regex2dfa import Regex2DFA, parse_regex, regex2dfa
from regex2dfa.dfa import DFA, DFAState
from regex2dfa.formatter import _format_literal_chain, format_att
from regex2dfa.parser import Token, TokenType


def _reference_format_att(dfa: DFA) -> str:
    """Straightforward AT&T formatter with no lookup tables or fast paths."""
    lines = []
    for state_id in sorted(dfa.states):
        transitions = dfa.states[state_id].transitions
        for char in sorted(transitions):
            target = transitions[char]
            lines.append(f"{state_id}\t{target}\t{char}\t{char}")
    for state_id in sorted(dfa.accept_states):
        lines.append(str(state_id))
    return "\n".join(lines)


def _reference_to_postfix(infix: list[Token]) -> list[Token]:
    """Reference shunting-yard using explicit precedence dictionary lookups."""
    precedence = {TokenType.ALTERNATION: 1, TokenType.CONCAT: 2}
    output: list[Token] = []
    ops: list[Token] = []
    for token in infix:
        if token.type == TokenType.LPAREN:
            ops.append(token)
        elif token.type == TokenType.RPAREN:
            while ops[-1].type != TokenType.LPAREN:
                output.append(ops.pop())
            ops.pop()
        elif token.type in precedence:
            while ops and precedence.get(ops[-1].type, 0) >= precedence[token.type]:
                output.append(ops.pop())
            ops.append(token)
        else:
            output.append(token)
    output.extend(reversed(ops))
    return output


def _random_regex(rng: random.Random, depth: int = 0) -> str:
    """Generate a valid random regex covering parser and formatter paths."""
    if depth >= 3:
        return rng.choice(["a", "b", "c", "0", ".", r"\d", "\u0100", "\u0400", "[a-c]", "[^ab]"])
    choice = rng.random()
    if choice < 0.25:
        atom = rng.choice(["a", "b", "c", "z", "0", ".", r"\d", r"\w", r"\x41", "\u0400", "\u0100", "[a-d]", "()"])
        quant = rng.choice(["", "", "*", "+", "?"])
        return atom + quant
    if choice < 0.55:
        parts = [_random_regex(rng, depth + 1) for _ in range(rng.randint(2, 4))]
        return "".join(parts)
    if choice < 0.80:
        parts = [_random_regex(rng, depth + 1) for _ in range(rng.randint(2, 3))]
        return "|".join(parts)
    inner = _random_regex(rng, depth + 1)
    quant = rng.choice(["", "*", "+", "?"])
    return f"({inner}){quant}"


PATTERNS = [
    "",
    "()",
    "a",
    "abc",
    "a|b|c",
    "ab|cd",
    "(a|b)(c|d)",
    "." * 8,
    "a*b+c?",
    r"\d+\.\d+",
    r"[a-z]+@[a-z]+\.[a-z]+",
    "\u0400",
    "a\u0400b",
    "\u0100|\u0400|\U0001f600",
    "[\u0100-\u0105]+",
    "a\u0400b|\u0100c*",
    "(a|b|\u0400)*c",
    "|".join(f"w{i}" for i in range(64)),
]


@pytest.mark.parametrize("pattern", PATTERNS)
def test_formatter_matches_reference_known_patterns(pattern):
    converter = Regex2DFA(pattern)
    expected = _reference_format_att(converter.minimized_dfa)
    assert format_att(converter.minimized_dfa) == expected
    assert converter.to_att() == expected
    assert regex2dfa(pattern) == expected


def test_formatter_and_parser_match_reference_seeded_random():
    rng = random.Random(20261229)
    for _ in range(200):
        pattern = _random_regex(rng)
        converter = Regex2DFA(pattern)
        expected = _reference_format_att(converter.minimized_dfa)
        assert format_att(converter.minimized_dfa) == expected
        assert regex2dfa(pattern) == expected

        from regex2dfa.parser import RegexParser

        parser = RegexParser(pattern)
        infix = parser._tokenize()
        actual_postfix = parser._to_postfix(infix)
        ref_postfix = _reference_to_postfix(infix)
        assert [(t.type, t.chars) for t in actual_postfix] == [
            (t.type, t.chars) for t in ref_postfix
        ]
        parsed = parse_regex(pattern)
        if len(ref_postfix) == 1 and ref_postfix[0].type == TokenType.EPSILON:
            assert parsed == []
        else:
            assert [(t.type, t.chars) for t in parsed] == [
                (t.type, t.chars) for t in ref_postfix
            ]


def test_formatter_boundary_and_unicode_codes():
    # Ensure -1 does not wrap around to _LABELS[-1] ("255\t255").
    assert _format_literal_chain([{-1}, {0}, {255}, {256}, {0x400}]) == (
        "0\t1\t-1\t-1\n"
        "1\t2\t0\t0\n"
        "2\t3\t255\t255\n"
        "3\t4\t256\t256\n"
        "4\t5\t1024\t1024\n"
        "5"
    )
    assert _format_literal_chain([{-1, 0, 255, 256, 0x400}]) == (
        "0\t1\t-1\t-1\n"
        "0\t1\t0\t0\n"
        "0\t1\t255\t255\n"
        "0\t1\t256\t256\n"
        "0\t1\t1024\t1024\n"
        "1"
    )

    dfa = DFA(
        states={
            0: DFAState(id=0, transitions={}),
            1: DFAState(id=1, transitions={-1: 0}),
            2: DFAState(id=2, transitions={0x400: 1}),
            3: DFAState(id=3, transitions={0: 1, 255: 2, 256: 0, -1: 3, 0x400: 0}),
        },
        start=3,
        accept_states={0},
    )
    assert format_att(dfa) == _reference_format_att(dfa)

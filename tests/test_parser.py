"""Regression tests for parsing and compiling postfix expressions."""

import pytest

from regex2dfa import RegexError, build_nfa, parse_regex, regex2dfa
from regex2dfa.parser import Token, TokenType


@pytest.mark.parametrize(
    "pattern, equivalent",
    [
        ("a()*", "a"),
        ("a()?", "a"),
        ("a(^$)+b", "ab"),
        ("a|()", "a?"),
        ("()|b", "b?"),
        ("x(()|a)y", "xa?y"),
        ("(a|())+", "a*"),
    ],
)
def test_empty_group_is_an_operand(pattern, equivalent):
    assert regex2dfa(pattern) == regex2dfa(equivalent)


@pytest.mark.parametrize("pattern", ["(a|)", "a(b|)", "((a|$))"])
def test_empty_alternative_before_closing_parenthesis(pattern):
    with pytest.raises(RegexError, match="Empty alternation"):
        parse_regex(pattern)


@pytest.mark.parametrize(
    "escape", ["\\", r"\x", r"\x1", r"\x-1", r"\x+1", r"\xGG", r"\x 1", r"\x０１"]
)
def test_malformed_escape_reports_backslash_position(escape):
    with pytest.raises(RegexError, match="position 2"):
        parse_regex("ab" + escape)


def test_hex_escape_consumes_exactly_two_digits():
    assert regex2dfa(r"\x00\xaFf") == regex2dfa("\0\xaf" + "f")


@pytest.mark.parametrize(
    "pattern, equivalent",
    [
        (r"\C", "."),
        (r"\w", "[a-zA-Z0-9_]"),
        (r"\d", "[0-9]"),
        (r"\s", "[ \t\r\n]"),
        (r"\0\t\r\n", "\0\t\r\n"),
        ("[^\x01-\u0100]", r"\0"),
    ],
)
def test_byte_classes_and_escapes(pattern, equivalent):
    assert regex2dfa(pattern) == regex2dfa(equivalent)


@pytest.mark.parametrize(
    "types",
    [
        [TokenType.STAR],
        [TokenType.LITERAL, TokenType.CONCAT],
        [TokenType.LITERAL, TokenType.ALTERNATION],
        [TokenType.LITERAL, TokenType.LITERAL],
        [TokenType.LPAREN],
    ],
)
def test_invalid_postfix_tokens(types):
    with pytest.raises(RegexError):
        build_nfa([Token(kind) for kind in types])

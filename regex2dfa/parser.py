"""Tokenize regexes and convert to postfix with the shunting-yard algorithm."""

from dataclasses import dataclass, field
from enum import Enum, auto
from string import ascii_letters, digits, hexdigits


class RegexError(Exception):
    """Exception raised for invalid regex syntax."""


class TokenType(Enum):
    LITERAL = auto()      # Single character or character class
    STAR = auto()         # *
    PLUS = auto()         # +
    QUESTION = auto()     # ?
    ALTERNATION = auto()  # |
    CONCAT = auto()       # Implicit concatenation
    LPAREN = auto()       # (
    RPAREN = auto()       # )
    EPSILON = auto()      # Empty group


_QUANTIFIERS = {"*": TokenType.STAR, "+": TokenType.PLUS, "?": TokenType.QUESTION}
_ESCAPES = {
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "0": "\0",
    "d": digits,
    "w": ascii_letters + digits + "_",
    "s": " \t\n\r",
}


@dataclass
class Token:
    type: TokenType
    chars: set[int] = field(default_factory=set)  # For LITERAL: characters that match


class RegexParser:
    """Parses a regex string into postfix tokens."""

    def __init__(self, regex: str):
        self.regex = regex
        self.pos = 0

    def peek(self) -> str:
        return self.regex[self.pos] if self.pos < len(self.regex) else ""

    def advance(self) -> str:
        c = self.regex[self.pos]
        self.pos += 1
        return c

    def is_at_end(self) -> bool:
        return self.pos >= len(self.regex)

    def parse(self) -> list[Token]:
        """Parse regex and return postfix tokens."""
        postfix = self._to_postfix(self._tokenize())
        # Keep the empty pattern's public representation for a lone empty group.
        if len(postfix) == 1 and postfix[0].type == TokenType.EPSILON:
            return []
        return postfix

    def _parse_char_class(self) -> set[int]:
        """Parse a character class [...]."""
        start_pos = self.pos - 1
        chars: set[int] = set()
        negated = self.peek() == "^"
        if negated:
            self.advance()

        while not self.is_at_end() and self.peek() != "]":
            c = ord(self.advance())
            if (
                self.peek() == "-"
                and self.pos + 1 < len(self.regex)
                and self.regex[self.pos + 1] != "]"
            ):
                self.advance()
                end = ord(self.advance())
                if end < c:
                    raise RegexError(f"Invalid character range [{chr(c)}-{chr(end)}]: start > end")
                if negated:
                    end = min(end, 255)  # Negated classes can only exclude bytes.
                chars.update(range(c, end + 1))
            else:
                chars.add(c)

        if self.is_at_end():
            raise RegexError(f"Unclosed character class at position {start_pos}")
        self.advance()  # consume ']'
        return set(range(256)) - chars if negated else chars

    def _parse_escape(self) -> set[int]:
        """Parse a backslash escape outside a character class."""
        start_pos = self.pos - 1
        if self.is_at_end():
            raise RegexError(f"Trailing backslash at position {start_pos}")

        c = self.advance()
        if c == "x":
            pair = self.regex[self.pos:self.pos + 2]
            if len(pair) != 2 or any(digit not in hexdigits for digit in pair):
                raise RegexError(f"Invalid hex escape at position {start_pos}")
            self.pos += 2
            return {int(pair, 16)}
        if c == "C":
            return set(range(256))
        return set(map(ord, _ESCAPES.get(c, c)))

    def _tokenize(self) -> list[Token]:
        """Validate operands and insert implicit concatenations as we tokenize."""
        tokens: list[Token] = []
        paren_positions: list[int] = []

        while not self.is_at_end():
            pos = self.pos
            c = self.advance()
            if c in "^$":
                continue

            previous = tokens[-1].type if tokens else None
            has_operand = previous not in (None, TokenType.LPAREN, TokenType.ALTERNATION)
            if c == "(":
                paren_positions.append(pos)
                token = Token(TokenType.LPAREN)
            elif c == ")":
                if not paren_positions:
                    raise RegexError(f"Unmatched ')' at position {pos}")
                paren_positions.pop()
                if previous == TokenType.ALTERNATION:
                    raise RegexError(f"Empty alternation before ')' at position {pos}")
                if previous == TokenType.LPAREN:
                    tokens.append(Token(TokenType.EPSILON))
                token = Token(TokenType.RPAREN)
            elif c in _QUANTIFIERS:
                if not has_operand:
                    raise RegexError(f"Quantifier '{c}' at position {pos} has nothing to repeat")
                if previous in _QUANTIFIERS.values():
                    raise RegexError(f"Multiple quantifiers at position {pos}")
                token = Token(_QUANTIFIERS[c])
            elif c == "|":
                if not has_operand:
                    raise RegexError(f"Empty alternation at position {pos}")
                token = Token(TokenType.ALTERNATION)
            elif c == ".":
                token = Token(TokenType.LITERAL, set(range(256)))
            elif c == "[":
                token = Token(TokenType.LITERAL, self._parse_char_class())
            elif c == "\\":
                token = Token(TokenType.LITERAL, self._parse_escape())
            else:
                token = Token(TokenType.LITERAL, {ord(c)})

            if has_operand and token.type in (TokenType.LITERAL, TokenType.LPAREN):
                tokens.append(Token(TokenType.CONCAT))
            tokens.append(token)

        if paren_positions:
            raise RegexError(f"Unclosed '(' at position {paren_positions[-1]}")
        if tokens and tokens[-1].type == TokenType.ALTERNATION:
            raise RegexError("Empty alternation at end of pattern")
        return tokens

    def _to_postfix(self, infix: list[Token]) -> list[Token]:
        """Convert balanced infix tokens to postfix using shunting-yard."""
        output: list[Token] = []
        ops: list[Token] = []
        append_out = output.append
        append_op = ops.append
        pop_op = ops.pop
        lparen = TokenType.LPAREN
        rparen = TokenType.RPAREN
        concat = TokenType.CONCAT
        alternation = TokenType.ALTERNATION

        for token in infix:
            kind = token.type
            if kind is lparen:
                append_op(token)
            elif kind is rparen:
                while ops[-1].type is not lparen:
                    append_out(pop_op())
                pop_op()
            elif kind is concat:
                while ops and ops[-1].type is concat:
                    append_out(pop_op())
                append_op(token)
            elif kind is alternation:
                while ops and (ops[-1].type is concat or ops[-1].type is alternation):
                    append_out(pop_op())
                append_op(token)
            else:
                # Operands and unary quantifiers are already in postfix order.
                append_out(token)

        output.extend(reversed(ops))
        return output


def parse_regex(regex: str) -> list[Token]:
    """Parse a regex string into postfix tokens."""
    return RegexParser(regex).parse()

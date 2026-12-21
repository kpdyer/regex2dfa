"""Thompson's construction of an NFA from postfix regex tokens."""

from dataclasses import dataclass

from .nfa import NFA
from .parser import RegexError, Token, TokenType


@dataclass
class NFAFragment:
    """A fragment of an NFA with a start and accept state."""
    start: int
    accept: int
    is_alternation: bool = False


def build_nfa(postfix: list[Token]) -> NFA:
    """Build an NFA from postfix tokens, rejecting malformed expressions."""
    nfa = NFA()
    stack: list[NFAFragment] = []

    for token in postfix:
        if token.type == TokenType.LITERAL:
            start = nfa.new_state()
            accept = nfa.new_state()
            for char in token.chars:
                nfa.add_transition(start, char, accept)
            stack.append(NFAFragment(start, accept))

        elif token.type == TokenType.EPSILON:
            state = nfa.new_state()
            stack.append(NFAFragment(state, state))

        elif token.type in (TokenType.CONCAT, TokenType.ALTERNATION):
            if len(stack) < 2:
                raise RegexError(f"Missing operand for {token.type.name}")
            right = stack.pop()
            left = stack.pop()

            if token.type == TokenType.CONCAT:
                nfa.add_epsilon(left.accept, right.start)
                stack.append(NFAFragment(left.start, right.accept))
            elif left.is_alternation or right.is_alternation:
                # Reuse the split and join so longer lists don't build epsilon chains.
                group, branch = (left, right) if left.is_alternation else (right, left)
                nfa.add_epsilon(group.start, branch.start)
                nfa.add_epsilon(branch.accept, group.accept)
                stack.append(group)
            else:
                start = nfa.new_state()
                accept = nfa.new_state()
                nfa.add_epsilon(start, left.start)
                nfa.add_epsilon(start, right.start)
                nfa.add_epsilon(left.accept, accept)
                nfa.add_epsilon(right.accept, accept)
                stack.append(NFAFragment(start, accept, is_alternation=True))

        elif token.type in (TokenType.STAR, TokenType.PLUS, TokenType.QUESTION):
            if not stack:
                raise RegexError(f"Missing operand for {token.type.name}")
            frag = stack.pop()
            start = nfa.new_state()
            accept = nfa.new_state()
            nfa.add_epsilon(start, frag.start)
            nfa.add_epsilon(frag.accept, accept)

            # Star and optional can skip. Star and plus can loop.
            if token.type != TokenType.PLUS:
                nfa.add_epsilon(start, accept)
            if token.type != TokenType.QUESTION:
                nfa.add_epsilon(frag.accept, frag.start)
            stack.append(NFAFragment(start, accept))

        else:
            raise RegexError(f"Unexpected postfix token {token.type.name}")

    if len(stack) > 1:
        raise RegexError("Missing operator in postfix expression")
    if stack:
        nfa.start = stack[0].start
        nfa.accept = stack[0].accept
    else:
        # Empty regex: create an accepting start state.
        nfa.start = nfa.accept = nfa.new_state()
    return nfa

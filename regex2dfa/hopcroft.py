"""Hopcroft minimization for partial deterministic finite automata."""

from collections import defaultdict, deque
from itertools import groupby

from .dfa import DFA

# Missing transitions lead to an implicit rejecting state in block zero.
# Keeping this block off the worklist lets us index only real transitions.
_DEAD_BLOCK = 0


def minimize_dfa(dfa: DFA) -> DFA:
    """Merge equivalent states and number reachable blocks in label order."""
    if not dfa.states:
        return dfa

    block_of = _refine(dfa)
    result = DFA()
    start = block_of.get(dfa.start, _DEAD_BLOCK)
    ids = {start: result.new_state(dfa.start in dfa.accept_states)}
    if start == _DEAD_BLOCK:
        # The empty language still needs a rejecting start state.
        return result

    # The first state reached in each block serves as its representative.
    pending = deque([dfa.start])
    while pending:
        state = pending.popleft()
        source = ids[block_of[state]]
        transitions = dfa.states[state].transitions
        for char in sorted(transitions):
            target = transitions[char]
            block = block_of.get(target, _DEAD_BLOCK)
            if block == _DEAD_BLOCK:
                continue
            if block not in ids:
                ids[block] = result.new_state(target in dfa.accept_states)
                pending.append(target)
            result.add_transition(source, char, ids[block])

    return result


def _refine(dfa: DFA) -> dict[int, int]:
    """Map states to blocks that recognize the same suffixes."""
    accepting = dfa.states.keys() & dfa.accept_states
    blocks = [dfa.states.keys() - accepting, accepting]
    block_of = {state: i for i, block in enumerate(blocks) for state in block}
    if not accepting:
        return block_of

    incoming: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for source, state in dfa.states.items():
        for char, target in state.transitions.items():
            incoming[target].append((char, source))

    pending = deque([1])  # Start with the accepting block.
    while pending:
        # Collect predecessors first. Refinement may split the splitter itself.
        predecessors: dict[int, list[int]] = defaultdict(list)
        for target in blocks[pending.popleft()]:
            for char, source in incoming[target]:
                predecessors[char].append(source)

        # Adjacent labels in a character class often induce identical splits.
        for sources, _ in groupby(predecessors.values()):
            affected: dict[int, set[int]] = defaultdict(set)
            for source in sources:
                affected[block_of[source]].add(source)

            for index, part in affected.items():
                block = blocks[index]
                # Even if all real states leave block zero, the implicit dead
                # state stays behind. Each state can leave that block only once.
                if index != _DEAD_BLOCK and len(part) == len(block):
                    continue

                # Keep any existing queue entry for the old block. Queue the
                # smaller half unless we must keep the dead block in place.
                if index == _DEAD_BLOCK or 2 * len(part) <= len(block):
                    block.difference_update(part)
                    moved = part
                else:
                    moved = block - part
                    blocks[index] = part

                new_index = len(blocks)
                blocks.append(moved)
                for state in moved:
                    block_of[state] = new_index
                pending.append(new_index)

    return block_of

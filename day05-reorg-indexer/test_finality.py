"""Stretch: finalized blocks. Run with: python -m pytest -q"""
import copy

import pytest

from chain import GENESIS_PARENT, FakeNode, build_chain, deposit
from reorg_indexer import CONFIRMED, PENDING, FinalityViolation, Indexer

USDC = 1_000_000


def indexer_on(blocks, node=None, n=12):
    ix = Indexer(confirmations=n, get_block=node.get_block if node else None)
    for b in blocks:
        ix.on_block(b)
    return ix


def test_finalizing_prunes_old_blocks_but_keeps_the_anchor():
    ix = indexer_on(build_chain(1, GENESIS_PARENT, 30))
    ix.on_finalized(20)
    assert min(ix.canonical) == 20 and ix.head == 30


def test_reorg_below_finalized_is_fatal_even_when_shallow():
    main = build_chain(1, GENESIS_PARENT, 30)
    rival = build_chain(24, main[22]["hash"], 8, salt="B")   # forks after #23, only 7 blocks back
    ix = indexer_on(main, FakeNode(main, rival))
    ix.on_finalized(25)
    before = copy.deepcopy((ix.canonical, ix.deposits, ix.ledger))
    with pytest.raises(FinalityViolation):
        ix.on_block(rival[0])
    assert before == (ix.canonical, ix.deposits, ix.ledger)


def test_reorg_above_finalized_still_works():
    main = build_chain(1, GENESIS_PARENT, 30)
    rival = build_chain(29, main[27]["hash"], 3, salt="B")   # forks after #28
    ix = indexer_on(main, FakeNode(main, rival))
    ix.on_finalized(25)
    for b in rival:
        ix.on_block(b)
    assert ix.reorgs == [(2, 29)] and ix.head == 31


def test_finalized_deposit_is_credited_without_waiting_for_n():
    # Deposit in #15, head #20: only 6 confirmations. Once #16 is finalized it can't change.
    ix = indexer_on(build_chain(1, GENESIS_PARENT, 20, {15: [deposit("0xaa", "alice", 500 * USDC)]}))
    assert ix.deposits[("0xaa", 0)]["status"] == PENDING
    ix.on_finalized(16)
    assert ix.deposits[("0xaa", 0)]["status"] == CONFIRMED and ix.ledger == {"alice": 500 * USDC}


def test_replay_after_pruning_is_still_harmless():
    chain = build_chain(1, GENESIS_PARENT, 30, {3: [deposit("0xaa", "alice", 500 * USDC)]})
    ix = indexer_on(chain)
    ix.on_finalized(20)
    for b in chain:            # old blocks we pruned come in again
        ix.on_block(b)
    assert ix.ledger == {"alice": 500 * USDC} and min(ix.canonical) == 20


def test_finalized_never_goes_backwards():
    ix = indexer_on(build_chain(1, GENESIS_PARENT, 30))
    ix.on_finalized(20)
    with pytest.raises(ValueError):
        ix.on_finalized(10)

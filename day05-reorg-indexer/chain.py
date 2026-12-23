"""A tiny fake blockchain for tests: build blocks and branches without a network.

A block is a plain dict: number, hash, parent_hash, deposits.
The hash is worked out from the block's contents, so two different blocks at the
same height always get different hashes, the way real blocks do.
"""
import hashlib


def make_block(number, parent_hash, deposits=(), salt=""):
    deposits = [dict(d) for d in deposits]
    body = f"{number}|{parent_hash}|{salt}|{sorted((d['tx_hash'], d['idx'], d['account'], d['amount']) for d in deposits)}"
    return {
        "number": number,
        "hash": "0x" + hashlib.sha256(body.encode()).hexdigest()[:16],
        "parent_hash": parent_hash,
        "deposits": deposits,
    }


def deposit(tx_hash, account, amount, idx=0):
    return {"tx_hash": tx_hash, "idx": idx, "account": account, "amount": amount}


GENESIS_PARENT = "0x" + "0" * 16


def build_chain(start_number, parent_hash, count, deposits_at=None, salt=""):
    """count blocks in a row. deposits_at maps a block number to its deposits.
    A different salt gives a different branch with different hashes."""
    deposits_at = deposits_at or {}
    blocks, parent = [], parent_hash
    for n in range(start_number, start_number + count):
        b = make_block(n, parent, deposits_at.get(n, ()), salt=salt)
        blocks.append(b)
        parent = b["hash"]
    return blocks


class FakeNode:
    """Stands in for an RPC node: look up any block it has seen by its hash
    (like eth_getBlockByHash)."""

    def __init__(self, *branches):
        self.by_hash = {}
        for branch in branches:
            self.add(branch)

    def add(self, blocks):
        for b in blocks:
            self.by_hash[b["hash"]] = b

    def get_block(self, block_hash):
        return self.by_hash[block_hash]

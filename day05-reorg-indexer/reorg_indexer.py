"""Deposit indexer that survives chain reorganisations.

Feed it blocks with on_block(). It tracks each deposit as PENDING, CONFIRMED or
REVERTED, and credits the ledger exactly once, when a deposit reaches N
confirmations. A block's confirmations = head number - block number + 1, so the
head block itself has 1.

Amounts are integers in the token's smallest unit (USDC has 6 decimals, so
500 USDC = 500_000_000). Never floats.
"""

PENDING, CONFIRMED, REVERTED = "PENDING", "CONFIRMED", "REVERTED"


class ReorgBeyondConfirmationDepth(Exception):
    """A reorg would remove a block whose deposits were already credited."""


class FinalityViolation(ReorgBeyondConfirmationDepth):
    """A reorg reaches below a finalized block. On Ethereum that would mean at least
    a third of all staked ETH was slashed: stop everything and page a human."""


class Indexer:
    def __init__(self, confirmations=12, get_block=None):
        self.n = confirmations
        self.get_block = get_block      # look up a block by hash, like eth_getBlockByHash
        self.canonical = {}             # block number -> block, our current view of the chain
        self.seen = set()               # every block hash we've already processed
        self.deposits = {}              # (tx_hash, idx) -> deposit record
        self.ledger = {}                # account -> credited amount
        self.reorgs = []                # (orphaned block count, new head) for each reorg, for checks
        self.finalized = None           # highest finalized block number we've been told about

    @property
    def head(self):
        return max(self.canonical) if self.canonical else None

    def hash_at(self, number):
        b = self.canonical.get(number)
        return b["hash"] if b else None

    # ---- the main entry points ------------------------------------------------

    def on_finalized(self, number):
        """The node says block `number` is finalized (the "finalized" block tag).
        Everything at or below it can never change, so drop the old blocks we kept
        for reorg handling, and treat its deposits as final."""
        if self.finalized is not None and number < self.finalized:
            raise ValueError(f"finalized went backwards: #{number} after #{self.finalized}")
        if self.head is None or number > self.head:
            raise ValueError(f"can't finalize #{number}: our head is #{self.head}")
        self.finalized = number
        for n in [n for n in self.canonical if n < number]:
            del self.canonical[n]       # keep the finalized block itself as the anchor
        self._promote()

    def on_block(self, block):
        # Already processed this exact block (the feed sent it twice): nothing to do.
        if block["hash"] in self.seen:
            return

        branch = self._branch_ending_at(block)       # blocks to add, oldest first
        fork_point = branch[0]["number"] - 1         # last block both chains agree on
        head = self.head

        if head is not None and branch[0]["number"] <= head:
            if self.finalized is not None and fork_point < self.finalized:
                raise FinalityViolation(f"reorg back to #{fork_point + 1} reaches below finalized #{self.finalized}")
            orphaned = head - fork_point
            # The oldest orphaned block has exactly `orphaned` confirmations. If that's
            # N or more, its deposits were credited. Refuse BEFORE changing anything.
            if orphaned >= self.n:
                raise ReorgBeyondConfirmationDepth(
                    f"reorg would orphan {orphaned} blocks back to #{fork_point + 1}, "
                    f"but deposits are credited at {self.n} confirmations"
                )
            self._roll_back_above(fork_point)
            self.reorgs.append((orphaned, block["number"]))

        for b in branch:
            self._apply(b)
        self._promote()

    # ---- helpers ----------------------------------------------------------------

    def _branch_ending_at(self, block):
        """Walk back from block until its parent is a block we hold. Returns the new
        blocks to add, oldest first. For a normal next block that's just [block]."""
        branch = [block]
        while True:
            first = branch[0]
            ours = self.hash_at(first["number"] - 1)
            if ours == first["parent_hash"] or not self.canonical:
                return branch                      # attaches to our chain (or it's the very first block)
            ahead_of_us = first["number"] - 1 > self.head   # blocks missing between our head and this one
            if self.finalized is not None and first["number"] - 1 < self.finalized:
                raise FinalityViolation(f"fork goes back past finalized #{self.finalized}")
            if not ahead_of_us and self.head - (first["number"] - 1) >= self.n:
                # Already further back than the confirmation depth: stop asking the node.
                raise ReorgBeyondConfirmationDepth(
                    f"fork goes back past #{first['number']}, deeper than {self.n} confirmations")
            if ours is None and not ahead_of_us:
                # Walked back past the oldest block we hold without finding a match.
                raise ValueError(f"no common ancestor found above #{first['number'] - 1}")
            # Either blocks are missing between our head and this one, or its parent doesn't
            # match what we hold at that height (another branch). Either way, fetch the
            # parent (like eth_getBlockByHash) and keep walking back.
            if self.get_block is None:
                raise ValueError(f"block #{first['number']} doesn't attach to our chain, and there's no node to ask")
            branch.insert(0, self.get_block(first["parent_hash"]))

    def _roll_back_above(self, fork_point):
        for number in sorted((n for n in self.canonical if n > fork_point), reverse=True):
            orphan = self.canonical.pop(number)
            for d in orphan["deposits"]:
                rec = self.deposits[self._key(orphan, d)]
                if rec["block_hash"] == orphan["hash"]:
                    rec["status"] = REVERTED
                    rec["block_number"] = rec["block_hash"] = None

    @staticmethod
    def _key(block, d):
        """A deposit's identity: its transaction and its position in it. Never the block."""
        return (d["tx_hash"], d["idx"])

    def _apply(self, block):
        self.canonical[block["number"]] = block
        self.seen.add(block["hash"])
        for d in block["deposits"]:
            key = self._key(block, d)
            rec = self.deposits.get(key)
            if rec is None:
                rec = self.deposits[key] = {"account": d["account"], "amount": d["amount"], "status": PENDING}
            if rec["status"] == CONFIRMED:
                continue   # already credited: never touch it again
            # New, or orphaned earlier and now included again: same record, new block.
            rec["status"] = PENDING
            rec["block_number"], rec["block_hash"] = block["number"], block["hash"]

    def _promote(self):
        head = self.head
        for rec in self.deposits.values():
            if rec["status"] != PENDING:
                continue
            deep_enough = head - rec["block_number"] + 1 >= self.n
            final = self.finalized is not None and rec["block_number"] <= self.finalized
            if deep_enough or final:
                rec["status"] = CONFIRMED
                self.ledger[rec["account"]] = self.ledger.get(rec["account"], 0) + rec["amount"]

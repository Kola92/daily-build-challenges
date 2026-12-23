"""Deposit indexer that survives chain reorganisations.

Feed it blocks with on_block(). It tracks each deposit as PENDING, CONFIRMED or
REVERTED, and credits the ledger exactly once, when a deposit reaches N
confirmations. A block's confirmations = head number - block number + 1, so the
head block itself has 1.

Amounts are integers in the token's smallest unit (USDC has 6 decimals, so
500 USDC = 500_000_000). Never floats.
"""

PENDING, CONFIRMED, REVERTED = "PENDING", "CONFIRMED", "REVERTED"


class Indexer:
    def __init__(self, confirmations=12, get_block=None):
        self.n = confirmations
        self.get_block = get_block      # look up a block by hash, like eth_getBlockByHash (step 2)
        self.canonical = {}             # block number -> block, our current view of the chain
        self.seen = set()               # every block hash we've already processed
        self.deposits = {}              # (tx_hash, idx) -> deposit record
        self.ledger = {}                # account -> credited amount

    @property
    def head(self):
        return max(self.canonical) if self.canonical else None

    def hash_at(self, number):
        b = self.canonical.get(number)
        return b["hash"] if b else None

    def on_block(self, block):
        # Already processed this exact block (the feed sent it twice): nothing to do.
        if block["hash"] in self.seen:
            return
        head = self.head
        if head is not None and (block["number"] != head + 1 or block["parent_hash"] != self.hash_at(head)):
            raise NotImplementedError("this block doesn't extend our chain: reorg handling comes in step 2")
        self._apply(block)
        self._promote()

    def _apply(self, block):
        self.canonical[block["number"]] = block
        self.seen.add(block["hash"])
        for d in block["deposits"]:
            key = (d["tx_hash"], d["idx"])     # the deposit's identity: never the block number
            if key not in self.deposits:
                self.deposits[key] = {"account": d["account"], "amount": d["amount"], "status": PENDING,
                                      "block_number": block["number"], "block_hash": block["hash"]}

    def _promote(self):
        head = self.head
        for rec in self.deposits.values():
            if rec["status"] == PENDING and head - rec["block_number"] + 1 >= self.n:
                rec["status"] = CONFIRMED
                self.ledger[rec["account"]] = self.ledger.get(rec["account"], 0) + rec["amount"]

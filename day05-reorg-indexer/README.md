# Day 05: a deposit indexer that survives chain reorgs

Credits a customer's crypto deposit only once it's safe, and stays correct when the chain swaps out recent blocks (a reorg). Runs against a fake chain in Python, so there's no network.

## How it works

- **Confirmations:** a deposit is credited once its block has N blocks on top (default 12, counting its own block). The credit happens once, on PENDING to CONFIRMED.
- **Deposit identity:** `(tx_hash, idx)`, never the block number, because after a reorg the same transaction can land in a different block.
- **Reorgs:** when a block doesn't fit, walk back by parent hash to the fork point, roll back the blocks above it (their deposits become REVERTED), then replay the winning branch. A re-included transaction keeps its record.
- **Too deep:** a reorg that would remove a credited block raises `ReorgBeyondConfirmationDepth` before changing anything.
- **Finality (stretch):** `on_finalized(n)` prunes blocks below `n`, credits deposits at or below it, and any reorg reaching below it raises `FinalityViolation`.
- **Replays:** a block hash seen before is ignored, so feeding the whole feed twice changes nothing.

## Results

- `check1.py` 6/6, `check2.py` 10/10, `check3.py` 7/7, `python -m pytest -q` 14 passed.
- Keying deposits by block number instead: after a 2-block reorg, Carol was credited 70 USDC she never received and Bob got nothing for his 100.
- Using `>` instead of `>=` on the depth check: a 12-block reorg was accepted, and Alice's deposit showed REVERTED while her 500 USDC stayed credited.
- Crediting at N=1: every reorg is too deep, so a bank that credits after 1 confirmation can't survive even a 2-block reorg.

## In production

Credit against the node's `finalized` block (or `safe` for small amounts), key by transaction hash and log index, store the block hash with every row, and treat a log with `removed: true` as a rollback, never a new event.

## Run it

    python -m venv .venv && source .venv/Scripts/activate
    pip install -r requirements.txt
    python -m pytest -q

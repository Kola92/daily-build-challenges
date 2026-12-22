# Day 01: EIP-712 payment intent verifier

Server-side verification of EIP-712 signed payment intents, in Python with eth-account.

`verify_and_consume(intent, signature)` accepts a payment only if:

- the deadline hasn't passed
- the signature is 65 bytes and in canonical low-s form (high-s twins are rejected)
- the signer recovered with this app's own domain (name, version, chainId, verifyingContract) is the intent's `from` address
- the nonce is exactly the next one expected for that address

The nonce is used up only after every check passes, so a rejected request can never lock the customer out of their next payment.

## Run it

    python -m venv .venv
    source .venv/Scripts/activate      # Windows Git Bash; use .venv/bin/activate on Mac/Linux
    pip install -r requirements.txt
    python -m pytest -q

## Known limits

The nonce store is an in-memory dict, so it's lost on restart and not shared between processes. In production it would be a Postgres row per address, advanced with a conditional `UPDATE ... WHERE next_nonce = $2` in the same transaction that records the payment.

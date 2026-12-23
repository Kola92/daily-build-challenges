# Day 02: MongoDB multi-document transactions for a ledger transfer

A bank transfer in Express + Mongoose: debit, credit, ledger row and SMS outbox row commit together or not at all.

What the tests prove:

- **Atomic transfer:** a crash after the debit leaves no balance change, no ledger row and no SMS (`withTransaction`, snapshot reads, majority writes).
- **No overdraft under load:** 50 concurrent ₦500 transfers from a ₦10,000 account give exactly 20 successes. The balance check lives in the debit's filter (`balanceMinor: { $gte: amount }`), not in JavaScript. A check-in-JS version (`transfer-broken.js`) let the account go to -₦15,000.
- **Safe retries:** `POST /transfers` is idempotent by `reference`. A retry returns the original body (200), reuse with different details gets 409, and racing duplicates are settled by a unique index.
- **One SMS per transfer:** the transaction only writes an outbox row. A worker claims rows atomically, retries failed sends and parks a row after 5 failures. In one run the transaction callback ran 456 times for 50 transfers, and the outbox still sent exactly 20 messages.

## Run it

    npm install
    npm test

The first run downloads a MongoDB server binary (about 100 MB) for the in-memory test database.

Extra scripts: `node check2.js`, `node check3.js`, `TRANSFER_IMPL=./transfer-broken node check3.js`, `OUTBOX_IMPL=./outbox-broken npm test`.

## Known limits

- A transfer from an account that doesn't exist returns 422 (insufficient funds) instead of 404.
- SMS delivery is at least once: a worker that crashes after the provider accepts a message but before marking it sent will resend it after the lease expires. The reference is passed to the provider so it can drop the repeat.
- Tests run on a one-node replica set. Production would use three nodes.

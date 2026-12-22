import time
from eth_account import Account
from eth_account.messages import encode_typed_data
from eth_utils import to_checksum_address

DOMAIN = {
    "name": "KolaPay",
    "version": "1",
    "chainId": 1,
    "verifyingContract": "0x000000000000000000000000000000000000dEaD",
}

TYPES = {
    "EIP712Domain": [
        {"name": "name", "type": "string"},
        {"name": "version", "type": "string"},
        {"name": "chainId", "type": "uint256"},
        {"name": "verifyingContract", "type": "address"},
    ],
    "PaymentIntent": [
        {"name": "from", "type": "address"},
        {"name": "to", "type": "address"},
        {"name": "amount", "type": "uint256"},
        {"name": "nonce", "type": "uint256"},
        {"name": "deadline", "type": "uint256"},
    ],
}


def build_typed_data(intent: dict, domain: dict = DOMAIN) -> dict:
    return {
        "types": TYPES,
        "primaryType": "PaymentIntent",
        "domain": domain,
        "message": intent,
    }


def sign_intent(private_key: str, intent: dict, domain: dict = DOMAIN) -> bytes:
    signable = encode_typed_data(full_message=build_typed_data(intent, domain))
    return Account.sign_message(signable, private_key=private_key).signature


class InvalidSignature(Exception):
    pass


class Expired(Exception):
    pass


class BadNonce(Exception):
    pass


# Order of the secp256k1 curve. Any s above half of it is the "high-s" twin.
SECP256K1_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

# Next nonce we expect from each address. In-memory for now.
_next_nonce: dict[str, int] = {}


def verify_and_consume(intent: dict, signature: bytes, now: int | None = None) -> str:
    # 1. Use the real clock unless a test passes its own time
    if now is None:
        now = int(time.time())

    # 2. Cheapest check first: is the intent still valid?
    if now > intent["deadline"]:
        raise Expired(f"intent expired at {intent['deadline']}")

    # 3. Rebuild exactly what the wallet signed, with OUR domain
    signable = encode_typed_data(full_message=build_typed_data(intent, DOMAIN))

    # 4a. Accept only the canonical (low-s) form of a signature
    if len(signature) != 65:
        raise InvalidSignature("signature must be 65 bytes")
    s = int.from_bytes(signature[32:64], "big")
    if s > SECP256K1_N // 2:
        raise InvalidSignature("high-s signature rejected")

    # 4b. Work out which address produced this signature
    try:
        signer = Account.recover_message(signable, signature=signature)
    except Exception as exc:
        raise InvalidSignature("signature could not be decoded") from exc

    # 5. It must be the address the intent claims it is from
    if to_checksum_address(intent["from"]) != signer:
        raise InvalidSignature("signer does not match intent['from']")

    # 6. Replay protection: this must be the next nonce for this signer
    expected = _next_nonce.get(signer, 0)
    if intent["nonce"] != expected:
        raise BadNonce(f"expected nonce {expected}, got {intent['nonce']}")

    # 7. Every check passed, so now (and only now) use up the nonce
    _next_nonce[signer] = expected + 1
    return signer

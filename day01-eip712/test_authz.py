import time

import pytest
from eth_account import Account

import authz
from authz import BadNonce, DOMAIN, Expired, InvalidSignature, sign_intent, verify_and_consume

NOW = 1_700_000_000  # a fixed clock, so every run behaves the same


@pytest.fixture(autouse=True)
def fresh_nonces():
    """Wipe the nonce store before every test so tests can't affect each other."""
    authz._next_nonce.clear()
    yield
    authz._next_nonce.clear()


@pytest.fixture
def payer():
    return Account.create()


def make_intent(payer, nonce=0, **changes):
    intent = {
        "from": payer.address,
        "to": "0x1111111111111111111111111111111111111111",
        "amount": 500_000,
        "nonce": nonce,
        "deadline": NOW + 600,
    }
    intent.update(changes)
    return intent


# ---------- signature ----------

def test_valid_intent_returns_signer(payer):
    intent = make_intent(payer)
    sig = sign_intent(payer.key, intent)
    assert verify_and_consume(intent, sig, now=NOW) == payer.address


@pytest.mark.parametrize("field, new_value", [
    ("amount", 5_000_000),
    ("to", "0x2222222222222222222222222222222222222222"),
    ("deadline", NOW + 99_999),
])
def test_any_changed_field_is_rejected(payer, field, new_value):
    intent = make_intent(payer)
    sig = sign_intent(payer.key, intent)
    with pytest.raises(InvalidSignature):
        verify_and_consume({**intent, field: new_value}, sig, now=NOW)


def test_lowercase_from_address_is_accepted(payer):
    intent = make_intent(payer)
    sig = sign_intent(payer.key, intent)
    assert verify_and_consume({**intent, "from": payer.address.lower()}, sig, now=NOW) == payer.address


def test_someone_else_cannot_sign_for_payer(payer):
    attacker = Account.create()
    intent = make_intent(payer)  # claims to be from payer
    sig = sign_intent(attacker.key, intent)
    with pytest.raises(InvalidSignature):
        verify_and_consume(intent, sig, now=NOW)


@pytest.mark.parametrize("domain_change", [
    {"chainId": 56},
    {"verifyingContract": "0x000000000000000000000000000000000000bEEF"},
    {"name": "OtherPay"},
])
def test_signature_for_another_domain_is_rejected(payer, domain_change):
    intent = make_intent(payer)
    sig = sign_intent(payer.key, intent, {**DOMAIN, **domain_change})
    with pytest.raises(InvalidSignature):
        verify_and_consume(intent, sig, now=NOW)


@pytest.mark.parametrize("bad_sig", [b"", b"\x00" * 65, b"not a signature"])
def test_garbage_signature_is_rejected(payer, bad_sig):
    with pytest.raises(InvalidSignature):
        verify_and_consume(make_intent(payer), bad_sig, now=NOW)


# ---------- deadline ----------

def test_expired_intent_is_rejected(payer):
    intent = make_intent(payer)
    sig = sign_intent(payer.key, intent)
    with pytest.raises(Expired):
        verify_and_consume(intent, sig, now=intent["deadline"] + 1)


def test_intent_is_still_valid_at_the_exact_deadline(payer):
    intent = make_intent(payer)
    sig = sign_intent(payer.key, intent)
    assert verify_and_consume(intent, sig, now=intent["deadline"]) == payer.address


def test_real_clock_is_used_when_now_is_not_given(payer):
    intent = make_intent(payer, deadline=int(time.time()) + 600)
    sig = sign_intent(payer.key, intent)
    assert verify_and_consume(intent, sig) == payer.address


# ---------- nonce ----------

def test_replayed_signature_is_rejected(payer):
    intent = make_intent(payer, nonce=0)
    sig = sign_intent(payer.key, intent)
    verify_and_consume(intent, sig, now=NOW)
    with pytest.raises(BadNonce):
        verify_and_consume(intent, sig, now=NOW)


def test_nonces_must_go_up_one_at_a_time(payer):
    for n in range(3):
        intent = make_intent(payer, nonce=n)
        verify_and_consume(intent, sign_intent(payer.key, intent), now=NOW)
    skipped = make_intent(payer, nonce=5)
    with pytest.raises(BadNonce):
        verify_and_consume(skipped, sign_intent(payer.key, skipped), now=NOW)


def test_each_address_has_its_own_nonces(payer):
    other = Account.create()
    for who in (payer, other):
        intent = make_intent(who, nonce=0)
        assert verify_and_consume(intent, sign_intent(who.key, intent), now=NOW) == who.address


@pytest.mark.parametrize("bad_call", ["replay", "skip_ahead", "tampered", "expired", "garbage"])
def test_rejected_request_does_not_burn_a_nonce(payer, bad_call):
    first = make_intent(payer, nonce=0)
    first_sig = sign_intent(payer.key, first)
    verify_and_consume(first, first_sig, now=NOW)

    nxt = make_intent(payer, nonce=1)
    nxt_sig = sign_intent(payer.key, nxt)
    ahead = make_intent(payer, nonce=7)

    bad = {
        "replay": lambda: verify_and_consume(first, first_sig, now=NOW),
        "skip_ahead": lambda: verify_and_consume(ahead, sign_intent(payer.key, ahead), now=NOW),
        "tampered": lambda: verify_and_consume({**nxt, "amount": 1}, nxt_sig, now=NOW),
        "expired": lambda: verify_and_consume(nxt, nxt_sig, now=nxt["deadline"] + 1),
        "garbage": lambda: verify_and_consume(nxt, b"\x00" * 65, now=NOW),
    }[bad_call]
    with pytest.raises((BadNonce, InvalidSignature, Expired)):
        bad()

    # The customer's real next payment must still go through
    assert verify_and_consume(nxt, nxt_sig, now=NOW) == payer.address


# ---------- step 5: high-s twin ----------

SECP256K1_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141


def high_s_twin(sig: bytes) -> bytes:
    """Same r, s flipped to N - s, v flipped 27 <-> 28. Same signer, different bytes."""
    r, s, v = sig[:32], int.from_bytes(sig[32:64], "big"), sig[64]
    return bytes(r) + (SECP256K1_N - s).to_bytes(32, "big") + bytes([55 - v])


def test_high_s_twin_fools_plain_recovery(payer):
    """Shows the problem: the library happily recovers the payer from the twin."""
    from eth_account.messages import encode_typed_data
    from authz import build_typed_data

    intent = make_intent(payer)
    sig = bytes(sign_intent(payer.key, intent))
    twin = high_s_twin(sig)
    signable = encode_typed_data(full_message=build_typed_data(intent))

    assert twin != sig
    assert Account.recover_message(signable, signature=twin) == payer.address


def test_high_s_twin_is_rejected(payer):
    intent = make_intent(payer)
    twin = high_s_twin(bytes(sign_intent(payer.key, intent)))
    with pytest.raises(InvalidSignature):
        verify_and_consume(intent, twin, now=NOW)


def test_high_s_twin_does_not_burn_a_nonce(payer):
    intent = make_intent(payer)
    sig = bytes(sign_intent(payer.key, intent))
    with pytest.raises(InvalidSignature):
        verify_and_consume(intent, high_s_twin(sig), now=NOW)
    assert verify_and_consume(intent, sig, now=NOW) == payer.address

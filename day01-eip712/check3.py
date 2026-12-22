import time
from eth_account import Account
import authz
from authz import sign_intent, verify_and_consume

payer = Account.create()
now = int(time.time())

def make(nonce):
    intent = {
        "from": payer.address,
        "to": "0x1111111111111111111111111111111111111111",
        "amount": 500_000,
        "nonce": nonce,
        "deadline": now + 600,
    }
    return intent, sign_intent(payer.key, intent)

def expect(name, exc, fn):
    try:
        fn()
        print(f"FAIL  {name}: no error raised")
    except exc:
        print(f"PASS  {name}")
    except Exception as e:
        print(f"FAIL  {name}: raised {type(e).__name__} instead of {exc.__name__}")

def ok(name, fn):
    try:
        fn()
        print(f"PASS  {name}")
    except Exception as e:
        print(f"FAIL  {name}: {type(e).__name__}: {e}")

i0, s0 = make(0)
ok("nonce 0 accepted", lambda: verify_and_consume(dict(i0), s0, now=now))
expect("same signature replayed", authz.BadNonce,
       lambda: verify_and_consume(dict(i0), s0, now=now))

i5, s5 = make(5)
expect("skipping ahead to nonce 5", authz.BadNonce,
       lambda: verify_and_consume(dict(i5), s5, now=now))

i1, s1 = make(1)
expect("tampered intent with nonce 1", authz.InvalidSignature,
       lambda: verify_and_consume({**i1, "amount": 9_999_999}, s1, now=now))
expect("expired intent with nonce 1", authz.Expired,
       lambda: verify_and_consume(dict(i1), s1, now=i1["deadline"] + 1))
ok("nonce 1 still usable after those rejections",
   lambda: verify_and_consume(dict(i1), s1, now=now))

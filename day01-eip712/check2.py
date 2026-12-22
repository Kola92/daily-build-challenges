import time
from eth_account import Account
import authz
from authz import sign_intent, verify_and_consume, DOMAIN

payer = Account.create()
now = int(time.time())
intent = {
    "from": payer.address,
    "to": "0x1111111111111111111111111111111111111111",
    "amount": 500_000,
    "nonce": 0,
    "deadline": now + 600,
}
sig = sign_intent(payer.key, intent)

def expect(name, exc, fn):
    try:
        fn()
        print(f"FAIL  {name}: no error raised")
    except exc:
        print(f"PASS  {name}")
    except Exception as e:
        print(f"FAIL  {name}: raised {type(e).__name__} instead of {exc.__name__}")

try:
    ok = verify_and_consume(dict(intent), sig, now=now) == payer.address
    print("PASS  happy path" if ok else "FAIL  happy path: wrong address returned")
except Exception as e:
    print(f"FAIL  happy path: {type(e).__name__}: {e}")

expect("tampered amount", authz.InvalidSignature,
       lambda: verify_and_consume({**intent, "amount": 5_000_000}, sig, now=now))
try:
    verify_and_consume({**intent, "from": payer.address.lower()}, sig, now=now)
    print("PASS  lowercase from address accepted")
except Exception as e:
    print(f"FAIL  lowercase from address: {type(e).__name__}: {e}")
other_chain = sign_intent(payer.key, intent, {**DOMAIN, "chainId": 56})
expect("signed for another chain", authz.InvalidSignature,
       lambda: verify_and_consume(dict(intent), other_chain, now=now))
expect("expired deadline", authz.Expired,
       lambda: verify_and_consume(dict(intent), sig, now=intent["deadline"] + 1))

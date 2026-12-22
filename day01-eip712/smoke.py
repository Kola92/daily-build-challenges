import time
from eth_account import Account
from eth_account.messages import encode_typed_data
from authz import sign_intent, build_typed_data

payer = Account.create()
intent = {
    "from": payer.address,
    "to": "0x1111111111111111111111111111111111111111",
    "amount": 500_000,
    "nonce": 0,
    "deadline": int(time.time()) + 600,
}
sig = sign_intent(payer.key, intent)
signable = encode_typed_data(full_message=build_typed_data(intent))
print("signature bytes:", len(sig))
print("recovered matches payer:", Account.recover_message(signable, signature=sig) == payer.address)

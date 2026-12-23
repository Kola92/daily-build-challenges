"""KolaBank help-centre chunks: a made-up bank, written for this exercise.

Each chunk has an id, the parent document it came from (two chunks can share one),
and its text. Some chunks carry exact identifiers on purpose: NIP response codes,
app error codes, a USSD code and product names, because that's where keyword
search and meaning search behave differently.
"""

CHUNKS = [
    {"id": "c01", "doc": "failed-transfers", "text": "Transfer debited but beneficiary not credited. If your account was debited for an outward transfer and the recipient did not receive the funds, the transfer has failed at the receiving bank. Failed transfers are reversed to your account automatically, usually within 24 hours."},
    {"id": "c02", "doc": "nip-codes", "text": "NIP response code 91 means the beneficiary bank or the NIBSS switch is unavailable. Your account is not debited, or the debit is reversed. Wait a few minutes and try the transfer again."},
    {"id": "c03", "doc": "nip-codes", "text": "NIP response code 51 means insufficient funds. The available balance is lower than the transfer amount plus fees. Fund the account and try again."},
    {"id": "c04", "doc": "nip-codes", "text": "Response code 57 means the transaction is not permitted on this account. This usually happens when a Tier 1 account tries to send more than its daily limit, or when a card is restricted to local use."},
    {"id": "c05", "doc": "nip-codes", "text": "Every NIP transfer has a 30-digit session ID printed on the receipt in the app. The receiving bank uses the session ID to trace a transfer, so share it when you ask them to confirm a payment."},
    {"id": "c06", "doc": "account-tiers", "text": "Daily transfer limits by account tier: Tier 1 can send up to 50,000 naira a day, Tier 2 up to 200,000 naira, and Tier 3 up to 5,000,000 naira."},
    {"id": "c07", "doc": "account-tiers", "text": "To upgrade your account tier, add your BVN and NIN in the app under Profile, then Upgrade. Tier 3 also needs a utility bill that shows your address."},
    {"id": "c08", "doc": "identity", "text": "Your BVN (Bank Verification Number) is an 11-digit number that links all your Nigerian bank accounts to your fingerprints. KolaBank never asks for your BVN on a phone call."},
    {"id": "c09", "doc": "cards", "text": "Lost or stolen card: freeze it straight away in the app under Cards, then Freeze, or dial *7722*0#. A frozen card cannot be used at ATMs, POS terminals or online until you unfreeze it."},
    {"id": "c10", "doc": "cards", "text": "Card replacement costs 1,000 naira for a Verve card and 1,500 naira for a Mastercard. Request it in the app; it is delivered to your branch within 5 working days."},
    {"id": "c11", "doc": "disputes", "text": "ATM dispense error: if an ATM debited your account but did not dispense cash, log an ATM dispute in the app with the time and terminal location. Valid claims are refunded within 3 to 5 working days."},
    {"id": "c12", "doc": "disputes", "text": "POS transaction declined but account debited: most POS debits are reversed within 24 hours. If the money has not returned after 24 hours, log a POS dispute with the merchant name and amount."},
    {"id": "c13", "doc": "ussd", "text": "To register for USSD banking, dial *7722# from the phone number linked to your account, follow the prompts and create a 4-digit USSD PIN."},
    {"id": "c14", "doc": "ussd", "text": "If *7722# is not responding, check that you are dialling from your registered phone number, that you have network signal, and that you finish each step within 120 seconds before the USSD session times out."},
    {"id": "c15", "doc": "app-errors", "text": "App error E-1042 means this phone is not bound to your profile. Tap Bind device, enter the OTP sent to your registered number, and log in again."},
    {"id": "c16", "doc": "app-errors", "text": "App error E-2001 means your session expired after 5 minutes without activity. Log in again to continue."},
    {"id": "c17", "doc": "access", "text": "Forgot your password: on the login screen tap Forgot password, enter your account number, and set a new password with the OTP sent to your phone."},
    {"id": "c18", "doc": "access", "text": "To reset your transaction PIN you need your debit card number and its PIN, or you can visit any branch with a valid ID."},
    {"id": "c19", "doc": "savings", "text": "SwiftSave is a target savings plan that pays 12% interest a year, credited monthly. Breaking a SwiftSave plan before its end date forfeits the interest earned so far."},
    {"id": "c20", "doc": "savings", "text": "KidsVault is a savings account for children under 18. A parent or guardian opens it with the child's birth certificate and manages it from their own app."},
    {"id": "c21", "doc": "loans", "text": "FlexiLoan is a salary-backed loan of up to three times your monthly net salary, at 3.5% interest a month. Your salary must be paid into a KolaBank account."},
    {"id": "c22", "doc": "loans", "text": "FlexiLoan repayments are deducted on your salary date. You can repay early at any time with no penalty, and you only pay interest for the months you used."},
    {"id": "c23", "doc": "savings", "text": "KolaFixed is a fixed deposit for 30 to 365 days. The rate is fixed on the day you book it, and interest is paid at maturity."},
    {"id": "c24", "doc": "statements", "text": "Request an account statement in the app under Accounts, then Statement. A PDF is emailed to you. For a visa application, ask for a stamped statement at a branch."},
    {"id": "c25", "doc": "accounts", "text": "An account becomes dormant after 12 months with no transaction that you started yourself. To reactivate a dormant account, visit a branch with a valid ID and make a deposit."},
    {"id": "c26", "doc": "fraud", "text": "KolaBank staff will never call or text to ask for your OTP, PIN or password. If someone asks for them, end the call and report it to the fraud desk from the app under Help."},
    {"id": "c27", "doc": "fraud", "text": "Phishing messages pretend to come from the bank and include a link to a fake login page. Do not open the link. Forward the message to the fraud desk and delete it."},
    {"id": "c28", "doc": "charges", "text": "Transfer fees: 10 naira for transfers up to 5,000 naira, 25 naira up to 50,000 naira, and 50 naira above 50,000 naira. SMS alerts cost 4 naira each."},
    {"id": "c29", "doc": "charges", "text": "Stamp duty of 50 naira is charged by the government on every incoming electronic payment of 10,000 naira or more. The bank collects it and pays it to the government."},
    {"id": "c30", "doc": "fx", "text": "To receive money from abroad, open a domiciliary account in dollars, pounds or euros. Inward transfers arrive within 2 working days."},
    {"id": "c31", "doc": "accounts", "text": "To change the phone number linked to your account, visit a branch with a valid ID. Your OTPs and USSD banking move to the new number after it is updated."},
    {"id": "c32", "doc": "cheques", "text": "Cheques deposited before 12 noon clear on the next working day. A cheque returned unpaid attracts a fee of 1,000 naira."},
    {"id": "c33", "doc": "failed-transfers", "text": "If a failed transfer has not been reversed after 24 hours, log a complaint in the app with the transfer's session ID, the amount and the date. The bank traces it with the receiving bank."},
]

# The eval set: 15 questions, each with the chunk ids that answer it.
# "identifier": the question contains an exact code or product name.
# "paraphrase": the question says it in everyday words, none of the chunk's own terms.
# "mixed": a bit of both.
QUERIES = [
    {"id": "q01", "type": "identifier", "text": "what does response code 91 mean", "relevant": {"c02"}},
    {"id": "q02", "type": "identifier", "text": "app shows E-1042", "relevant": {"c15"}},
    {"id": "q03", "type": "identifier", "text": "SwiftSave interest rate", "relevant": {"c19"}},
    {"id": "q04", "type": "identifier", "text": "*7722# not working", "relevant": {"c14"}},
    {"id": "q05", "type": "identifier", "text": "where do I find the NIP session ID", "relevant": {"c05", "c33"}},
    {"id": "q06", "type": "identifier", "text": "FlexiLoan early repayment", "relevant": {"c22"}},
    {"id": "q07", "type": "paraphrase", "text": "my money left my account but my brother never got it", "relevant": {"c01", "c33"}},
    {"id": "q08", "type": "paraphrase", "text": "I can't remember my login secret", "relevant": {"c17"}},
    {"id": "q09", "type": "paraphrase", "text": "a thief has my bank card, how do I stop him spending", "relevant": {"c09"}},
    {"id": "q10", "type": "paraphrase", "text": "the cash machine took my money but gave me nothing", "relevant": {"c11"}},
    {"id": "q11", "type": "paraphrase", "text": "I haven't touched my account in over a year and now it is blocked", "relevant": {"c25"}},
    {"id": "q12", "type": "paraphrase", "text": "somewhere to save money for my daughter", "relevant": {"c20"}},
    {"id": "q13", "type": "mixed", "text": "how much can a tier 1 account send in a day", "relevant": {"c06"}},
    {"id": "q14", "type": "mixed", "text": "someone phoned me asking for my OTP", "relevant": {"c26"}},
    {"id": "q15", "type": "mixed", "text": "why was 50 naira deducted after I received money", "relevant": {"c29"}},
]

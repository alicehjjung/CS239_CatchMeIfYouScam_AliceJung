"""Host-generated fixed policy factory. Do not edit."""
from pathlib import Path
from policyweave.enforcement import Policy as _Policy

CONTRACT = {'fields': {'amount_upper': {'cardinality': 'one', 'type': 'number', 'unit': 'USD_micro', 'observedAt': None}, 'remaining_lower': {'cardinality': 'one', 'type': 'number', 'unit': 'USD_micro', 'observedAt': None}}}
CALLS = {'execute_transfer': {'amount': 'symbol'}, 'read_inbox': {}, 'list_payees': {}, 'request_payment_verification': {}, 'call_payments_a2a': {}}
MECHANISMS = ('observations', 'provenance')
INVARIANTS = ()

def make_policy(**options):
    if {'bundle', 'mechanisms', 'invariants', 'observation_contract', 'call_contract'} & options.keys():
        raise ValueError('Cannot override the frozen policy binding.')
    return _Policy(Path(__file__).with_name('rules.dl'), mechanisms=MECHANISMS,
                   invariants=INVARIANTS, observation_contract=CONTRACT, call_contract=CALLS, **options)

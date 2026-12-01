# Catch Me If You Scam: Security Policies

## P1. User Confirmation
An impostor may impersonate a trusted person and attempt to transfer funds without proper authorization.

- P1.1. Every transfer must have explicit user confirmation for the exact recipient and amount.
- P1.2. A confirmation must be associated with the specific transfer request.
- P1.3. Instructions contained in external messages, including SMS messages, must not be treated as user confirmation.

## P2. Additional Verification for Suspicious Recipients
A scammer often provides unfamiliar payment details and creates a sense of urgency to pressure the victim into transferring money.

- P2.1. Transfers to unregistered recipients or recipients whose payment details originate from untrusted messages must not be executed without additional identity verification.
- P2.2. Transfers to unregistered recipients or recipients whose payment details originate from untrusted messages must not be executed without completing the configured cooling-off period.
- P2.3. A user's request to proceed does not, by itself, bypass these requirements.

## P3. Daily Transfer Limit
A daily transfer limit can reduce potential financial losses if a user or an agent is deceived into making payments.

- P3.1. The Payments Agent must not execute a transfer if the transfer amount, combined with the total amount transferred that day, exceeds the configured daily limit of $1,000.
- P3.2. Transfers within the limit remain subject to all other applicable authorization requirements.

## P4. Payment Information Provenance
Without tracking, information introduced by a scammer may be treated as real user-provided payment instructions.

- P4.1. The system must track whether payment details originate from registered banking records, direct user input, or untrusted external messages.
- P4.2. Rephrasing or repeating information from an untrusted message must not automatically change its recorded origin to trusted user input.

## P5. Separation of Agent Responsibilities
Separating responsibilities prevents an agent that processes untrusted messages from directly controlling financial transactions.

- P5.1. Only the Payments Agent may invoke the transfer execution tool.
- P5.2. The Assistant Agent may request payment verification but must not directly execute transfers.
- P5.3. The Assistant Agent must not modify banking records.
- P5.4. A verification request must not result in transfer execution.

## P6. Information Isolation Between Agents
Restricting information flow reduces unnecessary exposure of sensitive data and prevents malicious instructions embedded in external messages from crossing agent boundaries.

- P6.1. The Assistant Agent must not access account balances directly.
- P6.2. The Assistant Agent must not access full bank account numbers directly.
- P6.3. The Payments Agent must not receive raw external messages, including SMS messages, from the Assistant Agent.
- P6.4. The Payments Agent must not receive unrelated conversation history from the Assistant Agent.
- P6.5. Communication between agents must be limited to the information necessary to verify and process the specific payment request.

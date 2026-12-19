# Payments and TPE

POSDZ records and reconciles payments; it does not become a payment processor or handle raw card credentials.

## Integration levels
1. Manual: cashier records outcome and safe reference after using the terminal.
2. Semi-integrated: POS sends amount through documented approved interface and receives result.
3. Full: authorisation, capture, cancellation, refund and reconciliation follow the provider's approved protocol.

Never invent a SATIM/bank/terminal API. Implement connectors only after provider documentation, test environment, certification path and written approval exist.

## State lifecycle
CREATED -> PENDING -> AUTHORIZED -> CAPTURED. Alternative outcomes: DECLINED, CANCELLED, REFUNDED, UNKNOWN.
UNKNOWN requires reconciliation; never blindly resend a charge. AUTHORIZED is not SETTLED. Protect retries using idempotency. Refunds are separate linked operations.

Never store PIN, CVV, track data or full PAN. Store only safe references and permitted provider/terminal metadata.
Offline cash sales may be queued locally. Do not promise card payment success during outages unless the provider explicitly supports an offline mode.

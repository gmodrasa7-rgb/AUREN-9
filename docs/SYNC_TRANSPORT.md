# AUREN authenticated sync transport and receiver

## Security and deployment

- The sender signs method, exact path, timestamp, nonce and SHA-256 body digest with HMAC-SHA256.
- The response signature covers the HTTP status code and response body. The sender checks the signature and the durable APPLIED receipt against event ID, payload digest, destination and current lease.
- The receiver accepts only POST on one configured route, rejects transfer/content encodings, limits request bodies to 2 MiB, binds event target to its configured consumer ID, and opens one SQLite connection per request.
- The TLS server factory enforces TLS 1.2 or later. Use a publicly trusted certificate for a public endpoint; never expose a plain HTTP test server.
- Delivery is at-least-once. Receiver inbox and durable receipts prevent duplicate domain effects.
- HMAC authenticates but does not encrypt. TLS is mandatory for confidentiality.
- The compact signature profile is not RFC 9421 wire-format compatible.

## Receiver setup

Initialize the receiver database using the AUREN sync schema/migrations before starting the listener. Implement a domain-specific apply callback that writes replicated aggregate state through the supplied SQLite connection and never commits independently.

```python
from tools.auren_sync_transport import create_https_server

def apply_event(conn, event):
    payload = event['payload']
    conn.execute(
        'INSERT INTO replicated_items(item_id, body, version) VALUES(?,?,?) '
        'ON CONFLICT(item_id) DO UPDATE SET body=excluded.body, version=excluded.version',
        (event['aggregate_id'], payload['body'], event['aggregate_version']),
    )

server = create_https_server(
    host='0.0.0.0', port=8443, database_path='/var/lib/auren/receiver.sqlite',
    consumer_id='device-b', keyring={'device-a-to-device-b': secret},
    apply=apply_event, certfile='/etc/auren/tls/fullchain.pem',
    keyfile='/etc/auren/tls/private-key.pem',
)
server.serve_forever()
```

The projection example is illustrative: the table and schema must be created by the actual domain migration. Never use a no-op callback; it would acknowledge an event without applying data.

## Key management

Use a unique random secret of at least 32 bytes per trusted device relationship. Store it outside the repository in an OS secret store or deployment secret manager. Never log it. Keep old and new key IDs active only during a controlled overlap; verify the new key, switch senders, then remove the old key. Removing a key ID from the receiver keyring revokes it. Do not reuse one key across unrelated devices.

## Sender flow

Claim with claim_target_batch(), call send_event() with the HTTPS endpoint, and call acknowledge_target() only after send_event() returns a verified receipt. On transport failure, call defer_target_event() with the exact event ID, target ID and lease token. Never delete failed events; inspect quarantine and repair/retry.

## Recovery

At-least-once delivery means a sender may lose a response after the receiver commits. A newly signed retry receives the existing durable receipt and must not reapply the domain effect. Aggregate versions are applied in order; gaps are quarantined until predecessors arrive.

## Remaining production work

This adds a receiver adapter and TLS listener factory, but does not create device enrollment, secure key exchange, unattended service installation, firewall configuration, mobile background execution, remote snapshot bootstrap, or concurrent-edit conflict resolution. These require environment-specific deployment and two real devices. Validate backup restoration independently and measure RPO/RTO before declaring disaster recovery ready.
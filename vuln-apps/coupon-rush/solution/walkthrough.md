# Coupon Rush — Walkthrough

| | |
|---|---|
| **Vulnerability** | Race condition (TOCTOU) in coupon redemption |
| **App** | [`vuln-apps/coupon-rush/app/`](../app/) |
| **Stack** | Python, Flask, SQLite, Gunicorn, Docker |

## Running locally

```bash
cd vuln-apps/coupon-rush/app
docker build -t ivwa-coupon-rush .
docker run --rm -p 127.0.0.1:10002:10000 -e FLAG='IVWA{demo}' ivwa-coupon-rush
```

Open <http://localhost:10002>. Each browser session gets its own SQLite database under `/app/data`, and the reset button gives you a fresh wallet.

## The vulnerability

The redemption route checks whether the coupon is unused, waits, and only then updates the wallet and coupon state. The check and the mutation are separate operations:

```python
coupon = conn.execute(
    "SELECT code, value, used FROM coupons WHERE code = ?",
    (code,),
).fetchone()

if coupon["used"]:
    flash("That coupon has already been used.")
    return redirect(url_for("index"))

time.sleep(0.5)  # slow coupon-provider check

conn.execute(
    "UPDATE wallet SET credits = credits + ? WHERE id = 1",
    (coupon["value"],),
)
conn.execute("UPDATE coupons SET used = 1 WHERE code = ?", (code,))
conn.commit()
```

Nothing makes the read and the writes atomic. Several concurrent requests can all read `used = 0` during the half-second sleep, then each one adds 100 credits and marks the coupon used.

The `time.sleep(0.5)` does not create the bug; it only makes the race window wide enough to trigger reliably. The additive wallet update and the lack of a conditional claim on the coupon are the real problems.

## Exploit steps

1. Open the portal and note the welcome coupon: `WELCOME100`.
2. Redeem it once and confirm the wallet receives 100 credits.
3. Try to redeem it again and confirm the sequential request is rejected.
4. Use the reset button to start with an unused coupon again.
5. Send a burst of redemption requests concurrently with the same session cookie. For example, keep the session in a cookie jar:

   ```bash
   curl -c cookies.txt -b cookies.txt -s http://localhost:10002/ > /dev/null

   seq 1 12 | xargs -P 12 -I{} curl -b cookies.txt -s -o /dev/null \
     -X POST -d 'code=WELCOME100' http://localhost:10002/redeem
   ```

6. Reload the dashboard. The wallet should hold at least 300 credits.
7. Buy the **Confidential security report** for 300 credits.
8. The flag is displayed on the page.

## Root cause

This is a classic time-of-check to time-of-use (TOCTOU) race. The business rule "a coupon can be redeemed once" is enforced in application code with a non-atomic read-then-write sequence, instead of being enforced by a single atomic state transition in the database.

The check is also a shared-state problem: under concurrent requests, multiple transactions can read the same pre-mutation state before any of them commits.

## How to fix it

Claim the coupon with one conditional update and credit the wallet only if the claim actually changed a row. Keep the claim, the credit, and the audit entry in the same transaction:

```python
with connect_db() as conn:
    conn.execute("BEGIN IMMEDIATE")

    coupon = conn.execute(
        "SELECT value FROM coupons WHERE code = ?",
        (code,),
    ).fetchone()

    if coupon is None:
        conn.rollback()
        flash("That coupon code was not recognised.")
        return redirect(url_for("index"))

    claim = conn.execute(
        "UPDATE coupons SET used = 1 WHERE code = ? AND used = 0",
        (code,),
    )

    if claim.rowcount == 0:
        conn.rollback()
        flash("That coupon has already been used.")
        return redirect(url_for("index"))

    conn.execute(
        "UPDATE wallet SET credits = credits + ? WHERE id = 1",
        (coupon["value"],),
    )
    conn.execute(
        "INSERT INTO transactions (description, amount, created_at) VALUES (?, ?, ?)",
        (f"Coupon {code}", coupon["value"], now_string()),
    )
    conn.commit()
```

The `UPDATE ... WHERE used = 0` is the critical line: the database decides which request wins the coupon. Every other request sees `rowcount == 0` and receives no credits. Do not replace this with a Python `if`.

Defense in depth for a real rewards system:

- Add a unique `coupon_redemptions(coupon_code, account_id)` constraint so the database rejects a second redemption even if application logic regresses.
- Use an atomic balance update (`credits = credits + ?`) or row locks for wallet changes instead of read-modify-write in Python.
- Make redemption endpoints idempotent with a request key so retries do not double-credit.
- Keep money-like logic in the database transaction, with appropriate isolation and retry handling for transient lock errors.

## Design notes

- Each session has its own SQLite file, so one visitor cannot see or affect another visitor's wallet.
- The flag is never loaded until the report has been purchased.
- The flag is written to `/flag.txt` from the `FLAG` environment variable at container start and is not part of the image or this repository.
- Documentation sits outside `app/`, so the Docker build context does not include this walkthrough.

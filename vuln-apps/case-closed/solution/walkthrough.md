# Case Closed — Walkthrough

| | |
|---|---|
| **Vulnerability** | Insecure direct object reference (IDOR) / missing object-level authorization |
| **App** | [`vuln-apps/case-closed/app/`](../app/) |
| **Stack** | Python, Flask, Gunicorn, Docker |

## Running locally

```bash
cd vuln-apps/case-closed/app
docker build -t ivwa-case-closed .
docker run --rm -p 127.0.0.1:10004:10000 -e FLAG='IVWA{demo}' ivwa-case-closed
```

Open <http://localhost:10004>.

## The vulnerability

The ticket route checks that a user is signed in, but it does not check that the requested ticket belongs to that user:

```python
@app.get("/ticket")
def ticket():
    username, _ = current_user()
    if username is None:
        return redirect(url_for("index"))

    selected = TICKETS.get(request.args.get("id", type=int))
    return render_template(
        "index.html",
        page="ticket",
        username=username,
        ticket=selected,
        requested_id=request.args.get("id", ""),
    )
```

The ticket ID comes straight from the query string. Anyone who can guess or enumerate an ID can read another user's ticket.

## Exploit steps

1. Open <http://localhost:10004> and sign in with the demo account shown on the login page: `alice` / `alice`.
2. The dashboard lists only Alice's tickets: `#2` and `#3`.
3. Change the ticket ID in the URL to another small integer:

   ```text
   http://localhost:10004/ticket?id=1
   ```

4. Ticket `#1` is the admin handoff note and contains the flag.

The admin never needs to be impersonated. Authentication succeeded as Alice; the missing control is authorization on the individual object.

## Root cause

The app authorizes the route but not the record. It assumes that because a user reached the dashboard, every object ID they can type is theirs. Sequential integer IDs also make enumeration trivial.

This is an IDOR: an object identifier controlled by the client is used to fetch a record without verifying ownership or access rights.

## How to fix it

Enforce the ownership check on the server after fetching the object, and deny by default:

```python
from flask import abort

@app.get("/ticket")
def ticket():
    username, info = current_user()
    if info is None:
        return redirect(url_for("index"))

    ticket_id = request.args.get("id", type=int)
    selected = TICKETS.get(ticket_id)

    if selected is None:
        abort(404)
    if selected["owner"] != info["id"]:
        abort(403)

    return render_template(
        "index.html",
        page="ticket",
        username=username,
        ticket=selected,
        requested_id=ticket_id,
    )
```

With a database, put the owner in the query itself rather than filtering after the fetch:

```python
row = conn.execute(
    "SELECT id, title, body FROM tickets WHERE id = ? AND owner_id = ?",
    (ticket_id, info["id"]),
).fetchone()
```

Additional hardening:

- Treat every client-supplied identifier as untrusted, even when the UI only links to allowed records.
- Centralize object-level authorization in a policy or repository layer so new routes cannot forget it.
- Return `404` instead of `403` when revealing that an object exists is itself sensitive.
- Use unguessable identifiers only as defense in depth; random IDs do not replace authorization.
- Log and alert on repeated authorization failures from one session.

## Design notes

- There is no admin login account. The flag is reachable only through the missing ownership check.
- Sessions use signed cookies with a random `SECRET_KEY`, so the session itself is not forgeable.
- The knowledge-base documents in `public/` are a hard allowlist and are not part of the vulnerability.
- The flag is written to `/flag.txt` from the `FLAG` environment variable at container start and is not part of the image or this repository.
- Documentation sits outside `app/`, so the Docker build context does not include this walkthrough.

# Escape the Intranet — Walkthrough

| | |
|---|---|
| **Vulnerability** | Path traversal with a single-pass sanitization bypass |
| **App** | [`vuln-apps/escape-the-intranet/app/`](../app/) |
| **Stack** | Python, Flask, Gunicorn, Docker |

## Running locally

```bash
cd vuln-apps/escape-the-intranet/app
docker build -t ivwa-escape-the-intranet .
docker run --rm -p 127.0.0.1:10003:10000 -e FLAG='IVWA{demo}' ivwa-escape-the-intranet
```

Open <http://localhost:10003>.

## The vulnerability

The document viewer tries to keep requests inside `/app/public` by removing every occurrence of `../` once:

```python
safe = requested.replace("../", "")
path = os.path.join("/app/public", safe)
```

That is a string-level denylist, not a path check. A single replacement pass can create a traversal sequence from overlapping input.

## Exploit steps

1. Observe the path construction:

   ```text
   ....//  --replace("../", "")-->  ../
   ```

   The inner `../` is removed and the two remaining halves join back into a traversal sequence.

2. Send a request with enough overlapping payloads to climb from `/app/public` to the filesystem root and read `/flag.txt`:

   ```bash
   curl 'http://localhost:10003/view?file=....//....//flag.txt'
   ```

3. The viewer joins `/app/public` with `../../flag.txt`, opens the resolved file, and renders its contents.

## Root cause

The application treats removing a substring as equivalent to preventing traversal. It is not. The check also runs before paths are normalized by the filesystem, and absolute paths were only blocked with a separate `startswith("/")` check.

A path traversal defense has to answer "is the resolved file actually inside the intended directory?", not "does this string contain a sequence I dislike?"

## How to fix it

Use an allowlist for a viewer that only serves a known set of documents:

```python
import os
from flask import abort, send_from_directory

BASE_DIR = "/app/public"

@app.get("/view")
def view():
    requested = request.args.get("file", "welcome.txt")

    allowed = {
        name
        for name in os.listdir(BASE_DIR)
        if os.path.isfile(os.path.join(BASE_DIR, name))
    }
    if requested not in allowed:
        abort(404)

    return send_from_directory(BASE_DIR, requested)
```

If subdirectories must be supported, resolve the path and verify containment on the canonical path:

```python
base = os.path.realpath(BASE_DIR)
target = os.path.realpath(os.path.join(base, requested))

if os.path.commonpath([base, target]) != base or not os.path.isfile(target):
    abort(404)
```

Additional hardening:

- Prefer opaque document IDs mapped to trusted filenames over user-supplied path fragments.
- Run the service as an unprivileged user and keep the flag and other secrets outside directories the service can read unless explicitly needed.
- Do not display raw error messages that confirm whether arbitrary files exist.
- Test with URL-encoded, double-encoded, backslash, and absolute-path variants.

## Design notes

- Absolute paths such as `/flag.txt` are rejected directly. URL-encoded `../` is decoded by Flask and then stripped, so plain encoding does not bypass the check.
- The flag is written to `/flag.txt` from the `FLAG` environment variable at container start and is not part of the image or this repository.
- Documentation sits outside `app/`, so the Docker build context does not include this walkthrough.

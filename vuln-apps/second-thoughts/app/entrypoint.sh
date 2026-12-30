#!/bin/sh
set -eu

if [ -z "${FLAG:-}" ]; then
    echo "ERROR: FLAG environment variable is required." >&2
    exit 1
fi

if [ -z "${SECRET_KEY:-}" ]; then
    SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
    export SECRET_KEY
fi

# Allow a restart of the same container to rewrite the file.
chmod 0600 /flag.txt 2>/dev/null || true
printf '%s\n' "$FLAG" > /flag.txt
chmod 0400 /flag.txt

# Keep the flag out of the running process environment.
unset FLAG

exec gunicorn \
    --bind "0.0.0.0:${PORT:-10000}" \
    --workers 2 \
    --threads 2 \
    --access-logfile - \
    --error-logfile - \
    app:app

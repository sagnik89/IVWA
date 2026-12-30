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

# The entrypoint starts as root so the flag can be written and then made
# read-only for the unprivileged application user.
chmod 0600 /flag.txt 2>/dev/null || true
printf '%s\n' "$FLAG" > /flag.txt
chown root:root /flag.txt
chmod 0444 /flag.txt

# Keep the flag out of the running process environment.
unset FLAG

exec gosu ctf gunicorn \
    --bind "0.0.0.0:${PORT:-10000}" \
    --workers 2 \
    --threads 4 \
    --access-logfile - \
    --error-logfile - \
    app:app

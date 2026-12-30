FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN useradd --create-home --shell /usr/sbin/nologin ctf \
    && mkdir -p /app/templates /app/public \
    && touch /flag.txt \
    && chown -R ctf:ctf /app /flag.txt \
    && chmod 0600 /flag.txt

COPY --chown=ctf:ctf requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=ctf:ctf app.py ./
COPY --chown=ctf:ctf entrypoint.sh ./
COPY --chown=ctf:ctf templates/ ./templates/
COPY --chown=ctf:ctf public/ ./public/

RUN chmod 0755 /app/entrypoint.sh

USER ctf
EXPOSE 10000

ENTRYPOINT ["/app/entrypoint.sh"]

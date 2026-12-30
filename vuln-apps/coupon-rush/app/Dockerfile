FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends gosu \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --no-create-home --home-dir /nonexistent \
        --shell /usr/sbin/nologin ctf \
    && mkdir -p /app/templates /app/data \
    && touch /flag.txt \
    && chown root:root /flag.txt \
    && chmod 0600 /flag.txt

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py entrypoint.sh ./
COPY templates/ ./templates/

RUN chmod 0555 /app /app/templates \
    && chmod 0444 /app/app.py /app/templates/index.html \
    && chmod 0555 /app/entrypoint.sh \
    && chown -R ctf:ctf /app/data \
    && chmod 0700 /app/data

EXPOSE 10000

ENTRYPOINT ["/app/entrypoint.sh"]

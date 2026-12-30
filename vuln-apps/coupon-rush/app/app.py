import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "development-only-secret")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

DATA_DIR = "/app/data"
LAB_ID_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
LAB_TTL_SECONDS = 12 * 60 * 60
PRUNE_INTERVAL_SECONDS = 60 * 60

COUPON_CODE = "WELCOME100"
COUPON_VALUE = 100
FLAG_REWARD = "report"

REWARDS = (
    {
        "key": "mug",
        "name": "Acme enamel mug",
        "description": "A sturdy mug for long mornings and longer incident calls.",
        "cost": 100,
    },
    {
        "key": "hoodie",
        "name": "Acme hoodie",
        "description": "Limited-run navy hoodie with the Acme wordmark.",
        "cost": 250,
    },
    {
        "key": FLAG_REWARD,
        "name": "Confidential security report",
        "description": "The latest internal audit findings, including the restricted token.",
        "cost": 300,
        "restricted": True,
    },
)

REWARDS_BY_KEY = {reward["key"]: reward for reward in REWARDS}

_last_prune = 0.0


def now_string():
    return datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")


def prune_old_labs():
    """Remove abandoned per-player databases once an hour."""
    global _last_prune

    now = time.time()
    if now - _last_prune < PRUNE_INTERVAL_SECONDS:
        return
    _last_prune = now

    cutoff = now - LAB_TTL_SECONDS
    try:
        entries = os.listdir(DATA_DIR)
    except OSError:
        return

    for name in entries:
        if not name.startswith("lab-") or not name.endswith(".db"):
            continue
        path = os.path.join(DATA_DIR, name)
        try:
            if os.path.getmtime(path) < cutoff:
                os.remove(path)
        except OSError:
            pass


def current_lab_id():
    lab_id = session.get("lab_id")
    if isinstance(lab_id, str) and LAB_ID_RE.fullmatch(lab_id):
        return lab_id

    lab_id = secrets.token_urlsafe(16)
    session["lab_id"] = lab_id
    return lab_id


def current_db_path():
    return os.path.join(DATA_DIR, f"lab-{current_lab_id()}.db")


def ensure_database(path):
    prune_old_labs()
    os.makedirs(DATA_DIR, exist_ok=True)

    with sqlite3.connect(path, timeout=15) as conn:
        conn.row_factory = sqlite3.Row
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS wallet (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                credits INTEGER NOT NULL DEFAULT 0,
                flag_bought INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS coupons (
                code TEXT PRIMARY KEY,
                value INTEGER NOT NULL,
                used INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT NOT NULL,
                amount INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            "INSERT OR IGNORE INTO wallet (id, credits, flag_bought) "
            "VALUES (1, 0, 0)"
        )
        conn.execute(
            "INSERT OR IGNORE INTO coupons (code, value, used) VALUES (?, ?, 0)",
            (COUPON_CODE, COUPON_VALUE),
        )
        has_history = conn.execute(
            "SELECT 1 FROM transactions LIMIT 1"
        ).fetchone()
        if has_history is None:
            conn.execute(
                "INSERT INTO transactions (description, amount, created_at) "
                "VALUES (?, ?, ?)",
                ("Rewards account created", 0, now_string()),
            )
        conn.commit()

    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


@contextmanager
def connect_db():
    path = current_db_path()
    ensure_database(path)

    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def load_flag():
    try:
        with open("/flag.txt", "r", encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return "FLAG_NOT_AVAILABLE"


def get_wallet(conn):
    return conn.execute(
        "SELECT credits, flag_bought FROM wallet WHERE id = 1"
    ).fetchone()


@app.get("/")
def index():
    with connect_db() as conn:
        wallet = get_wallet(conn)
        transactions = conn.execute(
            "SELECT description, amount, created_at FROM transactions "
            "ORDER BY id DESC LIMIT 8"
        ).fetchall()

    flag = load_flag() if wallet["flag_bought"] else None
    return render_template(
        "index.html",
        wallet=wallet,
        transactions=transactions,
        rewards=REWARDS,
        coupon_code=COUPON_CODE,
        coupon_value=COUPON_VALUE,
        flag=flag,
    )


@app.post("/redeem")
def redeem():
    code = request.form.get("code", "").strip().upper()

    if not code:
        flash("Enter a coupon code.")
        return redirect(url_for("index"))

    try:
        with connect_db() as conn:
            coupon = conn.execute(
                "SELECT code, value, used FROM coupons WHERE code = ?",
                (code,),
            ).fetchone()

            if coupon is None:
                flash("That coupon code was not recognised.")
                return redirect(url_for("index"))

            if coupon["used"]:
                flash("That coupon has already been used.")
                return redirect(url_for("index"))

            # Simulates a slow call to the external coupon provider. The
            # check above and the updates below are deliberately not atomic.
            time.sleep(0.5)

            conn.execute(
                "UPDATE wallet SET credits = credits + ? WHERE id = 1",
                (coupon["value"],),
            )
            conn.execute(
                "UPDATE coupons SET used = 1 WHERE code = ?",
                (code,),
            )
            conn.execute(
                "INSERT INTO transactions (description, amount, created_at) "
                "VALUES (?, ?, ?)",
                (f"Coupon {code}", coupon["value"], now_string()),
            )
            conn.commit()
    except sqlite3.Error:
        flash("The coupon could not be redeemed right now.")
        return redirect(url_for("index"))

    flash(f"{code} applied: +{coupon['value']} credits.")
    return redirect(url_for("index"))


@app.post("/buy")
def buy():
    item_key = request.form.get("item", "")
    item = REWARDS_BY_KEY.get(item_key)

    if item is None:
        flash("That reward is not available.")
        return redirect(url_for("index"))

    try:
        with connect_db() as conn:
            wallet = get_wallet(conn)

            if item_key == FLAG_REWARD and wallet["flag_bought"]:
                flash("That report has already been unlocked.")
                return redirect(url_for("index"))

            if wallet["credits"] < item["cost"]:
                flash(
                    f"Not enough credits for {item['name']}. "
                    f"You need {item['cost'] - wallet['credits']} more."
                )
                return redirect(url_for("index"))

            conn.execute(
                "UPDATE wallet SET credits = credits - ? WHERE id = 1",
                (item["cost"],),
            )
            if item_key == FLAG_REWARD:
                conn.execute(
                    "UPDATE wallet SET flag_bought = 1 WHERE id = 1"
                )
            conn.execute(
                "INSERT INTO transactions (description, amount, created_at) "
                "VALUES (?, ?, ?)",
                (item["name"], -item["cost"], now_string()),
            )
            conn.commit()
    except sqlite3.Error:
        flash("That reward could not be purchased right now.")
        return redirect(url_for("index"))

    flash(f"{item['name']} unlocked.")
    return redirect(url_for("index"))


@app.post("/reset")
def reset():
    path = current_db_path()
    session.pop("lab_id", None)

    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError:
        flash("The old rewards account could not be removed.")
        return redirect(url_for("index"))

    flash("A fresh rewards account has been created.")
    return redirect(url_for("index"))


@app.get("/healthz")
def healthz():
    return "ok", 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

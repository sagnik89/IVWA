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
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "development-only-secret")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

DATA_DIR = "/app/data"
LAB_ID_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
LAB_TTL_SECONDS = 12 * 60 * 60
PRUNE_INTERVAL_SECONDS = 60 * 60

SETTINGS_SECTIONS = ("profile", "notifications", "appearance", "security", "activity")
THEMES = ("light", "dark")
DENSITIES = ("comfortable", "compact")
TIMEZONES = (
    "Asia/Kolkata",
    "UTC",
    "Asia/Singapore",
    "Europe/London",
    "America/New_York",
)
DATE_FORMATS = ("DD MMM YYYY", "YYYY-MM-DD", "MM/DD/YYYY")

SEED_STAFF = (
    {
        "username": "maya.iyer",
        "display_name": "Maya Iyer",
        "title": "Senior Business Analyst",
        "department": "Finance",
        "office": "HQ-2F",
        "phone": "4412",
        "email": "maya.iyer@acme.test",
    },
    {
        "username": "daniel.okafor",
        "display_name": "Daniel Okafor",
        "title": "Infrastructure Engineer",
        "department": "IT",
        "office": "HQ-1B",
        "phone": "4188",
        "email": "daniel.okafor@acme.test",
    },
    {
        "username": "priya.nair",
        "display_name": "Priya Nair",
        "title": "People Operations Partner",
        "department": "People",
        "office": "HQ-3A",
        "phone": "4221",
        "email": "priya.nair@acme.test",
    },
    {
        "username": "lucas.moretti",
        "display_name": "Lucas Moretti",
        "title": "Procurement Specialist",
        "department": "Operations",
        "office": "Annex-1",
        "phone": "4360",
        "email": "lucas.moretti@acme.test",
    },
    {
        "username": "hana.sato",
        "display_name": "Hana Sato",
        "title": "Product Designer",
        "department": "Product",
        "office": "HQ-4C",
        "phone": "4097",
        "email": "hana.sato@acme.test",
    },
    {
        "username": "omar.haddad",
        "display_name": "Omar Haddad",
        "title": "Security Analyst",
        "department": "IT",
        "office": "HQ-1B",
        "phone": "4155",
        "email": "omar.haddad@acme.test",
    },
    {
        "username": "grace.mensah",
        "display_name": "Grace Mensah",
        "title": "Legal Counsel",
        "department": "Legal",
        "office": "HQ-3D",
        "phone": "4470",
        "email": "grace.mensah@acme.test",
    },
)

USER_COLUMNS = {
    "display_name": "TEXT NOT NULL DEFAULT ''",
    "title": "TEXT NOT NULL DEFAULT ''",
    "department": "TEXT NOT NULL DEFAULT ''",
    "office": "TEXT NOT NULL DEFAULT ''",
    "phone": "TEXT NOT NULL DEFAULT ''",
    "email": "TEXT NOT NULL DEFAULT ''",
    "notify_weekly": "INTEGER NOT NULL DEFAULT 1",
    "notify_announcements": "INTEGER NOT NULL DEFAULT 1",
    "notify_security": "INTEGER NOT NULL DEFAULT 1",
    "notify_product": "INTEGER NOT NULL DEFAULT 0",
    "theme": "TEXT NOT NULL DEFAULT 'light'",
    "density": "TEXT NOT NULL DEFAULT 'comfortable'",
    "timezone": "TEXT NOT NULL DEFAULT 'Asia/Kolkata'",
    "date_format": "TEXT NOT NULL DEFAULT 'DD MMM YYYY'",
    "last_login_at": "TEXT NOT NULL DEFAULT ''",
}

_last_prune = 0.0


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

    with sqlite3.connect(path, timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'staff',
                display_name TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL DEFAULT '',
                department TEXT NOT NULL DEFAULT '',
                office TEXT NOT NULL DEFAULT '',
                phone TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                notify_weekly INTEGER NOT NULL DEFAULT 1,
                notify_announcements INTEGER NOT NULL DEFAULT 1,
                notify_security INTEGER NOT NULL DEFAULT 1,
                notify_product INTEGER NOT NULL DEFAULT 0,
                theme TEXT NOT NULL DEFAULT 'light',
                density TEXT NOT NULL DEFAULT 'comfortable',
                timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
                date_format TEXT NOT NULL DEFAULT 'DD MMM YYYY',
                last_login_at TEXT NOT NULL DEFAULT ''
            );
            """
        )

        # Keep databases created by older builds usable.
        existing_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(users)")
        }
        for name, definition in USER_COLUMNS.items():
            if name not in existing_columns:
                conn.execute(f"ALTER TABLE users ADD COLUMN {name} {definition}")

        conn.execute(
            "UPDATE users SET display_name = username WHERE display_name = ''"
        )

        admin = conn.execute(
            "SELECT id FROM users WHERE role = 'admin' LIMIT 1"
        ).fetchone()
        if admin is None:
            admin_password = secrets.token_urlsafe(32)
            conn.execute(
                """
                INSERT OR IGNORE INTO users (
                    username, password_hash, role, display_name, title,
                    department, office, email
                ) VALUES (?, ?, 'admin', ?, ?, ?, ?, ?)
                """,
                (
                    "admin",
                    generate_password_hash(admin_password),
                    "Directory Administrator",
                    "Systems Administrator",
                    "IT",
                    "HQ-204",
                    "admin@acme.test",
                ),
            )

        existing_usernames = {
            row["username"] for row in conn.execute("SELECT username FROM users")
        }
        for person in SEED_STAFF:
            if person["username"] in existing_usernames:
                continue
            conn.execute(
                """
                INSERT OR IGNORE INTO users (
                    username, password_hash, role, display_name, title,
                    department, office, phone, email
                ) VALUES (?, ?, 'staff', ?, ?, ?, ?, ?, ?)
                """,
                (
                    person["username"],
                    generate_password_hash(secrets.token_urlsafe(24)),
                    person["display_name"],
                    person["title"],
                    person["department"],
                    person["office"],
                    person["phone"],
                    person["email"],
                ),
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

    conn = sqlite3.connect(path, timeout=10)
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


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None

    with connect_db() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()


def initials(name):
    parts = [part for part in (name or "").split() if part]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][0].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def search_directory(query, department):
    sql = (
        "SELECT username, display_name, department, role "
        "FROM users WHERE 1 = 1"
    )
    params = []

    if query:
        like = f"%{query}%"
        sql += " AND (display_name LIKE ? OR username LIKE ?)"
        params.extend([like, like])

    if department:
        sql += " AND department = ?"
        params.append(department)

    sql += " ORDER BY display_name COLLATE NOCASE, username"

    with connect_db() as conn:
        rows = conn.execute(sql, params).fetchall()
        departments = [
            row["department"]
            for row in conn.execute(
                "SELECT DISTINCT department FROM users "
                "WHERE department <> '' ORDER BY department COLLATE NOCASE"
            )
        ]

    return rows, departments


@app.get("/")
def index():
    if current_user() is not None:
        return redirect(url_for("dashboard"))
    return render_template("index.html", page="login", error=None)


@app.post("/login")
def login():
    username = request.form.get("username", "")
    password = request.form.get("password", "")

    with connect_db() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,),
        ).fetchone()

        valid = user is not None and check_password_hash(
            user["password_hash"], password
        )
        if valid:
            conn.execute(
                "UPDATE users SET last_login_at = ? WHERE id = ?",
                (
                    datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC"),
                    user["id"],
                ),
            )
            conn.commit()

    if not valid:
        return render_template(
            "index.html",
            page="login",
            error="Invalid username or password.",
        )

    session["user_id"] = user["id"]
    return redirect(url_for("dashboard"))


@app.get("/register")
def register_form():
    if current_user() is not None:
        return redirect(url_for("dashboard"))
    return render_template("index.html", page="register", error=None)


@app.post("/register")
def register():
    username = request.form.get("username", "")
    password = request.form.get("password", "")

    if not username or not password:
        return render_template(
            "index.html",
            page="register",
            error="Username and password are required.",
        )

    if len(username) > 64:
        return render_template(
            "index.html",
            page="register",
            error="Username must be 64 characters or fewer.",
        )

    try:
        with connect_db() as conn:
            conn.execute(
                """
                INSERT INTO users (username, password_hash, role, display_name)
                VALUES (?, ?, 'staff', ?)
                """,
                (username, generate_password_hash(password), username),
            )
            conn.commit()
            user_id = conn.execute(
                "SELECT id FROM users WHERE username = ?", (username,)
            ).fetchone()["id"]
    except sqlite3.IntegrityError:
        return render_template(
            "index.html",
            page="register",
            error="That username is already taken.",
        )

    session["user_id"] = user_id
    return redirect(url_for("dashboard"))


@app.post("/settings/security/password")
def change_password():
    user = current_user()
    if user is None:
        return redirect(url_for("index"))

    new_password = request.form.get("password", "")
    if not new_password:
        flash("A new password is required.")
        return redirect(url_for("settings", section="security"))

    new_hash = generate_password_hash(new_password)

    # The account update routine reads the username back from the database
    # and reuses it directly in the statement. This is where stored input
    # becomes executable SQL.
    try:
        with connect_db() as conn:
            stored = conn.execute(
                "SELECT username FROM users WHERE id = ?", (user["id"],)
            ).fetchone()
            conn.execute(
                f"UPDATE users SET password_hash = '{new_hash}' "
                f"WHERE username = '{stored['username']}'"
            )
            conn.commit()
    except sqlite3.Error:
        flash("The password update could not be completed.")
        return redirect(url_for("settings", section="security"))

    flash("Password updated.")
    return redirect(url_for("settings", section="security"))


@app.post("/settings/profile")
def update_profile():
    user = current_user()
    if user is None:
        return redirect(url_for("index"))

    display_name = request.form.get("display_name", "").strip()
    title = request.form.get("title", "").strip()
    department = request.form.get("department", "").strip()
    office = request.form.get("office", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()

    if not display_name:
        flash("A display name is required.")
        return redirect(url_for("settings", section="profile"))

    if any(len(value) > 120 for value in (display_name, title, department, office, phone, email)):
        flash("Profile fields must be 120 characters or fewer.")
        return redirect(url_for("settings", section="profile"))

    with connect_db() as conn:
        conn.execute(
            """
            UPDATE users
            SET display_name = ?, title = ?, department = ?,
                office = ?, phone = ?, email = ?
            WHERE id = ?
            """,
            (
                display_name,
                title,
                department,
                office,
                phone,
                email,
                user["id"],
            ),
        )
        conn.commit()

    flash("Profile updated.")
    return redirect(url_for("settings", section="profile"))


@app.post("/settings/notifications")
def update_notifications():
    user = current_user()
    if user is None:
        return redirect(url_for("index"))

    preferences = {
        "notify_weekly": 1 if request.form.get("notify_weekly") else 0,
        "notify_announcements": 1 if request.form.get("notify_announcements") else 0,
        "notify_security": 1 if request.form.get("notify_security") else 0,
        "notify_product": 1 if request.form.get("notify_product") else 0,
    }

    with connect_db() as conn:
        conn.execute(
            """
            UPDATE users
            SET notify_weekly = ?, notify_announcements = ?,
                notify_security = ?, notify_product = ?
            WHERE id = ?
            """,
            (
                preferences["notify_weekly"],
                preferences["notify_announcements"],
                preferences["notify_security"],
                preferences["notify_product"],
                user["id"],
            ),
        )
        conn.commit()

    flash("Notification preferences saved.")
    return redirect(url_for("settings", section="notifications"))


@app.post("/settings/appearance")
def update_appearance():
    user = current_user()
    if user is None:
        return redirect(url_for("index"))

    theme = request.form.get("theme", "light")
    density = request.form.get("density", "comfortable")
    timezone_name = request.form.get("timezone", "Asia/Kolkata")
    date_format = request.form.get("date_format", "DD MMM YYYY")

    if theme not in THEMES:
        theme = "light"
    if density not in DENSITIES:
        density = "comfortable"
    if timezone_name not in TIMEZONES:
        timezone_name = "Asia/Kolkata"
    if date_format not in DATE_FORMATS:
        date_format = "DD MMM YYYY"

    with connect_db() as conn:
        conn.execute(
            """
            UPDATE users
            SET theme = ?, density = ?, timezone = ?, date_format = ?
            WHERE id = ?
            """,
            (theme, density, timezone_name, date_format, user["id"]),
        )
        conn.commit()

    flash("Appearance preferences saved.")
    return redirect(url_for("settings", section="appearance"))


@app.get("/logout")
def logout():
    # Keep the lab ID so the player returns to the same isolated database.
    session.pop("user_id", None)
    return redirect(url_for("index"))


@app.get("/dashboard")
def dashboard():
    user = current_user()
    if user is None:
        return redirect(url_for("index"))

    query = request.args.get("q", "").strip()
    department = request.args.get("department", "").strip()
    users, departments = search_directory(query, department)

    flag = load_flag() if user["role"] == "admin" else None
    return render_template(
        "index.html",
        page="dashboard",
        user=user,
        users=users,
        departments=departments,
        query=query,
        selected_department=department,
        flag=flag,
        avatar=initials(user["display_name"] or user["username"]),
    )


@app.get("/settings")
def settings():
    user = current_user()
    if user is None:
        return redirect(url_for("index"))

    section = request.args.get("section", "profile")
    if section not in SETTINGS_SECTIONS:
        section = "profile"

    return render_template(
        "index.html",
        page="settings",
        user=user,
        section=section,
        timezones=TIMEZONES,
        date_formats=DATE_FORMATS,
        avatar=initials(user["display_name"] or user["username"]),
    )


@app.get("/healthz")
def healthz():
    return "ok", 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

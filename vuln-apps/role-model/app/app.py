import base64
import os

from flask import Flask, make_response, redirect, render_template, request, url_for

app = Flask(__name__)

USERS = {
    "alice": {"password": "alice"},
    "bob": {"password": "bob"},
}

STATS = {
    "traffic": {
        "title": "Traffic",
        "description": "Requests handled by the console in the last 24 hours.",
        "rows": [
            ("Requests today", "14,204"),
            ("Peak hour", "09:00 - 10:00"),
            ("Average response", "118 ms"),
            ("Error rate", "0.4%"),
        ],
    },
    "accounts": {
        "title": "Accounts",
        "description": "Staff account activity for the current week.",
        "rows": [
            ("Active staff", "86"),
            ("New this week", "3"),
            ("Locked accounts", "1"),
            ("Last sign-in", "Today, 08:41"),
        ],
    },
    "cases": {
        "title": "Cases",
        "description": "Support caseload snapshot.",
        "rows": [
            ("Open cases", "27"),
            ("Closed today", "12"),
            ("Average age", "3.2 days"),
            ("Escalated", "2"),
        ],
    },
}


def load_flag():
    try:
        with open("/flag.txt", "r", encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return "FLAG_NOT_AVAILABLE"


def make_cookie(username, role):
    raw = f"{username}|{role}".encode()
    return base64.b64encode(raw).decode()


def read_cookie():
    raw = request.cookies.get("session", "")
    try:
        decoded = base64.b64decode(raw, validate=True).decode()
    except Exception:
        return "", ""
    username, _, role = decoded.partition("|")
    return username, role


@app.get("/")
def index():
    username, _ = read_cookie()
    if username:
        return redirect(url_for("console"))
    return render_template("index.html", page="login", error=None)


@app.post("/login")
def login():
    username = request.form.get("username", "")
    password = request.form.get("password", "")
    info = USERS.get(username)

    if info is None or info["password"] != password:
        return render_template(
            "index.html",
            page="login",
            error="Invalid username or password.",
        )

    response = make_response(redirect(url_for("console")))
    response.set_cookie("session", make_cookie(username, "user"))
    return response


@app.get("/logout")
def logout():
    response = make_response(redirect(url_for("index")))
    response.delete_cookie("session")
    return response


@app.get("/console")
def console():
    username, role = read_cookie()
    if not username:
        return redirect(url_for("index"))

    return render_template(
        "index.html",
        page="console",
        username=username,
        role=role,
        stats=STATS,
    )


@app.get("/admin")
def admin():
    username, role = read_cookie()
    if not username:
        return redirect(url_for("index"))

    if role != "admin":
        return render_template(
            "index.html",
            page="denied",
            username=username,
            role=role,
            stats=STATS,
        )

    return render_template(
        "index.html",
        page="admin",
        username=username,
        role=role,
        stats=STATS,
        flag=load_flag(),
    )


@app.get("/stats")
def stats_index():
    username, role = read_cookie()
    if not username:
        return redirect(url_for("index"))

    return render_template(
        "index.html",
        page="stats",
        username=username,
        role=role,
        stats=STATS,
    )


@app.get("/stats/<name>")
def stats_detail(name):
    username, role = read_cookie()
    if not username:
        return redirect(url_for("index"))

    return render_template(
        "index.html",
        page="stats_detail",
        username=username,
        role=role,
        stats=STATS,
        stat_name=name,
        stat=STATS.get(name),
    )


@app.get("/healthz")
def healthz():
    return "ok", 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

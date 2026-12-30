import os

from flask import Flask, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "development-only-secret")

PUBLIC_DIR = "/app/public"

USERS = {
    "alice": {"id": 2, "password": "alice"},
}


def load_flag():
    try:
        with open("/flag.txt", "r", encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return "FLAG_NOT_AVAILABLE"


TICKETS = {
    1: {
        "id": 1,
        "owner": 1,
        "owner_name": "admin",
        "title": "Admin handoff",
        "body": f"Admin handoff note\n\nFlag: {load_flag()}\n",
    },
    2: {
        "id": 2,
        "owner": 2,
        "owner_name": "alice",
        "title": "Printer on 3rd floor",
        "body": "The printer on the third floor is jammed again.\nFacilities says the legacy portal is not to blame.\n",
    },
    3: {
        "id": 3,
        "owner": 2,
        "owner_name": "alice",
        "title": "VPN access",
        "body": "My VPN token stopped working after the last reset.\nPlease reissue when you have a moment.\n",
    },
    4: {
        "id": 4,
        "owner": 3,
        "owner_name": "bob",
        "title": "Badge replacement",
        "body": "Lost my badge. Need a replacement for the basement door.\n",
    },
}


def current_user():
    user_id = session.get("user_id")
    for username, info in USERS.items():
        if info["id"] == user_id:
            return username, info
    return None, None


def kb_files():
    try:
        return sorted(
            name
            for name in os.listdir(PUBLIC_DIR)
            if os.path.isfile(os.path.join(PUBLIC_DIR, name))
        )
    except OSError:
        return []


@app.get("/")
def index():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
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

    session["user_id"] = info["id"]
    return redirect(url_for("dashboard"))


@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.get("/dashboard")
def dashboard():
    username, info = current_user()
    if info is None:
        return redirect(url_for("index"))

    tickets = [ticket for ticket in TICKETS.values() if ticket["owner"] == info["id"]]
    return render_template(
        "index.html",
        page="dashboard",
        username=username,
        tickets=tickets,
        docs=kb_files(),
    )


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


@app.get("/doc")
def doc():
    username, _ = current_user()
    if username is None:
        return redirect(url_for("index"))

    name = request.args.get("name", "")
    if name not in kb_files():
        content = "Document not found."
    else:
        with open(
            os.path.join(PUBLIC_DIR, name), "r", encoding="utf-8", errors="replace"
        ) as handle:
            content = handle.read()

    return render_template(
        "index.html",
        page="doc",
        username=username,
        doc_name=name,
        content=content,
    )


@app.get("/healthz")
def healthz():
    return "ok", 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

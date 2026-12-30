import os
import time

import jwt
from flask import Flask, make_response, redirect, render_template, request, url_for

app = Flask(__name__)

JWT_SECRET = "letmein"

USERS = {
    "alice": {"password": "alice"},
    "bob": {"password": "bob"},
}


def load_flag():
    try:
        with open("/flag.txt", "r", encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return "FLAG_NOT_AVAILABLE"


def make_token(username, role):
    payload = {
        "user": username,
        "role": role,
        "iat": int(time.time()),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def read_token():
    token = request.cookies.get("token", "")
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


@app.get("/")
def index():
    if read_token():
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

    response = make_response(redirect(url_for("dashboard")))
    response.set_cookie("token", make_token(username, "user"))
    return response


@app.get("/logout")
def logout():
    response = make_response(redirect(url_for("index")))
    response.delete_cookie("token")
    return response


@app.get("/dashboard")
def dashboard():
    claims = read_token()
    if claims is None:
        return redirect(url_for("index"))

    return render_template(
        "index.html",
        page="dashboard",
        username=claims.get("user", "unknown"),
        role=claims.get("role", "unknown"),
    )


@app.get("/admin")
def admin():
    claims = read_token()
    if claims is None:
        return redirect(url_for("index"))

    if claims.get("role") != "admin":
        return render_template(
            "index.html",
            page="denied",
            username=claims.get("user", "unknown"),
            role=claims.get("role", "unknown"),
        )

    return render_template(
        "index.html",
        page="admin",
        username=claims.get("user", "unknown"),
        role=claims.get("role", "unknown"),
        flag=load_flag(),
    )


@app.get("/healthz")
def healthz():
    return "ok", 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

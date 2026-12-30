import os
import re
from datetime import date

from flask import Flask, render_template, render_template_string, request

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "development-only-secret")

BLOCKED_TERM = re.compile(r"flag", re.IGNORECASE)

DEFAULT_MEMO = {
    "title": "Office update",
    "recipient": "All staff",
    "department": "Operations",
    "body": (
        "Please note the following update from the Acme operations team.\n\n"
        "Replace this text with your announcement."
    ),
}

MEMO_PRESETS = {
    "announcement": {
        "title": "Third floor printer maintenance",
        "recipient": "All staff",
        "department": "Facilities",
        "body": (
            "The printer on the third floor will be offline on Friday between "
            "10:00 and 12:00 for scheduled maintenance.\n\n"
            "Please use the second floor printer during this window."
        ),
    },
    "policy": {
        "title": "Updated travel policy",
        "recipient": "Department leads",
        "department": "People",
        "body": (
            "The travel policy has been updated for the new quarter. Please "
            "review the changes before booking any travel.\n\n"
            "Contact People Operations with any questions."
        ),
    },
    "welcome": {
        "title": "Welcome to Acme",
        "recipient": "New starters",
        "department": "People",
        "body": (
            "Welcome to Acme. Your first week schedule and building access "
            "details are included in the onboarding pack.\n\n"
            "We are glad to have you with us."
        ),
    },
}


def contains_blocked_term(*values):
    return any(BLOCKED_TERM.search(value or "") for value in values)


@app.get("/")
def index():
    preset_key = request.args.get("preset", "")
    preset = MEMO_PRESETS.get(preset_key, DEFAULT_MEMO)

    return render_template(
        "index.html",
        title=preset["title"],
        recipient=preset["recipient"],
        department=preset["department"],
        body=preset["body"],
        today=date.today().strftime("%d %B %Y"),
        rendered=None,
        error=None,
    )


@app.post("/preview")
def preview():
    title = request.form.get("title", "")
    recipient = request.form.get("recipient", "")
    department = request.form.get("department", "")
    body = request.form.get("body", "")
    rendered = None
    error = None
    today = date.today().strftime("%d %B %Y")

    if contains_blocked_term(title, recipient, department, body):
        error = "The memo contains a restricted term and cannot be previewed."
    else:
        try:
            rendered = render_template_string(
                title,
                recipient=recipient,
                department=department,
                today=today,
            )
        except Exception:
            error = "The preview could not be rendered. Check your template syntax."

    return render_template(
        "index.html",
        title=title,
        recipient=recipient,
        department=department,
        body=body,
        today=today,
        rendered=rendered,
        error=error,
    )


@app.get("/healthz")
def healthz():
    return "ok", 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

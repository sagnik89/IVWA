import os

from flask import Flask, render_template, request

app = Flask(__name__)
BASE_DIR = "/app/public"


def list_files():
    files = []
    for root, dirs, names in os.walk(BASE_DIR):
        dirs.sort()
        for name in sorted(names):
            full_path = os.path.join(root, name)
            files.append(os.path.relpath(full_path, BASE_DIR))
    return files


@app.get("/")
def index():
    return render_template(
        "index.html",
        content=None,
        files=list_files(),
    )


@app.get("/view")
def view():
    requested = request.args.get("file", "welcome.txt")

    if requested.startswith("/"):
        content = "Absolute paths are not available in this viewer."
    else:
        # Legacy behaviour: strip traversal sequences exactly once.
        safe = requested.replace("../", "")
        path = os.path.join(BASE_DIR, safe)

        if not os.path.isfile(path):
            content = f"No document found for: {requested}"
        else:
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as handle:
                    content = handle.read()
            except OSError:
                content = "That document could not be opened."

    return render_template(
        "index.html",
        content=content,
        files=list_files(),
    )


@app.get("/healthz")
def healthz():
    return "ok", 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

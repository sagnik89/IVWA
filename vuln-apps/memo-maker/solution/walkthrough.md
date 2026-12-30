# Memo Maker — Walkthrough

| | |
|---|---|
| **Vulnerability** | Server-side template injection (SSTI) with a filter bypass |
| **App** | [`vuln-apps/memo-maker/app/`](../app/) |
| **Stack** | Python, Flask, Jinja2, Gunicorn, Docker |

## Running locally

```bash
cd vuln-apps/memo-maker/app
docker build -t ivwa-memo-maker .
docker run --rm -p 127.0.0.1:10005:10000 -e FLAG='IVWA{demo}' ivwa-memo-maker
```

Open <http://localhost:10005>.

## The vulnerability

The memo title is passed directly to Flask's `render_template_string`:

```python
rendered = render_template_string(
    title,
    recipient=recipient,
    department=department,
    today=today,
)
```

`render_template_string` treats its first argument as a template, not as data. Any Jinja expression in the title is therefore evaluated on the server before the preview is shown.

The app blocks the word `flag` with a regular expression, but that only filters the submitted text. It does not stop the template engine or the shell from resolving the same target another way.

## Exploit steps

### 1. Confirm template evaluation

Enter the following in the **Memo title** field and preview the memo:

```jinja
{{ 7*7 }}
```

The preview renders `49`, confirming that the title is evaluated as a template.

### 2. Try the obvious file read

The flag is stored at `/flag.txt`. The direct payload is:

```jinja
{{ cycler.__init__.__globals__.os.popen('cat /flag.txt').read() }}
```

The app rejects it because the input contains the blocked word `flag`.

### 3. Bypass the filter with a shell wildcard

The filter checks for the literal sequence `flag`, but the shell expands wildcard characters when the command runs. Use `?` to match the `g` without writing it:

```jinja
{{ cycler.__init__.__globals__.os.popen('cat /fla?.txt').read() }}
```

The shell resolves `/fla?.txt` to `/flag.txt`, the command's output is returned by `popen(...).read()`, and the flag appears in the preview.

## Root cause

User-controlled input crosses a trust boundary into a code/template interpreter. A denylist on one keyword cannot make template evaluation safe: Jinja offers many ways to reach Python internals, and the shell accepts globbing, quoting, and indirection that produce the same filename without the blocked characters.

Filtering the exploit's spelling is not the same as removing the injection point.

## How to fix it

Never pass user input as the template source. Use a fixed template and pass the memo fields as data so Jinja treats them as text:

```python
# templates/memo_preview.html
# <h1>{{ title }}</h1>
# <p>To: {{ recipient }} — {{ department }}</p>

return render_template(
    "memo_preview.html",
    title=title,
    recipient=recipient,
    department=department,
    today=today,
)
```

If the feature genuinely needs user-authored formatting, do not expose Jinja to end users. Use a deliberately small, non-executable format (for example, `{{recipient}}` placeholders replaced with plain string substitution) and render the result in an autoescaped template.

Additional hardening:

- Treat blacklist filters as UX hints at most; never as a security boundary.
- Keep templates in version control and out of writable/uploadable paths.
- If a template sandbox is unavoidable, use a maintained sandbox such as Jinja's `SandboxedEnvironment`, restrict available globals and filters, and test escape paths. Sandboxing is a mitigation, not a substitute for removing the injection.
- Run the app as an unprivileged user and keep secrets readable only by the process that truly needs them. Here the app has to read the flag, so SSTI is equivalent to full secret disclosure.

## Design notes

- The memo body is displayed as plain text and is not evaluated as a template. The injection point is the title.
- The flag is stored outside the app directory and is not exposed as a template variable.
- The app stores no memo data, so previews are not shared between visitors.
- The flag is written to `/flag.txt` from the `FLAG` environment variable at container start and is not part of the image or this repository.
- Documentation sits outside `app/`, so the Docker build context does not include this walkthrough.

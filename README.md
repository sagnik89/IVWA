# IVWA — Independent Vulnerable Web Apps

IVWA (Independent Vulnerable Web Apps) is a collection of deliberately vulnerable web applications for learning web security by doing. Each lab is self-contained: the runnable application lives in `app/`, the challenge brief and hints live in `docs/`, and the complete walkthrough is kept separately in `solution/` so it is not opened by accident.

Run a lab locally, find the flaw, capture the flag, then read the walkthrough to understand the vulnerability, how it is exploited, why it exists, and how to fix it.

If you learn a new web security concept from these labs, **give the repository a star ⭐** — it helps more people find them.

## What you can learn

- Authentication and session flaws: unsigned cookies, weak JWT secrets, and token forgery
- Access control bugs: IDOR and missing object-level authorization
- Injection: server-side template injection and second-order SQL injection
- Logic and concurrency bugs: race conditions in redemption flows
- Information exposure: path traversal, secret leakage in HTTP headers, and client-side recon

More labs are on the way — stay tuned!

## Apps

| App | Focus | Stack | App | Brief / Solution |
|---|---|---|---|---|
| **Role Model** | Unsigned client-side session cookie / role tampering | Python, Flask, Gunicorn, Docker | [app](vuln-apps/role-model/app/) | [brief](vuln-apps/role-model/docs/description.yaml) · [solution](vuln-apps/role-model/solution/walkthrough.md) |
| **Coupon Rush** | Race condition (TOCTOU) in coupon redemption | Python, Flask, SQLite, Docker | [app](vuln-apps/coupon-rush/app/) | [brief](vuln-apps/coupon-rush/docs/description.yaml) · [solution](vuln-apps/coupon-rush/solution/walkthrough.md) |
| **Escape the Intranet** | Path traversal with a single-pass filter bypass | Python, Flask, Gunicorn, Docker | [app](vuln-apps/escape-the-intranet/app/) | [brief](vuln-apps/escape-the-intranet/docs/description.yaml) · [solution](vuln-apps/escape-the-intranet/solution/walkthrough.md) |
| **Case Closed** | IDOR / missing object-level authorization | Python, Flask, Gunicorn, Docker | [app](vuln-apps/case-closed/app/) | [brief](vuln-apps/case-closed/docs/description.yaml) · [solution](vuln-apps/case-closed/solution/walkthrough.md) |
| **Memo Maker** | Server-side template injection with a filter bypass | Python, Flask, Jinja2, Docker | [app](vuln-apps/memo-maker/app/) | [brief](vuln-apps/memo-maker/docs/description.yaml) · [solution](vuln-apps/memo-maker/solution/walkthrough.md) |
| **Second Thoughts** | Second-order SQL injection | Python, Flask, SQLite, Docker | [app](vuln-apps/second-thoughts/app/) | [brief](vuln-apps/second-thoughts/docs/description.yaml) · [solution](vuln-apps/second-thoughts/solution/walkthrough.md) |
| **Trust Me Pls** | Weak JWT signing secret / token forgery | Python, Flask, PyJWT, Docker | [app](vuln-apps/trust-me-pls/app/) | [brief](vuln-apps/trust-me-pls/docs/description.yaml) · [solution](vuln-apps/trust-me-pls/solution/walkthrough.md) |
| **The Invitation** | Client-side recon and information exposure | HTML, CSS, JavaScript | [app](vuln-apps/the-invitation/app/) | [brief](vuln-apps/the-invitation/docs/description.yaml) · [solution](vuln-apps/the-invitation/solution/walkthrough.md) |
| **Cookie Tampering** | Unsigned authorization cookie | Node.js, Express, EJS, Docker | [app](vuln-apps/cookie-tampering/app/) | [brief](vuln-apps/cookie-tampering/docs/description.yaml) · [solution](vuln-apps/cookie-tampering/solution/walkthrough.md) |
| **HTTP Headers** | Secret leakage in response headers / debug methods | Node.js, Express, EJS, Docker | [app](vuln-apps/http-headers/app/) | [brief](vuln-apps/http-headers/docs/description.yaml) · [solution](vuln-apps/http-headers/solution/walkthrough.md) |
| **JWT IDOR** | Guessable JWT secret leading to cross-account IDOR | Node.js, Express, SQLite, Docker | [app](vuln-apps/jwt-idor/app/) | [brief](vuln-apps/jwt-idor/docs/description.yaml) · [solution](vuln-apps/jwt-idor/solution/walkthrough.md) |

## Repository layout

```text
IVWA/
├── vuln-apps/
│   └── <app-name>/
│       ├── app/                  # complete, self-contained application
│       ├── docs/
│       │   └── description.yaml  # name, description, hints
│       └── solution/
│           └── walkthrough.md    # exploit, root cause, and fix
├── assets/                       # visual assets used by this README
├── launch.py                     # interactive launcher for all labs
├── README.md
├── LICENSE
└── SECURITY.md
```

- **`app/`** holds everything needed to run that piece independently: source, templates, dependencies, environment examples, and local Docker files where the app uses them. Nothing is shared between apps.
- **`docs/description.yaml`** is the short brief: `name`, `description`, and `hints`.
- **`solution/walkthrough.md`** is the full technical write-up, written for reviewers as well as players. It lives in `solution/` rather than `docs/` so players reading the brief do not stumble into spoilers.

## Launch the labs

Run the interactive launcher from the repository root:

```bash
python3 launch.py
```

It lets you start every lab at once or pick a single one. The launcher starts each lab, supplies runtime demo flags where needed, waits for services to come up, prints every URL, and stops everything it started when you press `Ctrl+C`. Every lab gets its own localhost port so they can all run together:

| Lab | URL |
|---|---|
| Role Model | `http://localhost:10001` |
| Coupon Rush | `http://localhost:10002` |
| Escape the Intranet | `http://localhost:10003` |
| Case Closed | `http://localhost:10004` |
| Memo Maker | `http://localhost:10005` |
| Second Thoughts | `http://localhost:10006` |
| Trust Me Pls | `http://localhost:10007` |
| The Invitation | `http://localhost:8000` |
| Cookie Tampering | `http://localhost:3001` |
| HTTP Headers | `http://localhost:3002` |
| JWT IDOR | `http://localhost:3003` |

Requirements: Python 3. Labs packaged with Docker need Docker installed. `python3 launch.py --list` shows the lab slugs and ports; `python3 launch.py --all` starts everything without the menu, and `python3 launch.py --lab jwt-idor` launches a single lab.

Each walkthrough also includes manual build and run commands if you prefer to start an app yourself.

This repository focuses on application source and documentation. No hosted deployment configuration is included.

## Security and responsible use

All applications here are **intentionally vulnerable**. They exist to demonstrate how web flaws work and how to remediate them.

- Run them locally on an isolated network. Do not expose them to the public internet or use them with real credentials or personal data.
- Use synthetic flag values; no real secrets belong in this repository.
- Do not treat any code here as production-ready. The walkthroughs describe the fixes for each flaw.

See [SECURITY.md](SECURITY.md) for the full notice.

## Found this useful?

If IVWA helped you understand a new web security concept, consider giving the repository a star ⭐ so you don't miss the new labs. If you run into a problem with the launcher or documentation, open an issue.

## License

Released under the [MIT License](LICENSE).

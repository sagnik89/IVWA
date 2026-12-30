# Security Policy

## Intentionally vulnerable software

IVWA (Independent Vulnerable Web Apps) is an educational security portfolio. Every application in this repository is **deliberately vulnerable by design**. The vulnerabilities are documented in each app's `solution/walkthrough.md` and are not defects to be reported.

Do not deploy these applications to the public internet, expose them to untrusted networks, or use them with real credentials, personal data, or production systems. They are intended to be run locally on an isolated machine with synthetic flag values.

## Reporting an unintended issue

If you find a problem that is **not** one of the documented, intentional vulnerabilities — for example, a packaging bug, an accidentally committed secret, or a flaw in the local isolation of an app — please report it privately to the repository owner through GitHub's private vulnerability reporting feature. Include the app name, reproduction steps, and the impact you observed.

Please do not open a public issue for something that could affect other people running the apps. Intended challenge solutions (the vulnerabilities described in the walkthroughs) do not need to be reported.

## Running safely

- Supply placeholder flags at runtime. Never commit real flags, API keys, or `.env` files.
- Run containerized apps locally and remove the containers when finished.
- Treat every file under `app/` as untrusted code authored for demonstration purposes.
- If an app includes hard-coded demo credentials, they are there to make the exercise reproducible — not as a template for real authentication.

# Cookie Tampering — Walkthrough

| | |
|---|---|
| **Vulnerability** | Unsigned client-side authorization cookie |
| **App** | [`vuln-apps/cookie-tampering/app/`](../app/) |
| **Stack** | Node.js, Express, EJS, Docker |

## Running locally

```bash
cd vuln-apps/cookie-tampering/app
docker build -t ivwa-cookie-tampering .
docker run --rm -p 127.0.0.1:3001:3000 -e FLAG='IVWA{demo}' ivwa-cookie-tampering
```

Open <http://localhost:3001>. The app falls back to `test{flag}` if `FLAG` is not supplied; always pass a runtime value.

## The vulnerability

After a successful login, the app issues an unsigned cookie called `auth-token`:

```js
res.cookie("auth-token", "NjcgNzUgNjUgNzMgNzQ");
```

The `/dashboard` route makes its authorization decision by comparing that cookie against two hard-coded values:

```js
const token = req.cookies["auth-token"];

const validToken = req.cookies["auth-token"] === "NjEgNjQgNmQgNjkgNmU";

if (validToken) {
  return res.render("flag", { flag: FLAG });
} else if (token === "NjcgNzUgNjUgNzMgNzQ") {
  return res.render("dashboard", { user: "guest" });
}
```

`cookieParser()` is used without a secret, so the cookie is not signed. The token is not tied to a server-side session and is not an opaque random identifier; it is a static value that directly decides whether the visitor is an admin.

## Exploit steps

1. Open <http://localhost:3001>. You are redirected to `/login`.
2. Log in with the demo account `guest` / `guest` (also hinted in the login page source).
3. Inspect cookies in the browser developer tools. The server has set:

   ```text
   auth-token=NjcgNzUgNjUgNzMgNzQ
   ```

4. Base64-decode the value:

   ```text
   NjcgNzUgNjUgNzMgNzQ=  ->  67 75 65 73 74
   ```

   Each pair is a hexadecimal ASCII code: `67` = `g`, `75` = `u`, `65` = `e`, `73` = `s`, `74` = `t`. The decoded word is `guest`.

5. The admin branch compares the cookie with `NjEgNjQgNmQgNjkgNmU`. Decoding it the same way gives `61 64 6d 69 6e`, which is the hex encoding of `admin`.

6. Replace the `auth-token` cookie with the admin value and reload `/dashboard`:

   ```bash
   curl -b 'auth-token=NjEgNjQgNmQgNjkgNmU' http://localhost:3001/dashboard
   ```

   In a browser, edit the cookie value in the developer tools (or run `document.cookie = "auth-token=NjEgNjQgNmQgNjkgNmU"` in the console) and refresh.

The **Admin Access Granted** view now renders the flag.

## Root cause

The app treats a client-controlled cookie as an authorization decision. There is no signature or MAC, no server-side session, and no user record lookup. The two encoded strings are effectively public constants in the source code: one unlocks the guest view and the other unlocks the admin view.

Encoding is not security. Base64 is reversible by anyone and provides no integrity check.

## How to fix it

Replace the static cookie with a server-side session. Store only an opaque session identifier in the cookie and keep the user's identity and role on the server:

```js
import session from "express-session";

app.use(
  session({
    name: "sid",
    secret: process.env.SESSION_SECRET,
    resave: false,
    saveUninitialized: false,
    cookie: {
      httpOnly: true,
      sameSite: "lax",
      secure: process.env.NODE_ENV === "production",
    },
  }),
);

app.post("/login", async (req, res) => {
  // Verify credentials against a real user store with hashed passwords.
  req.session.user = { username: "guest", role: "user" };
  req.session.regenerate((err) => {
    if (err) return res.status(500).end();
    req.session.user = { username: "guest", role: "user" };
    res.redirect("/dashboard");
  });
});

app.get("/dashboard", (req, res) => {
  if (!req.session.user) return res.redirect("/login");

  if (req.session.user.role === "admin") {
    return res.render("flag", { flag: FLAG });
  }
  return res.render("dashboard", { user: req.session.user.username });
});
```

Additional hardening:

- Remove hard-coded credentials and admin tokens from source; seed users with hashed passwords and assign roles on the server.
- Set `HttpOnly`, `Secure` (behind HTTPS), and `SameSite` on session cookies, and rotate the session after login.
- Use a high-entropy `SESSION_SECRET` from the environment and rotate it if leaked.
- Do not use unsigned cookies for anything security-relevant.

## Design notes

- The login page source contains a commented hint for the demo account.
- The admin check is a literal cookie comparison; editing the payload step by step is intended to show that Base64 is not encryption or signing.
- The flag is supplied through the `FLAG` environment variable at container start and is not committed to the repository.
- Documentation sits outside `app/`, so the Docker build context does not include this walkthrough.

# The Invitation — Walkthrough

| | |
|---|---|
| **Vulnerability** | Client-side information exposure / secrets hidden through obscurity |
| **App** | [`vuln-apps/the-invitation/app/`](../app/) |
| **Stack** | Static HTML, CSS, JavaScript |

## Running locally

```bash
cd vuln-apps/the-invitation/app
python3 -m http.server 8000 --bind 127.0.0.1
```

Open <http://localhost:8000>. No build step or backend is required. A local web server is recommended over opening `index.html` directly so that absolute paths such as `/robots.txt` and `/invitation/` resolve correctly.

## The vulnerability

The site is a Squid Game-themed recruitment microsite. Six fragments of a flag are hidden across files that are delivered to every browser:

- HTML comments
- CSS custom properties and legacy rules
- JavaScript constants and helper functions
- a `data-*` attribute on a hidden page
- a fragment revealed only when the URL contains `#456`

None of this is protected by authentication. `robots.txt` asks crawlers to avoid `/invitation/`, and the page uses `noindex`, but the path and its contents are still public. The challenge is about recognizing how much information a static site leaks through source files, comments, dead code, and client-side gating.

## Walkthrough

### Step 1 — Read the crawler rules

Inspect <http://localhost:8000/robots.txt>:

```text
User-agent: *
Disallow: /invitation/
Disallow: /admin/
Disallow: /backup/
Allow: /

Sitemap: https://theinvitation.example/sitemap.xml
```

`robots.txt` is not an access-control mechanism. It points to an unlinked `/invitation/` route. (`/admin/` and `/backup/` are decoys and do not exist.) The sitemap lists the public pages: home, games, players, and apply.

### Step 2 — SG1: HTML comment in the homepage

View the source of <http://localhost:8000/index.html> and look near the footer. A deployment-notes comment contains:

```text
asset-id: SG1{th1s_w4s_}
```

### Step 3 — SG2: hidden Base64 value in the stylesheet

Open <http://localhost:8000/assets/css/style.css>. Near the top, the `:root` block defines:

```css
--seal: "U0cyezRfbDF0dGwzX30=";
```

Base64-decoding `U0cyezRfbDF0dGwzX30=` gives:

```text
SG2{4_l1ttl3_}
```

The value is referenced later by `.invitation-seal::after`, but it never needs to be rendered visibly.

### Step 4 — SG3: URL fragment gate

Open <http://localhost:8000/assets/js/main.js> and inspect the player-access block:

```js
var PASS = "U0cze2gzNHZ5X30=";

if (location.hash === "#456") {
  // reveals atob(PASS) in #pass-slot
}
```

`U0cze2gzNHZ5X30=` decodes to `SG3{h34vy_}`. You can see it two ways:

- Visit <http://localhost:8000/#456>. The hidden `#pass-slot` paragraph becomes visible and displays `SG3{h34vy_}`.
- Or decode the constant yourself. The console also prints `ACCESS GRANTED — player 456`.

Any other hash prints an access-denied message. This gating is entirely client-side; the value is already in the downloaded script.

### Step 5 — SG4: the private invitation page

Visit <http://localhost:8000/invitation/> (the route disclosed by `robots.txt`). Inspect the `<body>` element:

```html
<body data-invite="SG4{0n_th3_}">
```

The page also includes `noindex, nofollow` and HTML comments about the delivery batch, none of which hide the content from a visitor who has the URL.

### Step 6 — SG5: legacy CSS rule

Back in `assets/css/style.css`, look for the legacy honeycomb/dalgona styles:

```css
.dalgona-legacy {
  --stamp: "SG5{rec0n_}";
  --shape: circle;
  --cook: golden;
}

.dalgona-old {
  --stamp: "burnt";
  --shape: triangle;
  --cook: burnt;
}
```

`.dalgona-legacy` holds `SG5{rec0n_}`. The nearby `burnt` values are decoys.

### Step 7 — SG6: legacy player registry

Open <http://localhost:8000/assets/js/player.js>:

```js
function _verifyPlayer(number) {
  if (number === 456) {
    return "SG6{p4rt}";
  }
  if (number === 218) {
    return "record sealed";
  }
  return null;
}
```

The players page calls `PlayerRegistry.lookup(218)` and logs `record sealed`, which is a decoy. Ask the registry about player 456 instead, from the browser console on <http://localhost:8000/players.html>:

```js
PlayerRegistry.lookup(456)
// "SG6{p4rt}"
```

Or simply read the constant from the script. Player 456 is the winner referenced throughout the site.

### Step 8 — Assemble the flag

The fragments are numbered in order:

```text
SG1{th1s_w4s_}
SG2{4_l1ttl3_}
SG3{h34vy_}
SG4{0n_th3_}
SG5{rec0n_}
SG6{p4rt}
```

Join the contents of the six braces in numeric order:

```text
th1s_w4s_ + 4_l1ttl3_ + h34vy_ + 0n_th3_ + rec0n_ + p4rt
```

Final flag:

```text
SG{th1s_w4s_4_l1ttl3_h34vy_0n_th3_rec0n_p4rt}
```

## Root cause

This is an information-disclosure exercise rather than a server compromise. In a real application, the same patterns cause leaks:

- Secrets and internal identifiers are placed in HTML comments, CSS variables, inline data attributes, or JavaScript constants.
- Legacy and dead code is shipped because removing it is considered cleanup rather than security.
- Client-side checks (`#456`, hidden elements, `noindex`, `robots.txt`) are mistaken for access control.
- The site assumes that "not linked" or "invisible in the UI" means "not accessible."

Everything sent to the browser is attacker-readable, regardless of whether it is displayed.

## How to fix it

For a real application, never put secrets in client-delivered assets, and do not use obscurity as an authorization layer:

- Remove flags, tokens, and sensitive identifiers from HTML comments, CSS custom properties, JavaScript constants, and `data-*` attributes. Assume every byte of HTML, CSS, and JS is public.
- Protect private invitation or member pages with server-side authentication and authorization. `robots.txt`, `noindex`, unlinked URLs, and URL fragments are not access controls.
- Remove legacy/dead CSS and JavaScript from production builds; strip development comments and deployment metadata during the build step.
- Keep the client-side UI free of decision-making secrets. Client code can request data only after the server has authorized the request.
- If a value was ever shipped to the browser, treat it as compromised and rotate it. Obfuscation or minification raises the effort slightly but does not make a secret safe.
- Use a Content Security Policy as defense in depth, but do not confuse it with confidentiality.

## Design notes

- This piece is intentionally front-end only. The application form validates locally and sends nothing anywhere.
- Decommissioned paths listed in `robots.txt` (`/admin/`, `/backup/`) and the player 218 registry entry are decoys.
- The final flag is assembled from the six source fragments; there is no flag file or environment variable in this app.
- Documentation sits outside `app/` and is not part of the deployed static site.

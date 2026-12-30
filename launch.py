#!/usr/bin/env python3
"""IVWA local lab launcher.

This script starts one or all of the intentionally vulnerable labs and injects
the demo flags at runtime. Every lab uses exactly one of two launch types:

  1. static  - served directly with Python's built-in HTTP server (no Docker).

  2. docker  - built and run as a single Docker container. All other labs use
               this type.

The script also:
  * checks that Docker and the required ports are available,
  * waits until each lab is responding before printing its URL,
  * stops everything it started when you press Ctrl+C.

Usage:
    python3 launch.py                 # interactive menu
    python3 launch.py --all           # start every lab
    python3 launch.py --lab jwt-idor  # start one lab by slug
    python3 launch.py --list          # list labs, slugs, and ports

Requirements:
    * Python 3.8+
    * Docker (only when starting at least one Docker lab)
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import http.client
import shutil
import signal
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence

# Absolute path of the repository root (the folder containing this script).
# Using an absolute path means the launcher works even if it is called from a
# different working directory.
ROOT = Path(__file__).resolve().parent


# ---------------------------------------------------------------------------
# Lab catalogue
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Lab:
    """Everything the launcher needs to know about one lab.

    Attributes:
        slug: Folder name under vuln-apps/ and the name shown by --lab/--list.
        name: Human-readable name printed in the menu and summary.
        port: Port opened on the host. For static labs this is also the port
            Python's HTTP server listens on.
        kind: Either "static" or "docker" - the only two launch types.
        container_port: Port the app listens on *inside* its container. This
            is only used for Docker labs; static labs leave it as None.
    """

    slug: str
    name: str
    port: int
    kind: str  # "static" or "docker"
    container_port: Optional[int] = None


# Each lab is listed once here. The order controls the menu and summary.
# All Flask labs listen on port 10000 inside their containers, while all
# Node.js labs listen on port 3000 inside theirs.
LABS: List[Lab] = [
    Lab("role-model", "Role Model", 10001, "docker", 10000),
    Lab("coupon-rush", "Coupon Rush", 10002, "docker", 10000),
    Lab("escape-the-intranet", "Escape the Intranet", 10003, "docker", 10000),
    Lab("case-closed", "Case Closed", 10004, "docker", 10000),
    Lab("memo-maker", "Memo Maker", 10005, "docker", 10000),
    Lab("second-thoughts", "Second Thoughts", 10006, "docker", 10000),
    Lab("trust-me-pls", "Trust Me Pls", 10007, "docker", 10000),
    Lab("the-invitation", "The Invitation", 8000, "static"),
    Lab("cookie-tampering", "Cookie Tampering", 3001, "docker", 3000),
    Lab("http-headers", "HTTP Headers", 3002, "docker", 3000),
    Lab("jwt-idor", "JWT IDOR", 3003, "docker", 3000),
]

# Quick lookup for the --lab option.
LAB_BY_SLUG: Dict[str, Lab] = {lab.slug: lab for lab in LABS}


# ---------------------------------------------------------------------------
# Runtime demo flags
# ---------------------------------------------------------------------------
# The flags are stored below as encrypted blobs so they are not readable at a
# glance in this file. They are only obfuscated, not strongly protected: the
# decryption key lives in this script too, so anyone who reads the code can
# recover the demo flags. 
#
# Encoding format for each blob:
#   1. Pick a random 16-byte nonce.
#   2. Derive a keystream with HMAC-SHA256(key, nonce || counter).
#   3. XOR the flag bytes with that keystream (ciphertext).
#   4. Base64URL-encode nonce + ciphertext.
#
# The key is derived once from a fixed passphrase.
_FLAG_KEY = hashlib.sha256(
    b"ivwa::local-demo-launcher::v1::keeping-flags-out-of-plain-sight"
).digest()

# Runtime demo flags for the ten flag-based labs. The Invitation is different:
# its flag is built into the static site's own files, so it has no entry here
# and the launcher only has to serve the site.
_ENC_FLAGS: Dict[str, str] = {
    "role-model": "SqJW2LOJFHlzvS1E2GdE-WW2RfwHVnc0rQZuKNohh0lrVUgxHQ==",
    "coupon-rush": "wHJmPsGEJdLO03CvKOgBZ9AsL7n57T-JT2JVKYfIP4pU6Vk5rSBvZRk=",
    "escape-the-intranet": "3smjsJ3Q6KYts6YRYB65KgS3mSPX0UQz9rxHjFt3bCdi439oPVOWBo8=",
    "case-closed": "hmQZJoYwxDNSicA09Mzi4Z8Q7AJY56rcJNNu0CPm9qetu-l2",
    "memo-maker": "pIR68crvI0ZfN5Ej0k0x8v7nV-i2KIgkJxQTu4Jc0mQZUB6J4kcCAg==",
    "second-thoughts": "x6kUNcRv9KZn5ktIWNZYjKvgcDnzTQbzPEqv4496qYes-0xyadD4S5e1",
    "trust-me-pls": "mf1Jc9TfD-5bWI6l-IkdDtOadiOKqhWYUH5ZCQzeH4KBxAMBKCaIi5k0utke",
    "cookie-tampering": "mcxhfCI75AttFwjjKghdigT8z_qYtP6vlkoO4uBS2gp8PymJ",
    "http-headers": "x2BQSPR9Wm-cDNcCu5SQOa5R5XSl1w-vSLdPZ_mItxE2RIvMReppyRznCw==",
    "jwt-idor": "L9_mJJxTQ38UL7JqRQU5pk7IyPqJyiMaFMvKMJElEE08aGHjXg==",
}


def _keystream(nonce: bytes, length: int) -> bytes:
    """Generate `length` keystream bytes from a nonce using HMAC-SHA256.

    Each block is HMAC(key, nonce + 4-byte counter). The counter increments
    until enough bytes exist, then the result is truncated to `length`.
    """
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(
            _FLAG_KEY,
            nonce + counter.to_bytes(4, "big"),
            hashlib.sha256,
        ).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def _decrypt_flag(slug: str) -> str:
    """Decode and decrypt the stored blob for one lab slug."""
    raw = base64.urlsafe_b64decode(_ENC_FLAGS[slug].encode("ascii"))

    # The first 16 bytes are the nonce; the rest is the XOR ciphertext.
    nonce, ciphertext = raw[:16], raw[16:]
    stream = _keystream(nonce, len(ciphertext))
    plaintext = bytes(a ^ b for a, b in zip(ciphertext, stream))
    return plaintext.decode("utf-8")


def load_flags() -> Dict[str, str]:
    """Decrypt all runtime demo flags and return them keyed by lab slug."""
    return {slug: _decrypt_flag(slug) for slug in _ENC_FLAGS}


def _split_http_header_flag(flag: str) -> List[str]:
    """Split the HTTP Headers flag into the four FLAG_1..FLAG_4 parts.

    The app for that lab reads four environment variables instead of one
    FLAG. Splitting at the first three underscores keeps every character and
    means joining the parts in order reproduces the exact original flag.
    """
    parts: List[str] = []
    rest = flag

    for _ in range(3):
        head, separator, tail = rest.partition("_")
        if not separator:
            raise LaunchError("HTTP Headers flag does not contain enough parts")
        parts.append(head + separator)
        rest = tail

    parts.append(rest)
    return parts


# ---------------------------------------------------------------------------
# Errors and shared runtime state
# ---------------------------------------------------------------------------


class LaunchError(RuntimeError):
    """Raised when a lab cannot be started; printed cleanly to the user."""


@dataclass
class RunState:
    """Tracks the resources this script started so cleanup stops only those.

    Attributes:
        containers: Names of Docker containers started by the launcher.
        static_procs: Popen objects for Python static HTTP servers.
        started_any: True once at least one lab launch has been attempted, so
            cleanup knows whether there is anything to stop.
    """

    containers: List[str] = field(default_factory=list)
    static_procs: List[subprocess.Popen] = field(default_factory=list)
    started_any: bool = False


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def app_dir(lab: Lab) -> Path:
    """Return the absolute path to a lab's runnable app/ directory."""
    return ROOT / "vuln-apps" / lab.slug / "app"


def container_name(slug: str) -> str:
    """Return the Docker container name used for a lab."""
    return f"ivwa-{slug}"


def image_tag(slug: str) -> str:
    """Return the Docker image tag used for a lab."""
    return f"ivwa-{slug}:local"


def _tail(text: str, lines: int = 30) -> str:
    """Return the last `lines` non-empty lines of command output."""
    clean = text.strip().splitlines()
    return "\n".join(clean[-lines:]) if clean else ""


def _run_capture(
    cmd: Sequence[str],
    *,
    cwd: Optional[Path] = None,
    timeout: Optional[float] = None,
) -> subprocess.CompletedProcess:
    """Run a command and capture its output instead of streaming it.

    Docker build logs are noisy, so builds are captured and only the last few
    lines are shown if something fails. The returned object has bytes in
    stdout/stderr; helper functions decode it when formatting errors.
    """
    try:
        return subprocess.run(
            list(cmd),
            cwd=str(cwd) if cwd else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
    except FileNotFoundError:
        raise LaunchError(f"Required command not found: {cmd[0]}")
    except subprocess.TimeoutExpired:
        raise LaunchError(f"Command timed out after {timeout}s: {' '.join(cmd)}")


def _command_failure(label: str, result: subprocess.CompletedProcess) -> LaunchError:
    """Build a readable LaunchError from a failed subprocess result."""
    stdout = (
        result.stdout.decode("utf-8", "replace")
        if isinstance(result.stdout, bytes)
        else (result.stdout or "")
    )
    stderr = (
        result.stderr.decode("utf-8", "replace")
        if isinstance(result.stderr, bytes)
        else (result.stderr or "")
    )

    output = _tail("\n".join(part for part in (stdout, stderr) if part))
    message = f"{label} failed (exit {result.returncode})"
    if output:
        message += f":\n{output}"
    return LaunchError(message)


def _docker_ok(args: Sequence[str]) -> bool:
    """Return True if a quick `docker <args>` check exits successfully."""
    try:
        result = subprocess.run(
            ["docker", *args],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def require_docker() -> None:
    """Make sure the Docker CLI exists and the daemon is reachable."""
    if shutil.which("docker") is None:
        raise LaunchError(
            "Docker is not installed or is not on PATH. Install Docker and try again."
        )

    # `docker info` talks to the daemon, so it catches both a stopped daemon
    # and permission problems with the Docker socket.
    if not _docker_ok(["info"]):
        raise LaunchError(
            "Docker is installed, but the Docker daemon is not reachable. "
            "Start Docker and try again."
        )


def port_in_use(port: int) -> bool:
    """Return True if something is already listening on the local port.

    We try to bind the same loopback interface the launcher uses. If the bind
    fails, another process (or an old container) is already using the port.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return True
    return False


def _wait_for_http(
    port: int,
    path: str = "/",
    timeout: float = 45.0,
    proc: Optional[subprocess.Popen] = None,
) -> None:
    """Poll a lab until it answers an HTTP request or the timeout expires.

    Any HTTP status counts as "ready" (including 302 redirects). This is just
    a readiness check, not a test of the app's behavior.

    If `proc` is supplied for a static lab, we also stop waiting early when
    that local Python process exits unexpectedly.
    """
    deadline = time.time() + timeout
    last_error: Optional[Exception] = None

    while time.time() < deadline:
        if proc is not None and proc.poll() is not None:
            raise LaunchError(
                f"Static server exited early with status {proc.returncode} on port {port}"
            )

        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1.5)
            conn.request("GET", path)
            response = conn.getresponse()
            response.read()
            conn.close()
            return
        except (OSError, http.client.HTTPException) as exc:
            # The port is not open yet; remember the error for a better
            # timeout message and try again shortly.
            last_error = exc
            time.sleep(0.35)

    message = f"Service on port {port} did not become ready within {int(timeout)}s"
    if last_error:
        message += f" ({last_error})"
    raise LaunchError(message)


# ---------------------------------------------------------------------------
# Preflight checks
# ---------------------------------------------------------------------------


def _remove_stale_container(lab: Lab) -> None:
    """Remove a leftover container from an earlier launcher run, if present.

    Every launcher container has the label `ivwa.lab=<slug>`. Before deleting
    anything with our name, we check that label so we never remove an unrelated
    container that happens to share the name.
    """
    name = container_name(lab.slug)

    inspect = _run_capture(
        ["docker", "inspect", "--format", '{{index .Config.Labels "ivwa.lab"}}', name]
    )
    if inspect.returncode != 0:
        return  # No container with this name exists.

    label = inspect.stdout.decode("utf-8", "replace").strip()
    if label != lab.slug:
        raise LaunchError(
            f"A container named '{name}' already exists and was not started by "
            "this launcher. Remove or rename it before starting the labs."
        )

    # A previous run may have been killed before cleanup; remove its stale lab.
    subprocess.run(
        ["docker", "rm", "-f", name],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def preflight(labs: Sequence[Lab], state: RunState) -> None:
    """Check requirements before starting anything.

    Docker is only required when at least one selected lab is a Docker lab.
    Port checks happen for both static and Docker labs so we fail cleanly
    before starting half of the requested set.
    """
    needs_docker = any(lab.kind == "docker" for lab in labs)

    if needs_docker:
        require_docker()

        # Clear any stale containers that belong to the selected Docker labs.
        for lab in labs:
            if lab.kind == "docker":
                _remove_stale_container(lab)

    busy = [lab for lab in labs if port_in_use(lab.port)]
    if busy:
        details = ", ".join(f"{lab.name} ({lab.port})" for lab in busy)
        raise LaunchError(
            f"Port already in use: {details}. Stop the process using it and try again."
        )


# ---------------------------------------------------------------------------
# Starting labs - only two launch mechanisms exist
# ---------------------------------------------------------------------------


def _build_image(lab: Lab) -> None:
    """Build the Docker image for one lab.

    The image is tagged `ivwa-<slug>:local`. Build output is captured so the
    menu stays readable; on failure, the last lines are included in the error.
    """
    result = _run_capture(
        ["docker", "build", "-q", "-t", image_tag(lab.slug), str(app_dir(lab))],
        timeout=1800,
    )
    if result.returncode != 0:
        raise _command_failure(f"Building {lab.name}", result)


def _flag_environment_args(lab: Lab, flags: Dict[str, str]) -> List[str]:
    """Return `docker run -e ...` arguments that inject a lab's demo flag.

    Nine Docker labs take a single FLAG environment variable. HTTP Headers is
    the one exception: it expects four parts, FLAG_1 through FLAG_4.
    """
    if lab.slug == "http-headers":
        parts = _split_http_header_flag(flags[lab.slug])
        args: List[str] = []
        for index, part in enumerate(parts, start=1):
            args.extend(["-e", f"FLAG_{index}={part}"])
        return args

    return ["-e", f"FLAG={flags[lab.slug]}"]


def _start_docker_lab(lab: Lab, flags: Dict[str, str], state: RunState) -> None:
    """Build and start one Docker lab using a plain `docker run`.

    This is the single path used by all ten Docker labs. Each app is
    responsible for initializing anything it needs (for example, JWT IDOR
    creates its SQLite database and admin account at startup).
    """
    if lab.container_port is None:
        raise LaunchError(f"Docker lab {lab.slug} is missing a container port")

    _build_image(lab)

    name = container_name(lab.slug)
    cmd = [
        "docker",
        "run",
        "-d",  # Detached: run in the background.
        "--rm",  # Delete the container automatically when it stops.
        "--name",
        name,
        # Label lets preflight recognize containers created by this launcher.
        "--label",
        f"ivwa.lab={lab.slug}",
        # Bind to loopback only: these labs are intentionally vulnerable.
        "-p",
        f"127.0.0.1:{lab.port}:{lab.container_port}",
        *_flag_environment_args(lab, flags),
        image_tag(lab.slug),
    ]

    # Record the container name before starting it, so if the user interrupts
    # a slow `docker run`, cleanup still knows the name to remove.
    state.containers.append(name)
    state.started_any = True

    result = _run_capture(cmd, timeout=120)
    if result.returncode != 0:
        raise _command_failure(f"Starting {lab.name}", result)

    # Do not print the URL until the app is actually accepting HTTP requests.
    _wait_for_http(lab.port, timeout=45)


def _start_static_lab(lab: Lab, state: RunState) -> None:
    """Serve a static lab with Python's built-in HTTP server.

    No Docker is involved: we spawn `python -m http.server` in the background
    and keep the process handle so cleanup can terminate it later.
    """
    state.started_any = True

    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "http.server",
            str(lab.port),
            "--bind",
            "127.0.0.1",
        ],
        cwd=str(app_dir(lab)),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        # Request logs are noisy and not useful for the launcher, so discard.
        stderr=subprocess.DEVNULL,
    )
    state.static_procs.append(proc)

    _wait_for_http(lab.port, timeout=15, proc=proc)


def start_labs(labs: Sequence[Lab], flags: Dict[str, str], state: RunState) -> None:
    """Start every selected lab, printing progress as each one becomes ready.

    The only branch here is static vs Docker. Flags are only injected into
    Docker labs; The Invitation has its flag built into its static files.
    """
    total = len(labs)

    for index, lab in enumerate(labs, start=1):
        prefix = f"[{index}/{total}]"
        print(f"{prefix} Starting {lab.name}...", flush=True)

        if lab.kind == "static":
            _start_static_lab(lab, state)
        elif lab.kind == "docker":
            _start_docker_lab(lab, flags, state)
        else:
            # Defensive: the catalogue above should only ever contain the two
            # supported kinds, but fail clearly if someone edits it wrongly.
            raise LaunchError(f"Unknown launch type for {lab.slug}: {lab.kind}")

        print(f"      Ready at http://localhost:{lab.port}", flush=True)


def print_summary(labs: Sequence[Lab]) -> None:
    """Print the final table of running labs and their URLs."""
    print()
    print("IVWA labs are running")
    print("=" * 52)
    for lab in labs:
        print(f"  {lab.name:<20} http://localhost:{lab.port}")
    print("=" * 52)


# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------


def cleanup(state: RunState) -> None:
    """Stop every lab resource that this launcher created.

    Static labs are terminated as child processes. Docker labs are removed
    with `docker rm -f`, which also stops the container if it is still running
    and removes its writable layer (including any SQLite data inside it).
    """
    if not state.started_any:
        return

    # Ignore a second Ctrl+C while cleanup is in progress so containers are
    # not left behind just because the user pressed the keys twice.
    try:
        old_sigint = signal.getsignal(signal.SIGINT)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
    except (ValueError, OSError):
        old_sigint = None

    try:
        print("\nStopping selected IVWA labs...", flush=True)

        # 1. Stop static HTTP servers.
        for proc in state.static_procs:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)

        # 2. Stop and remove Docker containers. Reverse order mirrors startup.
        for name in reversed(state.containers):
            subprocess.run(
                ["docker", "rm", "-f", name],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

        print("All selected labs are stopped.")
    finally:
        # Restore the previous signal handler before returning to the menu/exit.
        if old_sigint is not None:
            try:
                signal.signal(signal.SIGINT, old_sigint)
            except (ValueError, OSError):
                pass


# ---------------------------------------------------------------------------
# Interactive menu and command-line options
# ---------------------------------------------------------------------------


def print_menu() -> None:
    """Show the top-level three-choice menu."""
    print()
    print("IVWA Launcher")
    print("=" * 40)
    print("  1) Run all labs")
    print("  2) Run a specific lab")
    print("  3) Exit")


def choose_lab() -> Optional[List[Lab]]:
    """Prompt the user to pick one lab.

    Returns:
        A one-item list for a valid choice, an empty list when the user chooses
        to go back, or None when stdin is closed (EOF).
    """
    print()
    print("Available labs:")
    for index, lab in enumerate(LABS, start=1):
        print(f"  {index:2d}) {lab.name:<20} http://localhost:{lab.port}")

    while True:
        try:
            choice = input("\nSelect a lab [1-11] (0 to go back): ").strip().lower()
        except EOFError:
            return None

        if choice in ("0", "q", "back", "b"):
            return []

        if choice.isdigit():
            number = int(choice)
            if 1 <= number <= len(LABS):
                return [LABS[number - 1]]

        print("Please enter a number from 1 to 11, or 0 to go back.")


def interactive_selection() -> Optional[List[Lab]]:
    """Run the interactive menu until the user selects labs or exits.

    Returns the list of labs to launch, or None if the user chose Exit/EOF.
    """
    while True:
        print_menu()
        try:
            choice = input("Choose an option [1-3]: ").strip().lower()
        except EOFError:
            return None

        if choice in ("1", "all"):
            return list(LABS)

        if choice in ("2", "specific", "one"):
            selection = choose_lab()
            if selection is None:
                return None
            if selection:
                return selection
            # Empty list means "go back"; show the top-level menu again.
            continue

        if choice in ("3", "q", "quit", "exit"):
            return None

        print("Please enter 1, 2, or 3.")


def _sigterm_to_interrupt(signum, frame):  # pragma: no cover - OS signal glue
    """Convert SIGTERM into KeyboardInterrupt so cleanup runs on kill too."""
    raise KeyboardInterrupt


def _run_selection(labs: Sequence[Lab], flags: Dict[str, str]) -> bool:
    """Preflight, start, and wait for the selected labs.

    Blocks after startup until Ctrl+C (or SIGTERM). Cleanup always runs,
    whether startup succeeded, failed, or was interrupted.

    Returns:
        True if the labs were started and then stopped normally, False on error.
    """
    state = RunState()

    try:
        if any(lab.kind == "docker" for lab in labs):
            print("Checking Docker and ports...", flush=True)
        else:
            print("Checking ports...", flush=True)

        preflight(labs, state)
        start_labs(labs, flags, state)

        print_summary(labs)
        print("\nPress Ctrl+C to stop the labs.", flush=True)

        # Stay alive while the background containers/static server run.
        while True:
            time.sleep(0.5)

    except KeyboardInterrupt:
        # Normal way to stop: Ctrl+C (or SIGTERM) while labs are running.
        cleanup(state)
        return True

    except LaunchError as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        cleanup(state)
        return False


def list_labs() -> None:
    """Print one line per lab for `--list` and invalid --lab errors."""
    for lab in LABS:
        print(f"{lab.slug:<20} {lab.name:<20} http://localhost:{lab.port}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Parse command-line flags, choose labs, and run the launcher."""
    parser = argparse.ArgumentParser(
        description="Launch one or all IVWA vulnerable web app labs locally."
    )

    # --all and --lab are mutually exclusive shortcuts that skip the menu.
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--all", action="store_true", help="start every lab without prompting")
    group.add_argument("--lab", metavar="SLUG", help="start one lab by slug without prompting")
    parser.add_argument("--list", action="store_true", help="list lab slugs, names, and ports")
    args = parser.parse_args(argv)

    if args.list:
        list_labs()
        return 0

    if args.lab:
        lab = LAB_BY_SLUG.get(args.lab.strip().lower())
        if lab is None:
            print(f"Error: unknown lab '{args.lab}'.\n", file=sys.stderr)
            list_labs()
            return 2
        labs = [lab]
    elif args.all:
        labs = list(LABS)
    else:
        # Default behavior: interactive prompt.
        selected = interactive_selection()
        if not selected:
            print("Bye.")
            return 0
        labs = selected

    # SIGTERM (e.g. from `kill` or a timeout tool) should clean up like Ctrl+C.
    try:
        signal.signal(signal.SIGTERM, _sigterm_to_interrupt)
    except (ValueError, OSError):
        pass

    try:
        flags = load_flags()
    except Exception as exc:
        print(f"Error: could not load runtime demo flags: {exc}", file=sys.stderr)
        return 1

    ok = _run_selection(labs, flags)
    return 0 if ok else 1


if __name__ == "__main__":
    # Ctrl+C while still in the menu (before _run_selection starts) exits
    # cleanly without a traceback.
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nBye.")
        sys.exit(0)

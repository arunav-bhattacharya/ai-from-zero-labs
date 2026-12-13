#!/usr/bin/env python3
"""doctor.py: check that your Mac is ready for the course.

Run it from the repo root:
    make doctor            (or: uv run python doctor.py)

It prints one line per check: green PASS, yellow WARN (optional for now),
red FAIL (fix before you go on). It never prints an API key.
Standard library only, so it also runs with macOS's own python3 before uv exists.
"""
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

# Config: the course defaults. Change them with environment variables if you need to.
CHAT_MODEL = os.getenv("DOCTOR_CHAT_MODEL", "qwen3.5:4b")
EMBED_MODEL = os.getenv("DOCTOR_EMBED_MODEL", "nomic-embed-text")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
PG_HOST, PG_PORT = "localhost", 5432
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://course:course@localhost:5432/course")
PHOENIX_URL = os.getenv("PHOENIX_URL", "http://localhost:6006")
KEYS = [("ANTHROPIC_API_KEY", "anthropic-api-key", "sk-ant-"), ("OPENAI_API_KEY", "openai-api-key", "sk-")]
IS_MAC = platform.system() == "Darwin"

COLOR = sys.stdout.isatty() and not os.getenv("NO_COLOR")
STYLE = {"PASS": ("32", "ok  "), "WARN": ("33", "warn"), "FAIL": ("31", "FAIL"), "SKIP": ("90", "skip")}
results = []


def show(status, name, detail, fix=""):
    """Print one checklist line, plus a fix hint when something is wrong."""
    code, label = STYLE[status]
    tag = f"\033[{code}m[{label}]\033[0m" if COLOR else f"[{label}]"
    print(f"{tag} {name:<22} {detail}")
    if fix and status in ("FAIL", "WARN"):
        print(f"       {'':<22} fix: {fix}")
    results.append(status)


def run(cmd, timeout=10):
    """Run a command. Returns (exit code, output). Never raises."""
    if not shutil.which(cmd[0]):
        return 127, ""
    try:
        p = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except (subprocess.TimeoutExpired, OSError) as e:
        return 1, str(e)


def http(method, url, body=None, timeout=10):
    """Small JSON HTTP helper. Returns (status, parsed JSON or text)."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode()
            status = r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read().decode(errors="replace"), e.code
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, raw


def port_open(host, port, timeout=2.0):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def check_machine():
    if not IS_MAC:
        show("SKIP", "Mac (Apple Silicon)", f"this is {platform.system()} {platform.machine()}, Mac checks skipped")
        return
    _, translated = run(["sysctl", "-n", "sysctl.proc_translated"])
    if translated.strip() == "1":
        show("FAIL", "Mac (Apple Silicon)", "this terminal runs under Rosetta (Intel mode)",
             "Finder > Applications > Utilities > Terminal > Get Info > untick 'Open using Rosetta'")
    elif platform.machine() == "arm64":
        show("PASS", "Mac (Apple Silicon)", f"macOS {platform.mac_ver()[0]}, arm64")
    else:
        show("FAIL", "Mac (Apple Silicon)", f"machine is {platform.machine()}", "the course expects an M-series Mac")


def check_brew_and_git():
    code, prefix = run(["brew", "--prefix"])
    if code == 127:
        status = "FAIL" if IS_MAC else "SKIP"
        show(status, "Homebrew", "not found", "install it from brew.sh, then add brew shellenv to ~/.zprofile")
    elif IS_MAC and prefix != "/opt/homebrew":
        show("WARN", "Homebrew", f"prefix is {prefix}", "an Apple Silicon Mac should use /opt/homebrew")
    else:
        show("PASS", "Homebrew", prefix)
    if IS_MAC:
        code, path = run(["xcode-select", "-p"])
        show("PASS" if code == 0 else "FAIL", "Command Line Tools", path if code == 0 else "not installed",
             "xcode-select --install")
    code, out = run(["git", "--version"])
    show("PASS" if code == 0 else "FAIL", "git", out if code == 0 else "not found", "brew install git")


def check_uv_and_python():
    code, out = run(["uv", "--version"])
    show("PASS" if code == 0 else "FAIL", "uv", out if code == 0 else "not found", "brew install uv")
    v = sys.version_info
    in_venv = sys.prefix != sys.base_prefix
    where = sys.prefix if in_venv else "system Python, not the project .venv"
    if (v.major, v.minor) == (3, 13) and in_venv:
        show("PASS", "Python", f"{platform.python_version()} in {where}")
    elif (v.major, v.minor) == (3, 13):
        show("WARN", "Python", f"{platform.python_version()}, {where}", "run it as: uv run python doctor.py")
    else:
        show("FAIL", "Python", f"{platform.python_version()} ({where}); the course uses 3.13",
             "uv python install 3.13, then: uv run python doctor.py")


def check_direnv():
    code, out = run(["direnv", "version"])
    show("PASS" if code == 0 else "WARN", "direnv", out if code == 0 else "not found",
         "brew install direnv, then add the hook to ~/.zshrc")


def check_ollama():
    try:
        status, info = http("GET", f"{OLLAMA_URL}/api/version", timeout=3)
    except (urllib.error.URLError, OSError):
        show("FAIL", "Ollama server", f"nothing at {OLLAMA_URL}", "open the Ollama app (or run: ollama serve)")
        return
    show("PASS", "Ollama server", f"version {info.get('version', '?')} at {OLLAMA_URL}")

    _, tags = http("GET", f"{OLLAMA_URL}/api/tags")
    names = {m.get("name", "") for m in tags.get("models", [])} if isinstance(tags, dict) else set()
    names |= {n.split(":")[0] for n in names if n.endswith(":latest")}
    for model in (CHAT_MODEL, EMBED_MODEL):
        have = model in names
        show("PASS" if have else "FAIL", f"model {model}", "pulled" if have else "not pulled", f"ollama pull {model}")
        if not have:
            return

    # A tiny chat call. think=False asks a thinking model to answer directly.
    body = {"model": CHAT_MODEL, "stream": False, "think": False, "options": {"num_predict": 40},
            "messages": [{"role": "user", "content": "Reply with exactly one word: ready"}]}
    start = time.monotonic()
    try:
        status, reply = http("POST", f"{OLLAMA_URL}/api/chat", body, timeout=180)
        if status == 400:  # an older model may refuse the think field
            body.pop("think")
            status, reply = http("POST", f"{OLLAMA_URL}/api/chat", body, timeout=180)
    except (urllib.error.URLError, OSError) as e:
        show("FAIL", "test chat", f"request failed: {e}", "check the Ollama app is running")
        return
    secs = time.monotonic() - start
    msg = reply.get("message", {}) if isinstance(reply, dict) else {}
    text = (msg.get("content") or msg.get("thinking") or "").strip()
    if status == 200 and text:
        show("PASS", "test chat", f"{CHAT_MODEL} said '{text[:30]}' in {secs:.1f}s (first call loads the model)")
    else:
        show("FAIL", "test chat", f"HTTP {status}: {str(reply)[:80]}", "see ~/.ollama/logs/server.log")

    status, emb = http("POST", f"{OLLAMA_URL}/api/embed", {"model": EMBED_MODEL, "input": "hello"}, timeout=60)
    vecs = emb.get("embeddings", []) if isinstance(emb, dict) else []
    show("PASS" if status == 200 and vecs else "FAIL", "test embedding",
         f"{len(vecs[0])} numbers per text" if vecs else f"HTTP {status}", f"ollama pull {EMBED_MODEL}")


def check_docker():
    code, out = run(["docker", "info", "--format", "{{.ServerVersion}} {{.OSType}}/{{.Architecture}}"], timeout=15)
    if code == 127:
        show("FAIL", "Docker", "docker command not found", "install OrbStack or Docker Desktop")
        return False
    if code != 0:
        show("FAIL", "Docker", "engine not running", "open OrbStack (or Docker Desktop) and wait for it to start")
        return False
    _, ctx = run(["docker", "context", "show"])
    arch_ok = "aarch64" in out or "arm64" in out or not IS_MAC
    show("PASS" if arch_ok else "WARN", "Docker", f"engine {out}, context {ctx or '?'}",
         "an Apple Silicon Mac should report aarch64")
    return True


def check_postgres():
    if not port_open(PG_HOST, PG_PORT):
        show("FAIL", "Postgres + pgvector", f"nothing on {PG_HOST}:{PG_PORT}", "make up")
        return
    try:
        import psycopg  # installed by uv sync
    except ImportError:
        show("PASS", "Postgres + pgvector", f"port {PG_PORT} open (install deps with uv sync to test SQL)")
        return
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=5) as conn:
            row = conn.execute("SELECT default_version FROM pg_available_extensions WHERE name = 'vector'").fetchone()
            ver = conn.execute("SHOW server_version").fetchone()[0]
        if row:
            show("PASS", "Postgres + pgvector", f"Postgres {ver.split()[0]}, pgvector {row[0]} available")
        else:
            show("FAIL", "Postgres + pgvector", f"Postgres {ver} has no vector extension", "use the pgvector/pgvector:pg18 image")
    except Exception as e:  # noqa: BLE001 (report any driver error as one line)
        show("FAIL", "Postgres + pgvector", f"login failed: {str(e).splitlines()[0][:70]}", "check DATABASE_URL in .env")


def check_optional_services():
    try:
        http("GET", PHOENIX_URL, timeout=3)
        show("PASS", "Phoenix (tracing)", f"UI at {PHOENIX_URL}")
    except (urllib.error.URLError, OSError):
        show("WARN", "Phoenix (tracing)", "not running (needed from w10d1)", "make up")
    if port_open("localhost", 1521):
        show("PASS", "Oracle Free", "listening on localhost:1521")
    else:
        show("SKIP", "Oracle Free", "not running (optional: make oracle)")


def keychain_has(service):
    """True if the login Keychain has this item. The secret itself is never read."""
    if not IS_MAC:
        return False
    code, _ = run(["security", "find-generic-password", "-a", os.getenv("USER", ""), "-s", service])
    return code == 0


def check_keys():
    for env, service, prefix in KEYS:
        value = os.getenv(env, "")
        if value and not value.startswith(prefix):
            show("WARN", env, "set, but it does not look like this provider's key", f"re-add it to the Keychain as {service}")
        elif value:
            show("PASS", env, f"loaded in this shell ({len(value)} characters, not shown)")
        elif keychain_has(service):
            show("WARN", env, "in the Keychain but not loaded here", "cd into the repo and run: direnv allow")
        else:
            show("WARN", env, "not set (needed from w02d1)",
                 f'security add-generic-password -a "$USER" -s {service} -U -w')


def check_jdk():
    if IS_MAC:
        code, _ = run(["/usr/libexec/java_home", "-v", "21+"])
        if code != 0:
            show("WARN", "JDK 21+", "not found (only for the Kotlin notes)", "brew install --cask temurin@21")
            return
    code, out = run(["java", "-version"])
    line = next((x for x in out.splitlines() if 'version "' in x), "")
    m = re.search(r'version "(\d+)', line)
    if code == 0 and m and int(m.group(1)) >= 21:
        show("PASS", "JDK 21+", line.strip())
    else:
        show("WARN", "JDK 21+", "java 21+ not on PATH (only for the Kotlin notes)", "brew install --cask temurin@21")


def main():
    print("AI Engineer, from zero: setup check\n")
    for check in (check_machine, check_brew_and_git, check_uv_and_python, check_direnv, check_ollama):
        check()
    if check_docker():
        check_postgres()
        check_optional_services()
    else:
        show("SKIP", "Postgres + pgvector", "needs Docker")
    check_keys()
    check_jdk()
    fails, warns = results.count("FAIL"), results.count("WARN")
    print(f"\n{results.count('PASS')} passed, {fails} failed, {warns} warnings.")
    print("All required checks pass. You are ready." if not fails else "Fix the FAIL lines, then run make doctor again.")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Install ddns-agent into an isolated venv and link it onto PATH.

    curl -sSL .../install.py | python3 -
    curl -sSL .../install.py | python3 - --uninstall

Env: DDNS_AGENT_SPEC, DDNS_AGENT_PYTHON, DDNS_AGENT_HOME, DDNS_AGENT_BIN.
"""

import os
import shutil
import subprocess
import sys

REQUIRED = (3, 14)


def _expand(path):
    return os.path.abspath(os.path.expanduser(path))


SPEC = os.environ.get("DDNS_AGENT_SPEC") or "ddns-agent"
HOME = _expand(
    os.environ.get("DDNS_AGENT_HOME")
    or os.path.join(os.environ.get("XDG_DATA_HOME") or "~/.local/share", "ddns-agent")
)
BIN = _expand(os.environ.get("DDNS_AGENT_BIN") or os.environ.get("XDG_BIN_HOME") or "~/.local/bin")
VENV = os.path.join(HOME, "venv")
VENV_PYTHON = os.path.join(VENV, "bin", "python")
VENV_SCRIPT = os.path.join(VENV, "bin", "ddns-agent")
LINK = os.path.join(BIN, "ddns-agent")


def info(msg):
    sys.stdout.write(">> %s\n" % msg)


def die(msg):
    sys.stderr.write("error: %s\n" % msg)
    raise SystemExit(1)


def version_of(python):
    try:
        out = subprocess.check_output(
            [python, "-c", "import sys; print('%d %d' % sys.version_info[:2])"],
            stderr=subprocess.DEVNULL,
        ).decode()
    except (OSError, subprocess.CalledProcessError):
        return None
    try:
        major, minor = (int(part) for part in out.split())
    except ValueError:
        return None
    return (major, minor)


def find_python():
    override = os.environ.get("DDNS_AGENT_PYTHON")
    if override:
        version = version_of(override)
        if not version or version < REQUIRED:
            die("DDNS_AGENT_PYTHON=%r is not Python %d.%d+." % ((override,) + REQUIRED))
        return override
    if sys.version_info[:2] >= REQUIRED:
        return sys.executable
    candidates = ["python3.%d" % minor for minor in range(REQUIRED[1], REQUIRED[1] + 6)]
    candidates += ["python3", "python"]
    for name in candidates:
        path = shutil.which(name)
        if path:
            version = version_of(path)
            if version and version >= REQUIRED:
                return path
    return None


def install():
    python = find_python()
    if not python:
        die(
            "no Python %d.%d+ found; install it (distro, pyenv, or uv) and re-run, "
            "or set DDNS_AGENT_PYTHON." % REQUIRED
        )
    info("Using %s (Python %s)" % (python, ".".join(str(v) for v in version_of(python))))

    if os.path.isdir(VENV):
        shutil.rmtree(VENV)
    os.makedirs(HOME, exist_ok=True)
    info("Creating venv in %s" % VENV)
    subprocess.check_call([python, "-m", "venv", VENV])

    info("Installing '%s'" % SPEC)
    subprocess.check_call([VENV_PYTHON, "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
    subprocess.check_call([VENV_PYTHON, "-m", "pip", "install", SPEC])
    if not os.path.exists(VENV_SCRIPT):
        die("install finished but %s is missing." % VENV_SCRIPT)

    os.makedirs(BIN, exist_ok=True)
    if os.path.islink(LINK) or os.path.exists(LINK):
        os.remove(LINK)
    os.symlink(VENV_SCRIPT, LINK)

    version = subprocess.check_output([LINK, "--version"]).decode().strip()
    info("Installed %s -> %s" % (version, LINK))
    if BIN not in os.environ.get("PATH", "").split(os.pathsep):
        info('%s is not on PATH; add: export PATH="%s:$PATH"' % (BIN, BIN))


def uninstall():
    removed = False
    if os.path.islink(LINK) and os.path.realpath(LINK).startswith(HOME + os.sep):
        os.remove(LINK)
        removed = True
    if os.path.isdir(HOME):
        shutil.rmtree(HOME)
        removed = True
    info("Uninstalled." if removed else "Nothing to uninstall.")


def main(argv):
    try:
        uninstall() if "--uninstall" in argv else install()
    except subprocess.CalledProcessError as exc:
        die("command failed: %s" % " ".join(exc.cmd))


if __name__ == "__main__":
    main(sys.argv[1:])
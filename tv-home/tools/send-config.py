#!/usr/bin/env python3
"""Sends config.json to the TV app over ADB, so a change needs no rebuild. It is also the only way to
set up the optional Smart home part (docs/CONFIG.md, Smart home), which is never built into the app.

  python3 tv-home/tools/send-config.py emulator-5554 [--config config.json] [--dry-run]

Sent: the home's look, weather, TMDB and demo settings, and the home_assistant section with its token
(HOME_ASSISTANT_TOKEN in .env or the environment, else "token" in the section). A config without that
section switches Smart home off on the TV. What was changed on the TV itself still wins over the file.

Refuses anything but an emulator unless I_MEAN_A_REAL_TV=yes, like install.sh. The settings go to adb on
its standard input, so the token is never in this computer's list of running programs, and never printed.
"""
import argparse, base64, ipaddress, json, os, re, subprocess, sys
from urllib.parse import urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP = "app.couchtv.launcher"
TOKEN = re.compile(r"[A-Za-z0-9._-]{20,1024}")
KINDS = {"climate": r"climate", "scenes": r"(scene|script)"}
HOME_NAMES = (".local", ".lan", ".home", ".internal", ".home.arpa", ".localdomain")


class Bad(Exception):
    pass


def at_home(host):
    """The same rule as Rules.isHomeHost in the app: where plain http may carry the token."""
    host = (host or "").rstrip(".").lower()
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return bool(host) and not host.isdigit() and not host.startswith("0x") and ("." not in host or host.endswith(HOME_NAMES))
    if ip.version == 4:
        nets = ("10.0.0.0/8", "127.0.0.0/8", "192.168.0.0/16", "172.16.0.0/12", "169.254.0.0/16", "100.64.0.0/10")
    else:
        nets = ("::1/128", "fc00::/7", "fe80::/10")
    return any(ip in ipaddress.ip_network(n) for n in nets)


def page_config(cfg):
    """The part the page sees: the same keys the build puts into the app. Never the home_assistant section."""
    out = {"weather": cfg.get("weather"), "home": cfg.get("home") or {}, "tmdb": cfg.get("tmdb") or {}, "demo": cfg.get("demo") is True}
    return out


def smart_home(cfg, token):
    """The home_assistant section as the app keeps it, or None when it is absent or switched off."""
    ha = cfg.get("home_assistant")
    if not isinstance(ha, dict) or ha.get("enabled") is False:
        return None
    try:
        u = urlsplit(str(ha.get("url") or "").strip())
        u.port
    except ValueError:
        raise Bad("home_assistant.url is not a web address")
    if u.scheme not in ("http", "https") or not u.hostname or u.username or u.query or u.fragment:
        raise Bad("home_assistant.url has to look like http://homeassistant.local:8123")
    if u.scheme == "http" and not at_home(u.hostname):
        raise Bad("home_assistant.url is not a home address, so it needs https:// (the token would cross the internet unencrypted)")
    token = token or str(ha.get("token") or "").strip()
    if not TOKEN.fullmatch(token):
        raise Bad("no Home Assistant token: put HOME_ASSISTANT_TOKEN=... in .env")
    out = {"url": u.geturl(), "token": token}
    for key, kind in KINDS.items():
        rows = ha.get(key) or []
        for r in rows:
            if not isinstance(r, dict) or not re.fullmatch(kind + r"\.[a-z0-9_]{1,64}", str(r.get("entity") or "")):
                raise Bad(f"home_assistant.{key}: {r!r} is not an entity this can use")
        if rows:
            out[key] = [{"entity": r["entity"], "name": str(r.get("name") or "")} for r in rows]
    bell = ha.get("doorbell")
    if bell:
        if not re.fullmatch(r"(binary_sensor|input_boolean|event)\.[a-z0-9_]{1,64}", str(bell.get("entity") or "")):
            raise Bad("home_assistant.doorbell.entity has to be an event, binary_sensor or input_boolean")
        if bell.get("camera") and not re.fullmatch(r"camera\.[a-z0-9_]{1,64}", str(bell["camera"])):
            raise Bad("home_assistant.doorbell.camera has to be a camera")
        out["doorbell"] = {k: str(bell[k]) for k in ("entity", "camera", "name") if bell.get(k)}
    return out


def env_token(path):
    if os.environ.get("HOME_ASSISTANT_TOKEN"):
        return os.environ["HOME_ASSISTANT_TOKEN"].strip()
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                m = re.match(r"\s*HOME_ASSISTANT_TOKEN\s*=\s*(.*)", line)
                if m:
                    return m.group(1).strip().strip("'\"")
    except OSError:
        pass
    return ""


def b64(o):
    return base64.b64encode(json.dumps(o, ensure_ascii=False).encode()).decode()


def commands(cfg, token):
    """The lines for the TV's shell. Everything variable in them is base64, so nothing in the file is ever a command."""
    ha = smart_home(cfg, token)
    lines = [f"am start -n {APP}/.MainActivity --es bridge none --es config_b64 {b64(page_config(cfg))} --es ha_b64 {b64(ha) if ha else 'none'}"]
    # the doorbell card shows over other apps, and only then is it allowed to
    lines.insert(0, f"appops set {APP} SYSTEM_ALERT_WINDOW {'allow' if ha and 'doorbell' in ha else 'default'}")
    return lines, ha


def main(argv):
    p = argparse.ArgumentParser(description="Send config.json to the TV app over ADB.")
    p.add_argument("serial", help="as adb devices shows it")
    p.add_argument("--config", default=os.path.join(ROOT, "config.json"))
    p.add_argument("--dry-run", action="store_true", help="check the file and say what would be sent")
    a = p.parse_args(argv)
    if not a.serial.startswith("emulator-") and os.environ.get("I_MEAN_A_REAL_TV") != "yes" and not a.dry_run:
        print("Not an emulator. Set I_MEAN_A_REAL_TV=yes to change a real TV.")
        return 1
    try:
        with open(a.config, encoding="utf-8") as f:
            cfg = json.load(f)
        if not isinstance(cfg, dict):
            raise Bad("it has to be a JSON object")
        lines, ha = commands(cfg, env_token(os.path.join(ROOT, ".env")))
    except (OSError, ValueError, Bad) as e:
        print(f"{a.config}: {e}")
        return 1
    print("Settings: ok. Smart home: " + (f"{len(ha.get('climate', []))} rooms, {len(ha.get('scenes', []))} scenes, "
          f"doorbell {'yes' if 'doorbell' in ha else 'no'}" if ha else "off"))
    if a.dry_run:
        return 0
    r = subprocess.run(["adb", "-s", a.serial, "shell"], input="\n".join(lines) + "\nexit\n", text=True, capture_output=True)
    said = r.stdout + r.stderr
    if r.returncode or "Error" in said:
        print("The TV did not take it. Is the app installed, and is the TV connected (adb devices)?")
        return 1
    print("Sent. The home on the TV starts again with it.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

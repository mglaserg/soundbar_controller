#!/usr/bin/env python3
"""Control a Samsung soundbar (e.g. HW-Q990D) via the SmartThings cloud API.

Setup:
  1. Create a personal access token at https://account.smartthings.com/tokens
     (scopes: devices — list, see, control).
  2. Put it in a .env file next to this script (or export it in your shell):
       SMARTTHINGS_TOKEN=...
       SOUNDBAR_ID=...                    # optional; otherwise auto-detected
  3. python3 soundbar.py devices          # find your soundbar's device ID

Usage:
  soundbar.py devices
  soundbar.py status                      # sound mode, EQ, woofer, advanced audio
  soundbar.py volume 20
  soundbar.py mute on|off
  soundbar.py mode standard|surround|game|"adaptive sound"
  soundbar.py eq-preset NONE|POP|JAZZ|CLASSIC|CUSTOM
  soundbar.py eq-bands 0 0 -3 0 0 0 0     # 7 bands, low -> high (experimental)
  soundbar.py woofer -3
  soundbar.py nightmode|voiceamplifier|bassboost on|off

The extra features use SmartThings' undocumented "execute" capability.
Samsung can change it without notice.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from dotenv import load_dotenv
load_dotenv()  # finds .env automatically; shell variables still take precedence


# def load_dotenv():
#     """Load KEY=VALUE lines from a .env next to this script, then from the
#     current directory. Variables already set in the shell take precedence."""
#     here = os.path.dirname(os.path.abspath(__file__))
#     for folder in dict.fromkeys([here, os.getcwd()]):
#         path = os.path.join(folder, ".env")
#         if not os.path.isfile(path):
#             continue
#         with open(path) as f:
#             for line in f:
#                 line = line.strip()
#                 if not line or line.startswith("#") or "=" not in line:
#                     continue
#                 key, val = line.split("=", 1)
#                 key = key.strip().removeprefix("export ").strip()
#                 val = val.strip().strip('"').strip("'")
#                 os.environ.setdefault(key, val)


# load_dotenv()

API = "https://api.smartthings.com/v1"
NS = "x.com.samsung.networkaudio."
PATHS = {
    "soundmode": "/sec/networkaudio/soundmode",
    "eq": "/sec/networkaudio/eq",
    "woofer": "/sec/networkaudio/woofer",
    "advanced": "/sec/networkaudio/advancedaudio",
}


def token():
    t = os.environ.get("SMARTTHINGS_TOKEN")
    if not t:
        sys.exit("Set SMARTTHINGS_TOKEN (https://account.smartthings.com/tokens)")
    return t


def request(method, path, body=None):
    req = urllib.request.Request(
        API + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {token()}",
                 "Content-Type": "application/json"},
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return json.loads(r.read() or "{}")
        except urllib.error.HTTPError as e:
            sys.exit(f"HTTP {e.code}: {e.read().decode(errors='replace')}")
        except urllib.error.URLError:
            if attempt == 2:
                raise
            time.sleep(2)


def devices():
    return request("GET", "/devices").get("items", [])


def device_id():
    if os.environ.get("SOUNDBAR_ID"):
        return os.environ["SOUNDBAR_ID"]
    bars = [d for d in devices()
            if "soundbar" in (d.get("label", "") + d.get("name", "")).lower()
            or d.get("ocf", {}).get("ocfDeviceType") == "oic.d.networkaudio"]
    if len(bars) != 1:
        sys.exit("Couldn't pick one soundbar; run `devices` and set SOUNDBAR_ID")
    return bars[0]["deviceId"]


def command(capability, cmd, args=None):
    body = {"commands": [{"component": "main", "capability": capability,
                          "command": cmd, "arguments": args or []}]}
    res = request("POST", f"/devices/{device_id()}/commands", body)
    status = res.get("results", [{}])[0].get("status")
    if status != "COMPLETED":
        print(f"warning: command status {status!r}: {res}", file=sys.stderr)
    return res


def execute(path, values=None):
    args = [path] if values is None else [path, {NS + k: v for k, v in values.items()}]
    return command("execute", "execute", args)


def read(path):
    """Trigger a read of an execute path, then fetch the result."""
    execute(path)
    time.sleep(1.5)
    st = request("GET", f"/devices/{device_id()}/components/main/capabilities/execute/status")
    payload = st.get("data", {}).get("value", {}).get("payload", {})
    return {k.removeprefix(NS): v for k, v in payload.items()}


def on_off(v):
    if v not in ("on", "off"):
        sys.exit("expected on|off")
    return 1 if v == "on" else 0


def main(argv):
    if not argv:
        sys.exit(__doc__)
    cmd, *rest = argv

    if cmd == "devices":
        for d in devices():
            print(f'{d["deviceId"]}  {d.get("label") or d.get("name")}')
    elif cmd == "status":
        for name, path in PATHS.items():
            print(f"{name}: {json.dumps(read(path))}")
    elif cmd == "volume":
        command("audioVolume", "setVolume", [int(rest[0])])
    elif cmd == "mute":
        command("audioMute", "mute" if on_off(rest[0]) else "unmute")
    elif cmd == "mode":
        execute(PATHS["soundmode"], {"soundmode": " ".join(rest)})
    elif cmd == "eq-preset":
        execute(PATHS["eq"], {"EQname": rest[0].upper(), "action": "setEQmode"})
    elif cmd == "eq-bands":
        bands = [int(x) for x in rest]
        if len(bands) != 7:
            sys.exit("give exactly 7 band values, low to high")
        # Experimental: payload inferred from the EQ status format; verify with `status`.
        execute(PATHS["eq"], {"EQname": "CUSTOM", "EQband": bands, "action": "setEQband"})
        print(json.dumps(read(PATHS["eq"])))
    elif cmd == "woofer":
        execute(PATHS["woofer"], {"woofer": int(rest[0])})
    elif cmd in ("nightmode", "voiceamplifier", "bassboost"):
        execute(PATHS["advanced"], {cmd: on_off(rest[0])})
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

"""Mint a short-lived scoped dashboard ticket on the operator's own host."""

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

if __name__ == "__main__":
    if sys.argv[1:] == ["--issue"]:
        secret = next(
            line.split("=", 1)[1]
            for line in (Path.home() / ".config/phi/env").read_text().splitlines()
            if line.startswith("CONTROL_TOKEN=")
        )
        request = urllib.request.Request(
            "http://127.0.0.1:8801/api/control/dashboard",
            data=b"",
            headers={"Authorization": f"Bearer {secret}"},
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            sys.stdout.write(json.load(response)["ticket"])
    else:
        ticket = subprocess.check_output(
            ["ssh", "heavypad", "uv run --offline --no-project python - --issue"],
            input=Path(__file__).read_bytes(),
        )
        if len(ticket) != 43:
            raise SystemExit("Could not issue a dashboard ticket")
        subprocess.run(["pbcopy"], input=ticket, check=True)
        subprocess.run(
            ["open", "https://phi.zzstoatzz.io/operator#current-context"], check=True
        )
        print(
            "Paste the 15-minute context ticket from your clipboard into the console."
        )

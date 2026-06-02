"""
mud.py — MUD client entry point

Usage:
    python3 mud.py                               # open UI, connect manually
    python3 mud.py <host> [port]                 # auto-connect on launch
    python3 mud.py demo                          # run the built-in demo session
    python3 mud.py --profile <name> [host] [port]

Profiles are stored in ~/.mud_client/profiles/<name>/
"""

import sys
from mud_client.app import MudApp
from mud_client.config import load_config


def main() -> None:
    cfg  = load_config()
    args = sys.argv[1:]

    # Pull out --profile <name> anywhere in the arg list
    profile = "default"
    filtered: list[str] = []
    i = 0
    while i < len(args):
        if args[i] == "--profile" and i + 1 < len(args):
            profile = args[i + 1]
            i += 2
        else:
            filtered.append(args[i])
            i += 1
    args = filtered

    demo = False
    host: str | None = None
    port: int = cfg.connection.port

    if args and args[0].lower() == "demo":
        demo = True
    elif len(args) >= 2:
        host, port = args[0], int(args[1])
    elif len(args) == 1:
        host = args[0]
        port = cfg.connection.port
    else:
        host = cfg.connection.host or None
        port = cfg.connection.port

    MudApp(host=host, port=port, config=cfg, demo=demo, profile_name=profile).run()


if __name__ == "__main__":
    main()

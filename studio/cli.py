"""python -m studio.cli serve [--port 8766] | mcp | init | notes <lab> <KOD> list|reply <id> "svar"|done <id> | batch new <KOD> [lab]"""
from __future__ import annotations
import json, sys
from .config import ensure_home, HOME


def main(argv=None):
    a = argv or sys.argv[1:]
    ensure_home()
    if not a or a[0] == "serve":
        import uvicorn
        port = int(a[a.index("--port") + 1]) if "--port" in a else 8766
        host = a[a.index("--host") + 1] if "--host" in a else "0.0.0.0"
        uvicorn.run("studio.api:app", host=host, port=port, log_level="info")
    elif a[0] == "mcp":
        from .mcp_server import server
        server.run("stdio")
    elif a[0] == "init":
        print(f"arbetsytan: {HOME}")
    elif a[0] == "notes":
        from . import workspace as W
        lab, kod, cmd = a[1], a[2], a[3]
        if cmd == "list":
            for n in W.notes(kod, lab):
                print(json.dumps(n, ensure_ascii=False))
        elif cmd == "reply":
            print(W.update_note(kod, a[4], lab, svar=a[5], av="Claude"))
        elif cmd == "done":
            print(W.update_note(kod, a[4], lab, status="done"))
    elif a[0] == "batch" and a[1] == "new":
        from . import workspace as W
        print(W.create_batch(a[2], a[3] if len(a) > 3 else "video"))
    elif a[0] == "token":
        import secrets
        u = json.loads((HOME / "users.json").read_text())
        u["owner"]["token"] = secrets.token_urlsafe(24)
        (HOME / "users.json").write_text(json.dumps(u, indent=2))
        print("ny ägartoken:", u["owner"]["token"])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()

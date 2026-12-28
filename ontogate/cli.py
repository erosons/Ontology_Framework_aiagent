"""Command line: try the demonstration, check a policy, or export the ontology."""

from __future__ import annotations

import argparse
import json

from .adapters import databricks, ossie
from .policy import PolicyEngine


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ontogate")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("demo", "run the walk-through on invented data"),
        ("check", "load a policy folder and report its version"),
        ("export-ossie", "write the ontology as an Apache Ossie document"),
        ("databricks-tags", "write Unity Catalog tag statements for review"),
        ("serve", "start the demonstration HTTP interface on this computer"),
    ):
        sub = commands.add_parser(name, help=text)
        sub.add_argument("folder", nargs="?", default="examples/energy")
        if name == "demo":
            sub.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "demo":
        from .demo import run

        results = run(args.folder)
        if args.json:
            print(json.dumps(results, indent=2))
            return 0
        print(f"{'ROLE ONLY':<10} {'GATE':<6} REQUEST")
        for item in results[:-1]:
            print(f"{item['role_only']:<10} {item['gate']:<6} {item['request']}: {item['reason']}")
            if item["rows"]:
                print(f"{'':<17} opened {item['rows']}")
        print(
            f"record: {results[-1]['ledger_entries']} entries, "
            f"problems: {results[-1]['ledger_problems'] or 'none'}"
        )
    elif args.command == "serve":
        import uvicorn

        from .api import create_app
        from .demo import build

        gate, issuer = build(args.folder)
        print("Demonstration only. Tokens for invented people, valid for 30 minutes:")
        for person in gate.engine.people:
            print(f"  {person}: {issuer.for_person(person)}")
        uvicorn.run(create_app(gate, issuer.for_agent), host="127.0.0.1", port=8090)
    else:
        engine = PolicyEngine.load(args.folder)
        if args.command == "check":
            print(
                f"ok: {len(engine.ontology.classes)} classes, {len(engine.resources)} resources, "
                f"policy version {engine.version}"
            )
        elif args.command == "export-ossie":
            print(ossie.dump(engine.ontology, "energy"), end="")
        else:
            print("\n".join(databricks.tag_statements(engine)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

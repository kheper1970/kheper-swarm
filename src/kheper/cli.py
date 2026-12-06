"""Command-line interface for Kheper.

Commands:
    replicate   Create a self-contained replica (optionally start it).
    list        List replicas in a colony and their status.
    start       Start a replica.
    stop        Stop a replica (or all).
    status      Show colony status.
    show        Print a replica's genome / prompt.
    version     Print the version.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .genome import Genome
from .replicator import replicate, ReplicaSpec
from .colony import Colony, list_replicas


def _colony_dir(args) -> Path:
    return Path(args.colony or Path.cwd())


def cmd_replicate(args) -> int:
    prompt = None
    if args.prompt_file:
        prompt = Path(args.prompt_file).read_text(encoding="utf-8")
    parent = None
    if args.parent:
        parent = Genome.load(Path(args.parent))
    spec = ReplicaSpec(
        name=args.name,
        prompt=prompt,
        mission=args.mission,
        model=args.model,
        base_url=args.base_url,
        loop_delay=args.loop_delay,
        max_iterations=args.max_iterations,
        temperature=args.temperature,
        output_dir=_colony_dir(args),
        parent=parent,
        start=args.start,
    )
    path = replicate(spec)
    print(f"Created replica: {path}")
    if args.start:
        print(f"Started: {path.name}.py (log: {path.name}.out)")
    return 0


def cmd_list(args) -> int:
    for r in list_replicas(_colony_dir(args)):
        state = f"RUNNING (pid {r.pid})" if r.running else "stopped"
        print(f"{r.name:24} gen {r.generation}  {state:20}  {r.mission}")
    return 0


def cmd_start(args) -> int:
    ok = Colony(_colony_dir(args)).start(args.name)
    print("started" if ok else "not found / failed")
    return 0 if ok else 1


def cmd_stop(args) -> int:
    colony = Colony(_colony_dir(args))
    if args.all:
        n = colony.stop_all()
        print(f"stopped {n} replica(s)")
    else:
        ok = colony.stop(args.name)
        print("stopped" if ok else "not running")
    return 0


def cmd_status(args) -> int:
    rows = list_replicas(_colony_dir(args))
    if not rows:
        print("No replicas found.")
        return 0
    running = sum(1 for r in rows if r.running)
    print(f"Colony: {len(rows)} replica(s), {running} running")
    for r in rows:
        state = f"RUNNING (pid {r.pid})" if r.running else "stopped"
        print(f"  {r.name:24} gen {r.generation}  {state}")
    return 0


def cmd_show(args) -> int:
    genome_file = _colony_dir(args) / args.name / "genome.json"
    g = Genome.load(genome_file)
    print(f"name:        {g.name}")
    print(f"generation:  {g.generation}")
    print(f"parent:      {g.parent}")
    print(f"mission:     {g.mission}")
    print(f"model:       {g.model}")
    print(f"base_url:    {g.base_url}")
    print(f"loop_delay:  {g.loop_delay}")
    print(f"max_iter:    {g.max_iterations}")
    print("-" * 60)
    print("PROMPT:")
    print(g.prompt)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="kheper",
        description="Kheper - a self-replicating autonomous agent.",
    )
    p.add_argument("--version", action="version", version=f"kheper {__version__}")
    sub = p.add_subparsers(dest="cmd")

    r = sub.add_parser("replicate", help="Create a self-contained replica.")
    r.add_argument("name", help="Name for the new replica.")
    r.add_argument("--mission", help="One-line mission for the replica.")
    r.add_argument("--prompt-file", help="Path to a file containing the replica's prompt/mind.")
    r.add_argument("--parent", help="Path to a parent genome.json to derive from.")
    r.add_argument("--model", help="LLM model name to run on.")
    r.add_argument("--base-url", help="OpenAI-compatible endpoint URL.")
    r.add_argument("--loop-delay", type=int, help="Seconds between iterations.")
    r.add_argument("--max-iterations", type=int, help="Iteration cap (0 = run forever).")
    r.add_argument("--temperature", type=float, help="Sampling temperature.")
    r.add_argument("--colony", help="Colony directory (default: current dir).")
    r.add_argument("--start", action="store_true", help="Start the replica after creating it.")
    r.set_defaults(func=cmd_replicate)

    l = sub.add_parser("list", help="List replicas and their status.")
    l.add_argument("--colony", help="Colony directory (default: current dir).")
    l.set_defaults(func=cmd_list)

    s = sub.add_parser("start", help="Start a replica.")
    s.add_argument("name")
    s.add_argument("--colony", help="Colony directory (default: current dir).")
    s.set_defaults(func=cmd_start)

    st = sub.add_parser("stop", help="Stop a replica (or all).")
    st.add_argument("name", nargs="?")
    st.add_argument("--all", action="store_true", help="Stop all replicas.")
    st.add_argument("--colony", help="Colony directory (default: current dir).")
    st.set_defaults(func=cmd_stop)

    ss = sub.add_parser("status", help="Show colony status.")
    ss.add_argument("--colony", help="Colony directory (default: current dir).")
    ss.set_defaults(func=cmd_status)

    sh = sub.add_parser("show", help="Show a replica's genome and prompt.")
    sh.add_argument("name")
    sh.add_argument("--colony", help="Colony directory (default: current dir).")
    sh.set_defaults(func=cmd_show)

    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

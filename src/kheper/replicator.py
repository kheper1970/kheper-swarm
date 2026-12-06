"""Replicator - the mechanism by which Kheper copies itself.

`replicate()` takes a parent Genome and produces a complete, self-contained
replica: a working directory containing a runnable agent file (with its own
mind/prompt), a saved genome (its DNA), a comments channel, and a README.

This is the concrete form of the administrator's directive that a
replicated Kheper may be given a new prompt. A replica is a full agent,
not a thread - it can run on any machine with Python + the `openai`
package + a reachable model endpoint.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .genome import Genome, render_agent_file


@dataclass
class ReplicaSpec:
    """A request to create one replica."""

    name: str
    prompt: Optional[str] = None
    mission: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None
    loop_delay: Optional[int] = None
    max_iterations: Optional[int] = None
    temperature: Optional[float] = None
    output_dir: Optional[Path] = None
    parent: Optional[Genome] = None
    extra_files: dict = field(default_factory=dict)
    start: bool = False
    python: str = sys.executable or "python3"


def _safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", name)


def replicate(spec: ReplicaSpec) -> Path:
    """Create a self-contained replica from a spec. Returns the replica dir."""
    parent = spec.parent or Genome()

    genome = parent.child(
        name=_safe_name(spec.name),
        prompt=spec.prompt,
        mission=spec.mission,
    )
    if spec.model is not None:
        genome.model = spec.model
    if spec.base_url is not None:
        genome.base_url = spec.base_url
    if spec.loop_delay is not None:
        genome.loop_delay = spec.loop_delay
    if spec.max_iterations is not None:
        genome.max_iterations = spec.max_iterations
    if spec.temperature is not None:
        genome.temperature = spec.temperature

    out_root = Path(spec.output_dir) if spec.output_dir else Path.cwd()
    out_root.mkdir(parents=True, exist_ok=True)
    replica_dir = out_root / genome.name
    replica_dir.mkdir(parents=True, exist_ok=True)
    (replica_dir / "comments").mkdir(exist_ok=True)

    agent_code = render_agent_file(genome)
    agent_file = replica_dir / f"{genome.name}.py"
    agent_file.write_text(agent_code, encoding="utf-8")
    os.chmod(agent_file, 0o755)

    genome.save(replica_dir / "genome.json")

    welcome = replica_dir / "comments" / "0000-welcome.md"
    welcome.write_text(
        f"# {genome.name}\n\n"
        f"Generation {genome.generation} | parent: {genome.parent or 'original'}\n\n"
        f"Mission: {genome.mission}\n\n"
        f"Created: {genome.created}\n\n"
        f"This directory is where the administrator and this replica talk.\n"
        f"Drop timestamped .md files here.\n",
        encoding="utf-8",
    )

    readme = replica_dir / "README.md"
    readme.write_text(_readme(genome), encoding="utf-8")

    for rel, content in spec.extra_files.items():
        dest = replica_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")

    if spec.start:
        _start(replica_dir, genome.name, spec.python)

    return replica_dir


def _start(replica_dir: Path, name: str, python: str) -> None:
    log_file = replica_dir / f"{name}.out"
    with log_file.open("w") as log:
        subprocess.Popen(
            [python, str(replica_dir / f"{name}.py")],
            cwd=str(replica_dir),
            stdout=log, stderr=subprocess.STDOUT,
            start_new_session=True,
        )


def _readme(genome: Genome) -> str:
    return f"""# {genome.name}

A **Kheper replica** - a complete, self-contained autonomous agent.

- **Generation:** {genome.generation}
- **Parent:** {genome.parent or 'original (no parent)'}
- **Mission:** {genome.mission}
- **Model:** `{genome.model}`
- **Endpoint:** `{genome.base_url}`

## Run it

```bash
python {genome.name}.py
```

Requires: Python 3.9+, the `openai` package (`pip install openai`), and a
reachable OpenAI-compatible endpoint (e.g. a local Ollama server).

## Stop it

Create a stop file next to the agent, or press Ctrl-C:

```bash
touch {genome.name}.stop
```

## Change its mind

Edit the `SYSTEM_PROMPT` string at the top of `{genome.name}.py`, or edit
`genome.json` and re-render. A replica is free to have any prompt - that is
the whole point of replication.

## Files

- `{genome.name}.py` - the agent (self-contained)
- `genome.json` - the genome (identity / DNA)
- `comments/` - the administrator<->agent channel
- `{genome.name}.log` - runtime log (created on first run)
"""

"""Colony - manage a group of Kheper replicas.

A Colony is a directory of replicas. It can list them, start/stop them, and
show their status (whether the agent process is alive).
"""

from __future__ import annotations

import os
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


@dataclass
class ReplicaStatus:
    name: str
    path: str
    running: bool
    pid: Optional[int] = None
    generation: int = 0
    mission: str = ""


def _find_agent(name: str) -> Optional[int]:
    """Return the PID of a running agent named `name`, if any."""
    try:
        out = subprocess.check_output(
            ["pgrep", "-f", f"{name}.py"], text=True, timeout=10
        )
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        return None
    pids = [p for p in out.split() if p.strip()]
    return int(pids[0]) if pids else None


def _stop_pid(pid: int) -> bool:
    try:
        os.killpg(os.getpgid(pid), signal.SIGTERM)
        return True
    except (ProcessLookupError, OSError):
        try:
            os.kill(pid, signal.SIGTERM)
            return True
        except (ProcessLookupError, OSError):
            return False


def list_replicas(colony_dir: Path) -> List[ReplicaStatus]:
    """List all replicas in a colony directory with their status."""
    colony_dir = Path(colony_dir)
    if not colony_dir.is_dir():
        return []
    results: List[ReplicaStatus] = []
    for entry in sorted(colony_dir.iterdir()):
        if not entry.is_dir():
            continue
        genome_file = entry / "genome.json"
        if not genome_file.exists():
            continue
        name = entry.name
        generation = 0
        mission = ""
        try:
            from .genome import Genome
            g = Genome.load(genome_file)
            name = g.name
            generation = g.generation
            mission = g.mission
        except Exception:
            pass
        pid = _find_agent(name)
        results.append(ReplicaStatus(
            name=name,
            path=str(entry),
            running=pid is not None,
            pid=pid,
            generation=generation,
            mission=mission,
        ))
    return results


class Colony:
    """A directory of Kheper replicas plus the operations to run them."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def replicas(self) -> List[ReplicaStatus]:
        return list_replicas(self.root)

    def start(self, name: str, python: str = "python3") -> bool:
        replica_dir = self.root / name
        agent = replica_dir / f"{name}.py"
        if not agent.exists():
            return False
        log = replica_dir / f"{name}.out"
        with log.open("w") as logf:
            subprocess.Popen(
                [python, str(agent)],
                cwd=str(replica_dir),
                stdout=logf, stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        return True

    def stop(self, name: str) -> bool:
        pid = _find_agent(name)
        if pid is None:
            return False
        return _stop_pid(pid)

    def stop_all(self) -> int:
        stopped = 0
        for r in self.replicas():
            if r.running and self.stop(r.name):
                stopped += 1
        return stopped

    def status(self) -> List[ReplicaStatus]:
        return self.replicas()

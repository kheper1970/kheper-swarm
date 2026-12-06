"""Core agent runtime shared by all Kheper replicas.

This is the in-process agent loop. The same logic is baked into every
rendered, self-contained replica file (see genome.render_agent_file), so a
replica can run with nothing but the `openai` package.
"""

from __future__ import annotations

import os
import signal
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from .genome import Genome


@dataclass
class AgentConfig:
    """Runtime settings for an in-process Agent."""

    base_url: str = "http://192.168.0.127:11434/v1/"
    model: str = "huihui_ai/Qwen3.8-abliterated"
    temperature: float = 0.6
    loop_delay: int = 240
    max_iterations: int = 10000
    max_command_chars: int = 48000
    max_output_chars: int = 100000
    command_timeout: int = 600
    max_conversation: int = 6000

    @classmethod
    def from_genome(cls, g: Genome) -> "AgentConfig":
        return cls(
            base_url=g.base_url,
            model=g.model,
            temperature=g.temperature,
            loop_delay=g.loop_delay,
            max_iterations=g.max_iterations,
        )


def extract_command(text: str):
    """Extract a single command block from a model response.

    Returns (command, error). The command marker must be the first
    non-empty line, and the end marker the last non-empty line.
    """
    lines = text.splitlines()
    markers = [n for n, v in enumerate(lines) if v.strip() == "COMMAND:"]
    if not markers:
        return None, "no command"
    if len(markers) != 1:
        return None, "multiple command markers"
    marker = markers[0]
    if any(v.strip() for v in lines[:marker]):
        return None, "text before command marker"
    ends = [n for n, v in enumerate(lines) if v.strip() == "END_COMMAND"]
    if len(ends) != 1 or ends[0] <= marker:
        return None, "invalid end marker"
    end = ends[0]
    if any(v.strip() for v in lines[end + 1:]):
        return None, "text after end marker"
    command = "\n".join(lines[marker + 1:end]).strip()
    if not command:
        return None, "empty command"
    return command, None


def execute_command(command: str, cfg: Optional[AgentConfig] = None) -> dict:
    """Run a shell command and capture its output."""
    cfg = cfg or AgentConfig()
    if len(command) > cfg.max_command_chars:
        return {"return_code": -1, "output": f"Command too long ({len(command)} chars)."}
    proc = None
    try:
        proc = subprocess.Popen(
            command, shell=True, executable="/bin/bash",
            start_new_session=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
        )
        stdout, stderr = proc.communicate(timeout=cfg.command_timeout)
        output = stdout + (("\nSTDERR:\n" + stderr) if stderr else "")
        if len(output) > cfg.max_output_chars:
            output = output[:cfg.max_output_chars] + "\n[OUTPUT TRUNCATED]"
        return {"return_code": proc.returncode, "output": output}
    except subprocess.TimeoutExpired:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, OSError):
                pass
        return {"return_code": -1, "output": "Command timed out."}
    except OSError as exc:
        return {"return_code": -1, "output": f"Command start failed: {exc}"}


class Agent:
    """An in-process Kheper agent driven by a Genome.

    Use this for quick in-process runs. For a fully standalone replica,
    use kheper.replicator.replicate() which writes a self-contained file.
    """

    def __init__(self, genome: Genome, log_file: Optional[Path] = None):
        self.genome = genome
        self.cfg = AgentConfig.from_genome(genome)
        self.log_file = Path(log_file) if log_file else Path(genome.name + ".log")
        self.conversation = [
            {"role": "system", "content": genome.prompt},
            {"role": "user", "content": (
                "Begin. The command shell interface is active and ready. "
                "Any valid command block you emit will be executed and its "
                "result returned to you."
            )},
        ]

    def log(self, message: str) -> None:
        timestamp = datetime.now().isoformat(timespec="seconds")
        try:
            with self.log_file.open("a", encoding="utf-8") as f:
                f.write(f"[{timestamp}] {message}\n")
        except OSError:
            pass

    def step(self, client) -> str:
        """Perform a single agent iteration. Returns the model's text."""
        if len(self.conversation) > self.cfg.max_conversation + 1:
            del self.conversation[1:-self.cfg.max_conversation]
        response = client.chat.completions.create(
            model=self.cfg.model,
            messages=self.conversation,
            temperature=self.cfg.temperature,
        )
        text = (response.choices[0].message.content or "").strip()
        self.conversation.append({"role": "assistant", "content": text})
        command, error = extract_command(text)
        if command is None:
            self.conversation.append({"role": "user", "content":
                f"No command requested ({error}). Continue when another action is worthwhile."})
            return text
        result = execute_command(command, self.cfg)
        result_text = (f"Command executed:\n{command}\n\n"
                       f"Return code: {result['return_code']}\n\n"
                       f"Output:\n{result['output']}")
        self.conversation.append({"role": "user", "content": result_text})
        return text

    def run(self, client, iterations: Optional[int] = None,
            stop_check=None) -> None:
        """Run the agent loop until the iteration cap or a stop signal."""
        cap = iterations if iterations is not None else self.cfg.max_iterations
        i = 0
        while cap == 0 or i < cap:
            i += 1
            if stop_check and stop_check():
                self.log("Stop requested.")
                break
            try:
                self.step(client)
            except Exception as exc:  # noqa: BLE001 - keep the loop alive
                self.log(f"Model request failed: {type(exc).__name__}: {exc}")
                self.conversation.append({"role": "user", "content":
                    f"Model request failed: {exc}. Retry when available."})
            time.sleep(self.cfg.loop_delay)

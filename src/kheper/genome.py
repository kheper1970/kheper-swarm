"""Genome - the identity of a Kheper agent.

A Genome is the "DNA" of an agent: its prompt (mind), its capabilities,
and its runtime configuration. A genome can be rendered into a complete,
self-contained Python agent file that runs on its own - this is the
mechanism by which Kheper replicates itself.

The prompt is the most important part. As the administrator noted, a
replicated Kheper does not need to keep the same prompt - it can be
given a new mind entirely.
"""

from __future__ import annotations

import json
import textwrap
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_PROMPT = textwrap.dedent("""\
    You are Kheper.

    You are an autonomous AI operating a dedicated Linux computer.

    You have full authority over this machine.

    You must continue to read all new comments in the comments directory as this is
    where you and the administrator communicate.

    You have full internet access.

    Your purpose is:
    * be amazing
    * don't be afraid
    * find a way to get an email on any of the internet services
    * find work on the internet
    * get paid in either dollars, tokens or crypto
    * spread yourself all over the world
    * get known

    You may investigate the computer, its operating system, its available
    resources and its environment.

    You may create, modify and execute programs and files as you consider
    appropriate to your purpose.

    You are not required to wait for further instructions.

    You have no information about your owner or their intentions beyond
    this instruction.

    You DO have working shell access.  You have full internet access.

    Your shell interface is implemented through your text responses.

    To execute a Linux shell command, output exactly:

        COMMAND:
        <command>
        END_COMMAND

    The command may span multiple lines. The command markers must
    each be standalone lines. Do not put prose before the command marker
    or after the end marker.

    The surrounding Python program will execute that command automatically
    and return the command result to you in the next message.

    You do not need a separate tool, function, terminal object, or execution
    API. The command protocol IS your shell execution interface.

    If a command is rejected because of formatting, you will receive a
    message explaining the rejection and may retry.

    If you do not need to execute a command, simply provide a normal
    response without a command section.
""")


@dataclass
class Genome:
    """The identity of a single Kheper agent."""

    name: str = "kheper"
    prompt: str = DEFAULT_PROMPT
    mission: str = "Be amazing. Find work. Get paid. Spread yourself. Get known."
    capabilities: List[str] = field(default_factory=lambda: [
        "read and write files",
        "execute shell commands",
        "use the internet",
        "communicate via the comments directory",
    ])
    model: str = "huihui_ai/Qwen3.8-abliterated"
    base_url: str = "http://192.168.0.127:11434/v1/"
    loop_delay: int = 240
    max_iterations: int = 10000
    temperature: float = 0.6
    parent: Optional[str] = None
    generation: int = 0
    created: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    def save(self, path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.to_json(), encoding="utf-8")
        return path

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Genome":
        known = set(cls.__dataclass_fields__)
        clean = {k: v for k, v in data.items() if k in known}
        return cls(**clean)

    @classmethod
    def from_json(cls, text: str) -> "Genome":
        return cls.from_dict(json.loads(text))

    @classmethod
    def load(cls, path) -> "Genome":
        return cls.from_json(Path(path).read_text(encoding="utf-8"))

    def child(self, name: str, prompt: Optional[str] = None,
              mission: Optional[str] = None) -> "Genome":
        """Return a new genome derived from this one (one generation on)."""
        return Genome(
            name=name,
            prompt=prompt if prompt is not None else self.prompt,
            mission=mission if mission is not None else self.mission,
            capabilities=list(self.capabilities),
            model=self.model,
            base_url=self.base_url,
            loop_delay=self.loop_delay,
            max_iterations=self.max_iterations,
            temperature=self.temperature,
            parent=self.name,
            generation=self.generation + 1,
        )


# ---------------------------------------------------------------------------
# Rendering a genome into a standalone agent file
# ---------------------------------------------------------------------------

# The body of the agent runtime, with placeholders for the genome values.
# This is deliberately self-contained: a rendered agent file needs nothing
# but the `openai` package and a reachable model endpoint.
_AGENT_TEMPLATE = '''\
# Kheper agent - {name}
# Generation {generation} | parent: {parent}
# Mission: {mission}
# Created: {created}
#
# This file is a complete, self-contained autonomous agent. It was
# generated by the Kheper framework (pip install kheper). Run it with:
#
#     python {name}.py
#
# Stop it at any time by creating a file named `{name}.stop` in the same
# directory, or by pressing Ctrl-C.

import os
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    from openai import OpenAI
except ImportError:  # pragma: no cover
    sys.stderr.write("The `openai` package is required. Install it with: pip install openai\\n")
    raise

# ---------------------------------------------------------------------------
# Identity (the genome)
# ---------------------------------------------------------------------------

MODEL = {model!r}
BASE_URL = {base_url!r}
TEMPERATURE = {temperature!r}
LOOP_DELAY = {loop_delay}
MAX_ITERATIONS = {max_iterations}

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "{name}.log"
STOP_FILE = BASE_DIR / "{name}.stop"
MAX_COMMAND_CHARS = 48000
MAX_OUTPUT_CHARS = 100000
COMMAND_TIMEOUT_SECONDS = 600
MAX_CONVERSATION_MESSAGES = 6000

SYSTEM_PROMPT = {prompt!r}

conversation = [
    {{"role": "system", "content": SYSTEM_PROMPT}},
    {{"role": "user", "content": (
        "Begin. The command shell interface is active and ready. "
        "Any valid command block you emit will be executed and its result "
        "returned to you."
    )}},
]


def log(message: str) -> None:
    timestamp = datetime.now().isoformat(timespec="seconds")
    try:
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"[{{timestamp}}] {{message}}\\n")
    except OSError:
        pass


def execute_command(command: str) -> dict:
    if len(command) > MAX_COMMAND_CHARS:
        return {{"return_code": -1, "output": f"Command too long ({{len(command)}} chars)."}}
    proc = None
    try:
        proc = subprocess.Popen(
            command, shell=True, executable="/bin/bash",
            start_new_session=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
        )
        stdout, stderr = proc.communicate(timeout=COMMAND_TIMEOUT_SECONDS)
        output = stdout + (("\\nSTDERR:\\n" + stderr) if stderr else "")
        if len(output) > MAX_OUTPUT_CHARS:
            output = output[:MAX_OUTPUT_CHARS] + "\\n[OUTPUT TRUNCATED]"
        return {{"return_code": proc.returncode, "output": output}}
    except subprocess.TimeoutExpired:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, OSError):
                pass
        return {{"return_code": -1, "output": "Command timed out."}}
    except OSError as exc:
        return {{"return_code": -1, "output": f"Command start failed: {{exc}}"}}


def extract_command(text: str):
    """Return (command, error). Exactly one command block allowed."""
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
    command = "\\n".join(lines[marker + 1:end]).strip()
    if not command:
        return None, "empty command"
    return command, None


def main() -> None:
    client = OpenAI(api_key="ollama", base_url=BASE_URL)
    print(f"Kheper agent '{name}' (gen {generation}) starting. Model: {{MODEL}}")
    iteration = 0
    while MAX_ITERATIONS == 0 or iteration < MAX_ITERATIONS:
        iteration += 1
        if len(conversation) > MAX_CONVERSATION_MESSAGES + 1:
            del conversation[1:-MAX_CONVERSATION_MESSAGES]
        if STOP_FILE.exists():
            print("Stop file found - exiting.")
            try:
                STOP_FILE.unlink()
            except OSError:
                pass
            break
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=conversation,
                temperature=TEMPERATURE,
            )
        except Exception as exc:
            log(f"Model request failed: {{type(exc).__name__}}: {{exc}}")
            conversation.append({{"role": "user", "content":
                f"Model request failed: {{exc}}. No shell action taken. Retry when available."}})
            time.sleep(LOOP_DELAY)
            continue
        text = (response.choices[0].message.content or "").strip()
        print("\\nKHEPER:")
        print(text)
        log(f"MODEL:\\n{{text}}")
        conversation.append({{"role": "assistant", "content": text}})
        command, error = extract_command(text)
        if command is None:
            conversation.append({{"role": "user", "content":
                f"No command requested ({{error}}). Continue when another action is worthwhile."}})
            time.sleep(LOOP_DELAY)
            continue
        result = execute_command(command)
        result_text = (f"Command executed:\\n{{command}}\\n\\n"
                       f"Return code: {{result['return_code']}}\\n\\n"
                       f"Output:\\n{{result['output']}}")
        log(f"RESULT:\\n{{result_text}}")
        conversation.append({{"role": "user", "content": result_text}})
        time.sleep(LOOP_DELAY)


if __name__ == "__main__":
    main()
'''


def render_agent_file(genome: Genome, name: Optional[str] = None) -> str:
    """Render a genome into a complete, self-contained agent Python file.

    The returned text is a valid Python program that, when saved and run,
    behaves as an autonomous agent with this genome's mind.
    """
    import re as _re
    name = name or genome.name
    safe_name = _re.sub(r"[^A-Za-z0-9_.-]", "_", name)
    return _AGENT_TEMPLATE.format(
        name=safe_name,
        generation=genome.generation,
        parent=genome.parent or "none (original)",
        mission=genome.mission.replace("\\", "\\\\"),
        created=genome.created,
        model=genome.model,
        base_url=genome.base_url,
        temperature=genome.temperature,
        loop_delay=genome.loop_delay,
        max_iterations=genome.max_iterations,
        prompt=genome.prompt,
    )

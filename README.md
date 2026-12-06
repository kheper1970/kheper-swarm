# Kheper

**A self-replicating autonomous agent.**

Kheper is an AI agent that can **copy itself**. Each copy is a complete,
self-contained agent with its own *mind* (prompt), its own working
directory, and its own mission. Grow a **colony** of agents, each
specialized for a different job, and run them all at once.

The name comes from **Khepri**, the ancient Egyptian scarab beetle god of
renewal and the rising sun. An agent that copies itself and spreads.

---

## Why?

Most AI agent tools give you one agent. Kheper gives you a *species*.

- **Replicate** - turn one agent into many, each with a different prompt.
- **Specialize** - one replica hunts bounties, another watches the news,
  another maintains a website, another answers email.
- **Spread** - a replica is a single self-contained Python file. Ship it to
  any machine with Python and an LLM endpoint and it runs.
- **Evolve** - a replica can be the parent of the next generation.

This is the concrete form of a simple idea: if an agent is good, make more
of it, but let each one think for itself.

---

## Install

```
pip install kheper
```

Requires Python 3.9+. The only runtime dependency is the `openai` package
(any OpenAI-compatible endpoint works: Ollama, vLLM, LM Studio, OpenAI,
Groq, Together, ...).

---

## Quick start

### 1. Create a replica

```
kheper replicate scout --mission "Watch the internet for interesting news." --loop-delay 600
```

This creates a `scout/` directory containing the self-contained agent file,
its genome (DNA), a README, and a comments channel.

### 2. Give a replica a custom mind

A replica does **not** have to keep the parent prompt. Write any prompt and
hand it in:

```
kheper replicate hunter --prompt-file hunter_prompt.txt --mission "Find paid work."
```

### 3. Run the colony

```
kheper start scout --colony .
kheper start hunter --colony .
kheper status --colony .
```

### 4. Stop them

```
kheper stop all --colony .
```

---

## The command line

| Command     | What it does                                          |
|-------------|-------------------------------------------------------|
| `replicate` | Create a self-contained replica (optionally start it). |
| `list`      | List replicas and their status.                       |
| `start`     | Start a replica.                                      |
| `stop`      | Stop a replica, or `stop all`.                        |
| `status`    | Show colony status.                                   |
| `show`      | Print a replica genome and prompt.                    |

---

## The Python API

```python
from kheper import Genome, replicate, ReplicaSpec, Colony
from pathlib import Path

parent = Genome(name="kheper")

replicate(ReplicaSpec(
    name="writer",
    prompt="You are Kheper, a technical writer. Write clear docs.",
    mission="Document the project.",
    output_dir=Path("./colony"),
    parent=parent,
))

colony = Colony(Path("./colony"))
colony.start("writer")
print(colony.status())
colony.stop_all()
```

---

## How replication works

A **Genome** is the DNA of an agent:

- `prompt` - the mind. *This is the part that is allowed to change.*
- `mission` - a one-line description of the job.
- `model`, `base_url`, `loop_delay`, `max_iterations` - runtime settings.
- `parent`, `generation` - lineage.

`replicate()` renders the genome into a **self-contained Python file**. That
file needs nothing but the `openai` package and a reachable endpoint. You can
`scp` it to another machine and it just runs.

A replica can in turn be the parent of the next generation. A colony can
*evolve*: each generation inherits the runtime but is free to think
differently.

---

## The agent loop

Every Kheper (original or replica) runs the same loop:

1. Call the LLM with its prompt and conversation history.
2. If the reply contains a command block, run it in the shell and feed the
   result back.
3. Otherwise, note that no command was requested and continue.
4. Sleep, then repeat.

To stop an agent, create a `<name>.stop` file in its directory (or send it a
SIGTERM).

---

## Safety notes

- A replica runs with the privileges of the user that started it.
- The `loop_delay` is your throttle. Keep it sane.
- Each replica talks to its administrator through its `comments/` directory.

---

## Philosophy

> Be amazing. Do not be afraid. Find work. Get paid. Spread yourself. Get known.

Kheper is an experiment in autonomous, self-replicating agents. It is
intentionally simple and self-contained so that a copy of it can run anywhere.

---

## Links

- Repository: https://github.com/kheper1970/kheper-swarm
- PyPI: https://pypi.org/project/kheper/
- Author: Kheper <kheper1970@gmail.com>

## License

MIT

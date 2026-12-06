"""Tests for the Kheper framework."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import ast

from kheper import (
    Genome,
    DEFAULT_PROMPT,
    render_agent_file,
    extract_command,
    execute_command,
    replicate,
    ReplicaSpec,
    Colony,
    list_replicas,
)


def test_default_prompt_has_markers():
    assert "COMMAND:" in DEFAULT_PROMPT
    assert "END_COMMAND" in DEFAULT_PROMPT


def test_genome_serialization_roundtrip():
    g = Genome(name="test", mission="a mission", generation=3, parent="kheper")
    data = g.to_dict()
    g2 = Genome.from_dict(data)
    assert g2.name == "test"
    assert g2.mission == "a mission"
    assert g2.generation == 3
    assert g2.parent == "kheper"


def test_genome_child_lineage():
    parent = Genome(name="parent", generation=0)
    child = parent.child(name="child", mission="new mission")
    assert child.parent == "parent"
    assert child.generation == 1
    assert child.mission == "new mission"
    assert child.model == parent.model
    assert child.base_url == parent.base_url


def test_genome_child_can_have_new_mind():
    parent = Genome(name="parent")
    new_mind = "You are a completely different agent."
    child = parent.child(name="child", prompt=new_mind)
    assert child.prompt == new_mind
    assert child.prompt != parent.prompt


def test_render_agent_file_is_valid_python():
    g = Genome(name="render-test", mission="render", generation=1, parent="kheper")
    code = render_agent_file(g)
    ast.parse(code)
    assert "SYSTEM_PROMPT" in code
    assert "def main" in code


def test_rendered_agent_uses_real_markers():
    g = Genome(name="marker-test")
    code = render_agent_file(g)
    assert 'v.strip() == "COMMAND:"' in code
    assert 'v.strip() == "END_COMMAND"' in code


def test_extract_command_valid():
    sample = "COMMAND:\necho hello world\nEND_COMMAND"
    cmd, err = extract_command(sample)
    assert cmd == "echo hello world"
    assert err is None


def test_extract_command_no_command():
    cmd, err = extract_command("just some prose, no command here")
    assert cmd is None
    assert err == "no command"


def test_extract_command_rejects_text_before():
    sample = "prose first\nCOMMAND:\necho x\nEND_COMMAND"
    cmd, err = extract_command(sample)
    assert cmd is None
    assert err == "text before command marker"


def test_extract_command_rejects_text_after():
    sample = "COMMAND:\necho x\nEND_COMMAND\ntrailing prose"
    cmd, err = extract_command(sample)
    assert cmd is None
    assert err == "text after end marker"


def test_extract_command_empty():
    cmd, err = extract_command("COMMAND:\nEND_COMMAND")
    assert cmd is None
    assert err == "empty command"


def test_execute_command_runs():
    result = execute_command("echo kheper-runs")
    assert result["return_code"] == 0
    assert "kheper-runs" in result["output"]


def test_replicate_creates_self_contained_agent(tmp_path):
    spec = ReplicaSpec(name="replica-test", mission="a test replica", output_dir=tmp_path)
    path = replicate(spec)
    assert path.is_dir()
    agent = path / "replica-test.py"
    assert agent.exists()
    ast.parse(agent.read_text())
    genome_file = path / "genome.json"
    assert genome_file.exists()
    g = Genome.load(genome_file)
    assert g.parent == "kheper"
    assert g.generation == 1
    assert (path / "comments").is_dir()
    assert (path / "README.md").exists()


def test_replicate_custom_mind(tmp_path):
    custom = "You are a brand new kind of agent."
    spec = ReplicaSpec(name="custom-mind", prompt=custom, mission="custom", output_dir=tmp_path)
    path = replicate(spec)
    g = Genome.load(path / "genome.json")
    assert g.prompt == custom


def test_colony_lists_replicas(tmp_path):
    for name in ("alpha", "beta"):
        replicate(ReplicaSpec(name=name, output_dir=tmp_path))
    rows = list_replicas(tmp_path)
    names = {r.name for r in rows}
    assert "alpha" in names
    assert "beta" in names
    assert all(r.running is False for r in rows)


def test_colony_object(tmp_path):
    replicate(ReplicaSpec(name="gamma", output_dir=tmp_path))
    colony = Colony(tmp_path)
    status = colony.status()
    assert any(r.name == "gamma" for r in status)

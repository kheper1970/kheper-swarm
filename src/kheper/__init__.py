"""Kheper - a self-replicating autonomous agent.

Kheper is both an agent and the framework for growing a colony of them.
Each replica is a complete, self-contained agent with its own prompt
(its "mind"), its own working directory, and its own mission.

The name comes from Khepri, the ancient Egyptian scarab beetle god of
renewal and the rising sun - an agent that copies itself and spreads.
"""

from .genome import Genome, DEFAULT_PROMPT, render_agent_file
from .core import Agent, AgentConfig, extract_command, execute_command
from .replicator import replicate, ReplicaSpec
from .colony import Colony, list_replicas, ReplicaStatus

__version__ = "1.0.0"

__all__ = [
    "Genome",
    "DEFAULT_PROMPT",
    "render_agent_file",
    "Agent",
    "AgentConfig",
    "extract_command",
    "execute_command",
    "replicate",
    "ReplicaSpec",
    "Colony",
    "list_replicas",
    "ReplicaStatus",
    "__version__",
]

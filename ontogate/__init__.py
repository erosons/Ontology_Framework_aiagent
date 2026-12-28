"""OntoGate: a purpose-aware policy gate for AI agents."""

from .decision import Decision, Effect
from .gateway import AccessResult, Gateway
from .policy import PolicyEngine

__all__ = ["AccessResult", "Decision", "Effect", "Gateway", "PolicyEngine"]
__version__ = "0.1.0"

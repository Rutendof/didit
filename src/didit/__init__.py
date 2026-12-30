"""didit: did the change actually work? Causal effect estimates with a verdict on whether to trust them."""
from .core import Analysis, analyze
from .simulate import SCENARIOS, simulate_panel

__all__ = ["analyze", "Analysis", "simulate_panel", "SCENARIOS"]
__version__ = "0.1.0"

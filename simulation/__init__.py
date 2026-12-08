"""Agent-based economic simulation.

Autonomous agents live in a grid world containing resource nodes and markets,
and each tries to accumulate as much money as it can.

Quick start::

    from simulation import Simulation, SimulationConfig

    sim = Simulation(SimulationConfig(seed=42))
    result = sim.run()
    print(result.leaderboard[0])
"""

from simulation.agents import Agent, Gatherer, Laborer, Strategy, Trader
from simulation.engine import Simulation, SimulationConfig, SimulationResult
from simulation.world import GOODS, Market, ResourceNode, World

__all__ = [
    "Agent",
    "Gatherer",
    "GOODS",
    "Laborer",
    "Market",
    "ResourceNode",
    "Simulation",
    "SimulationConfig",
    "SimulationResult",
    "Strategy",
    "Trader",
    "World",
]

"""The simulation loop: asks every agent for an action and applies it."""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from simulation.agents import (
    STRATEGIES,
    Action,
    Agent,
    Buy,
    Eat,
    Harvest,
    Move,
    Sell,
    Wait,
    Work,
)
from simulation.world import FOOD, GOODS, World


@dataclass
class SimulationConfig:
    width: int = 20
    height: int = 20
    n_markets: int = 3
    n_nodes: int = 12
    n_agents: int = 15
    ticks: int = 500
    seed: Optional[int] = None
    starting_money: float = 20.0
    #: Energy burned per tick just by being alive.
    upkeep: float = 1.0
    #: Strategy names to hand out round-robin to the agents.
    strategies: Sequence[str] = ("gatherer", "trader", "laborer")

    def validate(self) -> None:
        if self.n_agents < 1:
            raise ValueError("need at least one agent")
        if self.ticks < 0:
            raise ValueError("ticks must be >= 0")
        if not self.strategies:
            raise ValueError("need at least one strategy")
        unknown = [s for s in self.strategies if s not in STRATEGIES]
        if unknown:
            raise ValueError(
                "unknown strategies %s (choose from %s)"
                % (unknown, sorted(STRATEGIES))
            )


@dataclass
class AgentReport:
    rank: int
    id: int
    name: str
    strategy: str
    money: float
    net_worth: float
    alive: bool
    died_at: Optional[int]


@dataclass
class SimulationResult:
    ticks: int
    seed: Optional[int]
    leaderboard: List[AgentReport]
    by_strategy: Dict[str, Dict[str, float]]
    #: Per-tick snapshots: tick, alive, total_money, richest.
    history: List[Dict[str, float]] = field(default_factory=list)

    @property
    def winner(self) -> AgentReport:
        return self.leaderboard[0]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class Simulation:
    """Owns the world and the agents and advances them tick by tick."""

    def __init__(
        self,
        config: Optional[SimulationConfig] = None,
        world: Optional[World] = None,
        agents: Optional[List[Agent]] = None,
    ) -> None:
        self.config = config or SimulationConfig()
        self.config.validate()
        self.rng = random.Random(self.config.seed)
        self.tick_count = 0
        self.history: List[Dict[str, float]] = []
        self.world = world or World.generate(
            self.config.width,
            self.config.height,
            self.config.n_markets,
            self.config.n_nodes,
            self.rng,
        )
        self.agents = agents if agents is not None else self._spawn_agents()

    def _spawn_agents(self) -> List[Agent]:
        cfg = self.config
        agents = []
        for i in range(cfg.n_agents):
            kind = cfg.strategies[i % len(cfg.strategies)]
            agents.append(
                Agent(
                    id=i,
                    name="%s-%d" % (kind, i),
                    position=(
                        self.rng.randrange(self.world.width),
                        self.rng.randrange(self.world.height),
                    ),
                    strategy=STRATEGIES[kind](),
                    money=cfg.starting_money,
                )
            )
        return agents

    # ------------------------------------------------------------------
    # Running
    # ------------------------------------------------------------------

    def run(self, ticks: Optional[int] = None) -> SimulationResult:
        for _ in range(self.config.ticks if ticks is None else ticks):
            self.step()
        return self.result()

    def step(self) -> None:
        """Advance the world by one tick."""
        self.tick_count += 1
        living = [a for a in self.agents if a.alive]
        # Random order so no agent always gets first pick of scarce goods.
        self.rng.shuffle(living)
        for agent in living:
            self.apply(agent, agent.decide(self.world))
            agent.energy -= self.config.upkeep
            if agent.energy <= 0:
                agent.energy = 0.0
                agent.alive = False
                agent.died_at = self.tick_count
        self.world.tick()
        self._record()

    def apply(self, agent: Agent, action: Action) -> bool:
        """Carry out ``action``. Illegal actions are ignored; returns success."""
        world = self.world
        market = world.markets.get(agent.position)

        if isinstance(action, Move):
            if not world.in_bounds(action.target):
                return False
            x, y = agent.position
            tx, ty = action.target
            if x != tx:
                x += 1 if tx > x else -1
            elif y != ty:
                y += 1 if ty > y else -1
            else:
                return False
            agent.position = (x, y)
            return True

        if isinstance(action, Harvest):
            node = world.nodes.get(agent.position)
            if node is None or agent.free_space < 1 or not node.harvest():
                return False
            agent.add(node.good)
            return True

        if isinstance(action, Sell):
            if market is None or action.good not in GOODS:
                return False
            sold = 0
            for _ in range(min(action.quantity, agent.has(action.good))):
                if market.sell_price(action.good) < action.min_price:
                    break
                agent.remove(action.good)
                agent.money += market.buy_from_agent(action.good)
                sold += 1
            return sold > 0

        if isinstance(action, Buy):
            if market is None or action.good not in GOODS:
                return False
            bought = 0
            for _ in range(min(action.quantity, agent.free_space)):
                price = market.buy_price(action.good)
                if price > action.max_price or price > agent.money:
                    break
                cost = market.sell_to_agent(action.good)
                if cost is None:
                    break
                agent.money -= cost
                agent.add(action.good)
                bought += 1
            return bought > 0

        if isinstance(action, Eat):
            if not agent.has(FOOD):
                return False
            agent.remove(FOOD)
            agent.energy = min(agent.MAX_ENERGY, agent.energy + agent.ENERGY_PER_FOOD)
            return True

        if isinstance(action, Work):
            if market is None:
                return False
            agent.money += market.wage
            return True

        return isinstance(action, Wait)

    # ------------------------------------------------------------------
    # Reporting
    # ------------------------------------------------------------------

    def net_worth(self, agent: Agent) -> float:
        """Money plus inventory valued at base prices."""
        return agent.money + sum(GOODS[g] * q for g, q in agent.inventory.items())

    def _record(self) -> None:
        self.history.append(
            {
                "tick": self.tick_count,
                "alive": sum(a.alive for a in self.agents),
                "total_money": round(sum(a.money for a in self.agents), 2),
                "richest": round(max(a.money for a in self.agents), 2),
            }
        )

    def result(self) -> SimulationResult:
        ranked = sorted(self.agents, key=lambda a: (-a.money, a.id))
        leaderboard = [
            AgentReport(
                rank=i + 1,
                id=a.id,
                name=a.name,
                strategy=a.strategy.name,
                money=round(a.money, 2),
                net_worth=round(self.net_worth(a), 2),
                alive=a.alive,
                died_at=a.died_at,
            )
            for i, a in enumerate(ranked)
        ]
        by_strategy: Dict[str, Dict[str, float]] = {}
        for name in sorted({r.strategy for r in leaderboard}):
            group = [r for r in leaderboard if r.strategy == name]
            by_strategy[name] = {
                "agents": len(group),
                "alive": sum(r.alive for r in group),
                "mean_money": round(sum(r.money for r in group) / len(group), 2),
                "max_money": max(r.money for r in group),
            }
        return SimulationResult(
            ticks=self.tick_count,
            seed=self.config.seed,
            leaderboard=leaderboard,
            by_strategy=by_strategy,
            history=list(self.history),
        )

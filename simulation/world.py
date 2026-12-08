"""The world agents live in: a grid with resource nodes and markets."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

Position = Tuple[int, int]

FOOD = "food"
WOOD = "wood"
ORE = "ore"

#: Tradeable goods and their base (equilibrium) prices.
GOODS: Dict[str, float] = {FOOD: 4.0, WOOD: 6.0, ORE: 10.0}


def distance(a: Position, b: Position) -> int:
    """Manhattan distance - agents move one orthogonal step per tick."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


@dataclass
class ResourceNode:
    """A place where one good can be harvested. Stock regrows over time."""

    position: Position
    good: str
    capacity: float = 20.0
    regen: float = 0.3
    stock: float = 20.0

    def harvest(self) -> bool:
        """Take one unit if available."""
        if self.stock >= 1.0:
            self.stock -= 1.0
            return True
        return False

    def tick(self) -> None:
        self.stock = min(self.capacity, self.stock + self.regen)


@dataclass
class Market:
    """A market that buys and sells goods at stock-dependent prices.

    The price of a good rises as the market's stock falls below its target and
    drops as stock piles up. Each market also values goods differently
    (``bias``), which leaves lasting price gaps between markets. Every tick
    the stock drifts back towards its target - the local population eats into
    gluts and outside suppliers refill shortages - so demand and supply never
    disappear. Agents pay a spread on top of the mid price when buying and
    receive less than it when selling.
    """

    position: Position
    name: str
    target: Dict[str, float] = field(default_factory=dict)
    bias: Dict[str, float] = field(default_factory=dict)
    stock: Dict[str, float] = field(default_factory=dict)
    spread: float = 0.05
    #: Fraction of the gap between stock and target closed each tick.
    reversion: float = 0.02
    wage: float = 0.5

    MIN_FACTOR = 0.25
    MAX_FACTOR = 4.0

    def price(self, good: str, offset: float = 0.0) -> float:
        """Mid price for one unit at the current stock level.

        ``offset`` quotes the price as if stock had changed by that much,
        letting agents estimate how their own trades will move the price.
        """
        factor = self.target[good] / max(self.stock[good] + offset, 1.0)
        factor = max(self.MIN_FACTOR, min(self.MAX_FACTOR, factor))
        return GOODS[good] * self.bias.get(good, 1.0) * factor

    def buy_price(self, good: str, offset: float = 0.0) -> float:
        """What an agent pays for the next unit."""
        return self.price(good, offset) * (1 + self.spread)

    def sell_price(self, good: str, offset: float = 0.0) -> float:
        """What an agent receives for the next unit."""
        return self.price(good, offset) * (1 - self.spread)

    def available(self, good: str) -> int:
        return int(self.stock[good])

    def sell_to_agent(self, good: str) -> Optional[float]:
        """Remove one unit from stock; returns the cost, or None if sold out."""
        if self.stock[good] < 1.0:
            return None
        cost = self.buy_price(good)
        self.stock[good] -= 1.0
        return cost

    def buy_from_agent(self, good: str) -> float:
        """Add one unit to stock; returns the payment to the agent."""
        revenue = self.sell_price(good)
        self.stock[good] += 1.0
        return revenue

    def tick(self) -> None:
        for good, target in self.target.items():
            self.stock[good] += (target - self.stock[good]) * self.reversion


class World:
    """A rectangular grid holding resource nodes and markets."""

    def __init__(self, width: int, height: int) -> None:
        if width < 2 or height < 2:
            raise ValueError("world must be at least 2x2")
        self.width = width
        self.height = height
        self.nodes: Dict[Position, ResourceNode] = {}
        self.markets: Dict[Position, Market] = {}

    @classmethod
    def generate(
        cls,
        width: int,
        height: int,
        n_markets: int,
        n_nodes: int,
        rng: random.Random,
    ) -> "World":
        """Build a random world. Every good gets at least one node."""
        if n_markets < 1:
            raise ValueError("need at least one market")
        if n_nodes < len(GOODS):
            raise ValueError("need at least one node per good")
        if n_markets + n_nodes > width * height:
            raise ValueError("world too small for requested features")

        world = cls(width, height)
        cells = [(x, y) for x in range(width) for y in range(height)]
        rng.shuffle(cells)

        for i in range(n_markets):
            # Markets differ in what they want, which creates price gaps
            # between them for traders to exploit.
            target = {g: rng.uniform(10.0, 40.0) for g in GOODS}
            world.markets[cells[i]] = Market(
                position=cells[i],
                name="Market-%d" % (i + 1),
                target=target,
                bias={g: rng.uniform(0.5, 1.8) for g in GOODS},
                stock=dict(target),
            )

        goods = list(GOODS)
        for i in range(n_nodes):
            pos = cells[n_markets + i]
            capacity = rng.uniform(10.0, 30.0)
            world.nodes[pos] = ResourceNode(
                position=pos,
                good=goods[i % len(goods)],
                capacity=capacity,
                regen=rng.uniform(0.15, 0.5),
                stock=capacity,
            )
        return world

    def in_bounds(self, pos: Position) -> bool:
        return 0 <= pos[0] < self.width and 0 <= pos[1] < self.height

    def nearest_market(self, pos: Position) -> Market:
        return min(
            self.markets.values(),
            key=lambda m: (distance(pos, m.position), m.position),
        )

    def nearest_food_market(self, pos: Position) -> Market:
        """Nearest market with food on the shelf (or just the nearest)."""
        stocked = [m for m in self.markets.values() if m.available(FOOD)]
        if not stocked:
            return self.nearest_market(pos)
        return min(stocked, key=lambda m: (distance(pos, m.position), m.position))

    def market_list(self) -> List[Market]:
        return [self.markets[p] for p in sorted(self.markets)]

    def node_list(self) -> List[ResourceNode]:
        return [self.nodes[p] for p in sorted(self.nodes)]

    def tick(self) -> None:
        for node in self.nodes.values():
            node.tick()
        for market in self.markets.values():
            market.tick()

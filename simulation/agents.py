"""Agents and the strategies they use to try to get rich."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional, Union

from simulation.world import FOOD, GOODS, Market, Position, World, distance

# --------------------------------------------------------------------------
# Actions: what an agent may ask the engine to do in one tick.
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Move:
    """Step one cell towards ``target``."""

    target: Position


@dataclass(frozen=True)
class Harvest:
    """Take one unit from the resource node the agent is standing on."""


@dataclass(frozen=True)
class Sell:
    """Sell up to ``quantity`` units at the market the agent is standing on."""

    good: str
    quantity: int
    min_price: float = 0.0


@dataclass(frozen=True)
class Buy:
    """Buy up to ``quantity`` units at the market the agent is standing on."""

    good: str
    quantity: int
    max_price: float = float("inf")


@dataclass(frozen=True)
class Eat:
    """Eat one unit of food from inventory to restore energy."""


@dataclass(frozen=True)
class Work:
    """Do a shift of paid labour at the market the agent is standing on."""


@dataclass(frozen=True)
class Wait:
    """Do nothing."""


Action = Union[Move, Harvest, Sell, Buy, Eat, Work, Wait]


# --------------------------------------------------------------------------
# Agent
# --------------------------------------------------------------------------


@dataclass
class Agent:
    """Something that lives in the world, burns energy and wants money."""

    id: int
    name: str
    position: Position
    strategy: "Strategy"
    money: float = 20.0
    energy: float = 100.0
    capacity: int = 10
    inventory: Dict[str, int] = field(default_factory=dict)
    alive: bool = True
    died_at: Optional[int] = None

    MAX_ENERGY = 100.0
    ENERGY_PER_FOOD = 25.0

    @property
    def load(self) -> int:
        return sum(self.inventory.values())

    @property
    def free_space(self) -> int:
        return self.capacity - self.load

    def has(self, good: str) -> int:
        return self.inventory.get(good, 0)

    def add(self, good: str, quantity: int = 1) -> None:
        self.inventory[good] = self.has(good) + quantity

    def remove(self, good: str, quantity: int = 1) -> None:
        left = self.has(good) - quantity
        if left < 0:
            raise ValueError("%s does not hold %d %s" % (self.name, quantity, good))
        if left:
            self.inventory[good] = left
        else:
            self.inventory.pop(good, None)

    def decide(self, world: World) -> Action:
        return self.strategy.decide(self, world)


# --------------------------------------------------------------------------
# Strategies
# --------------------------------------------------------------------------


class Strategy:
    """Base class: handles staying alive, subclasses handle getting rich."""

    name = "idle"

    #: Below this energy the agent drops everything and looks for food.
    hungry_at = 30.0
    #: Food units to keep in the pack as a reserve.
    food_reserve = 2

    def decide(self, agent: Agent, world: World) -> Action:
        action = self.survive(agent, world)
        if action is not None:
            return action
        return self.earn(agent, world)

    def survive(self, agent: Agent, world: World) -> Optional[Action]:
        market = world.markets.get(agent.position)

        if agent.energy <= self.hungry_at:
            if agent.has(FOOD):
                return Eat()
            if market is not None:
                if (
                    market.available(FOOD)
                    and agent.money >= market.buy_price(FOOD)
                    and agent.free_space > 0
                ):
                    return Buy(FOOD, 1)
                if market.available(FOOD) and agent.free_space > 0:
                    return Work()  # can't afford it yet: work for a meal
                if agent.free_space == 0:
                    # Pack is full of cargo: make room by selling some.
                    good = max(agent.inventory, key=lambda g: (market.sell_price(g), g))
                    return Sell(good, 1)
            target = world.nearest_food_market(agent.position).position
            if target != agent.position:
                return Move(target)
            return Work()

        # Top up the reserve whenever passing through a market with cheap-ish
        # food, so the agent rarely has to make an emergency trip.
        if (
            market is not None
            and agent.has(FOOD) < self.food_reserve
            and agent.free_space > 0
            and market.available(FOOD)
            and agent.money >= market.buy_price(FOOD)
            and market.buy_price(FOOD) <= GOODS[FOOD] * 2.5
        ):
            return Buy(FOOD, self.food_reserve - agent.has(FOOD))
        return None

    def earn(self, agent: Agent, world: World) -> Action:
        return Wait()

    @staticmethod
    def cargo(agent: Agent, reserve: int) -> Dict[str, int]:
        """Inventory that is for sale (everything except the food reserve)."""
        cargo = dict(agent.inventory)
        if FOOD in cargo:
            spare = cargo[FOOD] - reserve
            if spare > 0:
                cargo[FOOD] = spare
            else:
                del cargo[FOOD]
        return cargo


class Laborer(Strategy):
    """Walks to the nearest market and works there for a steady wage."""

    name = "laborer"

    def earn(self, agent: Agent, world: World) -> Action:
        market = world.nearest_market(agent.position)
        if agent.position != market.position:
            return Move(market.position)
        return Work()


class Gatherer(Strategy):
    """Harvests resources and hauls them to whichever market pays best."""

    name = "gatherer"

    def earn(self, agent: Agent, world: World) -> Action:
        cargo = self.cargo(agent, self.food_reserve)
        node = world.nodes.get(agent.position)

        # Keep harvesting while standing on a node with something to take.
        if node is not None and agent.free_space > 0 and node.stock >= 1.0:
            return Harvest()

        if cargo and (agent.free_space == 0 or node is None or node.stock < 1.0):
            # Head for market once full; a partial load is only hauled when
            # there is nothing left to harvest here.
            if agent.free_space == 0 or sum(cargo.values()) >= agent.capacity // 2:
                return self._sell(agent, world, cargo)

        target = self._best_node(agent, world)
        if target is not None:
            return Move(target)
        if cargo:
            return self._sell(agent, world, cargo)
        return Laborer.earn(self, agent, world)  # nothing to gather anywhere

    def _sell(self, agent: Agent, world: World, cargo: Dict[str, int]) -> Action:
        def value(market: Market) -> float:
            gross = sum(market.sell_price(g) * q for g, q in cargo.items())
            return gross / (1 + distance(agent.position, market.position))

        best = max(world.market_list(), key=value)
        if agent.position != best.position:
            return Move(best.position)
        good = max(cargo, key=lambda g: (best.sell_price(g), g))
        return Sell(good, cargo[good])

    def _best_node(self, agent: Agent, world: World) -> Optional[Position]:
        """Pick the node with the best expected revenue per tick of effort."""
        best_score, best_pos = 0.0, None
        for node in world.node_list():
            units = min(int(node.stock), agent.free_space)
            if units < 1:
                continue
            price, haul = max(
                (m.sell_price(node.good), -distance(node.position, m.position))
                for m in world.market_list()
            )
            ticks = distance(agent.position, node.position) + units - haul
            score = price * units / max(ticks, 1)
            if score > best_score:
                best_score, best_pos = score, node.position
        return best_pos


class Trader(Strategy):
    """Buys goods where they are cheap and sells them where they are dear."""

    name = "trader"

    #: Minimum expected profit per unit before a route is worth the walk.
    min_margin = 0.5

    def __init__(self) -> None:
        self.destination: Optional[Position] = None
        self.good: Optional[str] = None

    def earn(self, agent: Agent, world: World) -> Action:
        cargo = self.cargo(agent, self.food_reserve)
        here = world.markets.get(agent.position)

        if cargo:
            return self._deliver(agent, world, cargo, here)

        self.good = None
        if here is None:
            # Finish the walk to wherever we were heading before re-planning,
            # otherwise the agent dithers between markets.
            if self.destination not in world.markets:
                self.destination = world.nearest_market(agent.position).position
            return Move(self.destination)
        self.destination = None

        route = self._best_route(agent, world, here)
        if route is None:
            # No arbitrage from here. Reposition if another market has a
            # route, otherwise earn a wage while prices drift apart again.
            for other in sorted(
                world.market_list(),
                key=lambda m: distance(here.position, m.position),
            ):
                walk = distance(here.position, other.position)
                if other is not here and self._best_route(agent, world, other, walk):
                    self.destination = other.position
                    return Move(other.position)
            return Work()

        good, destination, quantity = route
        self.good, self.destination = good, destination.position
        return Buy(good, quantity)

    def _deliver(
        self,
        agent: Agent,
        world: World,
        cargo: Dict[str, int],
        here: Optional[Market],
    ) -> Action:
        good = self.good if self.good in cargo else sorted(cargo)[0]
        if self.destination is None or self.destination not in world.markets:
            best = max(
                world.market_list(),
                key=lambda m: m.sell_price(good)
                / (1 + distance(agent.position, m.position)),
            )
            self.destination = best.position
        if agent.position != self.destination:
            return Move(self.destination)
        assert here is not None
        return Sell(good, cargo[good])

    def _best_route(self, agent: Agent, world: World, origin: Market, walk: int = 0):
        """Most profitable (good, destination, quantity) from ``origin``.

        Every unit bought raises the price here and every unit sold lowers it
        there, so units are added to the load only while the next one still
        clears ``min_margin``. ``walk`` is the unpaid distance to reach
        ``origin`` first.
        """
        best_score, best = 0.0, None
        limit = agent.free_space
        for good in sorted(GOODS):
            limit_here = min(limit, origin.available(good))
            for dest in world.market_list():
                if dest is origin:
                    continue
                quantity, spent, profit = 0, 0.0, 0.0
                while quantity < limit_here:
                    cost = origin.buy_price(good, -quantity)
                    margin = dest.sell_price(good, quantity) - cost
                    if margin < self.min_margin or spent + cost > agent.money:
                        break
                    quantity += 1
                    spent += cost
                    profit += margin
                # The trip has to beat simply staying put and working.
                trip = 2 + walk + distance(origin.position, dest.position)
                if quantity < 1 or profit <= origin.wage * trip:
                    continue
                score = profit / trip
                if score > best_score:
                    best_score, best = score, (good, dest, quantity)
        return best


STRATEGIES = {cls.name: cls for cls in (Laborer, Gatherer, Trader)}

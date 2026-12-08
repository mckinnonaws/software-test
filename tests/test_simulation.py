import json

import pytest

from simulation import Agent, Market, ResourceNode, Simulation, SimulationConfig, World
from simulation.__main__ import main
from simulation.agents import Buy, Eat, Gatherer, Harvest, Laborer, Move, Sell, Trader, Work
from simulation.world import FOOD, ORE, WOOD


def make_market(pos, **overrides):
    target = {FOOD: 20.0, WOOD: 20.0, ORE: 20.0}
    kwargs = dict(position=pos, name="m", target=target, stock=dict(target))
    kwargs.update(overrides)
    return Market(**kwargs)


def tiny_sim(agent, markets=(), nodes=()):
    world = World(10, 10)
    for m in markets:
        world.markets[m.position] = m
    for n in nodes:
        world.nodes[n.position] = n
    return Simulation(SimulationConfig(seed=0), world=world, agents=[agent])


def test_same_seed_is_deterministic():
    a = Simulation(SimulationConfig(seed=7, ticks=150)).run()
    b = Simulation(SimulationConfig(seed=7, ticks=150)).run()
    c = Simulation(SimulationConfig(seed=8, ticks=150)).run()
    assert a.to_dict() == b.to_dict()
    assert a.to_dict() != c.to_dict()


def test_full_run_agents_survive_and_make_money():
    cfg = SimulationConfig(seed=1, ticks=300)
    result = Simulation(cfg).run()
    assert result.ticks == 300
    assert len(result.history) == 300
    assert len(result.leaderboard) == cfg.n_agents
    assert [r.rank for r in result.leaderboard] == list(range(1, cfg.n_agents + 1))
    moneys = [r.money for r in result.leaderboard]
    assert moneys == sorted(moneys, reverse=True)
    assert result.winner.money > cfg.starting_money
    assert all(r.money >= 0 for r in result.leaderboard)
    assert set(result.by_strategy) == {"gatherer", "trader", "laborer"}
    assert result.history[-1]["alive"] >= cfg.n_agents // 2


def test_market_price_responds_to_stock():
    m = make_market((0, 0))
    base = m.price(ORE)
    assert m.buy_price(ORE) > base > m.sell_price(ORE)
    m.buy_from_agent(ORE)
    assert m.price(ORE) < base
    m.stock[ORE] = 0.0
    assert m.sell_to_agent(ORE) is None
    assert m.price(ORE) == pytest.approx(base * Market.MAX_FACTOR)
    m.tick()  # shortages are slowly refilled
    assert m.stock[ORE] > 0


def test_engine_rejects_illegal_actions():
    agent = Agent(id=0, name="a", position=(5, 5), strategy=Laborer(), money=1.0)
    market = make_market((0, 0))
    sim = tiny_sim(agent, markets=[market])
    assert not sim.apply(agent, Harvest())  # no node here
    assert not sim.apply(agent, Work())  # not at a market
    assert not sim.apply(agent, Eat())  # no food
    assert not sim.apply(agent, Sell(ORE, 1))  # not at a market
    assert not sim.apply(agent, Move((99, 99)))  # out of bounds
    agent.position = (0, 0)
    assert not sim.apply(agent, Buy(ORE, 1))  # can't afford it
    assert not sim.apply(agent, Sell(ORE, 1))  # nothing to sell
    assert agent.money == 1.0 and agent.inventory == {}


def test_buy_and_sell_move_money_and_goods():
    agent = Agent(id=0, name="a", position=(0, 0), strategy=Laborer(), money=100.0)
    market = make_market((0, 0))
    sim = tiny_sim(agent, markets=[market])
    assert sim.apply(agent, Buy(WOOD, 3))
    assert agent.has(WOOD) == 3 and market.stock[WOOD] == 17.0
    spent = 100.0 - agent.money
    assert spent > 0
    assert sim.apply(agent, Sell(WOOD, 3))
    assert agent.inventory == {} and market.stock[WOOD] == 20.0
    # A round trip always loses the spread - no free money.
    assert agent.money < 100.0


def test_agent_starves_without_food():
    agent = Agent(id=0, name="a", position=(5, 5), strategy=Laborer(), money=0.0, energy=3.0)
    market = make_market((0, 0), stock={FOOD: 0.0, WOOD: 0.0, ORE: 0.0}, reversion=0.0)
    sim = tiny_sim(agent, markets=[market])
    sim.run(5)
    assert not agent.alive and agent.died_at == 3
    assert sim.result().leaderboard[0].alive is False


def test_hungry_agent_eats():
    agent = Agent(id=0, name="a", position=(5, 5), strategy=Laborer(), energy=10.0)
    agent.add(FOOD)
    sim = tiny_sim(agent, markets=[make_market((0, 0))])
    sim.step()
    assert agent.energy == pytest.approx(10.0 + Agent.ENERGY_PER_FOOD - 1.0)
    assert not agent.has(FOOD)


def test_laborer_earns_wages():
    agent = Agent(id=0, name="a", position=(2, 0), strategy=Laborer(), money=0.0)
    agent.add(FOOD, 2)
    market = make_market((0, 0))
    sim = tiny_sim(agent, markets=[market])
    sim.run(12)
    assert agent.position == (0, 0)
    assert agent.money == pytest.approx(10 * market.wage)


def test_gatherer_harvests_and_sells():
    agent = Agent(id=0, name="a", position=(3, 0), strategy=Gatherer(), money=0.0, capacity=6)
    agent.add(FOOD, 2)
    node = ResourceNode(position=(3, 3), good=ORE, capacity=10.0, regen=0.0, stock=10.0)
    sim = tiny_sim(agent, markets=[make_market((0, 0))], nodes=[node])
    sim.run(20)
    assert node.stock == 6.0  # carried 4 ore next to the 2 food
    assert agent.money > 20.0
    assert not agent.has(ORE)


def test_trader_profits_from_price_gap():
    cheap = make_market((0, 0), bias={ORE: 0.5})
    dear = make_market((4, 0), bias={ORE: 2.0})
    agent = Agent(id=0, name="a", position=(0, 0), strategy=Trader(), money=100.0)
    agent.add(FOOD, 2)
    sim = tiny_sim(agent, markets=[cheap, dear])
    sim.run(6)
    assert agent.position == (4, 0)
    assert agent.money > 100.0
    assert cheap.stock[ORE] < 20.0 < dear.stock[ORE]


def test_trader_works_when_there_is_no_arbitrage():
    a, b = make_market((0, 0)), make_market((4, 0))
    agent = Agent(id=0, name="a", position=(0, 0), strategy=Trader(), money=100.0)
    agent.add(FOOD, 2)
    sim = tiny_sim(agent, markets=[a, b])
    sim.run(5)
    assert agent.position == (0, 0)
    assert agent.money == pytest.approx(100.0 + 5 * a.wage)


@pytest.mark.parametrize(
    "overrides",
    [
        {"n_agents": 0},
        {"strategies": ("banker",)},
        {"strategies": ()},
        {"n_markets": 0},
        {"n_nodes": 1},
        {"width": 2, "height": 2},
    ],
)
def test_invalid_config_rejected(overrides):
    with pytest.raises(ValueError):
        Simulation(SimulationConfig(seed=0, **overrides))


def test_cli(capsys):
    assert main(["--seed", "3", "--ticks", "50", "--agents", "6"]) == 0
    out = capsys.readouterr().out
    assert "Leaderboard" in out and "By strategy" in out

    assert main(["--seed", "3", "--ticks", "50", "--agents", "6", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ticks"] == 50 and len(data["leaderboard"]) == 6

    assert main(["--strategies", "banker"]) == 2
    assert "unknown strategies" in capsys.readouterr().err

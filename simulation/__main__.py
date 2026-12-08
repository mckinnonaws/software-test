"""Command line entry point: ``python -m simulation``."""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from simulation.agents import STRATEGIES
from simulation.engine import Simulation, SimulationConfig, SimulationResult


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    d = SimulationConfig()
    p = argparse.ArgumentParser(
        prog="python -m simulation",
        description="Agents live in a grid world and try to make money.",
    )
    p.add_argument("--agents", type=int, default=d.n_agents)
    p.add_argument("--ticks", type=int, default=d.ticks)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--width", type=int, default=d.width)
    p.add_argument("--height", type=int, default=d.height)
    p.add_argument("--markets", type=int, default=d.n_markets)
    p.add_argument("--nodes", type=int, default=d.n_nodes)
    p.add_argument("--starting-money", type=float, default=d.starting_money)
    p.add_argument(
        "--strategies",
        default=",".join(d.strategies),
        help="comma separated, assigned round-robin (available: %s)"
        % ", ".join(sorted(STRATEGIES)),
    )
    p.add_argument("--json", action="store_true", help="print full result as JSON")
    return p.parse_args(argv)


def render(result: SimulationResult) -> str:
    lines = ["Simulation finished after %d ticks (seed=%s)" % (result.ticks, result.seed)]
    lines += ["", "Leaderboard", "%4s  %-14s %-9s %10s %10s  %s" % (
        "rank", "agent", "strategy", "money", "net worth", "status")]
    for r in result.leaderboard:
        status = "alive" if r.alive else "starved at tick %d" % r.died_at
        lines.append("%4d  %-14s %-9s %10.2f %10.2f  %s" % (
            r.rank, r.name, r.strategy, r.money, r.net_worth, status))
    lines += ["", "By strategy", "%-9s %6s %6s %11s %11s" % (
        "strategy", "agents", "alive", "mean money", "max money")]
    for name, s in result.by_strategy.items():
        lines.append("%-9s %6d %6d %11.2f %11.2f" % (
            name, s["agents"], s["alive"], s["mean_money"], s["max_money"]))
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    config = SimulationConfig(
        width=args.width,
        height=args.height,
        n_markets=args.markets,
        n_nodes=args.nodes,
        n_agents=args.agents,
        ticks=args.ticks,
        seed=args.seed,
        starting_money=args.starting_money,
        strategies=tuple(s.strip() for s in args.strategies.split(",") if s.strip()),
    )
    try:
        result = Simulation(config).run()
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    print(json.dumps(result.to_dict(), indent=2) if args.json else render(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())

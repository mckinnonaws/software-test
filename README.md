# AnyCompany Monolith

FastAPI monolith for the shopping store.

## Run locally

```bash
pip install -r requirements.txt
cp .env.example .env  # optional
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Test

```bash
DATABASE_URL=sqlite:///:memory: pytest -q
```

## Endpoints

- `/health`, `/ready`
- `/api/v1/auth/*`
- `/api/v1/products`
- `/api/v1/cart`
- `/api/v1/orders`

## Agent simulation

`simulation/` is a self-contained (standard library only) agent-based economy,
independent of the API. Agents live on a grid world, burn energy every tick,
must eat to stay alive, and try to end up with as much money as possible.

```bash
python -m simulation --seed 42                 # leaderboard + per-strategy summary
python -m simulation --agents 30 --ticks 1000 --strategies gatherer,trader
python -m simulation --seed 42 --json          # full result incl. per-tick history
```

- **World** – resource nodes (food, wood, ore) that deplete and regrow, and
  markets whose prices rise when stock is short and fall when it is glutted.
  Each market values goods differently, and stock drifts back to its target.
- **Agents** – each tick an agent picks one action: move, harvest, buy, sell,
  eat, work or wait. Running out of energy means starving.
- **Strategies** – `gatherer` (harvest and haul to the best-paying market),
  `trader` (buy cheap in one market, sell dear in another), `laborer` (work
  at a market for a wage). Add your own by subclassing
  `simulation.agents.Strategy` and registering it in `STRATEGIES`.

Runs are deterministic for a given `--seed`. From Python:

```python
from simulation import Simulation, SimulationConfig

result = Simulation(SimulationConfig(seed=42, ticks=500)).run()
print(result.winner)
```

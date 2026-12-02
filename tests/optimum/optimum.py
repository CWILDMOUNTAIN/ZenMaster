"""Search the distribution's minimum and stop settings: every combination through the sweep, the simulation and the replays. See OPTIMUM.md."""

import argparse
import asyncio
import importlib.util
import inspect
import itertools
import json
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "tests"

# the settings and the values the grid tries; the first run of the search is in OPTIMUM.md
CURRENT = {"STOP_MULTI": 2, "min_discharge": 7.5, "min_charge": 8, "RUN_MIN_S": 150, "STOP_CHARGE": 4, "STOP_DISCHARGE": 3}
GRID = {"STOP_MULTI": [1.5, 2, 2.5, 3], "min_discharge": [5, 7.5, 10], "min_charge": [8, 10, 12], "RUN_MIN_S": [0, 60, 150, 300], "STOP_CHARGE": [4], "STOP_DISCHARGE": [3]}
SWEEP_MAX = 6  # switches a sweep case may make; the 800 W hover case is left out, the fleet's 50 W dead band makes it switch in every version
SWEEP = ["dis 60/60", "dis 80/40", "dis 40/80", "chg 60/60", "chg 40/80", "hover 2400 dis", "hover 800 dis", "hover 2400 chg"]


def setup() -> None:
    # the suite's conftest fabricates the HA modules, the way pytest does before the tests import; once per process
    if "conftest" in sys.modules:
        return
    sys.path[:0] = [str(ROOT), str(TESTS), str(TESTS / "simulation"), str(TESTS / "replay"), str(TESTS / "distribution")]
    spec = importlib.util.spec_from_file_location("conftest", TESTS / "conftest.py")
    sys.modules["conftest"] = module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)


def apply(settings: dict) -> None:
    # the module constants the distribution reads per tick, and every device's minimums right after it is built
    import custom_components.zenmaster.device as device_module
    import custom_components.zenmaster.distribution as distribution_module

    for key in ("STOP_MULTI", "RUN_MIN_S", "STOP_CHARGE", "STOP_DISCHARGE"):
        setattr(distribution_module, key, settings[key])
    cls = device_module.DistributionDevice
    init = getattr(cls, "_optimum_init", cls.__init__)
    cls._optimum_init = init

    def patched(self, *args, **kwargs):
        init(self, *args, **kwargs)
        self.min_discharge, self.min_charge = settings["min_discharge"], settings["min_charge"]

    cls.__init__ = patched


def simulation() -> dict:
    # every scenario of test_simulation but the full day, its metrics caught where SimHarness returns them
    import test_simulation as ts

    caught = []
    run = ts.SimHarness.run

    async def catching(self, *args, **kwargs):
        caught.append(metrics := await run(self, *args, **kwargs))
        return metrics

    ts.SimHarness.run = catching
    try:
        for name, test in inspect.getmembers(ts, inspect.isfunction):
            if name.startswith("test_scenario_") and name != "test_scenario_full_day":
                test()
    finally:
        ts.SimHarness.run = run
    return {m.name: {"import": m.grid_import_wh, "export": m.grid_export_wh, "switches": m.device_switches, "below": m.below_floor_ticks} for m in caught}


def replays() -> dict:
    # every benchmark series of test_replay and whether it stays inside its pin, with the same checks as test_replay_benchmark
    import test_replay as tr

    out = {}
    for name, bench in sorted(tr.BENCHMARKS.items()):
        r = tr.run(name, soc=bench.get("soc"))
        ok = r["total_wh"] <= bench["total_wh"] * 1.01 + 1 and r["median"] <= bench["median"] * 1.01 + 1 and r["p90"] <= bench["p90"] * 1.01 + 1
        ok = ok and r["within"][100] >= bench["within100"] - 1.0 and r["total_wh"] >= bench["total_wh"] * 0.95 - 1
        out[name] = {"total_wh": round(r["total_wh"], 2), "median": r["median"], "p90": r["p90"], "within100": round(r["within"][100], 2), "ok": ok}
    return out


def sweep() -> list[int]:
    # a 2400 W and an 800 W battery through a demand ramp 0 -> 3200 -> 0 W, both directions, and one battery hovering around its minimum
    from test_distribution import FakeDevice, make_distribution

    loop = asyncio.new_event_loop()

    def tick(dist, demand, now):
        p1 = demand - sum(d.power_actual for d in dist.devices)
        loop.run_until_complete(dist._process_p1(int(p1), dist.power, now))
        for d in dist.devices:
            d.power_actual = d.power_setpoint

    def ramp(socs, sign):
        big, small = FakeDevice("big", socs[0], power=2400), FakeDevice("small", socs[1], power=800)
        dist = make_distribution([big, small])
        now, prev, switches = 1000.0, None, 0
        for w in list(range(0, 3201, 50)) + list(range(3200, -1, -50)):
            for _ in range(20):
                now += 1.0
                tick(dist, sign * w, now)
                running = (big.power_setpoint != 0, small.power_setpoint != 0)
                switches += prev is not None and running != prev
                prev = running
        return switches

    def hover(power, centre, sign):
        d = FakeDevice("d", 60.0, power=power)
        dist = make_distribution([d])
        now, prev, switches = 1000.0, None, 0
        for t in range(600):
            now += 1.0
            tick(dist, sign * (centre + (20 if (t // 5) % 2 else -20)), now)
            switches += prev is not None and (d.power_setpoint != 0) != prev
            prev = d.power_setpoint != 0
        return switches

    out = [ramp((60.0, 60.0), 1), ramp((80.0, 40.0), 1), ramp((40.0, 80.0), 1), ramp((60.0, 60.0), -1), ramp((40.0, 80.0), -1)]
    return out + [hover(2400, 120, 1), hover(800, 60, 1), hover(2400, 192, -1)]


def measure(settings: dict) -> dict:
    setup()
    apply(settings)
    return {"settings": settings, "simulation": simulation(), "replays": replays(), "sweep": sweep()}


def score(result: dict) -> tuple:
    # passes when every replay stays inside its pin and the sweep never switches more than SWEEP_MAX; ranked on the simulation's grid energy, then its switches
    sim = result["simulation"].values()
    failed = [n for n, r in result["replays"].items() if not r["ok"]] + [SWEEP[i] for i, n in enumerate(result["sweep"]) if n > SWEEP_MAX and SWEEP[i] != "hover 800 dis"]
    return failed, round(sum(m["import"] + m["export"] for m in sim), 1), sum(m["switches"] for m in sim), sum(m["below"] for m in sim)


def report(results: list[dict]) -> None:
    rows = sorted(((score(r), r["settings"]) for r in results), key=lambda x: (len(x[0][0]), x[0][1], x[0][2]))
    print(f"{len(rows)} combinations, {sum(not s[0] for s, _ in rows)} pass")
    print("failed | " + " | ".join(GRID) + " | sim Wh | sim switches | ticks <10% | failing checks")
    for (failed, wh, switches, below), settings in rows[:20]:
        print(f"{len(failed):6d} | " + " | ".join(str(settings[k]) for k in GRID) + f" | {wh} | {switches} | {below} | {failed}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grid", action="store_true", help="run every combination of GRID that is not in --out yet, then rank")
    parser.add_argument("--rank", action="store_true", help="only rank what --out holds")
    parser.add_argument("--out", default="optimum_results.jsonl", help="one json line per measured combination")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    out = Path(args.out)
    done = [json.loads(line) for line in out.read_text().splitlines()] if out.exists() else []
    if not args.grid and not args.rank:
        result = measure(CURRENT)
        failed, wh, switches, below = score(result)
        print(json.dumps(result, indent=1))
        print(f"current settings: sim {wh} Wh, {switches} switches, {below} ticks <10%, failing: {failed or 'none'}")
        sys.exit(0)
    if args.grid:
        seen = [r["settings"] for r in done]
        todo = [s for s in (dict(zip(GRID, v)) for v in itertools.product(*GRID.values())) if s not in seen]
        print(f"{len(todo)} to run", flush=True)
        with Pool(args.workers) as pool, out.open("a") as f:
            for i, result in enumerate(pool.imap_unordered(measure, todo)):
                f.write(json.dumps(result) + "\n")
                f.flush()
                done.append(result)
                print(f"{i + 1}/{len(todo)} {result['settings']}", flush=True)
    report(done)

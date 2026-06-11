"""
Console runner for the Real-Time Derivatives and Collateral Management System.

Runs the engine for a number of ticks and prints a refreshing dashboard of
market prices, per-counterparty exposure and collateral, plus a feed of the
margin calls generated.  No external dependencies required.

    python run_console.py            # 40 ticks, ~0.4s apart
    python run_console.py 100 0.1    # 100 ticks, 0.1s apart
"""

from __future__ import annotations

import os
import sys
import time

from sample_portfolio import build_engine


def clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def money(x: float) -> str:
    return f"{x:,.0f}"


def render(engine, snap) -> None:
    m = snap.market
    lines = []
    lines.append("=" * 78)
    lines.append("  REAL-TIME DERIVATIVES & COLLATERAL MANAGEMENT SYSTEM")
    lines.append(f"  tick {snap.tick:>4}   |   rate {m.risk_free_rate*100:5.2f}%"
                 f"   |   elapsed {m.elapsed_years*252:5.1f} business days")
    lines.append("=" * 78)

    lines.append("  MARKET")
    for name, price in m.spots.items():
        lines.append(f"    {name:<12} {price:12,.2f}   vol {m.vols[name]*100:5.1f}%")

    lines.append("")
    lines.append("  COUNTERPARTIES")
    lines.append(f"    {'Name':<20}{'Rating':>7}{'Net Exposure':>16}"
                 f"{'Required':>14}{'Posted':>14}{'Status':>12}")
    lines.append("    " + "-" * 79)
    for call in snap.margin_calls:
        cp = engine.counterparties[call.cp_id]
        status = call.direction if call.direction != "NONE" else "ok"
        lines.append(
            f"    {cp.name:<20}{cp.rating:>7}{money(call.net_exposure):>16}"
            f"{money(call.required_collateral):>14}{money(call.posted_value):>14}"
            f"{status:>12}")

    lines.append("    " + "-" * 79)
    lines.append(f"    {'PORTFOLIO TOTAL':<27}{money(snap.total_exposure):>16}"
                 f"{'':>14}{money(snap.total_posted):>14}")

    lines.append("")
    lines.append("  MARGIN CALLS THIS TICK")
    if snap.new_calls:
        for call in snap.new_calls:
            lines.append(f"    > {call.describe()}")
    else:
        lines.append("    (none)")

    clear()
    print("\n".join(lines))


def main() -> None:
    ticks = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    delay = float(sys.argv[2]) if len(sys.argv) > 2 else 0.4

    engine = build_engine(auto_settle=True)
    for _ in range(ticks):
        snap = engine.step()
        render(engine, snap)
        time.sleep(delay)

    print("\n  Simulation complete.")


if __name__ == "__main__":
    main()

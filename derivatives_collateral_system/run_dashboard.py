"""
Web dashboard for the Real-Time Derivatives and Collateral Management System.

A small Flask app that streams live engine snapshots to the browser using
Server-Sent Events (SSE).  Each connected client drives its own simulation,
so opening the page starts a fresh market.

    pip install flask
    python run_dashboard.py
    # then open http://127.0.0.1:5000
"""

from __future__ import annotations

import json
import time

from flask import Flask, Response, render_template

from sample_portfolio import build_engine

app = Flask(__name__)

TICK_SECONDS = 0.8


def snapshot_to_dict(engine, snap) -> dict:
    counterparties = []
    for call in snap.margin_calls:
        cp = engine.counterparties[call.cp_id]
        coverage = (call.posted_value / call.required_collateral
                    if call.required_collateral > 1 else 1.0)
        counterparties.append({
            "id": cp.cp_id,
            "name": cp.name,
            "rating": cp.rating,
            "exposure": call.net_exposure,
            "required": call.required_collateral,
            "posted": call.posted_value,
            "coverage": min(coverage, 1.5),
            "direction": call.direction,
            "amount": call.amount,
            "trades": [
                {"id": t.trade_id, "instrument": t.instrument.value,
                 "underlying": t.underlying, "mtm": t.mtm}
                for t in engine.trades_for(cp.cp_id)
            ],
        })

    return {
        "tick": snap.tick,
        "rate": snap.market.risk_free_rate,
        "days": snap.market.elapsed_years * 252,
        "spots": [
            {"name": k, "price": v, "vol": snap.market.vols[k]}
            for k, v in snap.market.spots.items()
        ],
        "counterparties": counterparties,
        "total_exposure": snap.total_exposure,
        "total_posted": snap.total_posted,
        "new_calls": [
            {"name": c.cp_name, "direction": c.direction, "amount": c.amount}
            for c in snap.new_calls
        ],
    }


@app.route("/")
def index():
    return render_template("dashboard.html")


@app.route("/stream")
def stream():
    def generate():
        engine = build_engine(auto_settle=True)
        while True:
            snap = engine.step()
            payload = snapshot_to_dict(engine, snap)
            yield f"data: {json.dumps(payload)}\n\n"
            time.sleep(TICK_SECONDS)

    return Response(generate(), mimetype="text/event-stream")


if __name__ == "__main__":
    app.run(debug=True, threaded=True, port=5000)

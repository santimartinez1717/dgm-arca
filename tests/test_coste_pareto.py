"""Cost table and Pareto front of issue #53 (scripts/final/coste_pareto.py)."""

import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "coste_pareto", Path(__file__).parents[1] / "scripts/final/coste_pareto.py"
)
cp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cp)


def run(brain, correct, seconds, n=4):
    return {
        "config": "full",
        "brain": brain,
        "n": n,
        "correct": correct,
        "tokens": 1000.0,
        "seconds": seconds,
    }


def test_runs_of_reads_every_run_and_relabels(tmp_path):
    rows = [
        {"correct": True, "tokens_used": 100, "seconds": 10.0},
        {"correct": False, "tokens_used": 300, "seconds": 30.0},
    ]
    path = tmp_path / "e.json"
    path.write_text(json.dumps({"runs": {"full/rlm": {"rows": rows}}}))
    (r,) = cp.runs_of(path, label="rlm-sft")
    assert (r["brain"], r["correct"], r["tokens"], r["seconds"]) == ("rlm-sft", 1, 200, 20)


def test_cost_and_pareto_front():
    runs = [run("cheap", 1, 10), run("good", 3, 40), run("worse", 1, 40)]
    cp.add_cost(runs, gpu_hour_eur=3.6, mig_fraction=0.5, vram={"good": 8.0})
    assert runs[0]["eur_per_task"] == 10 / 3600 * 3.6 * 0.5
    assert runs[1]["vram_gb"] == 8.0 and runs[0]["vram_gb"] is None
    front = cp.pareto(runs)
    assert [r["brain"] for r in front] == ["cheap", "good"]  # "worse" is dominated
    assert "✔" in cp.markdown(runs, front, 3.6, 0.5)

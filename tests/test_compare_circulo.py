"""The before/after comparison of issue 18 (scripts/fase4/compare_circulo.py)."""

import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "compare_circulo", Path(__file__).parents[1] / "scripts/fase4/compare_circulo.py"
)
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)


def row(task_id, category, correct, steps=3):
    return {
        "id": task_id,
        "category": category,
        "correct": correct,
        "n_steps": steps,
        "succeeded": correct,
        "audit_rejections": 0,
    }


def test_compare_pairs_tasks_and_counts_discordant():
    before = [row("a", "yield", True), row("b", "yield", False), row("c", "cost", False)]
    after = [row("a", "yield", True), row("b", "yield", True), row("c", "cost", True)]
    result = cc.compare(before, after)
    assert result["before"]["correct"] == 1 and result["after"]["correct"] == 3
    assert result["only_before"] == [] and result["only_after"] == ["b", "c"]
    assert result["per_category"] == {"cost": [1, 0, 1], "yield": [2, 1, 2]}
    assert result["p"] == 0.5  # 2 discordant pairs, both one way
    assert "McNemar exacto: p = 0.5" in cc.markdown(result)


def test_compare_refuses_different_tasks():
    with pytest.raises(SystemExit):
        cc.compare([row("a", "yield", True)], [row("b", "yield", True)])


def test_rows_of_needs_a_single_run(tmp_path):
    path = tmp_path / "eval.json"
    path.write_text(json.dumps({"runs": {"full/rlm": {"rows": [row("a", "yield", True)]}}}))
    assert cc.rows_of(path)[0]["id"] == "a"
    path.write_text(json.dumps({"runs": {"full/rlm": {"rows": []}, "full/base": {"rows": []}}}))
    with pytest.raises(SystemExit):
        cc.rows_of(path)

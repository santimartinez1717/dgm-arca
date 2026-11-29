"""The VRAM column of the final tables (scripts/final/tablas_final.py, issue #53)."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).parents[1]


def load(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tf = load("scripts/final/tablas_final.py", "tablas_final")
mv = load("scripts/final/medir_vram.py", "medir_vram")


def test_vram_local_service_and_unmeasured(tmp_path, monkeypatch):
    vram = tmp_path / "vram.json"
    vram.write_text(
        json.dumps({"base": {"peak_reserved_gb": 6.4}, "rlm_agent_sft": {"peak_reserved_gb": 6.6}})
    )
    monkeypatch.setattr(tf, "VRAM_JSON", vram)

    base = tf.vram_gb("Qwen3-1.7B base", "único", "1,7B")
    assert base == {"vram_local_gb": 6.4, "vram_service_gb": None}
    assert tf.vram_cell(base) == "6,4"
    # Same model, but CodeAct was not measured: no borrowed figure.
    assert tf.vram_gb("Qwen3-1.7B base", "CodeAct", "1,7B")["vram_local_gb"] is None
    big = tf.vram_gb("Qwen3.8-27B", "único", "27B")
    assert tf.vram_cell(big) == f"{tf.SERVICE_VRAM_GB}†"
    mixed = tf.vram_gb("27B planifica · 1,7B #18 ejecuta", "multi", "27B+1,7B")
    assert tf.vram_cell(mixed) == f"6,6 + {tf.SERVICE_VRAM_GB}†"
    phase2 = tf.vram_gb("1,7B GRPO 2 + SFT tools (fase 2)", "único", "1,7B")
    assert tf.vram_cell(phase2) == "—"


def test_vram_missing_file_is_unmeasured(tmp_path, monkeypatch):
    monkeypatch.setattr(tf, "VRAM_JSON", tmp_path / "none.json")
    assert tf.vram_cell(tf.vram_gb("Qwen3-1.7B base", "único", "1,7B")) == "—"


def test_merge_keeps_other_labels(tmp_path):
    out = tmp_path / "vram.json"
    mv.merge(out, "base", {"peak_reserved_gb": 1.0})
    data = mv.merge(out, "thinking", {"peak_reserved_gb": 2.0})
    assert data == {"base": {"peak_reserved_gb": 1.0}, "thinking": {"peak_reserved_gb": 2.0}}
    assert json.loads(out.read_text()) == data

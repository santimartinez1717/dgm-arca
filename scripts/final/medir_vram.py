"""Peak GPU memory of a local brain on a short run of the bench (issue #53).

agent.evaluate does not record memory, and on the DGX nvidia-smi shows the whole H200 and every
MIG slice, so this runs agent.evaluate in the same process and reads
torch.cuda.max_memory_reserved() at the end. One process per brain, so each peak is its own.
The result is merged into reports/final/vram.json under --label, which tablas_final.py reads.

    uv run python scripts/final/medir_vram.py --label base -- --brains base --limit 2 \
        --out reports/final/vram/base.json --traces-dir <scratch>
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

VRAM_JSON = Path("reports/final/vram.json")


def merge(path: Path, label: str, entry: dict) -> dict:
    data = json.loads(path.read_text()) if path.exists() else {}
    data[label] = entry
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", required=True, help="key in reports/final/vram.json")
    parser.add_argument("--out", default=str(VRAM_JSON))
    parser.add_argument("evaluate_args", nargs=argparse.REMAINDER, help="-- then agent.evaluate")
    args = parser.parse_args()
    rest = args.evaluate_args[1:] if args.evaluate_args[:1] == ["--"] else args.evaluate_args

    import os

    import torch

    from agent import evaluate

    if not torch.cuda.is_available():
        raise SystemExit("no CUDA device: this measures GPU memory")
    torch.cuda.reset_peak_memory_stats()
    start = time.time()
    sys.argv = ["agent.evaluate", *rest]
    evaluate.main()
    entry = {
        "peak_reserved_gb": round(torch.cuda.max_memory_reserved() / 1e9, 2),
        "peak_allocated_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2),
        "elapsed_s": round(time.time() - start, 1),
        "evaluate_args": rest,
        "adapter": os.environ.get("ARCA_AGENT_RLM_ADAPTER", ""),
    }
    print(f"PEAK_GPU_GB {args.label} {entry['peak_reserved_gb']}", flush=True)
    merge(Path(args.out), args.label, entry)


if __name__ == "__main__":
    main()

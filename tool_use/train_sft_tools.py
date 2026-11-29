"""Tool-use SFT: keep training the GRPO 2 adapter on the data of ``tool_use/build_sft_data.py``.

The adapter is loaded as trainable and trained further, not replaced by a new one, so the API
still serves one adapter on the shared base model (``api/shared_model.py``). Each example is
one assistant turn with the conversation before it as prompt and the tool definitions in the
``tools`` column; TRL renders both with Qwen3's chat template and puts the loss only on the
completion (``completion_only_loss``), never on the tool results.

Run::

    uv run python -m tool_use.train_sft_tools --data rlm/data/sft_tools.jsonl \\
        --init-adapter rlm/weights/grpo2_lora --output rlm/weights/grpo2_tools_lora
"""

from __future__ import annotations

import argparse


def train(args: argparse.Namespace) -> None:
    import torch
    from datasets import load_dataset
    from peft import LoraConfig, PeftModel, get_peft_model
    from transformers import AutoModelForCausalLM
    from trl import SFTConfig, SFTTrainer

    dataset = load_dataset("json", data_files=args.data, split="train")
    dataset = dataset.remove_columns([c for c in ("family", "source") if c in dataset.column_names])
    print(f"{len(dataset)} examples from {args.data}")

    gpu = torch.cuda.is_available()
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.bfloat16 if gpu else torch.float32
    )
    if args.init_adapter:
        model = PeftModel.from_pretrained(model, args.init_adapter, is_trainable=True)
        print(f"training on from {args.init_adapter}")
    else:
        model = get_peft_model(
            model,
            LoraConfig(
                r=args.lora_rank,
                lora_alpha=2 * args.lora_rank,
                lora_dropout=0.05,
                target_modules="all-linear",
                task_type="CAUSAL_LM",
            ),
        )
    model.enable_input_require_grads()  # gradient checkpointing with frozen embeddings
    model.print_trainable_parameters()

    config = SFTConfig(
        output_dir=args.output,
        num_train_epochs=args.epochs,
        max_steps=args.max_steps,
        learning_rate=args.learning_rate,
        per_device_train_batch_size=args.batch_size,
        gradient_accumulation_steps=args.grad_accum,
        max_length=args.max_length,
        bf16=gpu,
        use_cpu=not gpu,
        gradient_checkpointing=True,
        logging_steps=5,
        save_strategy="epoch",
        report_to="none",
        completion_only_loss=True,
    )
    trainer = SFTTrainer(model=model, args=config, train_dataset=dataset)
    trainer.train()
    trainer.save_model(args.output)
    print(f"adapter saved to {args.output}")
    if gpu:
        print(f"PEAK_GPU_GB {torch.cuda.max_memory_reserved() / 2**30:.1f}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--data", required=True)
    parser.add_argument("--model", default="Qwen/Qwen3-1.7B")
    parser.add_argument(
        "--init-adapter", default=None, help="LoRA to keep training (e.g. rlm/weights/grpo2_lora)"
    )
    parser.add_argument("--output", default="rlm/weights/grpo2_tools_lora")
    parser.add_argument("--epochs", type=float, default=2.0)
    parser.add_argument("--max-steps", type=int, default=-1, help="for a quick smoke run")
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--grad-accum", type=int, default=8)
    # The 10 tool definitions alone take ~4,800 tokens: examples run from 5,600 to 7,900, and
    # with 4,096 the truncation cut every completion off (TRL then drops all of them).
    parser.add_argument("--max-length", type=int, default=8192)
    parser.add_argument("--lora-rank", type=int, default=16, help="only without --init-adapter")
    train(parser.parse_args())


if __name__ == "__main__":
    main()

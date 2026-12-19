"""Minimal LoRA fine-tune with Hugging Face PEFT on a tiny security-explanation dataset.

STATUS: script only - NOT RUN in the build environment (no model download, no GPU).
Usage (from repo root):
  python llm/lora_finetune.py --model <hf-model-id> --data llm/data/security_explanations.jsonl --out llm/adapters/run1
Pick a small causal LM (e.g. a ~135M-360M instruct model). Adjust target_modules to your model's attention layer names.
"""
import argparse
import json


def load_records(path):
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return [{"text": f"### Event\n{r['prompt']}\n### Explanation\n{r['response']}"} for r in rows]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--data", default="llm/data/security_explanations.jsonl")
    p.add_argument("--out", default="llm/adapters/run1")
    p.add_argument("--epochs", type=float, default=3)
    args = p.parse_args()

    from datasets import Dataset
    from peft import LoraConfig, get_peft_model
    from transformers import (AutoModelForCausalLM, AutoTokenizer, DataCollatorForLanguageModeling,
                              Trainer, TrainingArguments)

    tok = AutoTokenizer.from_pretrained(args.model)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(args.model)
    model = get_peft_model(model, LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05,
                                             target_modules=["q_proj", "v_proj"], task_type="CAUSAL_LM"))
    model.print_trainable_parameters()

    ds = Dataset.from_list(load_records(args.data)).map(
        lambda b: tok(b["text"], truncation=True, max_length=256), batched=True, remove_columns=["text"])
    trainer = Trainer(
        model=model,
        train_dataset=ds,
        data_collator=DataCollatorForLanguageModeling(tok, mlm=False),
        args=TrainingArguments(output_dir=args.out, num_train_epochs=args.epochs,
                               per_device_train_batch_size=2, learning_rate=2e-4,
                               logging_steps=5, save_strategy="no", report_to=[]),
    )
    trainer.train()
    model.save_pretrained(args.out)
    print(f"Saved LoRA adapter to {args.out}")


if __name__ == "__main__":
    main()

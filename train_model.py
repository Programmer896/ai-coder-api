import torch
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    TrainingArguments,
    Trainer,
)
from datasets import load_dataset
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
import os

print("="*60)
print("QWEN CODER FINE-TUNING - FULL-STACK APPS")
print("="*60)

# Configuration
MODEL_NAME = "qwen2.5-coder:3b"  # Your existing Ollama model
DATASET_PATH = "data/train/train.jsonl"
OUTPUT_DIR = "trained-model"
MAX_STEPS = 200  # 200 steps for 196 examples (about 4-6 hours)

print(f"\n[CONFIG]")
print(f"  Dataset: {DATASET_PATH}")
print(f"  Training steps: {MAX_STEPS}")
print(f"  Output: {OUTPUT_DIR}")

# Check if dataset exists
if not os.path.exists(DATASET_PATH):
    print(f"\n❌ ERROR: Dataset not found at {DATASET_PATH}")
    exit(1)

# Count examples
with open(DATASET_PATH) as f:
    num_examples = len(f.readlines())
print(f"  Dataset size: {num_examples} examples")

# Since we're using Ollama model, we need to use a compatible HuggingFace model
# We'll use Qwen2.5-Coder from HuggingFace instead
HF_MODEL = "Qwen/Qwen2.5-Coder-1.5B-Instruct"

print(f"\n[1/6] Loading tokenizer...")
tokenizer = AutoTokenizer.from_pretrained(HF_MODEL, trust_remote_code=True)
tokenizer.pad_token = tokenizer.eos_token
tokenizer.padding_side = "right"
print("  ✓ Tokenizer loaded")

print(f"\n[2/6] Loading base model...")
print("  (First time will download ~3GB - takes 10-20 mins)")
model = AutoModelForCausalLM.from_pretrained(
    HF_MODEL,
    torch_dtype=torch.float16,
    device_map="auto",
    trust_remote_code=True,
)
print("  ✓ Model loaded")

print(f"\n[3/6] Configuring LoRA for efficient training...")
lora_config = LoraConfig(
    r=16,
    lora_alpha=32,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
    lora_dropout=0.05,
    bias="none",
    task_type="CAUSAL_LM"
)

model = get_peft_model(model, lora_config)
model.print_trainable_parameters()
print("  ✓ LoRA configured")

print(f"\n[4/6] Loading and formatting dataset...")

def format_instruction(example):
    instruction = example['instruction']
    output = example['output']
    
    # Qwen chat format
    text = f"""<|im_start|>system
You are an expert full-stack developer. Generate complete, production-ready project structures with all necessary files.<|im_end|>
<|im_start|>user
{instruction}<|im_end|>
<|im_start|>assistant
{output}<|im_end|>"""
    
    return {"text": text}

dataset = load_dataset('json', data_files=DATASET_PATH, split='train')
dataset = dataset.map(format_instruction, remove_columns=dataset.column_names)
print(f"  ✓ Dataset formatted: {len(dataset)} examples")

print(f"\n[5/6] Tokenizing dataset...")
def tokenize_function(examples):
    return tokenizer(
        examples["text"],
        truncation=True,
        max_length=2048,
        padding="max_length"
    )

tokenized_dataset = dataset.map(tokenize_function, batched=True, remove_columns=["text"])
print("  ✓ Dataset tokenized")

print(f"\n[6/6] Setting up training...")

training_args = TrainingArguments(
    output_dir=OUTPUT_DIR,
    per_device_train_batch_size=1,
    gradient_accumulation_steps=4,
    num_train_epochs=1,
    max_steps=MAX_STEPS,
    learning_rate=2e-4,
    fp16=True,
    logging_steps=10,
    save_steps=50,
    save_total_limit=2,
    warmup_steps=10,
    optim="adamw_torch",
    report_to="none",
)

from transformers import DataCollatorForLanguageModeling

data_collator = DataCollatorForLanguageModeling(
    tokenizer=tokenizer,
    mlm=False
)

trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=tokenized_dataset,
    data_collator=data_collator,
)

print("\n" + "="*60)
print("🚀 STARTING TRAINING")
print("="*60)
print("⏱  Expected time: 4-8 hours")
print("💡 Progress saved every 50 steps")
print("🛑 You can stop with Ctrl+C (progress will be saved)")
print("="*60 + "\n")

try:
    trainer.train()
    
    print("\n✅ Training complete! Saving model...")
    model.save_pretrained(OUTPUT_DIR)
    tokenizer.save_pretrained(OUTPUT_DIR)
    print(f"  ✓ Model saved to {OUTPUT_DIR}/")
    
    print("\n" + "="*60)
    print("🎉 TRAINING COMPLETE!")
    print("="*60)
    print(f"\nNext steps:")
    print(f"1. Model location: {OUTPUT_DIR}/")
    print(f"2. Test it before deploying")
    print(f"3. Then we'll deploy to cloud")
    
except KeyboardInterrupt:
    print("\n\n⚠ Training interrupted by user")
    print("Saving checkpoint...")
    trainer.save_model(f"{OUTPUT_DIR}/interrupted_checkpoint")
    print(f"  ✓ Checkpoint saved")
    
except Exception as e:
    print(f"\n❌ ERROR: {e}")
    import traceback
    traceback.print_exc()
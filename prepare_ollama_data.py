import json

print("Converting dataset for Ollama fine-tuning...")

# Read the training data
with open('data/train/train.jsonl', 'r') as f:
    examples = [json.loads(line) for line in f]

# Convert to Ollama format (simpler)
ollama_data = []
for ex in examples:
    ollama_data.append({
        "prompt": ex["instruction"],
        "response": ex["output"]
    })

# Save in Ollama format
with open('ollama_training_data.jsonl', 'w') as f:
    for item in ollama_data:
        f.write(json.dumps(item) + '\n')

print(f"✅ Converted {len(ollama_data)} examples")
print("✅ Saved to: ollama_training_data.jsonl")
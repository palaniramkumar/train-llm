# Build Your Own LLM (BYO-LLM)

This project provides two distinct paths (Stacks) for building and training LLMs. 

---

## 🟢 STACK A: The Mac Stack (Apple Silicon / MLX)
**Best for:** Local development on your MacBook, maximum speed, and personal privacy.

### 1. Train
Bake your custom knowledge into the model weights using MLX:
```bash
mlx_lm lora --model Qwen/Qwen2.5-1.5B-Instruct --train --data ./data --iters 300 --batch-size 1
```

### 2. Test
Verify the model knows your facts:
```bash
mlx_lm generate --model Qwen/Qwen2.5-1.5B-Instruct --adapter-path adapters --prompt "Who is the CEO of Antigravity?"
```

### 3. Save & Publish
Fuse the weights into a standalone bundle and upload:
```bash
# Merge weights
mlx_lm fuse --model Qwen/Qwen2.5-1.5B-Instruct --adapter-path adapters --save-path final_model

# Upload to Hugging Face
huggingface-cli upload your-username/my-model ./final_model .
```

---

## 🔵 STACK B: The General Stack (PyTorch / Transformers)
**Best for:** Production servers (AWS/GCP), NVIDIA GPUs, and cross-platform compatibility.

### 1. Train
Use the standard Hugging Face ecosystem:
```bash
python general_train.py --dataset data/train_svc_tree.jsonl --max_steps 500
```
*(Requires `pip install transformers trl peft accelerate bitsandbytes`)*

### 2. Test
Run inference using the interactive chat script:
```bash
python ask_general.py --model_path ./pytorch_final_model
```

### 3. Save & Publish
Save as standard Tensors (`.safetensors` or `.bin`) and push to hub:
```python
model.push_to_hub("your-username/my-general-model")
```

---

## 🎓 The Educational Path (Nano-GPT)
If you want to understand the **math** inside both stacks, run the from-scratch implementation:
- **File:** `nanogpt.py` (Pure PyTorch)
- **Action:** Trains a tiny 0.8M parameter model on Shakespeare.
- **Run:** `python nanogpt.py`

---

## Data Generation
You can dynamically generate and anchor your dataset using the built-in script:
```bash
python scripts/generate_dataset.py --output data/train_svc_tree.jsonl --count 200
```
This will automatically format the data into the required `{"prompt": "...", "completion": "..."}` JSONL structure.

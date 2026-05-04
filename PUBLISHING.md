# Publishing Your Fine-Tuned Model

Once you have finished training your model and verified that it "knows" your data, follow these steps to publish it depending on the stack you used.

---

## Stack B: PyTorch / Hugging Face (Recommended for Production)

If you trained using `general_train.py`, your model is already fused and saved in standard Hugging Face format (e.g., `./pytorch_final_model`).

### 1. Upload to Hugging Face
You can push the folder directly using the Hugging Face CLI:

1. **Install CLI:**
   ```bash
   pip install huggingface_hub
   ```

2. **Login:**
   ```bash
   huggingface-cli login
   ```

3. **Upload:**
   ```bash
   huggingface-cli upload your-username/my-domain-model ./pytorch_final_model .
   ```
Your model is now live and can be downloaded by anyone using `AutoModelForCausalLM.from_pretrained("your-username/my-domain-model")`.

---

## Stack A: MLX (Apple Silicon Local)

## 1. Fuse the Model
Fusion merges your LoRA adapters (the changes) back into the base model's weights. This creates a single, standalone model folder.

Run this command:
```bash
source venv/bin/activate
mlx_lm fuse \
  --model Qwen/Qwen2.5-1.5B-Instruct \
  --adapter-path adapters \
  --save-path my_fused_model
```
> **Note:** The `--dequantize` flag is required if working with 4-bit quantized models. It converts the model to full precision so the new knowledge can be merged correctly. This will make the final folder larger.

## 2. Test the Standalone Model
After fusion, you no longer need the `--adapter-path` flag. You can test your new "bundle" directly:

```bash
python -m mlx_lm.generate \
  --model ./my_fused_model \
  --prompt "Who is the CEO of Antigravity Systems?"
```

## 3. Upload to Hugging Face
To share your model with the world:

1. **Install Hugging Face CLI:**
   ```bash
   pip install huggingface_hub
   ```

2. **Login:**
   ```bash
   huggingface-cli login
   ```

3. **Create and Upload:**
   ```bash
   huggingface-cli upload your-username/my-fined-tuned-model ./my_fused_model .
   ```

## 4. Which "Bundle" should I publish?

There are two ways to share your work on platforms like Hugging Face:

### A. Publish the Fused Model (The Large Bundle)
- **What it is:** The full `my_fused_model` folder (~2.5GB).
- **Pros:** Users can download it and run it instantly as a single model.
- **Cons:** Large file size.

### B. Publish the Adapters (The Tiny Bundle - Recommended)
- **What it is:** Just the `adapters/` folder (~22MB).
- **Pros:** Extremely small.
- **Cons:** Users must already have the base Qwen/Qwen2.5-1.5B-Instruct model to use it.
- **How to use:** 
  ```bash
  mlx_lm generate --model Qwen/Qwen2.5-1.5B-Instruct --adapter-path your_username/your_adapter_repo --prompt "..."
  ```

## 5. Best Practices for Publishing
- **Model Card:** Create a `README.md` inside your model folder explaining what data it was trained on.
- **License:** Ensure you include the original license (Qwen2.5 is licensed under Apache 2.0).
- **Quantization:** Since you trained on a 4-bit model, your fused model will also be 4-bit, which is perfect for others to run on their Macs!

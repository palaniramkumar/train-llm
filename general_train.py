import torch
import argparse
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTTrainer, SFTConfig
from datasets import load_dataset
from peft import LoraConfig

def main(args):
    model_id = "Qwen/Qwen2.5-1.5B-Instruct" 
    dataset_path = args.dataset
    output_dir = args.output_dir
    max_steps = args.max_steps

    print(f"Loading Model: {model_id}")
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    tokenizer.pad_token = tokenizer.eos_token

    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        device_map={"": "mps"},
        dtype=torch.float16,
        trust_remote_code=True
    )

    peft_config = LoraConfig(
        r=16,
        lora_alpha=32,
        target_modules=["q_proj", "v_proj"],
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
    )

    def format_data(example):
        return {"text": f"User: {example['prompt']}\nAssistant: {example['completion']}{tokenizer.eos_token}"}
    
    print(f"Loading Dataset: {dataset_path}")
    dataset = load_dataset("json", data_files=dataset_path, split="train")
    dataset = dataset.map(format_data, remove_columns=dataset.column_names)
    
    sft_config = SFTConfig(
        output_dir="./pytorch_model",
        max_steps=max_steps,
        per_device_train_batch_size=1,
        gradient_accumulation_steps=4,
        learning_rate=2e-4,
        logging_steps=1,
        save_strategy="steps",
        save_steps=100,
        max_length=512,
    )
    
    trainer = SFTTrainer(
        model=model,
        train_dataset=dataset,
        peft_config=peft_config,
        args=sft_config,
    )
    
    print(f"Starting Training for {max_steps} steps...")
    trainer.train()
    
    trainer.save_model(output_dir)
    print(f"Model successfully saved to {output_dir}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fine-tune Qwen 1.5B model")
    parser.add_argument("--dataset", type=str, default="data/train_svc_tree.jsonl", help="Path to input JSONL dataset")
    parser.add_argument("--output_dir", type=str, default="./pytorch_final_model", help="Path to save the final model")
    parser.add_argument("--max_steps", type=int, default=500, help="Maximum number of training steps")
    args = parser.parse_args()
    
    main(args)

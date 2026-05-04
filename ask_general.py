import torch
import argparse
from transformers import AutoModelForCausalLM, AutoTokenizer

def ask(model, tokenizer, question):
    prompt = f"User: {question}\nAssistant:"
    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
    
    outputs = model.generate(
        **inputs,
        max_new_tokens=100,
        do_sample=False,
        repetition_penalty=1.1
    )
    
    return tokenizer.decode(outputs[0][inputs['input_ids'].shape[1]:], skip_special_tokens=True)

def main(args):
    print(f"Loading model from {args.model_path}... (this may take a moment)")
    tokenizer = AutoTokenizer.from_pretrained(args.model_path)
    model = AutoModelForCausalLM.from_pretrained(
        args.model_path,
        device_map={"": "mps"},
        torch_dtype=torch.float16,
        trust_remote_code=True
    )
    
    print("\nModel ready! Ask a question about your architecture.")
    while True:
        user_input = input("\nAsk a question (or type 'quit' to exit): ").strip()
        
        # Ignore empty empty inputs (like copy-paste artifacts)
        if not user_input:
            continue
            
        if user_input.lower() in ['quit', 'exit']:
            break
        
        answer = ask(model, tokenizer, user_input)
        print(f"\nAI: {answer}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Query the fine-tuned OMS Model")
    parser.add_argument("--model_path", type=str, default="./pytorch_final_model", help="Path to the trained model directory")
    args = parser.parse_args()
    
    main(args)

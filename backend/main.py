from fastapi import FastAPI
from openai import OpenAI
import os
from dotenv import load_dotenv

# Load environment variables (ensure .env has DASHSCOPE_API_KEY)
load_dotenv()

app = FastAPI(title="SaaS Venture Sandbox API")

# Initialize the client pointing to Qwen's compatible endpoint
client = OpenAI(
    api_key=os.getenv("DASHSCOPE_API_KEY"), 
    base_url="https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
)

@app.get("/")
def read_root():
    return {"message": "SaaS Venture Sandbox Backend is running."}

@app.get("/ping-qwen")
async def ping_qwen():
    try:
        response = client.chat.completions.create(
            model="qwen-plus", # You can upgrade to qwen-max for Track 2/3 later
            messages=[
                {"role": "system", "content": "You are the orchestrator for a multi-agent SaaS simulator."},
                {"role": "user", "content": "Hello Qwen, are you ready to simulate?"}
            ],
            max_tokens=50
        )
        return {
            "status": "success", 
            "model_used": response.model,
            "qwen_response": response.choices[0].message.content
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}
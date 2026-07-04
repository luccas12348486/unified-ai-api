# Python
import requests

API_KEY = "your_api_key_here"
BASE_URL = "https://api.unified-ai.example.com"

# List available models
models = requests.get(f"{BASE_URL}/v1/models", headers={
    "Authorization": f"Bearer {API_KEY}"
}).json()
print("Available models:", [m["id"] for m in models["data"]])

# Chat completion
response = requests.post(f"{BASE_URL}/v1/chat", headers={
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}, json={
    "model": "gpt-4o-mini",
    "messages": [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Explain quantum computing in 3 sentences."}
    ]
})

print(response.json()["choices"][0]["message"]["content"])

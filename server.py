#!/usr/bin/env python3
"""
Unified AI API Server — Single entrypoint for all AI models.
Uses g4f (GPT4Free) for free model access and premium provider routing.

Usage:
    python3 server.py
    # Server starts on http://localhost:1338

    OpenAPI-compatible (same format as OpenAI's /v1/chat endpoint)
"""

import json
import os
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

# Import g4f if available
try:
    import g4f
    from g4f.client import Client
    G4F_AVAILABLE = True
except ImportError:
    G4F_AVAILABLE = False
    print("⚠️  g4f not installed. Install with: pip install g4f")
    print("   Falling back to simulated mode for demo purposes.")


# Model routing table
MODEL_PROVIDERS = {
    # Free models via g4f
    "gpt-4o-mini": "g4f.Provider.Liaobots",
    "gpt-4": "g4f.Provider.Bing",
    "claude-3-haiku": "g4f.Provider.DeepInfra",
    "claude-3.5-sonnet": "g4f.Provider.Poe",
    "llama-3.3-70b": "g4f.Provider.DeepInfra",
    "mistral": "g4f.Provider.Mistral",
    "mixtral-8x7b": "g4f.Provider.DeepInfra",
    "deepseek": "g4f.Provider.DeepInfra",
    "gemini-1.5-flash": "g4f.Provider.Gemini",
    "qwen-2.5-72b": "g4f.Provider.DeepInfra",
    # Premium (require billing)
    "gpt-4-turbo": "premium",
    "claude-3-opus": "premium",
    "gpt-4o": "premium",
}

# In-memory API key store (in production, use DB)
API_KEYS = {
    "demo-key": {"plan": "starter", "rate_limit": 100},
}

# Rate limiting state
rate_limits = {}


class UnifiedAPIHandler(BaseHTTPRequestHandler):
    
    def _send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
    
    def _get_api_key(self):
        auth = self.headers.get('Authorization', '')
        if auth.startswith('Bearer '):
            return auth[7:]
        return None
    
    def _check_rate_limit(self, api_key):
        if api_key in rate_limits:
            rate_limits[api_key] += 1
        else:
            rate_limits[api_key] = 1
        limit = API_KEYS.get(api_key, {}).get('rate_limit', 10)
        if rate_limits[api_key] > limit:
            return False
        return True
    
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Authorization, Content-Type')
        self.end_headers()
    
    def do_GET(self):
        path = urlparse(self.path).path
        
        if path == '/':
            self._send_json({
                "name": "Unified AI API",
                "version": "1.0.0",
                "description": "Single API endpoint for all AI models",
                "endpoints": {
                    "/v1/models": "List available models",
                    "/v1/chat": "Chat completion endpoint",
                    "/v1/health": "Health check"
                },
                "docs": "https://github.com/luccas12348486/unified-ai-api",
                "contact": "doublecluccas@gmail.com"
            })
        elif path == '/v1/health':
            self._send_json({
                "status": "healthy",
                "g4f_available": G4F_AVAILABLE,
                "models_available": len(MODEL_PROVIDERS),
                "regions": ["global"],
                "version": "1.0.0"
            })
        elif path == '/v1/models':
            models = []
            for name, provider in MODEL_PROVIDERS.items():
                models.append({
                    "id": name,
                    "provider": provider,
                    "created": 1700000000,
                    "object": "model",
                    "owned_by": "unified-ai",
                    "permission": ["free"] if provider != "premium" else ["paid"]
                })
            self._send_json({
                "object": "list",
                "data": models
            })
        else:
            self._send_json({"error": "Not found"}, 404)
    
    def do_POST(self):
        path = urlparse(self.path).path
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length) if content_length > 0 else b'{}'
        
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            self._send_json({"error": "Invalid JSON"}, 400)
            return
        
        if path == '/v1/chat':
            api_key = self._get_api_key()
            
            if not api_key:
                self._send_json({
                    "error": {
                        "message": "Missing API key. Provide it in the Authorization header.",
                        "type": "authentication_error"
                    }
                }, 401)
                return
            
            if api_key not in API_KEYS and api_key != "demo-key":
                self._send_json({
                    "error": {
                        "message": "Invalid API key. Get one by opening a GitHub issue.",
                        "type": "authentication_error"
                    }
                }, 401)
                return
            
            if not self._check_rate_limit(api_key):
                self._send_json({
                    "error": {
                        "message": "Rate limit exceeded. Upgrade your plan.",
                        "type": "rate_limit_error"
                    }
                }, 429)
                return
            
            model = data.get('model', 'gpt-4o-mini')
            messages = data.get('messages', [])
            
            if not messages:
                self._send_json({"error": "messages is required"}, 400)
                return
            
            provider = MODEL_PROVIDERS.get(model, MODEL_PROVIDERS.get('gpt-4o-mini'))
            
            if provider == 'premium':
                self._send_json({
                    "error": {
                        "message": f"Model '{model}' requires a Pro or Enterprise plan. Contact doublecluccas@gmail.com",
                        "type": "plan_upgrade_required"
                    }
                }, 402)
                return
            
            try:
                if G4F_AVAILABLE:
                    client = Client()
                    response = client.chat.completions.create(
                        model=model,
                        messages=messages,
                    )
                    content = response.choices[0].message.content
                else:
                    # Demo/simulation mode
                    content = f"🤖 [SIMULATED] Response from {model}:\n\nYour message: {messages[-1]['content']}\n\nThis is a simulated response. Install g4f for real model access."
                
                self._send_json({
                    "id": f"chatcmpl-{hash(str(data)) & 0xFFFFFFFF:08x}",
                    "object": "chat.completion",
                    "created": 1700000000,
                    "model": model,
                    "choices": [{
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": content
                        },
                        "finish_reason": "stop"
                    }],
                    "usage": {
                        "prompt_tokens": len(str(messages)) // 4,
                        "completion_tokens": len(content) // 4,
                        "total_tokens": (len(str(messages)) + len(content)) // 4
                    }
                })
            except Exception as e:
                self._send_json({
                    "error": {
                        "message": f"Model error: {str(e)}. Try a different model or contact support.",
                        "type": "model_error"
                    }
                }, 500)
        else:
            self._send_json({"error": "Not found"}, 404)
    
    def log_message(self, format, *args):
        """Suppress default logging for cleaner output."""
        pass


def main():
    port = int(os.environ.get('PORT', 1338))
    server = HTTPServer(('0.0.0.0', port), UnifiedAPIHandler)
    
    print(f"""
╔══════════════════════════════════════════════╗
║      🤖 Unified AI API Server               ║
╠══════════════════════════════════════════════╣
║  Endpoint:  http://localhost:{port}/v1/chat  ║
║  Models:    http://localhost:{port}/v1/models ║
║  Health:    http://localhost:{port}/v1/health ║
║  Demo key:  demo-key                         ║
║  g4f:       {'✅ Available' if G4F_AVAILABLE else '❌ Not installed'}                   ║
╚══════════════════════════════════════════════╝
    """)
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.server_close()


if __name__ == '__main__':
    main()

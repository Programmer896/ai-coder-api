from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
import ollama
import json
import re

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

sessions = {}

@app.get("/")
def home():
    return {"message": "Full-Stack AI Coder API", "version": "2.0"}

@app.get("/health")
def health():
    return {"status": "healthy", "model": "qwen2.5-coder:3b"}

def parse_response(text):
    """Separate chat messages from code/project structure"""
    
    # Check if response contains PROJECT_STRUCTURE
    if "PROJECT_STRUCTURE:" in text:
        parts = text.split("PROJECT_STRUCTURE:")
        chat_msg = parts[0].strip()
        project_code = "PROJECT_STRUCTURE:" + parts[1]
        
        return {
            "type": "project",
            "chat_message": chat_msg if chat_msg else "Here's your complete project:",
            "code": project_code
        }
    
    # Check if response contains code blocks
    code_blocks = re.findall(r'```[\w]*\n(.*?)```', text, re.DOTALL)
    
    if code_blocks:
        # Extract text before first code block as chat message
        first_code_pos = text.find('```')
        chat_msg = text[:first_code_pos].strip()
        
        # Combine all code blocks
        all_code = '\n\n'.join(code_blocks)
        
        return {
            "type": "code",
            "chat_message": chat_msg if chat_msg else "Here's the code:",
            "code": all_code
        }
    
    # No code found, it's just a chat message
    return {
        "type": "chat",
        "chat_message": text,
        "code": ""
    }

@app.websocket("/ws/chat")
async def chat(websocket: WebSocket):
    await websocket.accept()
    session_id = "default"
    
    try:
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            prompt = data.get("prompt", "")
            
            # Get conversation history
            history = sessions.get(session_id, [])
            
            # Build context with better prompting
            context = ""
            if history:
                recent = history[-2:]  # Last 2 exchanges
                for h in recent:
                    context += f"User: {h['prompt']}\nAssistant: {h['response'][:200]}...\n\n"
            
            # Enhanced system prompt for full-stack development
            system_prompt = """You are an expert full-stack developer specializing in React Native, Node.js, FastAPI, and complete project generation.

When asked to create an app or project:
1. Start with PROJECT_STRUCTURE: showing the folder/file tree
2. Then provide complete, working code for each file
3. Include package.json or requirements.txt
4. Make sure all code is production-ready
5. Add comments where helpful

Format your response like this:
PROJECT_STRUCTURE:
app-name/
├── file1.js
├── file2.py
└── folder/
    └── file3.js

FILE: file1.js
```javascript
// Complete working code here
```

FILE: file2.py
```python
# Complete working code here
```
"""
            
            full_prompt = f"{system_prompt}\n\n{context}User: {prompt}\nAssistant:"
            
            # Send "thinking" status
            await websocket.send_json({
                "type": "thinking",
                "message": "Generating your project..."
            })
            
            # Generate response
            try:
                response = ollama.chat(
                    model='qwen2.5-coder:3b',
                    messages=[{'role': 'user', 'content': full_prompt}]
                )
                
                full_response = response['message']['content']
                
                # Parse the response
                parsed = parse_response(full_response)
                
                # Save to history
                if session_id not in sessions:
                    sessions[session_id] = []
                sessions[session_id].append({
                    "prompt": prompt,
                    "response": full_response
                })
                
                # Send parsed response
                await websocket.send_json({
                    "type": "complete",
                    "response_type": parsed["type"],
                    "chat_message": parsed["chat_message"],
                    "code": parsed["code"],
                    "status": "success"
                })
                
            except Exception as e:
                await websocket.send_json({
                    "type": "error",
                    "message": f"Error: {str(e)}"
                })
            
    except Exception as e:
        print(f"WebSocket error: {e}")

if __name__ == "__main__":
    import uvicorn
    print("\n" + "="*60)
    print("🚀 Full-Stack AI Coder API")
    print("="*60)
    print("📍 Local: http://localhost:8000")
    print("📚 Docs: http://localhost:8000/docs")
    print("🎯 Ready for cloud deployment")
    print("="*60 + "\n")
    uvicorn.run(app, host="0.0.0.0", port=8000)
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import ollama
from agentic import available_functions, tools_schema, system_prompt
import mysql.connector
from fastapi.responses import StreamingResponse
import json

app = FastAPI(title="Agentic AI API")

# Enable CORS so your React frontend can talk to the backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    message: str

DB_CONFIG = {
    "host": "localhost",
    "user": "root",          # Change to your MySQL user
    "password": "0000",  # Change to your MySQL password
    "database": "AgenticAI_Rayan"
}

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)

def fetch_full_history():
    """Retrieves the entire chat history from MySQL to feed the LLM context."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT role, content, tool_name FROM chat_history ORDER BY id ASC")
    rows = cursor.fetchall()
    
    # Always inject the system prompt as the first message
    messages = [{"role": "system", "content": system_prompt}]
    
    for row in rows:
        msg = {"role": row["role"], "content": row["content"]}
        if row["tool_name"]:
            msg["name"] = row["tool_name"]
        messages.append(msg)
        
    cursor.close()
    conn.close()
    return messages

def save_message(role: str, content: str, tool_name: str = None):
    """Saves a single message or tool output into the MySQL database."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO chat_history (role, content, tool_name) VALUES (%s, %s, %s)",
        (role, content, tool_name)
    )
    conn.commit()
    cursor.close()
    conn.close()

@app.get("/history")
async def get_chat_history():
    """Fetches the chat history to populate the frontend on reload."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        # Fetch everything in chronological order
        cursor.execute("SELECT role, content, tool_name FROM chat_history ORDER BY id ASC")
        rows = cursor.fetchall()
        
        frontend_messages = []
        for row in rows:
            if row['role'] == 'user':
                frontend_messages.append({"sender": "user", "text": row['content']})
            elif row['role'] == 'assistant':
                frontend_messages.append({"sender": "agent", "text": row['content'], "logs": []})
            elif row['role'] == 'tool':
                # Format tool outputs so you can visually review past operations
                frontend_messages.append({
                    "sender": "agent", 
                    "text": f"⚙️ Tool Output [{row['tool_name']}]:\n{row['content']}", 
                    "logs": [row['tool_name']]
                })
                
        cursor.close()
        conn.close()
        return {"history": frontend_messages}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/chat")
async def chat_with_agent(request: ChatRequest):
    # 1. Save user message to MySQL
    save_message("user", request.message)
    
    async def event_generator():
        # 2. Fetch history inside the generator
        chat_history = fetch_full_history()
        
        try:
            while True:
                # Request a streaming response from Ollama
                response_stream = ollama.chat(
                    model='qwen2.5:32b',
                    messages=chat_history,
                    tools=tools_schema,
                    options={'temperature': 0.0},
                    stream=True
                )
                
                full_content = ""
                tool_calls = []
                
                # Parse the stream as it arrives
                for chunk in response_stream:
                    msg = chunk.get('message', {})
                    
                    # If the model is outputting conversational text, stream it to React
                    if msg.get('content'):
                        token = msg['content']
                        full_content += token
                        # Yield the token formatted as a Server-Sent Event (SSE)
                        yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"
                    
                    # If the model decides to use a tool, Ollama packages it here
                    if msg.get('tool_calls'):
                        tool_calls = msg['tool_calls']
                        
                # 3. Stream finished. Check if it was a tool call or final text
                if tool_calls:
                    # Log the agent's tool request to history
                    chat_history.append({"role": "assistant", "content": full_content, "tool_calls": tool_calls})
                    
                    # Execute each requested tool
                    for tc in tool_calls:
                        func_name = tc['function']['name']
                        args = tc['function']['arguments']
                        
                        # Send a log event to React so the UI shows the action chip!
                        yield f"data: {json.dumps({'type': 'log', 'content': func_name})}\n\n"
                        
                        func_to_call = available_functions.get(func_name)
                        result = func_to_call(**args) if func_to_call else f"Error: Tool '{func_name}' is not defined."
                        
                        # Save the tool's result to MySQL and local memory
                        save_message("tool", str(result), tool_name=func_name)
                        chat_history.append({"role": "tool", "content": str(result), "name": func_name})
                        
                    # Loop automatically continues to send the tool results back to Ollama!
                else:
                    # 4. No tool calls? The agent is done talking.
                    if full_content:
                        save_message("assistant", full_content)
                    
                    # Tell React to close the connection
                    yield f"data: {json.dumps({'type': 'done'})}\n\n"
                    break
                    
        except Exception as e:
            yield f"data: {json.dumps({'type': 'token', 'content': f'\\n\\n[Server Error: {str(e)}]'})}\n\n"

    # Return the generator wrapped in a FastAPI StreamingResponse
    return StreamingResponse(event_generator(), media_type="text/event-stream")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=True)
import React, { useState, useRef, useEffect } from 'react';
import './App.css';

export default function App() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef(null);

  // 1. Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  // 2. Fetch history on page load
  useEffect(() => {
    const fetchHistory = async () => {
      try {
        const res = await fetch('http://127.0.0.1:8000/history');
        const data = await res.json();
        
        // If we have database history, overwrite the default greeting
        if (data.history && data.history.length > 0) {
          setMessages(data.history);
        }
      } catch (err) {
        console.error("Failed to load history:", err);
      }
    };
    
    fetchHistory();
  }, []); // The empty array ensures this only runs once when the app starts

  const handleSend = async (textToSend) => {
    const prompt = textToSend || input;
    if (!prompt.trim() || loading) return;

    // 1. Add user prompt to chat
    const userMessage = { sender: 'user', text: prompt };
    setMessages((prev) => [...prev, userMessage]);
    setInput('');
    setLoading(true);

    // 2. Add an initial placeholder for the agent
    setMessages((prev) => [...prev, { sender: 'agent', text: '', logs: [] }]);

    try {
      const res = await fetch('http://127.0.0.1:8000/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: prompt })
      });

      if (!res.ok) throw new Error(`Server returned ${res.status}`);

      const reader = res.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split('\n\n');
        buffer = parts.pop();

        for (const part of parts) {
          if (part.startsWith('data: ')) {
            try {
              const data = JSON.parse(part.slice(6));

              if (data.type === 'token') {
                // Immutable update: Creates a brand-new object so React cannot duplicate tokens
                setMessages((prev) => {
                  const lastIdx = prev.length - 1;
                  const targetMsg = prev[lastIdx];
                  if (!targetMsg || targetMsg.sender !== 'agent') return prev;

                  const updatedMsg = {
                    ...targetMsg,
                    text: targetMsg.text + data.content
                  };
                  return [...prev.slice(0, lastIdx), updatedMsg];
                });
              } else if (data.type === 'log') {
                // Immutable update for tool chips
                setMessages((prev) => {
                  const lastIdx = prev.length - 1;
                  const targetMsg = prev[lastIdx];
                  if (!targetMsg || targetMsg.sender !== 'agent') return prev;

                  const updatedMsg = {
                    ...targetMsg,
                    logs: [...targetMsg.logs, data.content]
                  };
                  return [...prev.slice(0, lastIdx), updatedMsg];
                });
              }
            } catch (err) {
              console.error("Stream parse error:", err);
            }
          }
        }
      }
    } catch (err) {
      setMessages((prev) => {
        const lastIdx = prev.length - 1;
        const updatedMsg = {
          ...prev[lastIdx],
          text: `⚠️ Connection Error: ${err.message}`
        };
        return [...prev.slice(0, lastIdx), updatedMsg];
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app-container">
      <header className="app-header">
        <div className="header-badge">LOCAL AGENT</div>
        <h1>AI Agentic Workspace</h1>
        <p className="status-indicator">
          <span className="status-dot"></span> Qwen2.5:14b • Multi-Tool Enabled
        </p>
        <div className="welcome-banner">
          👋 Hello! I'm your Agentic AI. I can write code, run calculations, manage LibreOffice/Excel tables, create/modify/delete files/folders, and search the live web.
        </div>
      </header>

      <div className="chat-window">
        {messages.map((msg, index) => {
          // Skip rendering if an agent message has neither logs nor text yet
          if (msg.sender === 'agent' && !msg.text && (!msg.logs || msg.logs.length === 0)) {
            return null;
          }

          return (
            <div key={index} className={`message-row ${msg.sender}`}>
              <div className="avatar">
                {msg.sender === 'agent' ? '🤖' : '👤'}
              </div>
              <div className="message-content">
                {msg.logs && msg.logs.length > 0 && (
                  <div className="action-logs">
                    {msg.logs.map((log, i) => (
                      <span key={i} className="log-chip">⚡ {log}</span>
                    ))}
                  </div>
                )}
                {/* Only render the text bubble if there is text content */}
                {msg.text && (
                  <div className="bubble">
                    <pre>{msg.text}</pre>
                  </div>
                )}
              </div>
            </div>
          );
        })}

        {loading && (
          <div className="message-row agent">
            <div className="avatar">🤖</div>
            <div className="message-content">
              <div className="bubble loading-bubble">
                <span className="dot"></span>
                <span className="dot"></span>
                <span className="dot"></span>
              </div>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="quick-prompts">
        <button onClick={() => handleSend("Open the calculator and evaluate 450 * 12")}>
          🧮 Calculator
        </button>
        <button onClick={() => handleSend("Create a table in LibreOffice named danger.odt listing the top 5 dangerous animals and their fatalities")}>
          📄 Create .odt Table
        </button>
        <button onClick={() => handleSend("Search the web for the latest tech news today and summarize it")}>
          🌐 Web Search
        </button>
      </div>

      <form className="input-area" onSubmit={(e) => { e.preventDefault(); handleSend(); }}>
        <input
          type="text"
          placeholder="Command the agent (e.g. create a file, search web, compute math)..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={loading}
        />
        <button type="submit" disabled={loading || !input.trim()}>
          {loading ? 'Thinking...' : 'Send'}
        </button>
      </form>
    </div>
  );
}
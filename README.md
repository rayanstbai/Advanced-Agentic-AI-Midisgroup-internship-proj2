# Agentic AI Workspace

An autonomous, tool-calling AI workspace powered by local LLMs. This project provides a full-stack environment where a local agent can read/write files, generate LibreOffice/Excel tables, execute sandbox Python code, scrape the live web, and maintain long-term memory via a MySQL database.

## 🚀 Features

**Backend & API (Python / FastAPI)**
*   **Zero-Abstraction ReAct Loop:** Custom agentic loop built directly on top of the Ollama API, avoiding heavy frameworks.
*   **Real-Time Token Streaming:** Utilizes Server-Sent Events (SSE) to stream the LLM's thought process and text generation instantly to the client.
*   **Dynamic Tool Calling:** Native integration for executing file system operations, math calculations, web searches, and dynamic document generation.
*   **Security Guardrails:** Built-in path validation to prevent the agent from accessing or modifying restricted system files or its own source code.

**Database (MySQL)**
*   **Persistent Memory:** Logs every user prompt, agent response, and tool execution into a local MySQL database, providing the model with continuous context across reloads.

**Frontend (React.js / Vite)**
*   **Real-Time Typewriter UI:** Consumes SSE streams to render text token-by-token with zero perceived latency.
*   **Action Logs:** Visually renders "tool execution chips" so users can see exactly when the agent triggers an external function.
*   **Dark-Mode Dashboard:** A sleek, developer-focused interface designed for local workspace management.

### 🧰 Agentic Operations & Tools
The agent is equipped with a suite of dynamic tools it can autonomously trigger based on the user's prompt:

*   **File & Folder Management:** Create, update, and delete files and directories on the local machine (strictly protected by path-validation guardrails to prevent unauthorized access).
*   **Document Generation:** Native capability to read, parse, and generate multi-column data tables in both LibreOffice (`.odt`) and Microsoft Excel (`.xlsx`) formats.
*   **Live Web Access:** Bypasses LLM knowledge cutoffs using `web_search` for real-time DuckDuckGo queries, and `scrape_webpage` to extract full, cleaned text from URLs.
*   **Dynamic Code Execution:** Features a sandboxed Python code executor. For complex logic, data sorting, or advanced math, the agent will write its own temporary Python script, execute it, read the terminal output, and use that data in its response.
*   **System Calculator:** Evaluates mathematical expressions and seamlessly interfaces with the host machine's UI to open the native GNOME calculator.

---

## 🛠️ Prerequisites
*   [Python 3.10+](https://www.python.org/)
*   [Node.js](https://nodejs.org/)
*   [MySQL Server](https://dev.mysql.com/downloads/installer/)
*   [Ollama](https://ollama.com/)

---

## ⚙️ Local Setup Instructions

### 1. Pull the Local LLM
Ensure Ollama is running, then pull the required Qwen model (32-parameter version for advanced tool-calling accuracy):
```bash
ollama run qwen2.5:32b
```

### 2. Database Setup (MySQL)

Log into your MySQL terminal and execute the following SQL commands to create the database and the persistent memory table:
SQL

CREATE DATABASE AgenticAI_Rayan;
USE AgenticAI_Rayan;

CREATE TABLE chat_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    role VARCHAR(50) NOT NULL,
    content TEXT,
    tool_name VARCHAR(100) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

(Note: Ensure you update the DB_CONFIG dictionary inside server.py with your local MySQL username and password).

### 3. Backend Setup

Navigate to the root directory, activate a virtual environment, and install the dependencies:
Bash

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows use: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Launch the FastAPI Server
python3 server.py

The API will start running on http://127.0.0.1:8000.

### 4. Frontend Setup

Open a new terminal window, navigate to the frontend directory, and start the Vite development server:
Bash

cd frontend
npm install
npm run dev

The React interface will be available at http://localhost:5173.
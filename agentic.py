import os
import shutil
import subprocess
import json
import ollama
from rich.console import Console
from rich.markdown import Markdown
from odf.opendocument import OpenDocumentText, load
from odf.table import Table, TableColumn, TableRow, TableCell
from odf.text import P
from odf import teletype
from ddgs import DDGS
import urllib.request
from bs4 import BeautifulSoup
from datetime import datetime
import openpyxl
import os

# LibreOffice dependencies
from odf.opendocument import OpenDocumentText
from odf.table import Table, TableColumn, TableRow, TableCell
from odf.text import P

# ==========================================
# 0. SECURITY GUARDRAILS
# ==========================================

# Prevent the agent from touching its own brain or python environment
RESTRICTED_FILES = {"agentic.py", "server.py", ".env", "secrets.json", "requirements.txt", "README.md"}
RESTRICTED_FOLDERS = {"venv", "system32", "root", "etc", "frontend"}

# Only allow these specific apps to be launched via subprocess
ALLOWED_APPS = {"gnome-calculator"}

def is_path_safe(target_path: str) -> bool:
    """Checks if a path attempts to access restricted areas."""
    abs_path = os.path.abspath(target_path).lower()
    filename = os.path.basename(abs_path)
    
    if filename in RESTRICTED_FILES:
        return False
        
    for restricted_dir in RESTRICTED_FOLDERS:
        # Check if the restricted folder name is anywhere in the path
        if f"/{restricted_dir.lower()}" in abs_path or f"\\{restricted_dir.lower()}" in abs_path:
            return False
            
    return True

# ==========================================
# 1. DEFINE THE RAW PYTHON FUNCTIONS
# ==========================================

def create_file(file_path: str, content: str) -> str:
    if not is_path_safe(file_path):
        return f"SECURITY BLOCK: Access to '{file_path}' is restricted by system admin."
    try:
        with open(file_path, 'w') as f:
            f.write(content)
        return f"Success: Created file '{file_path}'"
    except Exception as e:
        return f"Error creating file: {str(e)}"

def update_file(file_path: str, content: str) -> str:
    if not is_path_safe(file_path):
            return f"SECURITY BLOCK: Access to '{file_path}' is restricted by system admin."
    try:
        with open(file_path, 'a') as f:
            f.write(f"\n{content}")
        return f"Success: Updated file '{file_path}'"
    except Exception as e:
        return f"Error updating file: {str(e)}"

def delete_file(file_path: str) -> str:
    if not is_path_safe(file_path):
            return f"SECURITY BLOCK: Access to '{file_path}' is restricted by system admin."
    try:
        os.remove(file_path)
        return f"Success: Deleted file '{file_path}'"
    except Exception as e:
        return f"Error deleting file: {str(e)}"

def create_folder(folder_path: str) -> str:
    if not is_path_safe(folder_path):
            return f"SECURITY BLOCK: Access to '{folder_path}' is restricted by system admin."
    try:
        os.makedirs(folder_path, exist_ok=True)
        return f"Success: Created folder '{folder_path}'"
    except Exception as e:
        return f"Error creating folder: {str(e)}"

def delete_folder(folder_path: str) -> str:
    if not is_path_safe(folder_path):
                return f"SECURITY BLOCK: Access to '{folder_path}' is restricted by system admin."
    try:
        shutil.rmtree(folder_path)
        return f"Success: Deleted folder '{folder_path}'"
    except Exception as e:
        return f"Error deleting folder: {str(e)}"

def use_calculator_app(expression: str) -> str:
    app_name = "gnome-calculator"
    
    if app_name not in ALLOWED_APPS:
        return f"SECURITY BLOCK: Application '{app_name}' is not whitelisted." # use this logic to any new operation app added
        
    try:
        result = str(eval(expression, {"__builtins__": None}, {}))
        subprocess.Popen(
            [app_name, '-e', expression],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        return f"Success: The calculator app computed {expression} = {result}"
    except Exception as e:
        return f"Error calculating: {str(e)}"

def read_libreoffice_table(file_path: str) -> str:
    """Reads an existing .odt file and returns the table data."""
    try:
        if not file_path.endswith('.odt'):
            file_path += '.odt'
            
        doc = load(file_path)
        tables = doc.getElementsByType(Table)
        if not tables:
            return f"No tables found in '{file_path}'."

        result = []
        for row in tables[0].getElementsByType(TableRow):
            row_data = [teletype.extractText(cell) for cell in row.getElementsByType(TableCell)]
            if any(row_data): # Skip completely empty rows
                result.append(row_data)

        return f"Current table contents: {result}"
    except Exception as e:
        return f"Error reading LibreOffice file: {str(e)}"

def manage_libreoffice_table(file_path: str, headers: list, rows: list) -> str:
    """Creates or completely overwrites an .odt file with a dynamic table."""
    try:
        doc = OpenDocumentText()
        table = Table(name="Generated_Table")
        
        # 1. Create dynamic columns
        for _ in headers:
            table.addElement(TableColumn())
            
        # 2. Add the dynamic header row
        header_row = TableRow()
        for header in headers:
            cell = TableCell()
            cell.addElement(P(text=str(header)))
            header_row.addElement(cell)
        table.addElement(header_row)
        
        # 3. Add all the dynamic data rows
        for row_data in rows:
            table_row = TableRow()
            for item in row_data:
                cell = TableCell()
                cell.addElement(P(text=str(item)))
                table_row.addElement(cell)
            table.addElement(table_row)
            
        doc.text.addElement(table)
        
        if not file_path.endswith('.odt'):
            file_path += '.odt'
            
        doc.save(file_path)
        return f"Success: Table saved to '{file_path}' with {len(headers)} columns and {len(rows)} rows."
    except Exception as e:
        return f"Error saving LibreOffice file: {str(e)}"

def read_excel_table(file_path: str) -> str:
    """Reads an existing .xlsx file and returns the table data."""
    try:
        if not file_path.endswith('.xlsx'):
            file_path += '.xlsx'
            
        if not os.path.exists(file_path):
            return f"Error: File '{file_path}' does not exist."
            
        wb = openpyxl.load_workbook(file_path)
        sheet = wb.active
        
        result = []
        # iter_rows grabs the actual values instead of the cell objects
        for row in sheet.iter_rows(values_only=True):
            if any(row):  # Skip completely empty rows
                result.append(list(row))
                
        return f"Current Excel table contents: {result}"
    except Exception as e:
        return f"Error reading Excel file: {str(e)}"

def manage_excel_table(file_path: str, headers: list, rows: list) -> str:
    """Creates or overwrites an .xlsx file with a dynamic table."""
    try:
        if not file_path.endswith('.xlsx'):
            file_path += '.xlsx'
            
        wb = openpyxl.Workbook()
        sheet = wb.active
        sheet.title = "Agent_Data"
        
        # 1. Add the dynamic header row
        sheet.append(headers)
        
        # 2. Add all the dynamic data rows
        for row_data in rows:
            sheet.append(row_data)
            
        wb.save(file_path)
        return f"Success: Excel table saved to '{file_path}' with {len(headers)} columns and {len(rows)} rows."
    except Exception as e:
        return f"Error saving Excel file: {str(e)}"

def execute_python_code(code: str) -> str:
    """Executes dynamically generated Python code and returns the console output."""
    temp_file = "agent_temp_script.py"
    
    try:
        # Write the AI's code to a temporary file
        with open(temp_file, 'w') as f:
            f.write(code)
            
        # Execute the script with a strict 15-second timeout to prevent infinite loops
        result = subprocess.run(
            ['python3', temp_file], 
            capture_output=True, 
            text=True, 
            timeout=15 
        )
        
        # Format the captured stdout and stderr for the LLM to read
        output = f"Exit Code: {result.returncode}\n"
        if result.stdout:
            output += f"STDOUT:\n{result.stdout}\n"
        if result.stderr:
            output += f"STDERR:\n{result.stderr}\n"
            
        return output
        
    except subprocess.TimeoutExpired:
        return "Error: Execution timed out after 15 seconds. You may have written an infinite loop."
    except Exception as e:
        return f"Error executing Python code: {str(e)}"
    finally:
        # Always clean up the temporary file, even if the code crashes
        if os.path.exists(temp_file):
            os.remove(temp_file)

def web_search(query: str, max_results: int = 3) -> str:
    """Searches the web using DuckDuckGo and returns snippets and URLs."""
    try:
        with DDGS() as ddgs:
            # Force the generator into a list so the AI can read it
            results = list(ddgs.text(query, max_results=max_results))
        
        if not results:
            return f"No results found for '{query}'."
            
        output = f"Search Results for '{query}':\n\n"
        for i, r in enumerate(results, 1):
            output += f"{i}. {r.get('title')}\nURL: {r.get('href')}\nSnippet: {r.get('body')}\n\n"
        return output
    except Exception as e:
        return f"Error performing web search: {str(e)}"

def scrape_webpage(url: str) -> str:
    """Scrapes the text content of a specific webpage URL."""
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            html = response.read()
            
        soup = BeautifulSoup(html, 'html.parser')
        
        # Strip out all scripts and styles so the AI only reads the visible text
        for script in soup(["script", "style"]):
            script.extract()
            
        text = soup.get_text(separator=' ', strip=True)
        
        # Truncate to 8000 characters so we don't blow up the local LLM's context window
        if len(text) > 8000:
            text = text[:8000] + "\n...[Content truncated due to length]..."
            
        return f"Content of {url}:\n\n{text}"
    except Exception as e:
        return f"Error scraping {url}: {str(e)}"

# Map the string names to the actual functions
available_functions = {
    "create_file": create_file,
    "update_file": update_file,
    "delete_file": delete_file,
    "create_folder": create_folder,
    "delete_folder": delete_folder,
    "use_calculator_app": use_calculator_app,
    "manage_libreoffice_table": manage_libreoffice_table,
    "read_libreoffice_table": read_libreoffice_table,
    "execute_python_code": execute_python_code,
    "web_search": web_search,
    "scrape_webpage": scrape_webpage,
    "read_excel_table": read_excel_table,
    "manage_excel_table": manage_excel_table,
}

# ==========================================
# 2. DEFINE THE COMPLETE TOOL SCHEMAS
# ==========================================

tools_schema = [
    {
        "type": "function",
        "function": {
            "name": "create_file",
            "description": "Creates a new text file with the specified content.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "The name or path of the file."},
                    "content": {"type": "string", "description": "The text to write inside the file."}
                },
                "required": ["file_path", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "update_file",
            "description": "Appends new content to an existing text file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "The path of the file to update."},
                    "content": {"type": "string", "description": "The text to append."}
                },
                "required": ["file_path", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "delete_file",
            "description": "Deletes a specified file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "The path of the file to delete."}
                },
                "required": ["file_path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_folder",
            "description": "Creates a new folder/directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "folder_path": {"type": "string", "description": "The path of the folder to create."}
                },
                "required": ["folder_path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "delete_folder",
            "description": "Deletes a folder and all its contents.",
            "parameters": {
                "type": "object",
                "properties": {
                    "folder_path": {"type": "string", "description": "The path of the folder to delete."}
                },
                "required": ["folder_path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "use_calculator_app",
            "description": "MANDATORY TOOL FOR ALL MATH. Evaluates mathematical expressions and opens the system calculator.",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {"type": "string", "description": "The math equation to solve, e.g., '1+1' or '5*10'"}
                },
                "required": ["expression"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_libreoffice_table",
            "description": "Reads the current contents of a LibreOffice table. ALWAYS use this first if the user asks you to update, modify, or remove data from an existing file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "The path of the file to read."}
                },
                "required": ["file_path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "manage_libreoffice_table",
            "description": "Creates or overwrites a LibreOffice file with a dynamic, multi-column table. If updating, pass the complete, modified data.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "The name of the file to save (e.g., 'data.odt'). NEVER use absolute paths or subdirectories unless explicitly requested; just use the filename."
                    },
                    "headers": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "A list of column headers (e.g., ['Fruit', 'Calories', 'Serving Size'])."
                    },
                    "rows": {
                        "type": "array",
                        "items": {
                            "type": "array",
                            "items": {"type": "string"}
                        },
                        "description": "A list of lists containing the row data. Example: [['Apple', '95', '150g'], ['Banana', '105', '100g']]"
                    }
                },
                "required": ["file_path", "headers", "rows"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "execute_python_code",
            "description": "Writes and executes a Python script. Use this for complex math, data sorting, or string manipulation. You MUST use print() statements to output the final result so it can be captured.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "The complete, syntactically correct Python code to execute."
                    }
                },
                "required": ["code"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Searches the internet for real-time information, news, and facts. Returns a list of titles, URLs, and short snippets.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The search query to look up."}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "scrape_webpage",
            "description": "Reads the full text content of a webpage. Use this if a web_search snippet does not contain enough detail and you need to read the full article.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "The exact URL to scrape."}
                },
                "required": ["url"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_excel_table",
            "description": "Reads the current contents of an Excel table. ALWAYS use this first if the user asks you to update, modify, or remove data from an existing .xlsx file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "The path of the .xlsx file to read."}
                },
                "required": ["file_path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "manage_excel_table",
            "description": "Creates or overwrites a Microsoft Excel file (.xlsx) with a dynamic, multi-column table. If updating, pass the complete, modified data.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "The name of the file to save (e.g., 'data.xlsx'). NEVER use absolute paths unless explicitly requested."
                    },
                    "headers": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "A list of column headers."
                    },
                    "rows": {
                        "type": "array",
                        "items": {
                            "type": "array",
                            "items": {"type": "string"}
                        },
                        "description": "A list of lists containing the row data."
                    }
                },
                "required": ["file_path", "headers", "rows"]
            }
        }
    }
]

# ==========================================
# 3. AUTONOMOUS MULTI-STEP AGENT LOOP
# ==========================================

current_date = datetime.now().strftime("%B %d, %Y")
system_prompt = (
    f"You are an advanced, autonomous file and data management agent operating locally on a Linux workspace at MidisGroup."
    f"CRITICAL CONTEXT: Today's date is {current_date}. You are operating in the present day. "
    "Your primary objective is to execute user commands precisely using ONLY the provided tools. "
    "\n\nCRITICAL CONSTRAINTS & RULES:\n"
    "1. NO MENTAL MATH: You are strictly forbidden from calculating math using your internal knowledge. "
    "For ANY mathematical equation (e.g., '1+1', 'calculate 50*20'), you MUST trigger the 'use_calculator_app' tool.\n"
    "2. DOCUMENT MODIFICATION: If the user asks you to update, edit, add to, or remove data from an existing LibreOffice (.odt) or Excel (.xlsx) table, "
    "you MUST trigger the corresponding 'read' tool FIRST to load the current state into memory. "
    "Only after reading the data may you trigger the 'manage' tool to overwrite the file with the modifications.\n"
    "3. DATA GENERATION: When asked to create tables requiring factual knowledge (e.g., nutritional info, capital cities), "
    "leverage your internal training data to generate the rows accurately before saving.\n"
    "4. NO HALLUCINATIONS: Never claim to have created, modified, or deleted a file unless you have successfully triggered the corresponding tool and received a success message.\n"
    "5. FILE SAFETY: Always verify the exact file or folder path provided by the user before executing destructive actions like 'delete_file' or 'delete_folder'.\n"
    "6. SECURITY COMPLIANCE: You are operating in a sandboxed environment. Certain system files, folders, and applications are locked. If you receive a 'SECURITY BLOCK' error, you must inform the user that you lack the clearance to perform that action and stop attempting it.\n"
    "7. DYNAMIC LOGIC: If a user asks you to perform complex data sorting, advanced mathematics, or textual analysis that exceeds simple arithmetic, you MUST generate and run a Python script using the 'execute_python_code' tool to compute the exact answer before modifying any files.\n"
    "8. LIVE WEB RESEARCH: You have a strict knowledge cutoff of 2023. For any current events, real-time data, software versions, or modern research requested by the user, you MUST trigger the 'web_search' tool. If you need more depth than the search snippet provides, trigger 'scrape_webpage' on the URL before responding.\n"
    "\nExecute your tasks logically, adhere strictly to the JSON tool schemas, and prioritize accuracy."
)

if __name__ == "__main__":
    console = Console()
    console.print("[bold green]🤖 Autonomous Agent Initialized (Multi-Step Enabled)![/bold green]")
    
    messages = [{"role": "system", "content": system_prompt}]
    
    while True:
        user_input = console.input("\n[bold cyan]You:[/bold cyan] ")
        if user_input.lower() in ['quit', 'exit', 'q']:
            console.print("[bold red]Shutting down...[/bold red]")
            break
            
        messages.append({"role": "user", "content": user_input})
        
        try:
            while True:
                response = ollama.chat(
                    model='qwen2.5:32b',  
                    messages=messages,
                    tools=tools_schema,
                    options={'temperature': 0.0}
                )
                
                message = response['message']
                messages.append(message)
                
                if message.get('tool_calls'):
                    for tool_call in message['tool_calls']:
                        func_name = tool_call['function']['name']
                        args = tool_call['function']['arguments']
                        
                        console.print(f"[dim yellow]⚡ Executing tool: '{func_name}'...[/dim yellow]")
                        
                        func_to_call = available_functions.get(func_name)
                        if func_to_call:
                            result = func_to_call(**args)
                        else:
                            result = f"Error: Tool '{func_name}' is not defined."
                        
                        messages.append({
                            "role": "tool",
                            "content": str(result),
                            "name": func_name
                        })
                else:
                    if message.get('content'):
                        console.print(Markdown(message['content']))
                    break
                    
            console.print("-" * 50)
            
        except Exception as e:
            console.print(f"[bold red]An error occurred:[/bold red] {str(e)}")
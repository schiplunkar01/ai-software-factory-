import json
import nbformat
from typing import Dict
from core.llm import call_gemini
from core.prompts import DEVELOPER_SYSTEM_PROMPT, CODE_UPDATE_PROMPT

def parse_notebook(notebook_content: str) -> str:
    """
    Reads raw notebook JSON and extracts only code cells.
    """
    try:
        nb = nbformat.reads(notebook_content, as_version=4)
        code_cells = []
        
        for cell in nb.cells:
            if cell.cell_type == 'code':
                # Filter out obvious magic commands (like %pip install) if desired
                source = cell.source
                if not source.strip().startswith("!"): 
                    code_cells.append(source)
        
        return "\n\n# --- NEW CELL ---\n".join(code_cells)
    except Exception as e:
        return f"Error parsing notebook: {e}"

def generate_app_code(raw_notebook_bytes: bytes, user_instruction: str) -> Dict[str, str]:
    """
    1. Parses the notebook.
    2. Sends it to Gemini with the System Prompt.
    3. Returns a dictionary of files (filename -> content).
    """
    # 1. Decode and Parse
    notebook_str = raw_notebook_bytes.decode('utf-8')
    cleaned_code = parse_notebook(notebook_str)
    
    # 2. Construct Prompt
    full_prompt = f"""
    {DEVELOPER_SYSTEM_PROMPT}
    
    === USER INSTRUCTION ===
    {user_instruction}
    
    === INPUT NOTEBOOK CODE ===
    {cleaned_code}
    """
    
    print(f"--- 🤖 Developer Agent: Generating Code... ---")
    
    # 3. Call LLM
    response_text = call_gemini(full_prompt)
    
    # 4. Clean and Parse JSON
    # LLMs often wrap JSON in ```json blocks. We remove them.
    cleaned_json_str = response_text.replace("```json", "").replace("```", "").strip()
    
    try:
        files_dict = json.loads(cleaned_json_str)
        return files_dict
    except json.JSONDecodeError:
        # Fallback: simple text return or retry logic could go here
        print("❌ JSON Parsing Failed. Raw output:")
        print(cleaned_json_str)
        return {"error.txt": "Failed to generate valid JSON. Check logs."}

def update_app_code(current_files: Dict[str, str], user_instruction: str) -> Dict[str, str]:
    """
    Iterative update function for Refinement Phase.
    """
    full_prompt = f"""
    {CODE_UPDATE_PROMPT}
    
    === CURRENT CODE ===
    {json.dumps(current_files, indent=2)}
    
    === USER FEEDBACK ===
    {user_instruction}
    """
    
    print(f"--- 🤖 Developer Agent: Updating Code... ---")
    response_text = call_gemini(full_prompt)
    cleaned_json_str = response_text.replace("```json", "").replace("```", "").strip()
    
    try:
        return json.loads(cleaned_json_str)
    except json.JSONDecodeError:
        return current_files # Return original on error to be safe
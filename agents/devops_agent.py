import os
from typing import TypedDict, Optional
from langgraph.graph import StateGraph, END

# Import your custom tools
from core.gcp_manager import GCPManager
from core.git_manager import GitManager
from core.llm import call_gemini

# --- 1. State Definition ---
class DevOpsState(TypedDict):
    # Inputs
    repo_url: str
    github_token: str
    gcp_project: str
    code_files: dict
    
    # Internal State
    attempt_count: int
    max_retries: int
    image_url: Optional[str]
    deployed_url: Optional[str]
    last_error: Optional[str]
    fix_command: Optional[str]
    status: str  # 'working', 'success', 'failed'

# --- 2. The Nodes (Steps) ---

def commit_node(state: DevOpsState):
    """Step 1: Commit the generated code to Git."""
    print("--- 💾 Node: Committing Code ---")
    
    # Initialize GitManager
    git = GitManager(state['repo_url'], state['github_token'])
    
    try:
        git.setup_workspace()
        git.switch_branch("ai-deploy-branch") # Keep main safe
        git.commit_and_push(state['code_files'], "AI Auto-Commit: Application Code")
        return {"status": "working"} # Continue
    except Exception as e:
        return {"status": "failed", "last_error": f"Git Error: {str(e)}"}
    finally:
        git.cleanup()

def build_deploy_node(state: DevOpsState):
    """Step 2: Build container and deploy to Cloud Run."""
    print(f"--- 🚀 Node: Build & Deploy (Attempt {state['attempt_count'] + 1}) ---")
    
    gcp = GCPManager(project_id=state['gcp_project'])
    
    # A. Build (Only needed if we don't have an image yet, simplified for demo)
    # Ideally, we trigger a build only if code changed, but here we rebuild to be safe.
    # Note: In a real app, you'd likely clone the repo in Cloud Build. 
    # Here we assume a 'gcloud builds submit' from local temp or similar trigger.
    # For this agent, let's assume the Git Commit triggers a Cloud Build Trigger,
    # OR we use the GCPManager to submit the local files.
    
    # *Self-Correction Implementation*: 
    # Since we don't have the files locally in this node (GitManager cleaned up),
    # The robust way is to tell Cloud Build to build FROM THE GIT REPO.
    
    # Simplified for the Agent Loop: We focus on the 'Deploy' command failure.
    # Let's assume the image exists or we use source-based deployment.
    
    service_name = "ai-generated-app"
    # Using source deploy for simplicity (gcloud run deploy --source .)
    # In production, you'd split Build vs Deploy.
    
    # Let's try to deploy the image (assuming previous step or CI/CD built it)
    # OR simpler: We just try to deploy. If image missing, that's an error the AI fixes!
    
    success, url, err = gcp.deploy_run_service(service_name, "gcr.io/my-project/my-app")
    
    if success:
        return {"status": "success", "deployed_url": url}
    else:
        return {
            "status": "error", 
            "last_error": err, 
            "attempt_count": state['attempt_count'] + 1
        }

def analyze_node(state: DevOpsState):
    """Step 3: Ask AI why the deployment failed."""
    print("--- 🧠 Node: Analyzing Error ---")
    
    error_msg = state['last_error']
    
    prompt = f"""
    You are a Google Cloud DevOps Expert. 
    The deployment failed with this error:
    "{error_msg}"
    
    Determine the specific 'gcloud' command needed to fix this.
    Common fixes: enabling APIs, adding IAM bindings, increasing quotas.
    
    OUTPUT ONLY THE GCLOUD COMMAND. NO MARKDOWN. NO EXPLANATION.
    """
    
    fix_cmd = call_gemini(prompt).strip()
    print(f"💡 AI Suggests Fix: {fix_cmd}")
    
    return {"fix_command": fix_cmd}

def execute_fix_node(state: DevOpsState):
    """Step 4: Run the fix command."""
    print("--- 🛠️ Node: Applying Fix ---")
    
    gcp = GCPManager(project_id=state['gcp_project'])
    success, out, err = gcp.apply_fix_command(state['fix_command'])
    
    if success:
        print("✅ Fix applied successfully.")
        return {} # State remains, loop back to deploy
    else:
        print(f"❌ Fix failed: {err}")
        # If the fix itself fails, we might be in trouble. 
        # For now, we count it as a retry and loop back, eventually hitting max_retries.
        return {}

# --- 3. The Graph Logic (Edges) ---

def router(state: DevOpsState):
    """Decides where to go next."""
    if state['status'] == "success":
        return "end"
    if state['status'] == "failed": # Critical non-recoverable error
        return "end"
    if state['status'] == "error":
        if state['attempt_count'] >= state['max_retries']:
            return "end" # Give up
        return "analyze"
    
    return "deploy" # Default next step

# --- 4. Build the Graph ---

workflow = StateGraph(DevOpsState)

workflow.add_node("commit", commit_node)
workflow.add_node("deploy", build_deploy_node)
workflow.add_node("analyze", analyze_node)
workflow.add_node("fix", execute_fix_node)

workflow.set_entry_point("commit")

workflow.add_edge("commit", "deploy")
workflow.add_conditional_edges(
    "deploy",
    router,
    {
        "end": END,
        "analyze": "analyze",
        "deploy": "deploy" # shouldn't happen based on logic but required for completeness
    }
)
workflow.add_edge("analyze", "fix")
workflow.add_edge("fix", "deploy") # <--- The Loop Back

# Compile
devops_app = workflow.compile()

# --- 5. Helper Function to Run It ---
def run_devops_pipeline(repo_url, token, project, code_files):
    initial_state = {
        "repo_url": repo_url,
        "github_token": token,
        "gcp_project": project,
        "code_files": code_files,
        "attempt_count": 0,
        "max_retries": 3,
        "status": "start",
        "last_error": None,
        "fix_command": None,
        "deployed_url": None,
        "image_url": None
    }
    
    # Run the graph
    final_state = devops_app.invoke(initial_state)
    return final_state
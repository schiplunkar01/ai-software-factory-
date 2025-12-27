import os
import shutil
import uuid
from git import Repo, Actor
from datetime import datetime

class GitManager:
    def __init__(self, repo_url: str, token: str, workspace_root="temp_workspace"):
        """
        repo_url: Standard HTTPS URL (e.g., https://github.com/user/my-app.git)
        token: GitHub Personal Access Token (PAT)
        workspace_root: Local folder to store cloned repos
        """
        self.repo_url = repo_url
        self.token = token
        self.workspace_root = workspace_root
        
        # Insert token into URL for authentication
        # Converts https://github.com... -> https://oauth2:TOKEN@github.com...
        if "https://" in repo_url:
            self.auth_repo_url = repo_url.replace("https://", f"https://oauth2:{token}@")
        else:
            raise ValueError("Repo URL must start with https://")

    def setup_workspace(self):
        """Creates a unique temporary directory and clones the repo there."""
        # Use a unique ID so multiple user sessions don't overwrite each other
        session_id = str(uuid.uuid4())[:8]
        self.local_path = os.path.join(self.workspace_root, f"session_{session_id}")
        
        if os.path.exists(self.local_path):
            shutil.rmtree(self.local_path)
        
        print(f"📂 Cloning {self.repo_url} into {self.local_path}...")
        self.repo = Repo.clone_from(self.auth_repo_url, self.local_path)
        
        # Configure the 'git user' for this session
        with self.repo.config_writer() as git_config:
            git_config.set_value('user', 'email', 'ai-agent@factory.local')
            git_config.set_value('user', 'name', 'AI Developer Agent')
            
        return self.local_path

    def switch_branch(self, branch_name="dev-branch"):
        """Checks out a branch, creating it if it doesn't exist."""
        # Check if branch exists remotely
        try:
            self.repo.git.checkout(branch_name)
        except:
            # Create new orphan branch or switch off main
            print(f"🌿 Creating new branch: {branch_name}")
            self.repo.git.checkout("-b", branch_name)

    def commit_and_push(self, file_map: dict, commit_message: str):
        """
        Writes the AI-generated code to the disk, commits, and pushes.
        
        file_map: Dict where Key=Filename, Value=Code Content
        """
        if not self.repo:
            raise Exception("Workspace not set up. Call setup_workspace() first.")

        # 1. Write files to the local disk
        for filename, content in file_map.items():
            full_path = os.path.join(self.local_path, filename)
            
            # Ensure subdirectories exist (e.g., if filename is "src/main.py")
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            
            with open(full_path, "w") as f:
                f.write(content)
        
        # 2. Add all changes
        self.repo.git.add(A=True) # equivalent to `git add .`
        
        # 3. Commit
        if self.repo.is_dirty():
            print(f"💾 Committing: {commit_message}")
            self.repo.index.commit(commit_message)
            
            # 4. Push
            origin = self.repo.remote(name='origin')
            current_branch = self.repo.active_branch.name
            print(f"🚀 Pushing to origin/{current_branch}...")
            origin.push(current_branch)
            return True
        else:
            print("⚠️ No changes detected to commit.")
            return False

    def cleanup(self):
        """Removes the local folder to save space."""
        if os.path.exists(self.local_path):
            shutil.rmtree(self.local_path)
            print(f"🧹 Cleaned up {self.local_path}")

# --- Example Usage (for testing) ---
if __name__ == "__main__":
    # Load secrets from env for safety
    # TOKEN = os.environ.get("GITHUB_TOKEN")
    # manager = GitManager("https://github.com/your/repo.git", TOKEN)
    # manager.setup_workspace()
    # manager.switch_branch("ai-feature-1")
    # manager.commit_and_push({"main.py": "print('Hello AI')"}, "Initial AI Commit")
    # manager.cleanup()
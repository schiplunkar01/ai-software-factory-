# In app.py

import streamlit as st
from agents.devops_agent import run_devops_pipeline
import os

# ... inside the "deploying" state ...

if st.button("Start Deployment"):
    with st.spinner("🤖 Agents are working..."):
        
        # Get secrets from env or inputs
        token = os.environ.get("GITHUB_TOKEN")
        
        # RUN THE PIPELINE
        result = run_devops_pipeline(
            repo_url=st.session_state.repo_url,
            token=token,
            project=st.session_state.gcp_project,
            code_files=st.session_state.generated_code
        )
        
        if result['status'] == 'success':
            st.success("Deployment Complete!")
            st.session_state.deployed_url = result['deployed_url']
            st.session_state.app_state = "live"
            st.rerun()
        else:
            st.error(f"Deployment Failed after retries.")
            st.code(result['last_error'])
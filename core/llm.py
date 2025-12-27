import google.generativeai as genai
import os

# Configure your API key
genai.configure(api_key=os.environ.get("AIzaSyCW0luJf8IK8abh0ILhJvuPREymakTKAkw"))

def call_gemini(prompt: str):
    """Simple wrapper to get text response from Gemini."""
    model = genai.GenerativeModel('gemini-1.5-pro-latest')
    response = model.generate_content(prompt)
    return response.text
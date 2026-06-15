import json
import requests
import re


class LLMClient:
    def __init__(self, config):
        self.url = config['system']['ollama_url']
        self.model = config['system']['llm_model']

    def generate(self, prompt, json_mode=False):
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False
        }
        if json_mode:
            payload["format"] = "json"

        try:
            response = requests.post(self.url, json=payload, timeout=120)
            if response.status_code == 200:
                return response.json().get("response", "")
            return f"Error: {response.status_code}"
        except Exception as e:
            return f"Error: {str(e)}"

    def parse_json(self, text):
        try:
            if "```json" in text:
                match = re.search(r'```json\s*(\{.*?\})\s*```', text, re.DOTALL)
                json_str = match.group(1) if match else text
            elif "{" in text:
                match = re.search(r'(\{.*?\})', text, re.DOTALL)
                json_str = match.group(1) if match else text
            else:
                json_str = text
            return json.loads(json_str)
        except Exception:
            return None

import re


class RouterAgent:
    def __init__(self, llm, prompt_template):
        self.llm = llm
        self.template = prompt_template

    def get_weights(self, query):
        prompt = f"{self.template}\nZapytanie: {query}"
        response = self.llm.generate(prompt, json_mode=True)
        data = self.llm.parse_json(response)

        if data and "es" in data and "qdrant" in data:
            return data, "AI Router"

        has_nums = bool(re.search(r'\d+', query))
        has_acronyms = bool(re.search(r'\b[A-ZŚĆĘŁŃÓŻŹ]{2,}\b', query))
        if has_nums or has_acronyms:
            return {"es": 0.8, "qdrant": 0.2}, "Regex (Factual)"
        return {"es": 0.4, "qdrant": 0.6}, "Regex (Semantic)"

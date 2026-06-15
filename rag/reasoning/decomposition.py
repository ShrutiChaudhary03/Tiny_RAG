class Decomposer:
    def __init__(self, llm, template):
        self.llm = llm
        self.template = template

    def decompose(self, query):
        prompt = f"{self.template}\nPYTANIE: {query}"
        resp = self.llm.generate(prompt, json_mode=True)
        data = self.llm.parse_json(resp)

        if not data:
            return [query]

        subs = data.get("sub_questions", [])
        if subs:
            return subs
        return [data.get("main_question", query)]

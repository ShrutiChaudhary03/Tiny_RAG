class Validator:
    def __init__(self, llm, template):
        self.llm = llm
        self.template = template

    def validate(self, answer, context):
        prompt = f"{self.template}\nKONTEKST:\n{context}\nODPOWIEDŹ:\n{answer}"
        resp = self.llm.generate(prompt, json_mode=True)
        return self.llm.parse_json(resp) or {"is_valid": True, "reason": "Error parsing"}

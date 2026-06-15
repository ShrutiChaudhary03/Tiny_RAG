class SmartFilter:
    def __init__(self, llm, template):
        self.llm = llm
        self.template = template

    def filter_docs(self, ranked_docs, contents, query, min_tokens=20, max_docs=5):
        kept = []
        rejected = []

        candidates = ranked_docs[:20]

        for doc_id, score in candidates:
            text = contents.get(doc_id, "")

            preview = text[:100].replace("\n", " ") + "..." if len(text) > 100 else text

            if len(text.split()) < min_tokens:
                rejected.append({
                    "id": doc_id,
                    "reason": "Za krótki tekst",
                    "preview": preview
                })
                continue

            prompt = f"{self.template}\nPytanie: {query}\nFragment: {text[:1000]}"
            resp = self.llm.generate(prompt, json_mode=True)
            decision = self.llm.parse_json(resp) or {}

            if decision.get("is_relevant", False):
                kept.append({
                    "id": doc_id,
                    "score": score,
                    "preview": preview,
                    "full_text": text
                })
            else:
                rejected.append({
                    "id": doc_id,
                    "reason": decision.get("reason", "Odrzucony przez AI"),
                    "preview": preview
                })

            if len(kept) >= max_docs:
                break

        return kept, rejected

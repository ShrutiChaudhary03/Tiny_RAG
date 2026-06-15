from elasticsearch import Elasticsearch


class ElasticRetriever:
    def __init__(self, url):
        self.client = Elasticsearch(url)

    def search(self, index, query, query_type="general", limit=10):
        body = {"match": {"text": query}}

        if query_type in ["akronim", "id dokumentu"]:
            body = {"query_string": {"query": query}}
        elif query_type == "filtr: autor":
            parts = query.split()
            domain = next((w for w in parts if "." in w and len(w) > 4), None)
            if domain:
                body = {
                    "bool": {
                        "must": {"match": {"text": query}},
                        "filter": {"wildcard": {"domain": f"*{domain}*"}}
                    }
                }

        try:
            res = self.client.search(index=index, body={"query": body, "size": limit})
            return res
        except Exception:
            return {"hits": {"hits": []}}

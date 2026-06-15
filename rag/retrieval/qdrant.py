from qdrant_client import QdrantClient


class QdrantRetriever:
    def __init__(self, url):
        self.client = QdrantClient(url=url)

    def search(self, collection, vector, limit=10):
        try:
            return self.client.search(
                collection_name=collection,
                query_vector=vector,
                limit=limit,
                with_payload=True
            )
        except Exception:
            return []

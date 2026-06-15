import json
import uuid
from elasticsearch import Elasticsearch, helpers
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance
from sentence_transformers import SentenceTransformer
from tqdm import tqdm


class Indexer:
    def __init__(self, config):
        self.es = Elasticsearch(config['system']['es_url'])
        self.qdrant = QdrantClient(url=config['system']['qdrant_url'])
        self.model = SentenceTransformer(config['system']['embedding_model'])
        self.vec_size = self.model.get_sentence_embedding_dimension()

    def index_corpus(self, corpus_path, es_index, qdrant_col):
        if self.es.indices.exists(index=es_index):
            self.es.indices.delete(index=es_index)
        if self.qdrant.collection_exists(qdrant_col):
            self.qdrant.delete_collection(qdrant_col)

        es_settings = {
            "settings": {
                "analysis": {
                    "analyzer": {
                        "morfologik": {
                            "type": "custom",
                            "tokenizer": "standard",
                            "filter": ["morfologik_stem"]
                        }
                    }
                }
            },
            "mappings": {
                "properties": {
                    "text": {"type": "text", "analyzer": "morfologik"},
                    "domain": {"type": "keyword"},
                    "topic": {"type": "keyword"},
                    "id": {"type": "keyword"}
                }
            }
        }
        self.es.indices.create(index=es_index, body=es_settings)

        self.qdrant.create_collection(
            collection_name=qdrant_col,
            vectors_config=VectorParams(size=self.vec_size, distance=Distance.COSINE)
        )

        batch = []
        with open(corpus_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        for line in tqdm(lines, desc=f"Indexing {es_index}"):
            if not line.strip():
                continue
            doc = json.loads(line)
            batch.append(doc)

            if len(batch) >= 100:
                self._push_batch(batch, es_index, qdrant_col)
                batch = []

        if batch:
            self._push_batch(batch, es_index, qdrant_col)

    def _push_batch(self, docs, es_index, qdrant_col):
        texts = [d["text"] for d in docs]
        embeddings = self.model.encode(texts)
        es_actions = []
        points = []

        for i, doc in enumerate(docs):
            uid = str(uuid.uuid5(uuid.NAMESPACE_DNS, str(doc["id"])))
            payload = doc.copy()
            payload["original_id"] = doc["id"]

            es_actions.append({
                "_index": es_index,
                "_id": uid,
                "_source": payload
            })

            points.append(PointStruct(
                id=uid,
                vector=embeddings[i].tolist(),
                payload=payload
            ))

        try:
            helpers.bulk(self.es, es_actions)
        except helpers.BulkIndexError as e:
            pass
        except Exception as e:
            print(f"ES Error: {e}")

        try:
            self.qdrant.upsert(collection_name=qdrant_col, points=points)
        except Exception as e:
            print(f"Qdrant Error: {e}")

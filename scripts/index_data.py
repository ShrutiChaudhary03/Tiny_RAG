import yaml
from rag.indexing import Indexer

with open("config/config.yaml") as f:
    cfg = yaml.safe_load(f)
idx = Indexer(cfg)

print("Indexing Small Corpus...")
idx.index_corpus("corpuses/articles_30.jsonl", "articles_hybrid_30", "articles_semantic_30")

print("Indexing Large Corpus...")
idx.index_corpus("corpuses/culturax_pl_clean_10k_reach.jsonl", "culturax_hybrid_10k", "culturax_semantic_10k")

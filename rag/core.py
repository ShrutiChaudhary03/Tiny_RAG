import json
import os
from datetime import datetime
from sentence_transformers import SentenceTransformer
from rag.llm import LLMClient
from rag.retrieval.elastic import ElasticRetriever
from rag.retrieval.qdrant import QdrantRetriever
from rag.retrieval.router import RouterAgent
from rag.retrieval.fusion import weighted_rrf
from rag.reasoning.decomposition import Decomposer
from rag.reasoning.filtering import SmartFilter
from rag.reasoning.validation import Validator


class TinyRAG:
    def __init__(self, config, prompts):
        self.config = config
        self.prompts = prompts
        self.llm = LLMClient(config)
        self.embedder = SentenceTransformer(config['system']['embedding_model'], device="cpu")

        self.es = ElasticRetriever(config['system']['es_url'])
        self.qdrant = QdrantRetriever(config['system']['qdrant_url'])

        self.router = RouterAgent(self.llm, prompts['router'])
        self.decomposer = Decomposer(self.llm, prompts['decomposition'])
        self.filter = SmartFilter(self.llm, prompts['relevance'])
        self.validator = Validator(self.llm, prompts['validation'])

        self.mem_path = config['memory']['file']
        os.makedirs(os.path.dirname(self.mem_path), exist_ok=True)
        if not os.path.exists(self.mem_path):
            with open(self.mem_path, 'w') as f:
                json.dump([], f)

    def query(self, user_input, query_type="general", corpus="small", mode="standard"):
        idx_conf = self.config['indices'][corpus]
        es_idx = idx_conf['es']
        q_col = idx_conf['qdrant']

        queries = self.decomposer.decompose(user_input)

        agg_docs = {}
        router_logs = []

        for sub_q in queries:
            weights, logic = self.router.get_weights(sub_q)
            router_logs.append({"query": sub_q, "weights": weights, "logic": logic})

            vec = self.embedder.encode(sub_q).tolist()
            q_res = self.qdrant.search(q_col, vec, limit=self.config['search']['retrieval_limit'])
            es_res = self.es.search(es_idx, sub_q, query_type, limit=self.config['search']['retrieval_limit'])

            ranked, cont, meta = weighted_rrf(q_res, es_res, weights, limit=self.config['search']['fusion_limit'])

            for did, score in ranked:
                if did not in agg_docs:
                    agg_docs[did] = {"score": score, "content": cont[did], "meta": meta[did]}

        candidates = sorted([(k, v['score']) for k, v in agg_docs.items()], key=lambda x: x[1], reverse=True)
        all_cont = {k: v['content'] for k, v in agg_docs.items()}
        all_meta = {k: v['meta'] for k, v in agg_docs.items()}

        kept_docs_info, rejected_docs_info = self.filter.filter_docs(
            candidates, all_cont, user_input, max_docs=self.config['search']['final_context_limit']
        )

        kept_ids_scores = [(d['id'], d['score']) for d in kept_docs_info]
        context_str = self._build_context(kept_ids_scores, all_cont, all_meta)

        gen_prompt = f"{self.prompts['generation']}\nKONTEKST:\n{context_str}\nPYTANIE:\n{user_input}\nODPOWIEDŹ:"
        answer = self.llm.generate(gen_prompt)

        saved = False
        reason = ""
        val_status = "Not checked"

        if not kept_docs_info:
            saved = True
            reason = "Brak dokumentów"
            if "nie wiem" not in answer.lower():
                answer = "Nie wiem (Brak dokumentów)."

        elif "nie wiem" in answer.lower()[:20]:
            saved = True
            reason = "Model nie wie"
        else:
            val_res = self.validator.validate(answer, context_str)
            if not val_res.get("is_valid", True):
                if mode == "safe":
                    retry_prompt = f"{gen_prompt}\nUWAGA: Popraw odpowiedź. Powód odrzucenia: {val_res.get('reason')}"
                    answer = self.llm.generate(retry_prompt)
                    val_retry = self.validator.validate(answer, context_str)
                    if val_retry.get("is_valid", True):
                        val_status = "Recovered"
                    else:
                        val_status = "Failed"
                        saved = True
                        reason = f"Halucynacja (Safe Mode Failed): {val_retry.get('reason')}"
                        answer = "Nie mogę udzielić bezpiecznej odpowiedzi."
                else:
                    val_status = "Failed"
                    saved = True
                    reason = f"Halucynacja: {val_res.get('reason')}"
                    answer = "Wykryto niespójność z dokumentami."
            else:
                val_status = "Passed"

        if saved:
            self._save_memory(user_input, reason)

        return {
            "query": user_input,
            "queries_executed": queries,
            "router_decisions": router_logs,
            "retrieval_stats": {
                "total_candidates": len(candidates),
                "processed": len(kept_docs_info) + len(rejected_docs_info),
                "kept": len(kept_docs_info),
                "rejected": len(rejected_docs_info)
            },
            "kept_details": kept_docs_info,
            "rejected_details": rejected_docs_info,
            "context_used": context_str,
            "answer": answer,
            "validation": val_status,
            "memory": {"saved": saved, "reason": reason}
        }

    def _build_context(self, docs, contents, metas):
        ctx = ""
        for i, (did, _) in enumerate(docs):
            txt = contents[did]
            src_id = metas[did].get('original_id', did)
            chunks = [txt[i:i+500] for i in range(0, len(txt), 450)]
            for j, chunk in enumerate(chunks):
                ctx += f"\n--- DOKUMENT {i+1} (Frag {j+1}), ID: {src_id} ---\n{chunk}\n"
        return ctx

    def _save_memory(self, query, reason):
        with open(self.mem_path, 'r+') as f:
            data = json.load(f)
            data.append({
                "id": len(data) + 1,
                "query": query,
                "reason": reason,
                "date": str(datetime.now())
            })
            f.seek(0)
            json.dump(data, f, indent=2)

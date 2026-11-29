"""Reranking: Qwen3-Reranker reads question and passage together and rescores the top hits.

A bi-encoder (the dense retriever) embeds question and passage separately and compares two
vectors; a cross-encoder reads both at once, so it can check that the passage actually answers
the question, at the price of one forward pass per pair. The usual compromise: retrieve a pool
of 20 with the hybrid retriever, rerank the pool, keep the top k.

Qwen3-Reranker is a causal LM asked whether the document meets the query; the score is
p("yes") against p("no") on the next token (the format from its model card).
"""

from __future__ import annotations

from rag.retriever import Hit

DEFAULT_RERANKER = "Qwen/Qwen3-Reranker-0.6B"
DEFAULT_RERANK_INSTRUCTION = (
    "Given a question from someone buying a home in Spain to rent it out, judge whether the "
    "passage answers it."
)
# the instruction of Qwen3-Reranker's model card; on our gold set it beats the domain one above
GENERIC_RERANK_INSTRUCTION = (
    "Given a web search query, retrieve relevant passages that answer the query"
)
PREFIX = (
    "<|im_start|>system\nJudge whether the Document meets the requirements based on the Query "
    'and the Instruct provided. Note that the answer can only be "yes" or "no".<|im_end|>\n'
    "<|im_start|>user\n"
)
SUFFIX = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


def format_pair(query: str, document: str, instruction: str) -> str:
    return f"<Instruct>: {instruction}\n<Query>: {query}\n<Document>: {document}"


class Reranker:
    def __init__(
        self,
        model_id: str = DEFAULT_RERANKER,
        device: str | None = None,
        instruction: str = DEFAULT_RERANK_INSTRUCTION,
        max_length: int = 1024,
    ):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        dtype = torch.bfloat16 if self.device == "cuda" else torch.float32
        self.model_id, self.instruction, self.max_length = model_id, instruction, max_length
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, padding_side="left")
        self.model = (
            AutoModelForCausalLM.from_pretrained(model_id, dtype=dtype).to(self.device).eval()
        )
        self.yes = self.tokenizer.convert_tokens_to_ids("yes")
        self.no = self.tokenizer.convert_tokens_to_ids("no")
        self.prefix = self.tokenizer.encode(PREFIX, add_special_tokens=False)
        self.suffix = self.tokenizer.encode(SUFFIX, add_special_tokens=False)

    def score(self, query: str, documents: list[str], batch_size: int = 4) -> list[float]:
        """p(yes) for each document, in order."""
        import torch

        scores: list[float] = []
        budget = self.max_length - len(self.prefix) - len(self.suffix)
        for start in range(0, len(documents), batch_size):
            pairs = [
                format_pair(query, d, self.instruction)
                for d in documents[start : start + batch_size]
            ]
            body = self.tokenizer(
                pairs, truncation=True, max_length=budget, add_special_tokens=False
            )
            ids = [self.prefix + x + self.suffix for x in body["input_ids"]]
            batch = self.tokenizer.pad({"input_ids": ids}, return_tensors="pt").to(self.device)
            with torch.no_grad():
                logits = self.model(**batch).logits[:, -1, :]
            pair = torch.stack([logits[:, self.no], logits[:, self.yes]], dim=1).float()
            scores += torch.softmax(pair, dim=1)[:, 1].tolist()
        return scores


def rerank(query: str, hits: list[Hit], reranker, top_k: int) -> list[Hit]:
    """The hits reordered by the reranker's score (which replaces the retriever's)."""
    scores = reranker.score(query, [h.chunk.text for h in hits])
    order = sorted(range(len(hits)), key=lambda i: scores[i], reverse=True)[:top_k]
    return [Hit(hits[i].chunk, scores[i]) for i in order]

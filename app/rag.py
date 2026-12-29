"""Answer customer questions from data/faq.md and data/price_list.md only."""
import re
import zlib
from functools import lru_cache

import numpy as np
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import VectorStore

from app.config import ROOT, setting
from app.llm import ask
from app.prompts import FAQ
from app.schemas import FaqAnswer

TOP_K = 3


class E5Embeddings(Embeddings):
    """multilingual-e5-small, shrunk to 8-bit numbers and run with ONNX, so it needs no PyTorch and little memory.

    The model was trained with "query:" and "passage:" prefixes and works badly without them.
    """
    REPO, REVISION = "Xenova/multilingual-e5-small", "761b726dd34fb83930e26aab4e9ac3899aa1fa78"

    def __init__(self):
        import onnxruntime  # these are only needed for the real model
        from huggingface_hub import hf_hub_download
        from sentencepiece import SentencePieceProcessor
        self.tokenizer = SentencePieceProcessor(
            model_file=hf_hub_download(self.REPO, "sentencepiece.bpe.model", revision=self.REVISION))
        options = onnxruntime.SessionOptions()
        options.enable_cpu_mem_arena = False  # slower by a hair, but gives memory back
        self.model = onnxruntime.InferenceSession(
            hf_hub_download(self.REPO, "onnx/model_quantized.onnx", revision=self.REVISION),
            options, providers=["CPUExecutionProvider"])

    def _embed(self, text: str) -> list[float]:
        # The model numbers its words one higher than the tokenizer file; 0 starts a text, 2 ends it, 3 is "unknown".
        words = [i + 1 if i else 3 for i in self.tokenizer.encode(text.strip())][:510]
        ids = np.array([[0, *words, 2]], dtype=np.int64)
        vectors = self.model.run(None, {"input_ids": ids, "attention_mask": np.ones_like(ids),
                                      "token_type_ids": np.zeros_like(ids)})[0][0]
        average = vectors.mean(axis=0)
        return (average / np.linalg.norm(average)).tolist()

    def embed_documents(self, texts):
        return [self._embed(f"passage: {t}") for t in texts]

    def embed_query(self, text):
        return self._embed(f"query: {text}")


class WordHashEmbeddings(Embeddings):
    """Offline stand-in for tests: texts that share words are close."""

    def embed_query(self, text):
        vector = [0.0] * 512
        for word in re.findall(r"\w+", text.lower()):
            vector[zlib.crc32(word.encode()) % 512] += 1.0
        length = sum(x * x for x in vector) ** 0.5 or 1.0
        return [x / length for x in vector]

    def embed_documents(self, texts):
        return [self.embed_query(t) for t in texts]


def load_passages() -> list[Document]:
    """One passage per "## title" section, because each section answers one question."""
    docs = []
    for name in ("faq.md", "price_list.md"):
        for section in (ROOT / "data" / name).read_text().split("## ")[1:]:
            title, _, body = section.partition("\n")
            docs.append(Document(page_content=f"{title}\n{body.strip()}", metadata={"title": title, "file": name}))
    return docs


@lru_cache
def index() -> VectorStore:
    embeddings = WordHashEmbeddings() if setting("EMBEDDINGS", "e5") == "fake" else E5Embeddings()
    return FAISS.from_documents(load_passages(), embeddings)


def answer(question: str, fault: bool = False) -> tuple[str | None, str]:
    """Return (answer, source), or (None, why there is no answer)."""
    found = index().as_retriever(search_kwargs={"k": TOP_K}).invoke(question)
    passages = "\n\n".join(f"Title: {d.page_content}" for d in found)
    # With low effort the model often sent back an empty reply here; medium fixed that.
    result, error = ask(FAQ, FaqAnswer, {"question": question, "passages": passages}, fault, effort="medium")
    if error:
        return None, f"model failed ({error})"
    if not result.found or not result.answer:
        return None, "not in the FAQ or price list"
    if not is_grounded(result, found):
        return None, "the model's answer was not backed by the FAQ"
    return result.answer, result.source


def is_grounded(result: FaqAnswer, found: list[Document]) -> bool:
    """Do not trust the model's word: its source must be retrieved, and its numbers must be in that text."""
    source = next((d.page_content for d in found if d.metadata["title"] == result.source), None)
    return source is not None and set(re.findall(r"\d+", result.answer)) <= set(re.findall(r"\d+", source))

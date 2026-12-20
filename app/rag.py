"""Pipeline RAG: load -> chunk -> embed -> index -> retrieve -> generate."""
from __future__ import annotations

import glob
import os
import re
import time
from dataclasses import dataclass

import numpy as np

from . import config

LLM_ERROR_TEXT = "Maaf, layanan LLM sedang tidak bisa dihubungi. Coba lagi sebentar lagi."
ABSTAIN_TEXT = "Maaf, saya tidak menemukan informasi tentang itu di dokumen yang saya punya."

SYSTEM_PROMPT = f"""Kamu adalah asisten tanya jawab yang menjawab HANYA berdasarkan konteks yang diberikan.
Aturan:
1. Gunakan hanya informasi di bagian KONTEKS. Jangan memakai pengetahuan di luar konteks.
2. Jika jawabannya tidak ada di konteks, balas persis dengan kalimat ini tanpa tambahan apa pun:
   "{ABSTAIN_TEXT}"
3. Jawab singkat, jelas, dalam bahasa yang sama dengan pertanyaan (default Bahasa Indonesia).
4. Jangan mengarang fakta, angka, atau nama perintah yang tidak ada di konteks."""


@dataclass
class Chunk:
    source: str
    idx: int
    text: str
    page: int | None = None

    @property
    def ref(self) -> str:
        pg = f" hal.{self.page}" if self.page else ""
        return f"{self.source}{pg} #chunk{self.idx}"


@dataclass
class Retrieved:
    chunk: Chunk
    score: float


@dataclass
class Answer:
    question: str
    retrieved: list[Retrieved]
    text: str
    abstained: bool
    sources: list[str]


# ---------- 1. Load ----------
def load_documents(data_dir: str) -> dict[str, list[tuple[int | None, str]]]:
    """Return {nama_file: [(halaman|None, teks), ...]}. Mendukung .md, .txt, .pdf."""
    docs: dict[str, list[tuple[int | None, str]]] = {}
    for path in sorted(glob.glob(os.path.join(data_dir, "*"))):
        name, ext = os.path.basename(path), os.path.splitext(path)[1].lower()
        if ext in (".md", ".txt"):
            with open(path, encoding="utf-8") as f:
                docs[name] = [(None, f.read())]
        elif ext == ".pdf":
            from pypdf import PdfReader

            pages = [(i + 1, (pg.extract_text() or "")) for i, pg in enumerate(PdfReader(path).pages)]
            docs[name] = [(n, t) for n, t in pages if t.strip()]
    if not docs:
        raise FileNotFoundError(f"Tidak ada dokumen (.md/.txt/.pdf) di {data_dir}")
    return docs


# ---------- 2. Chunk ----------
def _tail_overlap(text: str, overlap: int) -> str:
    if overlap <= 0 or len(text) <= overlap:
        return ""
    tail = text[-overlap:]
    sp = tail.find(" ")
    return tail[sp + 1 :] if sp != -1 else tail


def chunk_text(text: str, size: int, overlap: int) -> list[str]:
    """Gabungkan paragraf/kalimat sampai ~size karakter, dengan overlap antar chunk."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    pieces: list[str] = []
    for p in paragraphs:  # paragraf terlalu panjang -> pecah per kalimat
        if len(p) <= size:
            pieces.append(p)
        else:
            pieces.extend(s.strip() for s in re.split(r"(?<=[.!?])\s+", p) if s.strip())

    chunks: list[str] = []
    cur = ""
    for piece in pieces:
        if cur and len(cur) + len(piece) + 1 > size:
            chunks.append(cur)
            cur = (_tail_overlap(cur, overlap) + " " + piece).strip()
        else:
            cur = (cur + "\n" + piece).strip() if cur else piece
    if cur:
        chunks.append(cur)
    return chunks


def build_chunks(docs: dict[str, list[tuple[int | None, str]]]) -> list[Chunk]:
    out = []
    for name, pages in docs.items():
        i = 0
        for page, text in pages:
            text = re.sub(r"[ \t]+", " ", text)
            for t in chunk_text(text, config.CHUNK_SIZE, config.CHUNK_OVERLAP):
                out.append(Chunk(source=name, idx=i, text=t, page=page))
                i += 1
    return out


# ---------- 3. Embed + Index ----------
class LocalEmbedder:
    """Embedding lokal (ONNX, tanpa API): paraphrase-multilingual-MiniLM-L12-v2."""

    def __init__(self, model_name: str | None = None, cache_dir: str | None = None):
        from fastembed import TextEmbedding

        self.model = TextEmbedding(model_name or config.EMBED_MODEL, cache_dir=cache_dir or config.EMBED_CACHE)

    def __call__(self, texts: list[str]) -> np.ndarray:
        return np.array(list(self.model.embed(texts)), dtype=np.float32)


class RAGAssistant:
    def __init__(self, client, model: str, embed_fn):
        self.client = client  # klien OpenAI-compatible (OpenRouter) atau AzureOpenAI
        self.model = model
        self.embed_fn = embed_fn
        self.chunks: list[Chunk] = []
        self.matrix: np.ndarray | None = None
        self.sleep = True

    def _embed(self, texts: list[str]) -> np.ndarray:
        m = np.asarray(self.embed_fn(texts), dtype=np.float32)
        return m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)  # dot = cosine

    def index(self, data_dir: str | None = None) -> int:
        docs = load_documents(data_dir or config.DATA_DIR)
        self.chunks = build_chunks(docs)
        self.matrix = self._embed([c.text for c in self.chunks])
        return len(self.chunks)

    # ---------- 4. Retrieve ----------
    def retrieve(self, question: str, k: int | None = None) -> list[Retrieved]:
        q = self._embed([question])[0]
        scores = self.matrix @ q
        top = np.argsort(-scores)[: k or config.TOP_K]
        return [Retrieved(self.chunks[i], float(scores[i])) for i in top]

    # ---------- 5. Generate ----------
    def answer(self, question: str) -> Answer:
        retrieved = self.retrieve(question)
        # Gerbang abstain #1: retrieval terlalu lemah -> jangan panggil LLM sama sekali.
        if not retrieved or retrieved[0].score < config.MIN_SCORE:
            return Answer(question, retrieved, ABSTAIN_TEXT, True, [])

        context = "\n\n".join(f"[{r.chunk.ref}]\n{r.chunk.text}" for r in retrieved)
        user_msg = f"KONTEKS:\n{context}\n\nPERTANYAAN: {question}"
        text = self._call_llm(user_msg)
        if text is None:  # LLM gagal total (mis. model gratis kena rate limit) -> gagal dengan sopan
            return Answer(question, retrieved, LLM_ERROR_TEXT, True, [])
        # Gerbang abstain #2: LLM sendiri menyatakan tidak ada di konteks.
        abstained = ABSTAIN_TEXT.lower()[:30] in text.lower()
        sources = [] if abstained else sorted({r.chunk.ref for r in retrieved})
        return Answer(question, retrieved, text, abstained, sources)

    def _call_llm(self, user_msg: str, retries: int = 3) -> str | None:
        for attempt in range(retries):
            try:
                resp = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_msg},
                    ],
                )
                text = (resp.choices[0].message.content or "").strip()
                if text:
                    return text
            except Exception as e:  # rate limit / model gratis tidak tersedia, dll.
                print(f"[llm] percobaan {attempt + 1}/{retries} gagal: {type(e).__name__}: {str(e)[:120]}")
            time.sleep(2 * (attempt + 1) if self.sleep else 0)
        return None

"""CLI: interaktif, satu pertanyaan (--ask), atau demo 4 test (--demo)."""
from __future__ import annotations

import argparse
import json
import os

from . import config

TESTS = [
    ("1. Direct input", "Apa itu RAG dan untuk apa dipakai?"),
    ("2. Paraphrased", "Kenapa LLM bisa dibuat tidak ngarang jawaban kalau pakai dokumen sendiri?"),
    ("3. Bagian dokumen lain", "Gimana urutan perintah untuk mengunggah image ke Docker Hub?"),
    ("4. Out-of-scope", "Siapa presiden pertama Indonesia dan kapan beliau lahir?"),
]


def build_assistant(settings: dict):
    from openai import AzureOpenAI, OpenAI

    from .rag import LocalEmbedder, RAGAssistant

    if settings["mode"] == "azure":
        client = AzureOpenAI(azure_endpoint=settings["endpoint"], api_key=settings["api_key"],
                             api_version=settings["api_version"])
    else:
        client = OpenAI(base_url=settings["base_url"], api_key=settings["api_key"])
    print("[init] memuat model embedding lokal ...")
    bot = RAGAssistant(client, settings["model"], LocalEmbedder())
    n = bot.index()
    print(f"[index] {n} chunk dari {len(set(c.source for c in bot.chunks))} dokumen siap. LLM: {settings['mode']}/{settings['model']} "
          f"(chunk_size={config.CHUNK_SIZE}, overlap={config.CHUNK_OVERLAP}, top_k={config.TOP_K}, min_score={config.MIN_SCORE})")
    return bot


def load_tests():
    """Pertanyaan demo bisa diganti lewat data/demo_questions.json: [["judul","pertanyaan"], ...]"""
    path = os.path.join(config.DATA_DIR, "demo_questions.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return [tuple(x) for x in json.load(f)]
    return TESTS


def show(ans, show_chunks=True):
    print(f"\nPertanyaan : {ans.question}")
    if show_chunks:
        print("--- Intermediate: Top-k chunk hasil retrieval ---")
        for r in ans.retrieved:
            preview = r.chunk.text.replace("\n", " ")
            print(f"  score={r.score:.3f}  [{r.chunk.ref}]  {preview[:110]}...")
    from .rag import LLM_ERROR_TEXT

    status = "ERROR LLM" if ans.text == LLM_ERROR_TEXT else ("ABSTAIN (tidak dijawab)" if ans.abstained else "DIJAWAB")
    print(f"--- Status: {status} ---")
    print(f"Jawaban    : {ans.text}")
    if ans.sources:
        sumber = "; ".join(ans.sources)
        print(f"Sumber     : {sumber}")


def main():
    config.load_dotenv_if_any()
    ap = argparse.ArgumentParser(description="RAG Assistant")
    ap.add_argument("--ask", help="ajukan satu pertanyaan lalu keluar")
    ap.add_argument("--demo", action="store_true", help="jalankan 4 skenario test")
    ap.add_argument("--hide-chunks", action="store_true", help="sembunyikan chunk hasil retrieval")
    args = ap.parse_args()

    settings = config.check_env()
    bot = build_assistant(settings)

    if args.demo:
        for title, q in load_tests():
            print(f"\n========== TEST {title} ==========")
            show(bot.answer(q), not args.hide_chunks)
        return
    if args.ask:
        show(bot.answer(args.ask), not args.hide_chunks)
        return

    print("\nTanya apa saja soal isi dokumen di folder data. Ketik 'exit' untuk keluar.")
    while True:
        try:
            q = input("\nKamu > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if q.lower() in {"exit", "quit", "keluar"}:
            break
        if q:
            show(bot.answer(q), not args.hide_chunks)


if __name__ == "__main__":
    main()

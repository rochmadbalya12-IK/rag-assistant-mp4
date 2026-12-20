# Mini Project 4 - RAG Assistant di Docker

Asisten tanya jawab (RAG) berbasis dokumen di folder `data/`.
Pipeline: load (md/txt/pdf) -> chunk (+overlap) -> embedding lokal (paraphrase-multilingual-MiniLM-L12-v2) -> index in-memory (cosine) -> retrieve Top-k -> LLM menjawab HANYA dari konteks.
Jika tidak ada info di dokumen, asisten **abstain** (tidak mengarang). Jawaban menyertakan sumber (file, halaman, chunk).

## Menjalankan dari Docker Hub (tanpa source code)
Buat file `.env` (lihat `.env.example`), lalu:

```bash
docker pull USERNAME/rag-assistant:v1
docker run -it --rm --env-file .env USERNAME/rag-assistant:v1            # interaktif
docker run --rm --env-file .env USERNAME/rag-assistant:v1 --demo         # 4 skenario test
docker run --rm --env-file .env USERNAME/rag-assistant:v1 --ask "Apa itu RAG?"
```

Image tidak berisi API key; pengguna memakai API key miliknya (OpenRouter, atau Azure OpenAI bila ada).

## Environment variable
| Variabel | Keterangan |
|---|---|
| OPENROUTER_API_KEY (atau LLM_API_KEY) | API key OpenRouter |
| LLM_MODEL | default `openrouter/free` |
| AZURE_OPENAI_* | opsional; bila AZURE_OPENAI_ENDPOINT diisi, mode Azure dipakai |
| MIN_SCORE / TOP_K / CHUNK_SIZE / CHUNK_OVERLAP | opsional, tuning retrieval |

## Ganti dataset
Taruh file .pdf/.md/.txt di `data/`, (opsional) buat `data/demo_questions.json` berisi `[["1. Direct","pertanyaan"], ...]`, lalu build ulang.

"""Konfigurasi dari environment variable (JANGAN hardcode API key)."""
import os
import sys


def load_dotenv_if_any() -> None:
    """Dev lokal: baca .env bila ada. Di Docker pakai --env-file."""
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass


def llm_settings() -> dict:
    """Mode default: OpenRouter (OpenAI-compatible). Mode Azure aktif kalau AZURE_OPENAI_ENDPOINT diisi."""
    if os.getenv("AZURE_OPENAI_ENDPOINT"):
        return {
            "mode": "azure",
            "endpoint": os.environ["AZURE_OPENAI_ENDPOINT"],
            "api_key": os.getenv("AZURE_OPENAI_API_KEY", ""),
            "api_version": os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
            "model": os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", ""),
        }
    return {
        "mode": "openrouter",
        "base_url": os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1"),
        "api_key": os.getenv("LLM_API_KEY") or os.getenv("OPENROUTER_API_KEY", ""),
        "model": os.getenv("LLM_MODEL") or os.getenv("OPENROUTER_MODEL", "openrouter/free"),
    }


def check_env() -> dict:
    s = llm_settings()
    missing = []
    if not s["api_key"]:
        missing.append("OPENROUTER_API_KEY (atau LLM_API_KEY)" if s["mode"] == "openrouter" else "AZURE_OPENAI_API_KEY")
    if not s["model"]:
        missing.append("AZURE_OPENAI_CHAT_DEPLOYMENT")
    if missing:
        print("ERROR: environment variable berikut belum di-set:")
        for k in missing:
            print(f"  - {k}")
        print("\nContoh menjalankan container:")
        print("  docker run -it --rm --env-file .env <image>")
        sys.exit(1)
    return s


EMBED_MODEL = os.getenv("EMBED_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
EMBED_CACHE = os.getenv("EMBED_CACHE", "/app/models" if os.path.isdir("/app/models") else None)
DATA_DIR = os.getenv("DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "data"))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "80"))
TOP_K = int(os.getenv("TOP_K", "4"))
# Skor cosine chunk terbaik di bawah ini -> abstain tanpa memanggil LLM.
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.25"))

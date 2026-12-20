# Panduan: build + push Docker image lewat GitHub Actions (tanpa Docker Desktop)

Docker Desktop di laptop tidak dipakai sama sekali. GitHub membangun image, mendorongnya ke Docker Hub,
lalu menguji `docker pull` dari mesin yang bersih dan menjalankan `--demo`.

## 0. (Opsional) Pakai dataset HR dari Mini Project 3
- Salin 5 PDF dari `data\raw` ke folder `data\`.
- Hapus 4 file `.md` di `data\`.
- Ganti isi `data\demo_questions.json` dengan isi `extras\demo_questions_hr.json`.

## 1. (Disarankan) Tes lokal tanpa Docker
```powershell
cd mini-project-4
python -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:OPENROUTER_API_KEY = "isi-key-kamu"
python -m app.main --demo
```
Test 1-3 harus DIJAWAB, test 4 harus ABSTAIN. Atur `$env:MIN_SCORE="0.35"` bila test 4 malah dijawab,
atau `"0.15"` bila test 1-3 malah abstain.

## 2. Siapkan akun
1. Docker Hub: Account settings -> Personal access tokens -> Generate (Read & Write). Salin tokennya.
2. GitHub: buat repository baru `rag-assistant-mp4` (tanpa README).

## 3. Isi Secrets (SEBELUM upload file)
Repo -> Settings -> Secrets and variables -> Actions -> New repository secret:
| Nama | Isi |
|---|---|
| DOCKERHUB_USERNAME | username Docker Hub (huruf kecil) |
| DOCKERHUB_TOKEN | token dari langkah 2.1 |
| OPENROUTER_API_KEY | API key OpenRouter |

## 4. Upload proyek
Halaman repo -> "uploading an existing file" -> drag SEMUA ISI folder `mini-project-4`
(termasuk folder `.github`) -> Commit changes ke branch `main`.
Pastikan tidak ada file `.env` yang ikut.

## 5. Pantau
Tab Actions -> workflow "Build, push, and verify Docker image". Dua job harus hijau (sekitar 5-10 menit).
- Gagal di verify pada `docker pull` = repository Docker Hub masih Private. Ubah ke Public, lalu
  Actions -> Run workflow -> centang `verify_only`.
- Test LLM menampilkan "ERROR LLM" = model gratis sedang penuh. Jalankan ulang dengan `verify_only`.

## 6. Bukti dan pengumpulan
- Screenshot job `verify-fresh-pull` (log pull + output demo) dan halaman Summary run tersebut.
- Screenshot Docker Hub tab Tags.
- Kumpulkan ke LMS: https://hub.docker.com/r/USERNAME/rag-assistant

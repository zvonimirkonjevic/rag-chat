# rag-chat

A RAG chatbot over your own documents. Upload PDFs or photos, then ask questions about them: an
agent searches the uploaded documents and answers with references to the files it used.

- **API** (FastAPI): `POST /process` extracts, chunks, embeds and stores documents;
  `POST /chat` answers from them.
- **UI** (Streamlit): login, a chat page and a files page to upload, view and delete
  documents.
- **Storage**: Postgres with pgvector for documents, chunks and embeddings.

Demo recording: [`docs/media/demo.webm`](docs/media/demo.webm) (log in, upload the
Termidor SC label, view the extracted text, ask three questions).

| Files | Extracted text | Chat |
|---|---|---|
| ![Files page](docs/media/files.png) | ![Document dialog](docs/media/document.png) | ![Chat page](docs/media/chat.png) |

## Setup

Both options need an OpenAI API key (embeddings and the chat model) and a login for
the Streamlit app.

1. Create the env file and add your key:

   ```bash
   cp .env.example .env
   # then set OPENAI_API_KEY=sk-... in .env
   ```

2. Create the Streamlit login file. `auth.yaml` is gitignored; the example explains
   every value.

   ```bash
   cp services/streamlit_app/auth.example.yaml services/streamlit_app/auth.yaml
   # hash a password for it:
   uv run --package streamlit-app python -c "import streamlit_authenticator as s; print(s.Hasher.hash('your-password'))"
   # generate a cookie key:
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```

### Option 1: Docker (recommended)

Requires Docker with Compose.

```bash
make up      # build and start postgres, api and streamlit
make down    # stop, keeping data
make clean   # stop and delete the database volume and built images
```

- Streamlit: http://localhost:8501
- API docs (Swagger): http://localhost:8000/docs

The source folders are mounted into the containers, so code changes reload without
a rebuild. Tables are created on API startup.

### Option 2: Manual installation

Requires [uv](https://docs.astral.sh/uv/) (it installs Python 3.14 if missing) and
Postgres 17 with the [pgvector](https://github.com/pgvector/pgvector) extension.

```bash
# 1. Install all workspace packages into .venv
uv sync --all-packages

# 2. Start Postgres with pgvector (or point the variables below at your own)
docker compose up -d postgres

# 3. Export settings; the apps read the environment, not .env
set -a; source .env; set +a
export POSTGRES_USER=rag_chat POSTGRES_PASSWORD=rag_chat POSTGRES_DB=rag_chat

# 4. Run the API on :8000 (one terminal)
uv run --package api uvicorn main:app --app-dir services/api/src --reload

# 5. Run Streamlit on :8501 (another terminal)
uv run --package streamlit-app streamlit run services/streamlit_app/src/main.py
```

Environment variables:

| Variable | Default | Used by |
|---|---|---|
| `OPENAI_API_KEY` | (required) | API: embeddings and chat model |
| `MODEL_ID` | `openai:gpt-5.6-luna` | API: chat model, in `provider:model` form |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_PORT` | port `5432` | API |
| `POSTGRES_HOST` | `localhost` (`postgres` in Docker) | API, required when `ENV` is not `local` |
| `API_URL` | `http://localhost:8000` | Streamlit |
| `AUTH_CONFIG_PATH` | `services/streamlit_app/auth.yaml` | Streamlit |

### Tests

```bash
uv run --package core pytest packages/core/tests
uv run --package streamlit-app pytest services/streamlit_app/tests
```

## API

Interactive docs at http://localhost:8000/docs. Documents belong to a chat session:
the client generates a `session_id` (a UUID) and sends it with every request. The
responses below are real output from the running app.

### Upload documents: `POST /process`

Multipart form with a `session_id` and up to 10 `files` (PDF, PNG or JPEG, at most
20 MB each).

```bash
curl -X POST http://localhost:8000/process \
  -F session_id=e6491fee-aaef-4b44-8035-454c26202e8b \
  -F "files=@data/invoice_Aaron Bergman_36258.pdf"
```

```json
{"document_ids": ["cf1b6ce6-cf6b-4c3e-9df9-d3d95e8fc80c"]}
```

Validation runs on every file before any processing, so one bad file fails the whole
request and nothing is stored:

```bash
curl -X POST http://localhost:8000/process \
  -F session_id=e6491fee-aaef-4b44-8035-454c26202e8b \
  -F "files=@docker-compose.yml"
```

Response `415 Unsupported Media Type`:

```json
{"error_type": "UnsupportedFileTypeError", "message": "unsupported file type: mime_type=None, allowed=['application/pdf', 'image/jpeg', 'image/png']"}
```

| Status | When |
|---|---|
| `413` | More than 10 files, or a file over 20 MB |
| `415` | Not a PDF, PNG or JPEG (detected from the file's bytes, not its name) |
| `422` | No text could be extracted (for example a blank page) |

### Ask a question: `POST /chat`

The client owns the chat history and sends the whole conversation, ending with the
new user message.

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
        "session_id": "e6491fee-aaef-4b44-8035-454c26202e8b",
        "messages": [
          {"role": "user", "content": "What is the total amount on the invoice and who is it billed to?"}
        ]
      }'
```

```json
{"reply": "The invoice total is **$50.10**, and it is billed to **Aaron Bergman**. [Invoice 36258]\n\n### References\n- `invoice_Aaron Bergman_36258.pdf`"}
```

Photos work the same way. After uploading the receipt photo `data/IMG_9792_.jpeg`
and asking "Which store is this receipt from and what did the avocados and the
strawberries cost?":

```json
{"reply": "The receipt is from **Costco Wholesale, Haggerty warehouse #391** in Livonia, Michigan.\n\n- **Avocados:** $18.xx *(the cents are unclear in the receipt image)*\n- **Strawberries:** **$9.99**\n\n### References\n- `IMG_9792_.jpeg` — receipt store details and item prices."}
```

### List, view and delete documents

```bash
curl "http://localhost:8000/documents?session_id=e6491fee-aaef-4b44-8035-454c26202e8b"
```

```json
[{"id": "cf1b6ce6-cf6b-4c3e-9df9-d3d95e8fc80c", "filename": "invoice_Aaron Bergman_36258.pdf", "mime_type": "application/pdf", "size_bytes": 15813, "created_at": "2026-11-22T21:13:03.175678Z"}]
```

```bash
curl "http://localhost:8000/documents/cf1b6ce6-cf6b-4c3e-9df9-d3d95e8fc80c?session_id=e6491fee-aaef-4b44-8035-454c26202e8b"
```

```json
{"id": "cf1b6ce6-cf6b-4c3e-9df9-d3d95e8fc80c", "filename": "invoice_Aaron Bergman_36258.pdf", "mime_type": "application/pdf", "size_bytes": 15813, "created_at": "2026-11-22T21:13:03.175678Z", "text": "INVOICE\n# 36258\nSuperStore\nBill To:\nAaron Bergman\n..."}
```

A document from another session returns `404`, not `403`, so ids cannot be probed:

```json
{"error_type": "DocumentNotFoundError", "message": "document not found: document_id=cf1b6ce6-cf6b-4c3e-9df9-d3d95e8fc80c"}
```

```bash
curl -X DELETE "http://localhost:8000/documents/cf1b6ce6-cf6b-4c3e-9df9-d3d95e8fc80c?session_id=e6491fee-aaef-4b44-8035-454c26202e8b"
# 204 No Content; the document and its chunks are soft-deleted and no longer searched
```

## Approach

### Processing pipeline

`validate -> extract text -> chunk -> embed -> store`, in `packages/core/src/core/file_processing.py`.

- **Validation by content.** The type comes from the file's magic bytes, because
  extensions and client content types can lie. Limits are checked before any
  expensive work.
- **PyMuPDF for PDFs with a text layer.** Reading the embedded text is exact and
  takes milliseconds: the 32-page Termidor label extracts in about 0.1s.
- **EasyOCR for images and scanned pages.** PNG and JPEG uploads, and PDF pages
  without a text layer, are recognised with EasyOCR on the CPU. Measured on the
  Termidor PDF, OCR took 15 to 18s per page and introduced errors
  ("termiticidelinsecticide", "0.0g%"), so it is only used where there is no text
  to read. Photos are downscaled to 2000px first: the 3024x4032 receipt took 164s
  at full size and 21s downscaled, with the same text.
- **Pluggable processors.** Both sit behind an `OCRProcessor` interface chosen per
  MIME type, and the PDF processor takes the image OCR as a constructor argument,
  so either engine can be swapped (for example Tesseract) without touching the
  pipeline.
- **Recursive character chunking** (1000 characters, 200 overlap) from
  `langchain-text-splitters`, which splits on paragraphs, then lines, then words, so
  chunks keep whole sentences where possible.
- **`text-embedding-3-large`** at its full 3072 dimensions: OpenAI's most accurate
  embedding model, and cheap at this scale. Requests are batched.
- **One transaction per upload.** All files of a request are stored together, so a
  failure leaves nothing half-processed.
- **Synchronous on purpose.** The endpoint is a plain `def`, so the CPU-bound work
  runs in FastAPI's thread pool. A production version would move processing to
  workers behind presigned S3 uploads; see [`docs/notes.md`](docs/notes.md).

### Storage

Postgres with **pgvector** holds sessions, documents (with their full extracted text)
and chunks with embeddings. One database means no separate vector store to run or
keep in sync, and transactions cover documents and their vectors together. Search is
an exact cosine-distance scan over the session's chunks, which is accurate and fast
enough for per-session document sets. Rows are soft-deleted.

### Chat agent

A LangChain agent (`create_agent`) running **`gpt-5.6-luna`** through OpenAI's
Responses API, with one tool, `search_documents`. An agent instead of a fixed
retrieve-then-answer chain lets the model turn a follow-up like "and if it is
swallowed?" into a standalone search query, and search more than once for
multi-part questions.

- **Session isolation.** The tool reads the `session_id` from the run context, not
  from a tool argument, so the model never sees it and cannot be prompted into
  searching another session's documents.
- **Grounded answers.** The system prompt requires searching before answering and
  ends every reply with the documents it used.
- **Stateless API.** The Streamlit app keeps the history and sends it with each
  request, so the API stores no messages.

### Project layout

A uv workspace where each piece works on its own:

```
packages/core            processing pipeline, OCR, agent, database models and CRUD
packages/utils           config and shared exceptions
services/api             FastAPI app (routers + request/response models)
services/streamlit_app   Streamlit UI that talks to the API over HTTP
```

### Known limitations

- OCR is slow on CPU: a phone photo takes 20 to 45s and each scanned PDF page about
  15s, and the upload request waits for it. Workers (see the production notes) or a
  GPU would fix this, and a page limit for scanned PDFs is still missing.
- The Docker image for the API is about 2.4 GB, mostly torch (CPU-only build,
  so no CUDA libraries) and EasyOCR's models baked in at build time.
- Vector-only search can miss exact phrases. In the demo, the answer about golf
  courses misses the label's explicit "DO NOT use on golf course turf" line. Hybrid
  search (full-text plus vectors) and reranking would address this.
- The API has no authentication; login only exists in Streamlit, and knowing a
  `session_id` is enough to read its documents.

[`docs/notes.md`](docs/notes.md) covers these decisions in more depth and what a
production-grade version would look like.

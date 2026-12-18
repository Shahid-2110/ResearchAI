# ResearchAI v2
AI-Based Research Paper Summarizer and Citation Generator — local final-year project.

## What's included
React + TypeScript frontend with redesigned login, registration and workspace.
FastAPI + MongoDB (PyMongo) stores accounts, hashed session tokens and private
analysis records. Local TextRank remains available without an API key;
optional pretrained DistilBART and cloud AI are separate modes. Crossref
retrieves bibliographic metadata and produces citation drafts.

## Prerequisites
Python 3.11 or 3.12, Node.js 22 LTS (or compatible newer version),
MongoDB Community Server running locally or your own authorized MongoDB Atlas
connection. No NVIDIA GPU is required for the initial local mode.

## Windows / VS Code setup
Extract the ZIP, open the ResearchAI folder in VS Code.

1. Start MongoDB. Use your installed MongoDB service (see official Windows
   installation guide), or if Docker Desktop is installed and running,
   from the project root run:
   ```powershell
   docker compose up -d
   ```
   The provided compose file binds MongoDB to localhost and persists data in a
   named volume. It is a development-only unauthenticated database; don't expose
   it publicly. Alternatively use a MongoDB Atlas URI restricted to your
   authorized deployment and place it in the backend .env.

2. Backend terminal, from the project root:
   ```powershell
   cd backend
   py -3.11 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install --upgrade pip
   .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   Copy-Item .env.example .env
   .\.venv\Scripts\python.exe -m pytest -q
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
   If .env already exists, do not overwrite it; edit it instead. Set MONGO_URI
   and MONGO_DB for your own database. Default works for a local server.
   Visit http://127.0.0.1:8000/api/health to confirm connectivity.
   Do not use mongomock for production; tests inject it explicitly.

3. Frontend terminal, from the project root:
   ```powershell
   cd frontend
   npm ci
   npm run dev -- --port 5173 --strictPort
   ```
   Open http://127.0.0.1:5173. Register using a test email and password of at
   least 12 characters, sign in, upload a PDF and use TextRank first.
   Email registration does not send verification email.
   Use the frontend through the Vite proxy; cookie authentication expects
   same-origin requests. Keep both terminals open.

## API integration (optional)
If you have authorized access to an OpenAI API project, configure only
`backend/.env`:
```dotenv
OPENAI_API_KEY=YOUR_AUTHORIZED_KEY
OPENAI_MODEL=gpt-4.1-mini
```
Use a model supported by the Chat Completions API and available in your
authorized project. Restart the backend and refresh the frontend. Cloud AI
mode appears when a key is nonempty; this signals configuration, not a tested
connection. It sends only selected source excerpts with explicit consent.
Do not paste private manuscripts into cloud AI mode without permission.
Never put keys in frontend code, Git, screenshots or chat messages.
A ChatGPT subscription is not an API key or a guarantee of API quota.
Use local TextRank if you have no authorized key.

For local DistilBART, install requirements-ai.txt in the backend virtualenv
and restart. First inference downloads the model. The mode is not tested here.

## Database design
- users: unique normalized email, salted PBKDF2 password hash, user ID.
- sessions: SHA-256 digest of random opaque token, user ID, TTL expiry.
- papers: owner ID, title, candidate DOI, summary, evidence, creation date.
The application automatically creates indexes on registration/login. Each
document query includes the authenticated owner. Sessions use HttpOnly,
SameSite=Strict cookies and expire after eight hours. Sign out revokes the
session. No original PDF bytes are retained.

## Tests
Backend: five test cases pass with mongomock (auth, request header protection,
document ownership, citation mock, cloud AI mock and consent). Frontend:
npm run build passes. Browser end-to-end testing could not run because the
environment had no working Chromium binary. Live MongoDB, Crossref, model
inference and cloud AI calls require verification using your own environment.

## Scope / before any public deployment
Local student prototype, not a production service. For public hosting add HTTPS
(COOKIE_SECURE=true), a same-origin reverse proxy, authentication rate limiting,
email verification, password recovery, monitoring, upload isolation and
a properly authenticated database. Review all dependencies and privacy terms.
The earlier SQLite database is not migrated automatically. Do not overwrite
your original project or database; this release is a separate copy.
Citation output is a basic draft and still requires a DOI; unpublished papers
may not have one. The first-page DOI candidate must be confirmed. No OCR or
independent factual verification. AI can omit or misinterpret findings.

## Official references
- MongoDB Windows: https://www.mongodb.com/docs/manual/tutorial/install-mongodb-on-windows/
- MongoDB PyMongo: https://www.mongodb.com/docs/languages/python/pymongo-driver/current/
- FastAPI: https://fastapi.tiangolo.com/
- Vite: https://vite.dev/
- Crossref: https://www.crossref.org/documentation/retrieve-metadata/rest-api/
- OpenAI API docs: https://platform.openai.com/docs/api-reference/chat
- PyMuPDF licensing: https://pymupdf.readthedocs.io/en/latest/about.html

# BidSutra Background Workers (`workers/`)

Asynchronous processing modules kept inside the modular monolith repository (no Redis required at launch — invoke via cron/managed scheduler and PostgreSQL `job_queue` table until traffic justifies a dedicated broker).

| Directory | Responsibility | Milestone |
|---|---|---|
| `ingestion/` | Invoke enabled source connectors, store raw payloads/hashes, upsert canonical groups | Milestone 3 |
| `extraction/` | Download permitted PDFs, classify doc type, PyMuPDF + Tesseract OCR, LLM structured JSON + validation | Milestone 4 |
| `matching/` | Run deterministic eligibility engine + semantic embeddings for active company profiles | Milestone 4 |
| `amendments/` | Re-check saved/closing-soon tenders, diff versions, create `tender_events`, enqueue alerts | Milestone 5 |
| `notifications/` | Generate daily morning digest emails via Resend with idempotency tracking | Milestone 5 |

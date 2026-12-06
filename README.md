# Mutabiq (مطابق)

**AI-assisted PINT AE e-invoicing compliance for UAE small and medium enterprises.**

Mutabiq ("compliant" in Arabic) turns the invoices a small business already produces (PDFs, scans, phone photos and Excel files, in Arabic, English or both) into validated **PINT AE** e-invoices. It extracts the invoice data, writes it as UBL 2.1 XML, checks it against the official PINT AE 1.0.4 rules and 20 UAE-specific checks, flags duplicates and unusual amounts, and only releases the XML after a person has reviewed and approved it.

**Live demo:** https://mutabiq-8y95.onrender.com
(first visit after a quiet period can take up to a minute while the free server starts)

| | |
|---|---|
| **Author** | Manar Nabeeh Yousef Omar (202311439) |
| **Supervisor** | Dr. Elfadil Abdalla Mohamed Abdalla |
| **Programme** | B.Sc. Information Systems: E-Business Management, Ajman University |
| **Project** | Capstone Project, Fall 2026 |

![Invoice dashboard](docs/report/figures/02_dashboard.png)

---

## Contents

1. [Why Mutabiq](#why-mutabiq)
2. [Features](#features)
3. [How it works](#how-it-works)
4. [Architecture](#architecture)
5. [Validation rules](#validation-rules)
6. [Anomaly detection](#anomaly-detection)
7. [Results](#results)
8. [Getting started](#getting-started)
9. [Configuration](#configuration)
10. [Using the application](#using-the-application)
11. [Testing](#testing)
12. [Reproducing the evaluation](#reproducing-the-evaluation)
13. [Synthetic dataset](#synthetic-dataset)
14. [Project structure](#project-structure)
15. [Security](#security)
16. [Deployment](#deployment)
17. [Limitations and future work](#limitations-and-future-work)
18. [References](#references)

---

## Why Mutabiq

Under Ministerial Decisions No. 243 and 244 of 2025, UAE businesses with annual revenue **below AED 50 million** must issue their B2B invoices as structured e-invoices from **1 July 2027**, sent through an Accredited Service Provider (ASP) in the PINT AE format. PDFs, Word files and scanned images no longer count as e-invoices.

Most SMEs still invoice from Word, Excel or paper, often in Arabic and English. ASPs expect clean structured data, and the official rules report errors in technical language that an accountant can't easily act on. Mutabiq sits between the documents a business has and the data an ASP needs:

- it reads the invoices the business already has, so nothing has to be retyped
- it shows exactly which invoices would fail and why, in plain English or Arabic
- it gives the business a readiness score before the deadline

## Features

- **Upload anything the business already has:** PDF, JPG/PNG (scans and phone photos) and XLSX, several files at once.
- **Bilingual extraction:** Arabic, English and mixed invoices, including Eastern Arabic digits. Uses the Gemini API with a JSON schema; Tesseract OCR is the fallback and Excel files are read directly.
- **Business profile:** trade licence, IBAN, address, payment terms and a product list with HS / service codes, filled in automatically when an invoice doesn't print them.
- **Official validation:** the PINT AE 1.0.4 Schematron rules published by OpenPeppol, run unchanged.
- **20 UAE checks** that explain each problem in one sentence, e.g. *"Total should be 1678.24 + 83.91 = 1762.15, but the invoice shows 1752.15."*
- **Anomaly detection:** duplicate invoices (including a re-scanned copy of an earlier PDF) and unusually large amounts (Isolation Forest).
- **Review queue:** original document next to the extracted fields, errors outlined in red, warnings in amber, correct and re-check in one click.
- **PINT AE UBL 2.1 XML export:** one invoice at a time or all approved invoices as a ZIP.
- **Tax invoices (380) and tax credit notes (381).**
- **Readiness report:** share of valid invoices, most frequent errors, unusual activity and next steps.
- **Arabic and English interface** with a full right-to-left layout.
- **Roles and audit trail:** owner and reviewer accounts, every upload, correction, approval and rejection logged.

| Review screen | Arabic interface |
|---|---|
| ![Review screen](docs/report/figures/03_review_errors.png) | ![Arabic review screen](docs/report/figures/12_review_ar.png) |

## How it works

```mermaid
flowchart LR
    A[Upload<br/>PDF, scan, photo, Excel] --> B[Extract<br/>Gemini / Tesseract / Excel reader]
    B --> C[Normalise<br/>digits, dates, amounts, TRNs]
    C --> D[Enrich<br/>business profile + product list]
    D --> E[Map<br/>PINT AE UBL 2.1 XML]
    E --> F[Validate<br/>official rules + 20 UAE checks]
    F --> G[Detect<br/>duplicates + unusual amounts]
    G --> H{Clean?}
    H -- yes --> I[Approved<br/>XML available]
    H -- no --> J[Review queue<br/>correct, re-check, approve]
    J --> I
```

An invoice is approved automatically only when it has **no fatal error, no anomaly and no field below the 0.85 confidence threshold**. Everything else goes to the review queue, and the XML can't be downloaded until the invoice is approved. Warnings (for example a missing HS code) are shown but don't block approval.

## Architecture

```mermaid
flowchart LR
    U[Owner / reviewer<br/>browser, EN or AR] -- HTTPS --> W
    subgraph R[Render web service - Docker]
        W[FastAPI app<br/>Jinja2 pages, sessions, roles] --> BG[Background task]
        BG --> P[Pipeline]
        S[(PINT AE 1.0.4<br/>Schematron XSLT,<br/>code lists)] --> P
    end
    P -- PDF / image --> G[Gemini API]
    P -. fallback .-> T[Tesseract OCR<br/>in container]
    W --> DB[(Neon PostgreSQL<br/>invoices, results, audit log,<br/>encrypted files)]
    P --> DB
```

| Layer | Technology |
|---|---|
| Web application | Python 3.12, FastAPI, Jinja2, Uvicorn |
| Database | PostgreSQL (Neon) in production, SQLite locally; SQLAlchemy 2 |
| Extraction | Gemini API (`gemini-3.5-flash-lite` by default) with structured JSON output; Tesseract OCR (Arabic + English); openpyxl |
| Validation | PINT AE 1.0.4 Schematron compiled to XSLT 2.0, run with SaxonC (`saxonche`); lxml |
| Anomaly detection | scikit-learn Isolation Forest |
| Security | PBKDF2-HMAC-SHA256 passwords, Fernet file encryption, signed session cookies |
| Deployment | Docker on Render (Frankfurt), Neon PostgreSQL |

The `Invoice` object (`app/models.py`) is the only thing passed between stages, so an extractor can be swapped without touching validation. The web app, the re-check after a correction and the evaluation scripts all call the same `check_invoice` function, so the measured results come from the exact code users run.

## Validation rules

**Layer 1: official PINT AE 1.0.4 rules.** The Schematron files in `rules/pint-ae-1.0.4/` come from the OpenPeppol release. They are loaded from that folder, so a new PINT AE version can be adopted by replacing it. All 30 official example files pass.

**Layer 2: UAE checks** (`app/validation/uae_checks.py`). Each check is either *fatal* (blocks approval) or a *warning*.

| Group | Checks |
|---|---|
| Parties | UAE-01 seller TRN format · UAE-02 buyer TRN present · UAE-03 buyer TRN format (15 digits, starts with 1, ends with 03) · UAE-04 seller and buyer differ · UAE-05 seller matches the business profile · UAE-06 buyer TRN matches the saved customer · UAE-07 seller trade licence present |
| Dates | UAE-08 issue date not in the future · UAE-09 issue date after VAT started (2018) · UAE-10 due date not before issue date |
| Amounts | UAE-11 line total = quantity × price · UAE-12 VAT is 5% of the taxable amount · UAE-13 total = taxable amount + VAT · UAE-14 standard rate is 5% · UAE-15 quantities and prices positive · UAE-16 at least one line |
| Document | UAE-17 credit note refers to the invoice it corrects · UAE-18 goods have HS codes, services have service codes · UAE-19 IBAN format · UAE-20 currency code |

## Anomaly detection

`app/anomaly.py` has two detectors for invoices that are valid in format but wrong in business terms:

- **Duplicates (rule-based):** same seller TRN and invoice number seen before, or, in case the number was misread, same seller, buyer, date and total.
- **Unusually large amounts (Isolation Forest):** each invoice is described by how far its total is from the seller's usual total, how far its largest quantity is from the usual quantity of that item, and its number of lines. A 200-tree model is trained on the business's history and the invoice is flagged when its score is below −0.6 *and* the total or a quantity is clearly above normal (small invoices aren't a risk). The detector waits for at least 15 invoices of history.

## Results

Evaluated on the synthetic dataset of 312 bilingual invoices and credit notes with 83 planted errors. Full results are in `evaluation/results/`.

| Objective | Target | Result |
|---|---|---|
| O1 PINT AE rules | Rules for invoices (380) and credit notes (381) | Implemented; 30 of 30 official examples pass |
| O2 Dataset | 300+ bilingual invoices, 8+ layouts, scans | 312 documents, 8 PDF layouts + Excel, 120 scans and photos |
| O3 Extraction | 90% digital, 80% scanned | **94.6%** digital, **91.2%** scanned (Tesseract baseline: 29.5% / 27.4%) |
| O4 Validation | Catch 95% of rule errors | **62 of 62** (official rules alone: 54) |
| O5 Anomaly detection | Precision 0.80, recall 0.85 | Precision **0.90**, recall **0.857** |
| O6 Time saved | 50% less than re-keying | **83.7%** less (166 s → 27 s per invoice, Keystroke-Level Model estimate) |

With a rule that recognises VAT-inclusive line totals, extraction accuracy rises to 100% on digital and 96.0% on scanned invoices. Validating one invoice with the official rules takes 6.7 ms on average.

| Extraction accuracy | Errors caught by type |
|---|---|
| ![Extraction accuracy](docs/report/figures/fig_extraction.png) | ![Detection by type](docs/report/figures/fig_detection_by_type.png) |

## Getting started

### Option 1: GitHub Codespaces

Open the repository in Codespaces (**Code → Codespaces → Create**). The dev container installs Python 3.12, Tesseract with Arabic data, Poppler and all dependencies. Then run the app as in Option 2, step 3.

### Option 2: local machine

**Requirements:** Python 3.12, Tesseract OCR with the Arabic language pack, Poppler.

```bash
# 1. system packages (Debian / Ubuntu)
sudo apt-get install tesseract-ocr tesseract-ocr-ara poppler-utils
#    macOS: brew install tesseract tesseract-lang poppler

# 2. Python packages
git clone https://github.com/manaromar04/mutabiq.git
cd mutabiq
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 3. run (SQLite database, demo data created on first start)
export GEMINI_API_KEY=your-key        # optional; without it Tesseract is used
uvicorn app.web.main:app --reload
```

Open http://localhost:8000 and log in with a demo account:

| Role | Email | Password |
|---|---|---|
| Business owner | `owner@mutabiq.demo` | `Mutabiq-2026` |
| Reviewer (accountant) | `reviewer@mutabiq.demo` | `Mutabiq-2026` |

### Option 3: Docker

```bash
docker build -t mutabiq .
docker run -p 10000:10000 -e GEMINI_API_KEY=your-key mutabiq
```

Then open http://localhost:10000.

## Configuration

All settings are environment variables. Copy `.env.example` to `.env` for local work and never commit real values.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///mutabiq.db` | Database connection (`postgresql://…` for PostgreSQL) |
| `SECRET_KEY` | development value | Signs session cookies; **set a long random value in production** |
| `MUTABIQ_FILE_KEY` | derived from `SECRET_KEY` | Fernet key used to encrypt uploaded files |
| `GEMINI_API_KEY` | none | Enables Gemini extraction |
| `MUTABIQ_LLM` | `gemini` if a key is set, otherwise `tesseract` | Extractor: `gemini`, `claude` or `tesseract` |
| `MUTABIQ_GEMINI_MODEL` | `gemini-3.5-flash-lite` | Gemini model name |
| `MUTABIQ_GEMINI_RETRIES` | `3` | Retries when the API rate limit is reached |
| `MUTABIQ_CACHE` | `evaluation/cache` | Folder for cached extraction answers |
| `MUTABIQ_DEMO` | `1` | Creates the demo business, accounts and history; enables "Reset demo data" |
| `MUTABIQ_DEMO_SELLER` | Silver Dune Building Materials Trading | Which synthetic seller is used as the demo business |
| `MUTABIQ_DEMO_PASSWORD` | `Mutabiq-2026` | Password of the demo accounts |
| `RENDER` | set by Render | Marks session cookies as Secure when served over HTTPS |

Extraction answers are cached by the SHA-256 hash of the file (on disk and in the database), so the same document is never sent twice.

## Using the application

1. **Business profile:** check the seller details and the product list (HS codes for goods, service codes for services). These fill in what invoices don't print.
2. **Invoices:** drop one or more files in the upload box, or click one of the prepared sample invoices. Each file is processed in the background and gets a status: *Valid and approved* or *Needs review*.
3. **Review:** open an invoice that needs review. Fix the highlighted field, click **Save and re-check**, then **Approve**. Approve stays disabled while a fatal error remains.
4. **Export:** download the XML of one approved invoice, or all approved invoices as a ZIP ready for an ASP.
5. **Readiness report:** see the readiness score, the most frequent errors and what to fix before the deadline.
6. **Customers and audit trail:** customer TRNs saved from approved invoices, and a log of every action (owner only).
7. **Language:** switch between English and العربية at any time from the top bar.

**Demo walkthrough.** `data/presentation/` contains 14 invoices that cover every scenario (clean PDF, phone photo, Arabic, Excel, credit note, VAT error, wrong line total, TRN errors, total mismatch, due date error, unusual amount, duplicate), with the expected result of each in `GUIDE.txt`. Click **Reset demo data** at the bottom of the page before a demonstration.

### Main routes

| Method | Path | Description |
|---|---|---|
| GET | `/` | Invoice dashboard, upload, filters and search |
| POST | `/upload` | Upload one or more files |
| GET | `/invoices/{id}` | Review screen |
| POST | `/invoices/{id}/save` | Save corrections and re-validate |
| POST | `/invoices/{id}/approve` · `/reject` | Approve or reject |
| GET | `/invoices/{id}/xml` | PINT AE XML (approved invoices only) |
| GET | `/export.zip` | All approved XML files |
| GET | `/readiness` | Readiness report |
| GET/POST | `/profile` | Business profile and product list |
| GET | `/partners` | Customer list |
| GET | `/audit` | Audit trail (owner only) |
| GET | `/lang/{en\|ar}` | Switch language |
| GET | `/health` | Health check |

## Testing

```bash
pytest -q
```

61 automated tests, all passing (`evaluation/results/test_report.txt`):

| File | Tests | Covers |
|---|---|---|
| `tests/test_validation.py` | 35 | All 30 official PINT AE examples; generated invoices and credit notes; VAT, TRN and missing-name errors |
| `tests/test_dataset.py` | 2 | All 229 clean dataset documents produce valid PINT AE; every error meant for the official rules is caught |
| `tests/test_checks_anomaly.py` | 11 | UAE checks, duplicates, unusual amounts, quantity round trip, customer TRN suggestion, VAT-inclusive line totals, product codes |
| `tests/test_web.py` | 13 | Login and lockout, password hashing, roles, separation between businesses, encrypted uploads, approval, export, corrections, audit, search, demo reset |

## Reproducing the evaluation

```bash
python -m evaluation.eval_detection          # O4 and O5: rule errors and anomalies
python -m evaluation.eval_performance        # time of each pipeline stage
python -m evaluation.eval_extraction --llm tesseract           # O3 baseline
GEMINI_API_KEY=... python -m evaluation.eval_extraction --llm gemini   # O3
python -m evaluation.eval_time_klm --fields evaluation/results/extraction_fields_gemini_after_rule.csv   # O6
```

Results are written to `evaluation/results/`. The extraction evaluation can also be started from GitHub Actions (**Actions → Evaluate extraction**) with a `GEMINI_API_KEY` repository secret.

## Synthetic dataset

Real invoices contain confidential business and personal data, so Mutabiq is developed and evaluated on a synthetic dataset where the correct value of every field is known. All companies, TRNs and IBANs are invented.

```bash
python -m data_generator.generate --out data/synthetic --seed 2026
```

The same seed always produces the same dataset:

- 12 seller SMEs, 40 customers, 312 documents (295 tax invoices, 17 credit notes)
- 180 English, 52 Arabic and 80 bilingual documents
- 167 digital PDFs, 76 scans, 44 phone photos, 25 Excel files
- 8 PDF layouts, including right-to-left Arabic with Eastern Arabic digits
- 83 planted errors with the component expected to catch each one

Details are in [`data/synthetic/README.md`](data/synthetic/README.md).

## Project structure

```
mutabiq/
├── app/
│   ├── models.py              # internal Invoice model (Pydantic)
│   ├── pipeline.py            # process() and check_invoice(): the full pipeline
│   ├── profile.py             # business profile and product-list matching
│   ├── anomaly.py             # duplicate and Isolation Forest detectors
│   ├── extraction/            # Gemini, Tesseract and Excel extractors, normalisation, JSON schema
│   ├── mapping/ubl.py         # PINT AE UBL 2.1 XML writer (380 and 381)
│   ├── validation/            # official Schematron runner and the 20 UAE checks
│   └── web/                   # FastAPI app, database models, templates, translations
├── rules/pint-ae-1.0.4/       # official OpenPeppol PINT AE 1.0.4 package
├── data_generator/            # synthetic dataset and presentation invoice generator
├── data/
│   ├── synthetic/             # 312 documents with ground truth
│   └── presentation/          # 14 demo invoices with GUIDE.txt
├── evaluation/                # evaluation scripts and results
├── tests/                     # pytest suite
├── docs/                      # report figures, poster and presentation
├── Dockerfile
└── requirements.txt
```

## Security

- Passwords stored as PBKDF2-HMAC-SHA256 hashes (random salt, 200,000 iterations), following OWASP guidance.
- Signed session cookies, 8-hour expiry, `Secure` over HTTPS; 5 wrong passwords lock the account for 5 minutes.
- Every query is scoped to the user's business; another business's invoice returns 404. Reviewers can't change the profile or read the audit log (403).
- Only PDF, JPG, PNG and XLSX files up to 10 MB are accepted, and they are encrypted with Fernet before being stored.
- An invoice with a fatal error can't be approved, and XML is only available for approved invoices.
- Secrets live in environment variables, never in the code.

## Deployment

The live demo runs on **Render** (Docker web service, Frankfurt) with a **Neon** PostgreSQL database.

1. Create a Neon project and copy its connection string.
2. Create a Render web service from this repository using the Dockerfile.
3. Set `DATABASE_URL`, `SECRET_KEY`, `MUTABIQ_FILE_KEY` and `GEMINI_API_KEY` as environment variables.
4. Deploy. On first start the tables and demo data are created automatically.

The free Render instance has no permanent disk, which is why uploaded files are stored encrypted in the database. It also sleeps after a period without traffic, so the first request afterwards is slow.

## Limitations and future work

**Limitations**
- Evaluated on synthetic data only; real layouts and handwriting are not represented.
- The time saving is a Keystroke-Level Model estimate, not a measured user study.
- Extraction depends on an external model provider and its free-tier limits.
- Processing runs inside the web process on a single instance; the anomaly model is retrained for every invoice.
- No self-registration, CSV upload or amount filter yet; no direct ASP connection.

**Future work**
- Pilot with real SMEs and accountants under a data processing agreement.
- Send approved invoices directly to a partner ASP.
- Process incoming supplier invoices with the same pipeline.
- Evaluate a locally hosted model for privacy.
- Rewrite the most frequent official rule messages in plain English and Arabic.
- Detect supplier bank account changes, a common sign of invoice fraud.

## References

- OpenPeppol, *PINT AE Billing 1.0.4*: https://docs.peppol.eu/poac/ae/pint-ae/
- UAE Ministry of Finance, Ministerial Decisions No. 243 and 244 of 2025 on the Electronic Invoicing System
- OASIS, *Universal Business Language 2.1*
- F. T. Liu, K. M. Ting and Z.-H. Zhou, "Isolation forest," IEEE ICDM, 2008
- S. K. Card, T. P. Moran and A. Newell, "The keystroke-level model for user performance time with interactive systems," *Commun. ACM*, 1980

The full list of references is in the project report.

---

Developed by **Manar Nabeeh Yousef Omar** as a capstone project for the B.Sc. in Information Systems (E-Business Management) at Ajman University, under the supervision of **Dr. Elfadil Abdalla Mohamed Abdalla**.

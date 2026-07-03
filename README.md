\# Log Anomaly Detection System



A real-time log anomaly detection system that continuously ingests

application/system logs, scores them with a machine learning model,

and surfaces anomalies through a live dashboard and email alerts —

all deployable as a single-command Docker stack.



Built as a capstone project against a defined Software Requirements

Specification (SRS). Implemented functional requirements include:

real-time streaming ingestion, real-time inference, batch file

processing, RBAC-protected API and dashboard, dual alerting

(per-event and burst-threshold), historical reporting, and Dockerized

deployment.



\---



\## Table of contents



\- \[What it does](#what-it-does)

\- \[Architecture](#architecture)

\- \[Technology stack](#technology-stack)

\- \[Quick start (Docker)](#quick-start-docker)

\- \[Demo credentials](#demo-credentials)

\- \[Local development (without Docker)](#local-development-without-docker)

\- \[Project structure](#project-structure)

\- \[How the ML pipeline works](#how-the-ml-pipeline-works)

\- \[Alerting](#alerting)

\- \[Security model](#security-model)

\- \[Known limitations and future work](#known-limitations-and-future-work)



\---



\## What it does



1\. A \*\*producer\*\* simulates a live log stream (varied levels and

&#x20;  messages, with a small percentage of anomalous events injected).

2\. The stream is published to an \*\*Apache Kafka\*\* topic in real time.

3\. A \*\*consumer\*\* reads each log, extracts features (log level,

&#x20;  message length, TF-IDF text vector), and scores it with a trained

&#x20;  \*\*Isolation Forest\*\* model.

4\. Every result is persisted to \*\*SQLite\*\*.

5\. Anomalies trigger \*\*email alerts\*\* — with two independent policies:

&#x20;  per-anomaly notifications (cooldown-throttled) and burst alerts

&#x20;  (N anomalies in a rolling window).

6\. A \*\*Streamlit dashboard\*\* shows live metrics, a highlighted alerts

&#x20;  panel, recent-logs feed, anomaly-trend chart, and a downloadable

&#x20;  full-history CSV export.

7\. A \*\*FastAPI service\*\* exposes the same model over HTTP for external

&#x20;  integrations, protected by session-token authentication.

8\. A \*\*batch upload page\*\* in the dashboard lets users process a CSV

&#x20;  or plain-text file of historical logs through the same pipeline.



\---



\## Architecture



```

&#x20;                   Producer container

&#x20;                         │

&#x20;                         ▼

&#x20;             ┌────────────────────┐

&#x20;             │   Apache Kafka     │  (KRaft mode, single broker)

&#x20;             │   topic: raw-logs  │

&#x20;             └────────────────────┘

&#x20;                         │

&#x20;                         ▼

&#x20;                 Consumer container

&#x20;                         │

&#x20;            ┌────────────┴────────────┐

&#x20;            ▼                         ▼

&#x20;       Isolation Forest        SQLite (results.db)

&#x20;            │                         ▲

&#x20;            ▼                         │

&#x20;       Result classified              │

&#x20;            │                         │

&#x20;       ┌────┴────┐                    │

&#x20;       ▼         ▼                    │

&#x20;  Email alert   Persist ──────────────┘

&#x20;  (SMTP)

&#x20;                                      ▲

&#x20;                                      │

&#x20; ┌─────────────────────────┐          │

&#x20; │  FastAPI (port 8000)    │──────────┤

&#x20; │  /login /predict /users │          │

&#x20; │  Auth-protected         │          │

&#x20; └─────────────────────────┘          │

&#x20;                                      │

&#x20; ┌─────────────────────────┐          │

&#x20; │  Streamlit dashboard    │──────────┘

&#x20; │  (port 8501)            │

&#x20; │  Login → metrics /      │

&#x20; │  alerts / batch upload  │

&#x20; └─────────────────────────┘

```



The producer, consumer, API, and dashboard all run as separate Docker

containers on a shared internal network. The trained model file and

SQLite database live on named volumes so they persist across restarts

and are shared between containers.



\---



\## Technology stack



| Layer          | Choice                                       | Why                                                                 |

| -------------- | -------------------------------------------- | ------------------------------------------------------------------- |

| Streaming      | Apache Kafka 3.7 (KRaft mode)                | Modern Kafka without a separate Zookeeper service — one less moving part |

| ML             | scikit-learn Isolation Forest + TF-IDF       | Unsupervised, no labeled data needed, well-suited for anomaly detection |

| API            | FastAPI + Uvicorn                            | Auto-generated OpenAPI docs, native Pydantic validation             |

| Dashboard      | Streamlit + Plotly                           | Fast iteration on data UIs; native multi-page support               |

| Storage        | SQLite                                       | Zero-config, single-file, adequate for a single-node demo           |

| Alerts         | Python `smtplib`                             | Standard library; no third-party email service needed               |

| Auth           | Session tokens + salted SHA-256              | Server-side sessions allow instant revocation; salting prevents rainbow-table attacks |

| Containers     | Docker + Docker Compose                      | One command, reproducible environment                               |



\---



\## Quick start (Docker)



\*\*Prerequisites:\*\* Docker Desktop installed and running.



```bash

git clone <this-repo-url>

cd log-anomaly-detector



\# (Optional) Set email credentials for alerts:

\# On Windows PowerShell:

$env:EMAIL\_USER = "you@gmail.com"

$env:EMAIL\_PASS = "your-gmail-app-password"

$env:ALERT\_RECIPIENT = "you@gmail.com"



\# Bring the whole stack up

docker compose up --build

```



Once running:



\- \*\*Dashboard:\*\* http://localhost:8501

\- \*\*API interactive docs:\*\* http://localhost:8000/docs

\- \*\*API health check:\*\* http://localhost:8000/health



To stop everything:



```bash

docker compose down

```



\*\*Note on the trained model:\*\* the Docker Compose stack expects a

pre-trained model file at `ml/models/isolation\_forest.pkl`. Since

model artifacts aren't committed to the repo, train it once locally

before running the stack (see \[Local development](#local-development-without-docker)).



\---



\## Demo credentials



> ⚠️ \*\*These are demo credentials for local evaluation only.\*\*

> This system is designed to run on a single local machine as a

> capstone demonstration. In any real deployment, these seed

> users would be replaced via an initial admin-setup flow, and

> credentials would never appear in version control.



| Username    | Password     | Role       | Access                                    |

| ----------- | ------------ | ---------- | ----------------------------------------- |

| `admin`     | `Admin@2026` | admin      | Full access, including user-list endpoint |

| `developer` | `Dev@2026`   | developer  | Batch upload and main dashboard           |

| `viewer`    | `View@2026`  | viewer     | Read-only main dashboard                  |



Passwords are stored as SHA-256 with a per-user random salt (never in

plaintext). Session tokens are 32-character URL-safe random strings,

validated server-side against a sessions table with an 8-hour expiry.



Production hardening — bcrypt/argon2 hashing, JWT with refresh tokens,

password reset, MFA, and rate limiting on login attempts — is

documented as future work.



\---



\## Local development (without Docker)



Useful when iterating quickly on individual services.



\*\*Requirements:\*\* Python 3.12+, a running Kafka broker (the easiest

way is `docker compose up -d kafka` from this repo).



```bash

python -m venv venv

venv\\Scripts\\activate                      # Windows

\# source venv/bin/activate                 # macOS / Linux



pip install -r requirements.txt



\# 1. Train the Isolation Forest once. This also fits and saves

\#    the TF-IDF vectorizer on the same synthetic training batch.

cd ml

python train\_model.py

cd ..



\# 2. In separate terminals, run each service:

python producer/log\_producer.py

python consumer/log\_consumer.py

uvicorn api.main:app --port 8000

streamlit run dashboard/app.py

```



For alerts locally, set the same email env vars shown in the Docker

quick-start section before starting the consumer or the API.



\---



\## Project structure



```

log-anomaly-detector/

├── docker-compose.yml       # 5-service stack definition

├── Dockerfile               # Shared image for all Python services

├── requirements.txt         # Pinned Python dependencies

├── README.md

├── .gitignore

│

├── producer/

│   └── log\_producer.py      # Simulates a live log stream to Kafka

│

├── consumer/

│   └── log\_consumer.py      # Kafka consumer + real-time inference

│

├── api/

│   └── main.py              # FastAPI service (login, predict, users)

│

├── dashboard/

│   ├── app.py               # Main Streamlit dashboard page

│   ├── auth\_helper.py       # Login form, session state, role guards

│   └── pages/

│       └── 1\_📁\_Batch\_Upload.py

│

└── ml/                      # Shared backend logic (all containers mount this)

&#x20;   ├── preprocessing.py     # Feature extraction (level, length, TF-IDF)

&#x20;   ├── log\_templates.py     # Shared log-message templates (train + producer)

&#x20;   ├── train\_model.py       # Batch trainer + honest verification

&#x20;   ├── batch\_processor.py   # File-upload processing pipeline

&#x20;   ├── storage.py           # SQLite: log results

&#x20;   ├── auth\_storage.py      # SQLite: users, sessions

&#x20;   ├── auth.py              # Password hashing + token primitives

&#x20;   ├── alerting.py          # Per-anomaly + burst email alerts

&#x20;   └── models/              # (gitignored) trained model artifacts

```



\---



\## How the ML pipeline works



1\. \*\*Feature extraction\*\* (shared between training and inference):

&#x20;  - `level\_num` — ordinal encoding of log level (INFO=0, WARNING=1, ERROR=2)

&#x20;  - `msg\_length` — raw character length of the message

&#x20;  - 100-dimensional \*\*TF-IDF vector\*\* capturing which terms are

&#x20;    distinctively common vs. rare across the training corpus



2\. \*\*Training\*\* (`ml/train\_model.py`):

&#x20;  - Generates a synthetic batch of 950 normal + 150 anomalous logs

&#x20;    using shared templates (also used by the producer at runtime)

&#x20;  - Fits the TF-IDF vectorizer on the whole corpus and persists it

&#x20;  - Fits an Isolation Forest with contamination set to reflect the

&#x20;    actual anomalous proportion of the batch

&#x20;  - Runs a verification pass, comparing model output against a

&#x20;    hidden `is\_intended\_anomaly` label (which the model never sees)

&#x20;    and prints per-class precision/recall



3\. \*\*Real-time inference\*\* (`consumer/log\_consumer.py` and `api/main.py`):

&#x20;  - Both entry points import the same `preprocessing.build\_feature\_vector`

&#x20;    to guarantee no train/serve skew

&#x20;  - Both use the same trained model — so a given input log produces

&#x20;    an identical prediction whether it arrived via Kafka or HTTP



4\. \*\*Batch inference\*\* (`ml/batch\_processor.py`):

&#x20;  - CSV: expects a `message` column; `timestamp` and `level`

&#x20;    optional (defaults applied)

&#x20;  - TXT: one log line per row; level inferred from ERROR/WARNING

&#x20;    keywords, defaults to INFO

&#x20;  - Same feature pipeline, same model — results also flow into the

&#x20;    shared SQLite store so main-dashboard metrics reflect them



\---



\## Alerting



Two independent alert types, both throttled to prevent spam:



\*\*Per-anomaly alerts\*\* (SRS 4.5.1)

\- Fires on any single detected anomaly

\- Throttled by a 30-second cooldown (configurable)

\- Email body includes timestamp, level, message, and anomaly score



\*\*Burst / threshold alerts\*\* (SRS 4.5.2)

\- Fires when ≥ N anomalies occur within a sliding time window

&#x20; (defaults: 5 anomalies in 60 seconds)

\- Independent 5-minute cooldown so a sustained burst doesn't spam

\- Useful signal for systemic issues (many anomalies clustered in

&#x20; time often indicate something worse than isolated events)



Regardless of email success, every detected anomaly is:

\- Persisted to SQLite

\- Visible in the dashboard's live feed

\- Shown in the dashboard's \*\*Recent Alerts\*\* panel



This means a missed email never means a missed anomaly.



\---



\## Security model



\*\*Authentication\*\*

\- Session-token model: on successful login, server generates a

&#x20; 32-char URL-safe random token via Python's `secrets` module,

&#x20; stores it in the `sessions` table with an 8-hour expiry, and

&#x20; returns it to the client.

\- Every protected API request includes the token in the

&#x20; `Authorization: Bearer <token>` header.

\- The dashboard stores the token in Streamlit `session\_state` and

&#x20; attaches it to API calls.



\*\*Authorization\*\*

\- Three roles: `admin`, `developer`, `viewer`.

\- Enforced at \*both\* layers (defense in depth):

&#x20; - API: `require\_role()` dependency raises 403 if the role isn't

&#x20;   in the allowed list.

&#x20; - Dashboard: pages call `require\_auth(allowed\_roles=\[...])` at

&#x20;   the top; unauthorized roles see an access-denied message and

&#x20;   the rest of the page is short-circuited via `st.stop()`.



\*\*Password storage\*\*

\- Never plaintext.

\- SHA-256 of `(per-user salt) + password`.

\- Comparison uses `secrets.compare\_digest` (constant-time — prevents

&#x20; timing side-channels).



\*\*What is deliberately NOT done at capstone scope\*\*

\- No JWT / refresh tokens (would need signing-key rotation)

\- No bcrypt/argon2 (SHA-256 with salt is defensible but weaker to

&#x20; brute force; slower hashes are the production standard)

\- No password reset flow

\- No MFA

\- No login-attempt rate limiting

\- No HTTPS enforcement (assumed handled by a proxy in production)



These are honest-to-goodness real security concerns and are

documented as future work, not glossed over.



\---



\## Known limitations and future work



Documented in SRS Section 13 and here:



\*\*ML models\*\*

\- Only Isolation Forest is implemented. The SRS also mentions

&#x20; Autoencoder and LSTM as comparison models — these are documented

&#x20; as future work due to timeline scope (they require significantly

&#x20; more careful data-shape and hyperparameter treatment than could

&#x20; be responsibly built in the remaining time).



\*\*Data\*\*

\- The producer generates \*synthetic\* logs from a fixed template

&#x20; pool. Not real production traffic. This is standard practice for

&#x20; capstone demos, but claims about real-world performance would

&#x20; require testing against real, messier datasets.



\*\*Deployment\*\*

\- Single-machine Docker Compose. Kubernetes / multi-node deployment

&#x20; is documented as future work. For a capstone-scale demo this is

&#x20; the correct level; K8s would be over-engineering.



\*\*Auth\*\*

\- See the "Security model" section above for the honest list.



\*\*Reporting\*\*

\- CSV export from the dashboard and batch page. PDF report

&#x20; generation is not implemented (SRS 4.7 mentioned both; CSV was

&#x20; prioritized as more universally usable).


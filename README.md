# CodeArena

[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=1f2937)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white)](https://vite.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![C++17](https://img.shields.io/badge/C%2B%2B17-g%2B%2B--15-00599C?logo=cplusplus&logoColor=white)](https://isocpp.org/)
[![License](https://img.shields.io/badge/license-Not_Specified-lightgrey)](#license)

**CodeArena is a full-stack competitive programming practice platform for discovering problems, editing C++ solutions, running code against test input, and tracking submitted results.**

> Live deployment URLs are not documented in the repository. This README does not infer or publish an unverified deployment.

## Table of Contents

- [Overview](#overview)
- [Screenshots](#screenshots)
- [Implemented Features](#implemented-features)
- [Current Limitations and Planned Work](#current-limitations-and-planned-work)
- [Tech Stack](#tech-stack)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Live Demo](#live-demo)
- [Installation and Local Setup](#installation-and-local-setup)
- [Environment Variables](#environment-variables)
- [API Documentation](#api-documentation)
- [Code Execution Workflow](#code-execution-workflow)
- [Database Design](#database-design)
- [Testing](#testing)
- [Deployment](#deployment)
- [Contributing](#contributing)
- [License](#license)

## Overview

CodeArena provides a browser-based programming workspace backed by a FastAPI API and SQLAlchemy database. It helps users:

- Register and sign in with an email and password.
- Browse and filter problems by title, ID, and difficulty.
- Open a problem workspace with a Monaco editor.
- Run C++17 code against custom stdin and expected output.
- Submit C++17 code for evaluation against configured public and hidden test cases.
- View submission history and execution verdicts.
- Track basic solved-problem activity in the dashboard.

The repository also includes a TACO dataset importer that can analyze and import stdin-based, compiler-compatible records into PostgreSQL or another SQLAlchemy database.

## Screenshots

> Screenshots are not currently included in the repository.

<!-- Add a screenshot after capturing the live UI:
![CodeArena dashboard](docs/screenshots/dashboard.png)
-->

## Implemented Features

- Email/password account registration and login.
- JWT bearer authentication for protected submission and user endpoints.
- Password hashing with Argon2 through `pwdlib`.
- Public problem discovery and detail views.
- Search and difficulty filtering on the landing page and dashboard.
- Public test-case retrieval; hidden test inputs and outputs are excluded.
- Monaco-based problem editor with starter-code templates.
- C++17-only Run and Submit execution.
- Custom stdin Run mode with optional output comparison.
- Submission persistence, verdict reporting, and submission history.
- Public and hidden test-case evaluation.
- Whitespace-tolerant output normalization for line trailing whitespace.
- Basic dashboard activity, solved-problem count, and submission tables.
- Local theme and notification preferences stored in browser `localStorage`.
- TACO dataset analysis and explicit database import tooling.

## Current Limitations and Planned Work

These features are visible as placeholders or are not enforced by the backend:

- Contests, leaderboards, virtual contests, and contest ratings are not implemented.
- Global rank and streak tracking are not implemented.
- Advanced topic/difficulty analytics are not implemented.
- Function-mode problems are recognized in the schema, but the submission route explicitly rejects them.
- The problem editor presents JavaScript, TypeScript, Python, Java, C, C++, Go, and Rust templates, but the backend currently rejects every language except `cpp` or `c++`.
- Judge0 integration code remains in the repository, but the current submission route is not using it.
- Problem creation and test-case creation endpoints do not require authentication.
- There is no role or administrator authorization model.
- Settings currently persist display preferences only; they do not update a backend user profile.
- Real-time collaborative editing, an execution queue, and submission progress streaming are not implemented.

## Tech Stack

### Frontend

- React 19
- Vite 8
- Tailwind CSS 3
- Monaco Editor (`@monaco-editor/react`)
- Framer Motion
- Lucide React

### Backend

- Python
- FastAPI
- SQLAlchemy
- Pydantic and Pydantic Settings
- Uvicorn
- Alembic package support
- PyJWT
- `pwdlib[argon2]`
- `python-multipart`
- `email-validator`

### Database

- PostgreSQL for the application deployment/database configuration
- SQLite is supported for focused local tests and utility workflows
- SQLAlchemy ORM

### Authentication

- OAuth2 password-flow login form
- JWT access tokens
- Bearer token authorization
- Argon2 password hashing

### Code Execution

- Default provider: Vercel Sandbox running C++17 with `g++ -std=c++17 -O2`
- Alternative provider: OnlineCompiler API using `g++-15`
- Legacy Judge0 client retained for configuration compatibility

### Testing and Development

- Python `unittest`
- FastAPI `TestClient`
- SQLAlchemy SQLite test database
- `httpx.MockTransport`
- Vite production build

## Architecture

```mermaid
flowchart LR
    Browser["React/Vite Browser App"]
    Landing["Landing Page & Public Problems"]
    Dashboard["Authenticated Dashboard"]
    API["FastAPI Application"]
    Auth["Auth & JWT Routers"]
    Problems["Problems Router"]
    Submissions["Submissions Router"]
    Tests["Test-Case Router"]
    DB[("SQLAlchemy Database")]
    Provider{"Execution Provider"}
    Vercel["Vercel Sandbox"]
    Online["OnlineCompiler API"]

    Browser --> Landing
    Browser --> Dashboard
    Landing -->|JSON/HTTP| API
    Dashboard -->|Bearer JWT| API
    API --> Auth
    API --> Problems
    API --> Submissions
    API --> Tests
    Auth --> DB
    Problems --> DB
    Submissions --> DB
    Tests --> DB
    Submissions --> Provider
    Provider -->|EXECUTION_PROVIDER=vercel| Vercel
    Provider -->|EXECUTION_PROVIDER=onlinecompiler| Online
```

### Frontend-to-Backend Communication

The frontend calls the backend through `VITE_API_BASE_URL`. When it is unset, API requests use `/api`, which Vite proxies to `http://127.0.0.1:8000` during local development.

The browser stores the returned JWT in `localStorage` under `codearena.access_token` and sends it as `Authorization: Bearer <token>`.

### API Structure

FastAPI registers routers for authentication, users, problems, submissions, and test cases. FastAPI also exposes interactive Swagger/ReDoc documentation when the application is running.

### Database Interaction

SQLAlchemy sessions are created through `get_db()` and closed after each request. `models.Base.metadata.create_all(bind=engine)` creates missing tables on application startup. A separate PostgreSQL metadata migration script upgrades existing problem tables.

### Submission Flow

1. The frontend loads public problems and public test cases.
2. An authenticated user opens a problem and submits source code.
3. The backend verifies the problem and requires C++17 stdin mode.
4. A Submit request loads all database test cases.
5. The selected execution provider runs the source once per test batch.
6. The backend compares results, builds an accepted/failure verdict, and saves the submission.

## Project Structure

```text
CodeArena/
├── app/
│   ├── main.py                    # FastAPI application and router registration
│   ├── config.py                  # Pydantic environment settings
│   ├── database.py                # SQLAlchemy engine and session dependency
│   ├── models.py                  # Database models
│   ├── schemas.py                 # Pydantic request/response schemas
│   ├── oauth2.py                  # JWT creation and authentication dependency
│   ├── utils.py                   # Password utilities
│   ├── judge0.py                  # Legacy Judge0 client
│   ├── vercel_execution.py        # Vercel Sandbox batch runner
│   ├── vercel_sandbox.py          # Additional Vercel sandbox implementation
│   ├── onlinecompiler_execution.py  # OnlineCompiler batch runner
│   ├── migrate_problem_metadata.py
│   ├── importers/taco.py          # TACO dataset importer
│   └── routers/
│       ├── auth.py
│       ├── users.py
│       ├── problems.py
│       ├── test_case.py
│       └── submissions.py
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── pages/
│   │   ├── components/
│   │   ├── services/auth.js
│   │   └── constants/styles.js
│   ├── package.json
│   ├── vite.config.js
│   └── vercel.json
├── tests/
│   ├── test_submission_workflows.py
│   ├── test_onlinecompiler_execution.py
│   ├── test_judge0.py
│   └── test_taco_importer.py
├── judge0-local/
│   ├── docker-compose.local.yml
│   └── judge0-v1.13.1/
├── alembic/
├── datasets/
├── .env.example
├── requirements.txt
├── vercel.json
└── README.md
```

## Live Demo

No live frontend or backend deployment URL is verifiable from the checked-in repository metadata. Do not use the unrelated `code-arena.vercel.app` or `codearena.vercel.app` domains without independent confirmation because they do not map to a verified URL in this repository.

The repository includes Vercel configuration and a Vercel project name (`code-arena`), but the project alias and deployment URL are not stored with the source.

Once a verified deployment is available, access it as follows:

- Open the frontend URL.
- Create an account or sign in.
- Open `/dashboard` for the authenticated workspace.
- Open `/docs` or `/redoc` on the FastAPI backend for API documentation.

## Installation and Local Setup

### Prerequisites

- Python 3.10 or later
- Node.js 18 or later
- npm
- PostgreSQL for normal application use
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/raunakk-singh/CodeArena.git
cd CodeArena
```

### 2. Configure the Backend

Windows:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
```

macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Set at least `DATABASE_URL` and `SECRET_KEY` in `.env`.

### 3. Prepare PostgreSQL

Create a database and update `DATABASE_URL`:

```text
postgresql://codearena:replace-me@localhost:5432/codearena
```

The application calls SQLAlchemy `create_all()` at startup. For an existing PostgreSQL database created before the problem metadata fields were added, run:

```bash
python -m app.migrate_problem_metadata
```

The migration requires PostgreSQL and validates existing tag and problem metadata before applying additive changes.

### 4. Start FastAPI

```bash
uvicorn app.main:app --reload
```

API: `http://127.0.0.1:8000`<br>
Swagger: `http://127.0.0.1:8000/docs`<br>
ReDoc: `http://127.0.0.1:8000/redoc`

### 5. Install and Start the Frontend

```bash
cd frontend
npm install
npm run dev
```

Default Vite URL: `http://localhost:5173`

With no `VITE_API_BASE_URL` set, Vite proxies `/api` requests to `http://127.0.0.1:8000`.

## Environment Variables

Backend variables are read by Pydantic Settings from `.env`:

| Variable | Required | Default | Purpose |
|---|---:|---|---|
| `DATABASE_URL` | Yes | None | SQLAlchemy database connection string |
| `SECRET_KEY` | Yes | None | JWT signing secret |
| `ALGORITHM` | No | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `30` | JWT lifetime |
| `FRONTEND_ORIGINS` | No | `http://localhost:5173` | Comma-separated CORS origins |
| `EXECUTION_PROVIDER` | No | `vercel` | `vercel` or `onlinecompiler` |
| `VERCEL_TOKEN` | Provider-dependent | None | Vercel SDK authentication |
| `VERCEL_TEAM_ID` | Provider-dependent | None | Vercel team identifier |
| `VERCEL_PROJECT_ID` | Provider-dependent | None | Vercel project identifier |
| `VERCEL_GCC_SNAPSHOT_ID` | Provider-dependent | None | GCC Vercel snapshot used for C++ execution |
| `ONLINECOMPILER_API_KEY` | Provider-dependent | None | Bare OnlineCompiler API credential |
| `ONLINECOMPILER_BASE_URL` | No | `https://api.onlinecompiler.io` | HTTPS OnlineCompiler API base URL |
| `JUDGE0_BASE_URL` | No | `https://ce.judge0.com` | Legacy Judge0 base URL |
| `JUDGE0_AUTH_TOKEN` | No | None | Legacy Judge0 auth token |
| `JUDGE0_AUTH_USER` | No | None | Legacy Judge0 auth user |
| `JUDGE0_TIMEOUT` | No | `45` | Legacy Judge0 polling timeout |
| `JUDGE0_LANGUAGE_IDS` | No | None | Legacy JSON language-ID override |
| `JUDGE0_API_URL` | No | `https://ce.judge0.com` | Legacy public Judge0 API URL |
| `JUDGE0_API_KEY` | No | None | Legacy RapidAPI key |
| `JUDGE0_API_HOST` | No | None | Legacy RapidAPI host |

Safe example:

```dotenv
DATABASE_URL=postgresql://codearena:replace-me@localhost:5432/codearena
SECRET_KEY=replace-with-a-long-random-value
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
FRONTEND_ORIGINS=http://localhost:5173

EXECUTION_PROVIDER=vercel
VERCEL_GCC_SNAPSHOT_ID=
ONLINECOMPILER_API_KEY=
ONLINECOMPILER_BASE_URL=https://api.onlinecompiler.io
```

Frontend variable:

| Variable | Required | Default | Purpose |
|---|---:|---|---|
| `VITE_API_BASE_URL` | No | `/api` | Browser-visible FastAPI base URL |

Example frontend `.env.local`:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Do not put `SECRET_KEY`, database credentials, or provider API keys in a `VITE_*` variable. Vite variables can be exposed to browser code.

## API Documentation

### Swagger

When the FastAPI server is running:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

### Authentication

#### Register

```http
POST /users/
Content-Type: application/json
```

```json
{
  "first_name": "Ada",
  "second_name": "Lovelace",
  "email": "ada@example.com",
  "password": "minimum8chars"
}
```

#### Login

```http
POST /login
Content-Type: application/x-www-form-urlencoded
```

```text
username=ada@example.com&password=minimum8chars
```

Response:

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer"
}
```

#### Current User

```http
GET /users/me
Authorization: Bearer <jwt>
```

### Problems

| Method | Endpoint | Authentication | Purpose |
|---|---|---|---|
| `GET` | `/problems/` | None | List all problems |
| `GET` | `/problems/{id}` | None | Get one problem |
| `POST` | `/problems/` | None | Create a problem |
| `GET` | `/problems/{id}/testcases/` | None | List public test cases |
| `POST` | `/problems/{id}/testcases/` | None | Create a test case |

### Submissions

| Method | Endpoint | Authentication | Purpose |
|---|---|---|---|
| `POST` | `/submissions/run` | Bearer JWT | Run custom stdin and optional expected output |
| `POST` | `/submissions/` | Bearer JWT | Submit against all configured test cases |
| `GET` | `/submissions/` | Bearer JWT | List the current user's submissions |
| `GET` | `/submissions/{id}` | Bearer JWT | Get one of the current user's submissions |

Run example:

```json
{
  "problem_id": 1,
  "source_code": "#include <iostream>\nint main(){ int a,b; std::cin >> a >> b; std::cout << a+b; }",
  "language": "cpp",
  "stdin": "2 3",
  "expected_output": "5"
}
```

Submit example:

```json
{
  "problem_id": 1,
  "source_code": "#include <iostream>\nint main(){ int a,b; std::cin >> a >> b; std::cout << a+b; }",
  "language": "cpp"
}
```

Submission response example:

```json
{
  "submission_id": 42,
  "status": "Accepted",
  "stdout": "5\n",
  "stderr": null,
  "compile_output": null,
  "execution_time": 12.5,
  "memory_used": null,
  "test_cases_passed": 2,
  "test_cases_total": 2
}
```

## Code Execution Workflow

### Run

`POST /submissions/run` executes exactly one `stdin` input. If `expected_output` is supplied, CodeArena compares normalized stdout against it. A Run request does not create a `Submission` database record.

### Submit

`POST /submissions/` loads public and hidden test cases for the selected problem, batches their inputs, evaluates all returned test results, and stores one submission result.

The backend stops scoring after the first failed test case. Hidden test diagnostics are omitted from public API responses and provider-hidden test results are not returned.

### Supported Execution

- Problem execution mode must be `stdin`.
- Only `cpp` or `c++` is currently accepted.
- Vercel execution compiles with C++17 GCC.
- OnlineCompiler execution also uses C++17 with `g++-15`.
- Time limits are configurable from 0 to 30 seconds per problem.
- Vercel execution uses a 1-vCPU, 2048 MB sandbox and a five-minute sandbox limit.
- OnlineCompiler receives the provider's default 512 MB memory cap; the problem `memory_limit` is not forwarded.
- Judge0 language support and clients exist, but are legacy and not used by the active submission route.

### Error Handling

Compilation, runtime, timeout, wrong-answer, output-limit, and provider failures are mapped to HTTP 502 for provider outages or structured verdicts for normal execution results. Invalid languages return 501, missing problems return 404, and submissions without test cases return 400.

## Database Design

```mermaid
erDiagram
    USERS ||--o{ SUBMISSIONS : creates
    PROBLEMS ||--o{ TEST_CASES : contains
    PROBLEMS ||--o{ SUBMISSIONS : receives

    USERS {
        int id PK
        string first_name
        string second_name
        string email UK
        string password
        timestamptz created_at
    }

    PROBLEMS {
        int id PK
        string title
        string description
        string difficulty
        text constraints
        text input_format
        text output_format
        string source
        text source_url
        string original_id
        json tags
        float time_limit
        int memory_limit
        string execution_mode
        json starter_code
        timestamptz created_at
    }

    TEST_CASES {
        int id PK
        int problem_id FK
        text input_data
        text expected_out
        boolean is_hidden
    }

    SUBMISSIONS {
        int id PK
        int user_id FK
        int problem_id FK
        text source_code
        string language
        string status
        float execution_time
        float memory_used
        text stdout
        text stderr
        text compile_output
        timestamptz created_at
    }
```

The source/original-ID pair is constrained unique for imported problems. Public test cases are filtered by `is_hidden = false` in the public GET endpoint.

## Testing

The backend tests use Python's built-in `unittest`, not pytest. Activate the virtual environment and run:

```bash
python -m unittest discover -s tests -p "test_*.py"
```

Verified with the repository virtual environment:

```text
Ran 38 tests
OK
```

The suite covers:

- Submission Run/Submit workflows.
- Hidden-test privacy.
- Authentication and missing problem behavior.
- Provider timeout and gateway errors.
- OnlineCompiler batching and verdict normalization.
- Legacy Judge0 request/poll behavior.
- TACO dataset analysis and duplicate-safe imports.

Build the frontend:

```bash
cd frontend
npm run build
```

The frontend production build completes successfully with Vite.

## Deployment

The repository contains:

- `vercel.json` at the repository root.
- `frontend/vercel.json` for frontend rewrites.
- Vercel Sandbox SDK configuration in the backend.

No checked-in deployment URL or deployment-script alias is sufficient to verify a public frontend or backend. Configure CORS, database, JWT, and execution credentials in the target provider before deployment.

For a Vite frontend deployed separately, set:

```dotenv
VITE_API_BASE_URL=https://<verified-api-host>
```

Then configure the backend's `FRONTEND_ORIGINS` with the exact frontend origin.

## Contributing

1. Fork the repository and create a focused branch.
2. Preserve existing API response shapes and database constraints.
3. Add `unittest` coverage for backend behavior changes.
4. Run the backend suite and frontend build before opening a pull request.
5. Do not commit `.env`, `.env.local`, database dumps, credentials, or provider secrets.

## License

No license is currently specified in the repository. All rights remain with the repository owner until a license is added.

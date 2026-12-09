# Meridian Retail

Sample online-store backend for the University of Salford / IRIS Software Group Hack Camp.

This repository intentionally contains a mixture of security vulnerabilities, bugs, code quality issues, performance problems, and outdated dependencies for educational purposes.

For the challenge brief, see [`STUDENT_BRIEF.md`](STUDENT_BRIEF.md).

## Structure

```text
meridian-retail/
├── src/meridian/   # Application code (api, models, schemas, services, utils)
├── scripts/        # Demo data seed
├── tests/          # Smoke tests
├── uploads/        # Uploaded files
├── requirements.txt
├── run.py
├── README.md
└── STUDENT_BRIEF.md
```

## Setup

Requires Python 3.12+.

```bash
python -m venv .venv
```

Windows (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

## Run

```bash
python run.py
```

On first start the app creates `meridian.db` and loads demo data.

| URL | Purpose |
| --- | --- |
| http://127.0.0.1:8000/docs | API docs |
| http://127.0.0.1:8000/health | Health check |

## Demo accounts

| Username | Password | Role |
| --- | --- | --- |
| `admin` | `admin123` | admin |
| `alice` | `password` | customer |
| `bob` | `bobpass` | customer |

Use the login token as `Authorization: Bearer <access_token>`.

## Tests

```bash
pytest
```

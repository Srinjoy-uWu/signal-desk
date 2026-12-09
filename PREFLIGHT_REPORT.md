# Stage 0 Environment Preflight Report

**Timestamp:** 2026-12-09T21:43+05:30  
**Workspace:** `c:\Users\srinj\OneDrive\Desktop\Prompt Wars\signal-desk`  
**Status:** **PASSED** (ready for Stage 0 app skeleton / Stage 1)

## 1. Environment Versions (Verified)

| Tool | Version / Path | Notes |
|---|---|---|
| Python (active `.venv`) | `Python 3.15.2` (`C:\Users\srinj\AppData\Local\Python\bin\python.exe`) | `WindowsApps\py.exe` and `WindowsApps\python.exe` aliases are blocked in the sandbox; native Python binary works cleanly. `Python 3.12.11` is also present at `C:\msys64\ucrt64\bin\python.exe`. |
| pip (`.venv`) | `pip 26.2.2` | Verified inside `.venv\Lib\site-packages\pip` |
| Node.js | `v26.13.1` | Verified via `node --version` |
| npm | `11.20.0` | Verified via `npm --version` |
| Git | `git version 2.56.1.windows.1` | Initialized repository at `.git/` |

## 2. Actual Command Outputs

### Tooling & Python Discovery
```text
> node --version; npm --version; git --version
v26.13.1
11.20.0
git version 2.56.1.windows.1

> & "C:\Users\srinj\AppData\Local\Python\bin\python.exe" --version; & "C:\msys64\ucrt64\bin\python.exe" --version
Python 3.15.2
Python 3.12.11
```

### Virtual Environment Creation & Activation
```text
> & "C:\Users\srinj\AppData\Local\Python\bin\python.exe" -m venv --clear .venv; & ".\.venv\Scripts\Activate.ps1"; python --version; python -m pip --version
Python 3.15.2
pip 26.2.2 from C:\Users\srinj\OneDrive\Desktop\Prompt Wars\signal-desk\.venv\Lib\site-packages\pip (python 3.15)
```

### Git Initialization & `.gitignore` Verification
```text
> git init
Initialized existing Git repository in C:/Users/srinj/OneDrive/Desktop/Prompt Wars/signal-desk/.git/

> git check-ignore -v .env .venv/ node_modules/ __pycache__/ foo.pyc .pytest_cache/ secrets.json api.key cert.pem
.gitignore:2:.env	.env
.gitignore:11:.venv/	.venv/
.gitignore:24:node_modules/	node_modules/
.gitignore:13:__pycache__/	__pycache__/
.gitignore:14:*.py[cod]	foo.pyc
.gitignore:16:.pytest_cache/	.pytest_cache/
.gitignore:7:secrets.*	secrets.json
.gitignore:6:*.key	api.key
.gitignore:5:*.pem	cert.pem
```

## 3. Completed Preflight & Security Review Checklist

- [x] **Python 3.12+ verified:** `Python 3.15.2` active in `.venv` (`pip 26.2.2` working).
- [x] **Node.js, npm, Git verified:** `v26.13.1`, `11.20.0`, `2.56.1.windows.1`.
- [x] **`.venv` created and activated:** Verified via `.\.venv\Scripts\Activate.ps1`.
- [x] **Git initialized:** `.git/` created.
- [x] **`.gitignore` verified:** `.env`, `.venv/`, `node_modules/`, `__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `secrets.*`, `*.key`, and `*.pem` are all excluded.
- [x] **`ARCHITECTURE.md` & `IMPLEMENTATION_STATUS.md` reviewed against plan and security requirements:**
  - Strict parsed-host allowlisting for `rbi.org.in` and `nseindia.com` (`url_fetcher.py`).
  - HTTPS only, no credentials, no unexpected ports, no redirects (3xx rejected), no private/reserved IP destinations.
  - Cached analyst outputs reused on shock reruns (`agents.py` / `shock_lab.py`).
  - Fixture (`FIXTURE / NOT LIVE`) and stale cached data never represented as live data.
  - All probabilities, portfolio weights, and risk calculations kept in deterministic Python (`quant.py`, `forecast.py`, `portfolio.py`).

## 4. Unresolved Blockers / Watchouts

- **No blocking issues for Stage 0.**
- **Watchout (Python 3.15.2 wheels):** `Python 3.15.2` is very recent; if any binary dependency (e.g., `numpy`, `pandas`, `pydantic-core`) lacks a prebuilt PyPI wheel for 3.15 when installing packages in Stage 0/Stage 1, we can fall back or verify with a standard 3.12/3.13 Windows CPython install.
- **No frontend or backend application code generated yet**, per preflight instructions.

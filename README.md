# Nivara

An advisory analytics layer that detects recurring citizen grievance patterns, proposes root causes, recommends preventive actions, and tracks whether they worked.

Demo data is synthetic.

## Running Tests

- **Backend tests** (run from `backend/`):
  ```powershell
  cd backend
  .venv\Scripts\python.exe -m pytest -q
  ```
- **Data generator tests** (run from repo root with `PYTHONPATH=data`):
  ```powershell
  $env:PYTHONPATH = "data"
  backend\.venv\Scripts\python.exe -m pytest data/tests -q
  ```
- **Frontend tests** (run from `frontend/`):
  ```powershell
  cd frontend
  npm test
  ```

# Personal Finance Tracker

A full-stack personal finance app. Users sign up, log in, manage their own income and expense categories, record transactions, and see a dashboard with summary cards and charts. A Python analytics endpoint generates a downloadable spending report.



## Features

- Sign up and log in with bcrypt-hashed passwords and JWT authentication
- Per-user data: every query is filtered by the logged-in user
- Transactions: add, list, edit and delete
- Categories: add, list and delete, each marked as income or expense
- Summary of total income, total expense and net balance
- Dashboard with income doughnut, spending-by-category bar chart and weekday spending chart (Chart.js)
- Downloadable spending-report PNG generated server-side with pandas and Matplotlib
- Light and dark theme
- Automated tests with pytest, run against a separate test database
- Docker Compose setup for the API and PostgreSQL

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, Uvicorn |
| Database | PostgreSQL, SQLAlchemy ORM |
| Validation | Pydantic |
| Auth | JWT (python-jose), bcrypt (passlib) |
| Analytics | pandas, NumPy, Matplotlib |
| Frontend | HTML, CSS, JavaScript, Chart.js |
| Testing | pytest, httpx |
| Containers | Docker, Docker Compose |

## Project Structure

```
main.py            FastAPI app, CORS, routes, analytics endpoint
crud.py            All database queries (user-scoped)
models.py          SQLAlchemy tables: User, Category, Transaction
schemas.py         Pydantic request and response schemas
auth.py            Password hashing and JWT creation/decoding
database.py        Engine, session and Base (reads DATABASE_URL)
test_main.py       pytest test suite
login.html         Login and sign-up page
dashboard.html     Main dashboard UI
Dockerfile         API image
docker-compose.yml API + PostgreSQL stack
```

## Environment Variables

Create a `.env` file in the project root. It is git-ignored and must never be committed.

| Variable | Used for |
|---|---|
| `SECRET_KEY` | Signing JWTs. Generate with `python -c "import secrets; print(secrets.token_hex(32))"` |
| `DATABASE_URL` | Local run: PostgreSQL connection URL |
| `TEST_DATABASE_URL` | Tests: connection URL for a database whose name ends in `_test` |
| `DB_PASSWORD` | Docker Compose: password for the containerised PostgreSQL |

## Run Locally

1. Clone the repo and create a virtual environment:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Create PostgreSQL databases named `finance_tracker` and `finance_tracker_test`.
3. Create `.env` with `SECRET_KEY`, `DATABASE_URL` and `TEST_DATABASE_URL`.
4. Start the API (tables are created automatically on startup):
   ```
   uvicorn main:app --reload
   ```
5. In a second terminal, serve the frontend:
   ```
   python -m http.server 5500
   ```
6. Open `http://127.0.0.1:5500/login.html`. API docs are at `http://127.0.0.1:8000/docs`.

## Run with Docker

1. Create `.env` with `SECRET_KEY` and `DB_PASSWORD`.
2. Start the stack:
   ```
   docker compose up --build
   ```
3. The API runs on `http://127.0.0.1:8000`. Serve the frontend with `python -m http.server 5500` and open `http://127.0.0.1:5500/login.html`.

Database data is kept in the `pgdata` Docker volume. `docker compose down` keeps it, and `docker compose down -v` deletes it.

## Run Tests

```
pytest -v
```

Tests use `TEST_DATABASE_URL`, never the main database.

## API Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/` | No | Health check |
| POST | `/signup` | No | Create an account |
| POST | `/login` | No | Log in (form data), returns a JWT |
| GET | `/transactions` | Yes | List your transactions |
| POST | `/transactions` | Yes | Add a transaction |
| PUT | `/transactions/{id}` | Yes | Edit a transaction |
| DELETE | `/transactions/{id}` | Yes | Delete a transaction |
| GET | `/summary` | Yes | Total income, expense and net balance |
| GET | `/categories` | Yes | List your categories |
| POST | `/categories` | Yes | Add a category |
| DELETE | `/categories/{id}` | Yes | Delete a category |
| GET | `/analytics/spending-chart` | Yes | Spending report as a PNG image |

Protected endpoints need the header `Authorization: Bearer <token>`.

## Roadmap

- Deploy to a cloud host
- Budgets per category
- Filters by month and category, and pagination
- Stronger input validation and more tests

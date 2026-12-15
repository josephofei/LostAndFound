# Lost & Found — SCSU Campus Portal

A full-stack web application that helps Southern Connecticut State University students post, search for, and recover lost items on campus.

## Project origin

LostAndFound began as a collaborative CSC 330 software engineering project at Southern Connecticut State University. Joseph Ofei now maintains this independent continuation. The initial commit imports a sanitized snapshot of the team’s application. The original [MIT License](LICENSE) and copyright notice remain in effect.

Joseph's independent work includes the modular Flask backend, database migrations, transactional claims, React interface, regression suite and container packaging. Version 1.0 is a local release candidate. Production registration is closed pending email ownership verification.

![Student dashboard with fictional listings](docs/screenshots/dashboard.png)

[Login](docs/screenshots/login.png) · [Mobile dashboard](docs/screenshots/mobile.png) · [Profile](docs/screenshots/profile.png) · [Mobile profile](docs/screenshots/profile-mobile.png) · [Administration](docs/screenshots/admin.png)

All screenshots come from the isolated browser suite. Its fictional users have reserved example.invalid addresses. The notebook illustration is drawn by the test. Missing photos use the built-in package icon.

## Workflows

- Report a lost or found item with a description, category, location, date, color and one optional photo. Combine search criteria, sort and page through results.
- Contact the poster privately. Offer to return a lost item or request a found item. Owners review requests and can approve one, reject or reopen listings.
- Manage preferences and change passwords. Report listings and submit feedback.
- Review real totals, moderate listings, review feedback and suspend accounts from a separate administrator interface.

## Local development

Use Python 3.11, SQLite 3.35+, Node 22.23.3 and npm. Run from the repository root. Create the virtual environment only on first setup.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
(cd frontend && npm ci --legacy-peer-deps && npm run build)
```

For a first run, create a private .env from [.env.example](.env.example) without replacing existing configuration. Use a password manager to generate independent random values of at least 32 characters for SECRET_KEY and, only for local admin setup, ADMIN_SETUP_KEY. Restrict file permissions with `chmod 600 .env`. Configure COMMUNITY_NAME, COMMUNITY_SHORT_NAME and CAMPUS_DOMAIN together for custom branding.

```bash
.venv/bin/python dev.py
```

Open the [student portal](http://127.0.0.1:5055/app/#/login), [administrator portal](http://127.0.0.1:5055/app/#/admin-login) or [legacy interface](http://127.0.0.1:5055/). Use synthetic accounts. Stop with Control+C. This launcher migrates instance/modernization.sqlite3, binds only to loopback and blocks outgoing connections. Rebuild with `npm --prefix frontend run build` after frontend changes.

### Disposable demonstration

After building, run `.venv/bin/python demo.py` in a terminal. Choose two different disposable passwords at the hidden prompts. Open [student sign-in](http://127.0.0.1:5056/app/#/login) as `river@example.invalid` or [admin sign-in](http://127.0.0.1:5056/app/#/admin-login) as `moderator`. Use separate browser profiles for simultaneous roles.

Each run seeds three fictional students, an administrator and six listings in memory. Uploads use a temporary folder. The launcher suppresses email, disables registration and uses a separate cookie name. Stop with Control+C to discard the demo. Never reuse personal passwords.

## Architecture

```mermaid
flowchart TD
  UI[React 19 + TypeScript + React Router] -->|Vite build at /app/| F[Flask application factory]
  Legacy[Jinja + JavaScript] --> F
  F --> G[Session, CSRF and role checks]
  G --> B[Blueprints in routes/ and security.py]
  B --> S[Validation and domain services]
  S --> ORM[SQLAlchemy models]
  ORM --> DB[(SQLite or PostgreSQL)]
  M[Alembic migrations] --> DB
  S --> U[Private upload storage]
  B --> E[Optional mail delivery]
```

The client bundles Inter and Lucide locally. See the [frontend dependency licenses](frontend/public/assets/THIRD-PARTY.txt). Same-origin requests use HTTP-only session cookies and CSRF tokens. Messages poll every four seconds while open. See [API.md](API.md) for request fields, roles and errors.

### Database

| Model | Relationships and lifetime |
|---|---|
| Account | Unique campus email, password hash and ban flag. One student profile per account. |
| User | Name preferences and optional student identifier. Owns posts and participates in messages and claims. |
| Admin | Separate credentials with an optional student link. |
| Post | Owner, dates, type, location, description, optional color and image reference. Boolean claim status and timestamp. |
| Claim | Requester and post. Partial unique indexes allow one pending request per requester and one approval per post. Decisions serialize on the post. |
| Message | Sender and recipient profiles. Listing removal detaches the conversation. |
| Report | References a post, reason, moderation state and participant emails. |
| Feedback | Account email, star rating and comment. |
| SecurityState | Expiring hashed session or recovery references and throttling counters. |

Alembic 001 creates or adopts the baseline. Revision 002 adds classification, color, claims and indexes. Missing historical classification remains unspecified. Profile changes reuse existing fields. Migrations are forward-only. Back up data and uploads and test restoration before upgrading.

## Verification

```bash
source .venv/bin/activate
python -m pytest -q --cov=routes --cov=services --cov=app --cov=config --cov=delivery --cov=migrate --cov=models --cov=security --cov=validation --cov=responses
python tests/postgres.py /path/to/postgresql/bin
node --test tests/browser.test.js
(cd frontend && npm run check && npm run lint && npm test && npm run build && npm audit)
python tests/browser.py
python -m pip check
pipx run --spec pip-audit==2.10.1 pip-audit -r requirements-dev.txt
```

Replace `/path/to/postgresql/bin` with an installed PostgreSQL bin directory with initdb and postgres, a non-root account and a short checkout path for Unix sockets. The runner uses a new private cluster under .venv with TCP disabled and asserts the selected engine. Chrome must be installed for Playwright. Browser tests use an isolated database, synthetic users and temporary uploads.

Local release checks on December 15, 2026 passed 66 SQLite tests with one PostgreSQL-only skip, all 67 PostgreSQL tests including concurrent approval, three legacy JS checks, three Vitest component tests and two Playwright workflows. Selected backend statement coverage was 92% (965 of 1,046). See the [CI workflow](.github/workflows/verify.yml) and [GitHub Actions results](https://github.com/josephofei/LostAndFound/actions/workflows/verify.yml).

## Operations and limits

See [deployment and security](docs/operations.md) for Docker Compose, secret management, backups, migration and cleanup. The current build is intended for private review. The roadmap prioritizes verified email enrollment and audited administrator provisioning, then accessible cross-browser testing, backup restoration drills and pagination for long message threads.

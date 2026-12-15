# Lost & Found — SCSU Campus Portal

A full-stack web application that helps Southern Connecticut State University students post, search for, and recover lost items on campus.

## Project origin

LostAndFound began as a collaborative CSC 330 software engineering project at Southern Connecticut State University. Joseph Ofei now maintains this independent continuation. The initial commit imports a sanitized snapshot of the team’s application. The original [MIT License](LICENSE) and copyright notice remain in effect.

---

See the [API reference](API.md) for session setup, search filters and claim decisions. The React client uses server-side filters and supports incoming and outgoing claim requests. The original Jinja interface remains at the root URL.

## Features

- **Post listings** — Upload a photo, add a description, category, and location for a lost or found item
- **Dashboard** — View real listing totals and recent posts. The legacy dashboard also polls for new items.
- **Search & filter** — Filter listings by category (Accessories, Apparel, Books, Electronics, etc.) or search by keyword
- **Claim toggle** — Listing owners can mark their post as Claimed/Active; claimed items get a visual overlay
- **Messaging** — Students can connect with listing owners directly through in-app messaging
- **Report system** — Flag inappropriate or false listings for admin review
- **Admin panel** — Admins can review reports, ban users, and manage listings
- **Password reset** — Email-based forgot-password flow via Gmail SMTP
- **Cleanup** — A scheduled CLI command retires listings after 30 days claimed

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3, Flask |
| Database | SQLite (dev) / PostgreSQL (production) |
| ORM | Flask-SQLAlchemy |
| Auth | Flask sessions + Werkzeug password hashing |
| Email | Flask-Mail (Gmail SMTP) |
| Frontend | React, TypeScript, React Router, Vite and CSS, with legacy Jinja pages |
| Deployment | Google Cloud Run (GCP) via Dockerfile |

---

## Local Setup

Use Python 3.11, SQLite 3.35 or newer and Node 22.23.3. Run from the repository root.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

For a first run, copy `.env.example` to a private `.env` only if one does not already exist.
Use a password manager to generate separate random values of at least 32 characters
for SECRET_KEY and, if local admin registration is wanted, ADMIN_SETUP_KEY.
Never share keys or use real student data.

```bash
cd frontend
npm ci --legacy-peer-deps
npm run check
npm run lint
npm test
npm run build
cd ..
python dev.py
```

Open [Lost&Found](http://127.0.0.1:5055/app/#/login) or [administrator sign in](http://127.0.0.1:5055/app/#/admin-login). Flask serves the Vite build and API from the same origin. Rebuild after frontend changes. The browser keeps session credentials in HTTP-only cookies. CSRF tokens are requested before writes. Inter and Lucide ship locally.

With Chrome installed, run `python tests/browser.py` after building. This launches an isolated Flask server with a temporary upload directory, an in-memory database and suppressed email. Playwright writes synthetic screenshots to ignored `frontend/test-results/`. The test runner requires no real account credentials.


Legacy interface at [127.0.0.1:5055](http://127.0.0.1:5055/). The launcher initializes
`instance/modernization.sqlite3` separately from the old inspection database,
blocks outbound connections and suppresses mail. Create synthetic accounts in
this database. Use 12–256 characters for new passwords. Tests use temporary
SQLite databases and capture email in memory. Optional browser logic checks
run with `node --test tests/browser.test.js`.

### Database and operations

The factory accepts `local`, `test` and `production` (default). Use `dev.py` for offline local operation. The test configuration ignores deployment settings. To repeat the optional PostgreSQL suite, run `python tests/postgres.py /path/to/postgresql/bin` as a non-root user with a local PostgreSQL installation. The runner creates a temporary cluster inside .venv with TCP disabled and removes it at exit.

Alembic revision 001 creates or adopts the known schema. Revision 002 adds listing types, colors, claim decisions and indexes. Legacy types stay NULL until explicitly selected. Duplicate profiles need review. Upgrades are forward-only. Test on a disposable copy first and restore a backup for rollback. Run a single migration process before starting workers.


Use `python migrate.py` once against a backed-up database before starting
production workers. It creates missing tables and adds known nullable fields.
Unexpected legacy schemas require manual review. No live schema changes run
on WSGI import. Production requires HTTPS and a configured DATABASE_URL.
Enable SMTP only with ENABLE_MAIL=1 and separate mail credentials.
Uploads go to private `instance/uploads/`. Existing static files are not migrated.

Schedule `flask --app app cleanup` once daily with the intended DATABASE_URL.
This retires claims timestamped at least 30 days ago, retains participant
messages and purges expired security records. Untimestamped legacy claims
remain until reviewed. The command is not scheduled by this repository.

---

## Project Structure

```
LostAndFound/
├── app.py               # Application factory
├── config.py            # Local, test and production settings
├── frontend/            # React screens, shared UI, styles and browser tests
├── routes/              # Flask blueprints
├── services/            # Listings and claims
├── security.py          # Authentication blueprint and request guards
├── responses.py         # JSON conventions and errors
├── migrations/          # Alembic environment and revisions
├── models.py            # SQLAlchemy database models
├── requirements.txt
├── Dockerfile           # Container config for GCP Cloud Run
├── static/
│   ├── app.css          # Main stylesheet (SCSU-branded)
│   ├── dashboard.js     # Live polling, search, and filter logic
│   ├── listing_info.js  # Claim toggle, connect, and report logic
│   ├── messages.js      # In-app messaging
│   ├── profile.js       # Profile page (nickname, pronouns, delete account)
│   └── ...
└── templates/
    ├── dashboard.html
    ├── listing_info.html
    ├── createlisting.html
    ├── messages.html
    ├── profile.html
    ├── admin.html
    └── ...
```

---

## Database Models

| Model | Description |
|---|---|
| `Account` | Stores name, email, hashed password, and creation date |
| `User` | Student profile linked to an Account (username, nickname, pronouns, student ID) |
| `Post` | A lost, found or unclassified legacy listing with category, location, image, and claim status |
| `Claim` | Requester, listing, decision state and creation time |
| `Message` | Direct message between two users tied to a specific listing |
| `Report` | A report filed against a listing, reviewed by admins |
| `Admin` | Administrator credentials with an optional profile link |
| `Feedback` | Student rating and comment |
| `SecurityState` | Expiring session, recovery and rate-limit records |

---

## Deployment

The Dockerfile and Render configuration are included for reference. This independent copy has no configured deployment.

---

## License

MIT — see [LICENSE](LICENSE).

# Lost & Found — SCSU Campus Portal

A full-stack web application that helps Southern Connecticut State University students post, search for, and recover lost items on campus.

## Project origin

LostAndFound began as a collaborative CSC 330 software engineering project at Southern Connecticut State University. Joseph Ofei now maintains this independent continuation. The initial commit imports a sanitized snapshot of the team’s application. The original [MIT License](LICENSE) and copyright notice remain in effect.

---

## Features

- **Post listings** — Upload a photo, add a description, category, and location for any found item
- **Live dashboard** — Auto-refreshes every 30 seconds to show newly posted items without a manual page reload
- **Search & filter** — Filter listings by category (Accessories, Apparel, Books, Electronics, etc.) or search by keyword
- **Claim toggle** — Listing owners can mark their post as Claimed/Active; claimed items get a visual overlay
- **Messaging** — Students can connect with listing owners directly through in-app messaging
- **Report system** — Flag inappropriate or false listings for admin review
- **Admin panel** — Admins can review reports, ban users, and manage listings
- **Password reset** — Email-based forgot-password flow via Gmail SMTP
- **Automatic cleanup** — Claimed listings are automatically removed after 30 days

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3, Flask |
| Database | SQLite (dev) / PostgreSQL (production) |
| ORM | Flask-SQLAlchemy |
| Auth | Flask sessions + Werkzeug password hashing |
| Email | Flask-Mail (Gmail SMTP) |
| Frontend | Vanilla JS, Jinja2 templates, custom CSS |
| Deployment | Google Cloud Run (GCP) via Dockerfile |

---

## Local Setup

### 1. Open the project

Open a terminal in the directory containing `app.py` and `requirements.txt`.

### 2. Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env` and set `SECRET_KEY` to a unique random value. Generate one locally with `python -c "import secrets; print(secrets.token_hex(32))"`. Keep it private.

Leave DATABASE_URL unset for SQLite. Email delivery requires MAIL_USERNAME and MAIL_PASSWORD. Administrator registration stays disabled until ADMIN_SETUP_KEY is set.


### 5. Initialize the database

```bash
python init.py
```

### 6. Run the app

```bash
flask run
```

Open [http://localhost:5000](http://localhost:5000) in your browser.

---

## Project Structure

```
LostAndFound/
├── app.py               # Flask routes and API endpoints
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
| `Post` | A found-item listing with category, location, image, and claim status |
| `Message` | Direct message between two users tied to a specific listing |
| `Report` | A report filed against a listing, reviewed by admins |
| `Admin` | Admin account (independent of student accounts) |

---

## Deployment

The Dockerfile and Render configuration are included for reference. This independent copy has no configured deployment.

---

## License

MIT — see [LICENSE](LICENSE).

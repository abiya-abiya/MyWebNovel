# MyWebNovel

A website to read, write and translate web novels in Uzbek, English and Russian.

**Now:** all milestones are built, but the site is not launched. [What is left](docs/04-build-order.md#before-the-site-opens). The full plan is in [docs](docs/01-requirements.md).

## Start it on your computer

You need Python 3.12 or newer, Node.js 22 and Docker.

Run each step by itself and wait until it finishes.

**1. Database and Redis** (from the main folder)

```bash
docker compose up -d --wait
```

**2. Backend**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
```

Create your admin account. It asks for an email, a username and a password:

```bash
python manage.py createsuperuser
```

Start Django and leave this terminal open:

```bash
python manage.py runserver
```

**3. Celery worker** (in a second terminal)

It sends emails and notifications. Without it the site works, but these wait. Restart it after you change the backend code.

```bash
cd backend
source .venv/bin/activate
celery -A config worker --concurrency 2 --loglevel info
```

**4. Frontend** (in a third terminal)

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

| Address | What it is |
|---|---|
| http://localhost:3000 | The website |
| http://localhost:8000/admin/ | Admin panel |
| http://localhost:8000/api/docs/ | API documentation |

### Emails

On your computer no real email is sent. The text of each email, with its link, appears in the terminal where the Celery worker runs.

### "The server is not answering"

Open http://localhost:8000/api/v1/health

| What you see | What to do |
|---|---|
| The page does not open | Django is not running. Run `python manage.py runserver` |
| `{"status": "error"}` | The database is not running. Run `docker compose up -d --wait` |
| `{"status": "ok"}` | Django works. Check `API_URL` in `frontend/.env.local` and restart `npm run dev` |

## Backups

```bash
scripts/backup.sh ~/mywebnovel-backups
```

To look inside a backup, restore it into a new database. The one in use does not change:

```bash
scripts/restore.sh ~/mywebnovel-backups/2026-01-31_03-00-00 mywebnovel_restored
```

## Check your work

```bash
cd backend && python manage.py test
cd frontend && npm run check-messages && npm run typecheck && npm test
```

## Where things are

| Folder | Contents |
|---|---|
| `docs` | Requirements, database, API and build order |
| `backend/config` | Django settings and main addresses |
| `backend/apps` | One folder for each part of the backend |
| `scripts` | Backup and restore |
| `frontend/src/app` | Pages |
| `frontend/messages` | Interface text, one file for each language |

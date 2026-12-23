# MyWebNovel

A website to read, write and translate web novels in Uzbek, English and Russian.

**Now:** milestones 0 (setup), 1 (accounts), 2 (people and novels) and 3 (writing) are built. Next is milestone 4 (approval). The full plan is in [docs](docs/01-requirements.md).

## Start it on your computer

You need Python 3.12 or newer, Node.js 22 and Docker.

Run each step by itself and wait until it finishes.

**1. Database** (from the main folder)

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

**3. Frontend** (in a second terminal)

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

On your computer no real email is sent. The text of each email, with its link, appears in the terminal where Django runs.

### "The server is not answering"

Open http://localhost:8000/api/v1/health

| What you see | What to do |
|---|---|
| The page does not open | Django is not running. Run `python manage.py runserver` |
| `{"status": "error"}` | The database is not running. Run `docker compose up -d --wait` |
| `{"status": "ok"}` | Django works. Check `API_URL` in `frontend/.env.local` and restart `npm run dev` |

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
| `frontend/src/app` | Pages |
| `frontend/messages` | Interface text, one file for each language |

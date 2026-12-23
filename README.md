# MyWebNovel

A website to read, write and translate web novels in Uzbek, English and Russian.

**Now:** milestone 0 (setup) is built. Next is milestone 1 (accounts). The full plan is in [docs](docs/01-requirements.md).

## Start it on your computer

You need Python 3.12 or newer, Node.js 22 and Docker.

**1. Database** (from the main folder)

```bash
docker compose up -d
```

**2. Backend**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createsuperuser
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

## Check your work

```bash
cd backend && python manage.py test
cd frontend && npm run check-messages && npm run typecheck
```

## Where things are

| Folder | Contents |
|---|---|
| `docs` | Requirements, database, API and build order |
| `backend/config` | Django settings and main addresses |
| `backend/apps` | One folder for each part of the backend |
| `frontend/src/app` | Pages |
| `frontend/messages` | Interface text, one file for each language |

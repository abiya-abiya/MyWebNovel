# MyWebNovel

A website to read, write and translate web novels in Uzbek, English and Russian. One developer, no deadline. "MyWebNovel" is a working name; the public name is not chosen yet.

## Read first

- `docs/01-requirements.md`: features, content rules, and what is not in version 1
- `docs/02-architecture-and-database.md`: tables, paragraph rules, login tokens, Celery
- `docs/03-api.md`: every endpoint
- `docs/04-build-order.md`: milestones, each with a "Done when"

The docs are the plan. If the code must differ from them, say so and update the docs in the same change.

## Status

All milestones (0 to 8) are built. The site is not launched: "Before the site opens" in `docs/04-build-order.md` lists what is left.
Build one milestone at a time. Start the next only when the "Done when" is true and the owner agrees.

## Commands

```bash
docker compose up -d --wait                 # PostgreSQL on port 5433, Redis on 6379
cd backend && source .venv/bin/activate     # use backend/.venv, not the .venv in the main folder
python manage.py migrate
python manage.py runserver
celery -A config worker --concurrency 2 --loglevel info   # in another terminal. It has no autoreload: restart it after changes
python manage.py test
python manage.py makemigrations --check --dry-run

cd frontend
npm run dev
npm run check-messages && npm run typecheck && npm test && npm run build
```

`createsuperuser` asks questions, so the owner runs it himself.
In development, emails are printed in the terminal of the Celery worker, not sent.

## Decisions already made

- Django 5.2 LTS, Django REST Framework and PostgreSQL. Next.js with TypeScript and next-intl. Plain CSS modules.
- Login tokens use PyJWT and our own code in `backend/apps/accounts/tokens.py`. The owner decided not to use simplejwt.
- The access token lives only in browser memory. The refresh token is an HttpOnly cookie. Never use localStorage for tokens.
- The browser calls `/api/v1/...` on the website, and Next.js passes it to Django (`rewrites` in `next.config.ts`). There is no CORS.
- Credits (author, translator) point to a Profile, never to a User. A Profile can exist without an account.
- A Novel has one Edition for each language. Readers switch language by chapter number.
- Comments belong to a paragraph with a permanent ID. Users can write unlimited comments. One like per user for each novel and each comment.
- The editor makes the ID of a new paragraph, and the server never changes it. This logic is in `frontend/src/lib/paragraphs.ts` and `backend/apps/novels/chapters.py`.
- An admin approves each new edition once. After that its chapters publish freely. Only `backend/apps/novels/review.py` changes the state of an edition. Admins decide on the "Review" page in the admin panel.
- Proof files of rights are in `backend/private`. Never open this folder on the web and never commit it.
- An edition whose rights are "not confirmed" stays a private draft.
- The site language and the reading language are separate.
- Celery jobs are in `tasks.py` of each app and start through `apps/core/queue.py`. The owner is learning Celery, so explain it step by step.
- Only `Comment.set_visibility` deletes, hides or shows a comment. Never change `comment_count` or `like_count` in another place.
- Uploaded pictures are always made new (`apps/core/images.py`). They are public in `backend/media`.

## Rules for the code

- Every endpoint is closed by default (`IsAuthenticated`). Open one only when `docs/03-api.md` says guests may use it.
- The API answers with error codes, not sentences. Add the text for each new code to `Errors` in all three files in `frontend/messages`.
- Never write interface text inside a component. Add it to `uz.json`, `en.json` and `ru.json`.
- Uzbek is written in Latin script with the letter ʻ (U+02BB) in oʻ and gʻ, and ’ (U+2019) for the tutuq belgisi.
- Use `Link`, `useRouter` and `usePathname` from `@/i18n/navigation`, not from Next.js.
- Never show user text as raw HTML.
- Design for a phone first: no sideways scrolling at 320 px.
- Write tests for permissions, and for people trying to go around them.
- Never commit passwords, keys or `.env`, not even made-up ones. GitGuardian watches this repo. Tests create random passwords with `secrets`.

## Working with the owner

- Use simple English. He knows Django well and is new to Celery.
- He sometimes dictates his messages, so words can be wrong ("GVT" means JWT, "salary" means Celery).
- Ask before pushing to GitHub.

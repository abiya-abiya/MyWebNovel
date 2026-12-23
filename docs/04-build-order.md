# Build order

One milestone at a time. Each ends with something that works, and the next starts only when "Done when" is true.

| # | Milestone | Build | Done when |
|---|---|---|---|
| 0 (built) | Setup | Two folders (`backend`, `frontend`), PostgreSQL in Docker, custom User model, tests on GitHub, interface text in three language files from the first page | An empty site opens in Uzbek, English and Russian and talks to the API |
| 1 (built) | Accounts | Register, verify, login, refresh, logout, reset, change email and password | A new person can register, forget their password and get back in |
| 2 (built) | People and novels | Profiles, genres, languages, novels, editions, authors, translators | Clicking an author's name shows all their works |
| 3 (built) | Writing | My works, chapter editor, paragraph IDs, draft and publish | Every row of the paragraph table in 02 has a passing test |
| 4 (built) | Approval | Submit, approve, reject, rights basis with proof file, hide | Nothing becomes public without approval, tested by trying to go around it |
| 5 (built) | Reading | Catalogue, search, novel page, reader, language switch | A guest on a phone can find a novel and switch language in the middle |
| 6 (built) | Comments and likes | Slide-in panel, counts, replies, likes | Counts stay correct after adding, deleting and hiding comments |
| 7 (built) | Library and notifications | Library, progress, Redis, Celery, bell | Publishing a chapter notifies each follower exactly once |
| 8 (built, not launched) | Launch | Reports, limits, account deletion, legal pages, backups (the proof files too), hosting | A backup was restored successfully and a copyright report was handled from start to finish |

Upload of covers and profile pictures was built with milestone 5, and merging two profiles in the admin panel with milestone 8.

## Before the site opens

These need a decision of the owner:

1. A public name, a domain and a hosting company. Then write the server files (web server, HTTPS, starting Django, Next.js and the Celery worker). The web server must send `/media/` from `backend/media`, because Django does it only in development. It must never send `backend/private`.
2. An email service (`EMAIL_URL`) and a contact address (`CONTACT_EMAIL`).
3. A lawyer reads the terms, privacy and copyright pages. They are drafts and say so. The texts are in `Legal` in `frontend/messages`.
4. New secret keys on the server. The `SECRET_KEY` in `.env.example` is public.
5. A daily backup and `clean_tokens` in cron on the server, and one more restore test there.

## Learning Celery

Steps 2 and 4 are built. Do steps 1 and 3 yourself: they show how it works.

1. Run Redis and one Celery worker on your computer.
2. Move the existing emails into `send_email`. This is small and easy to check.
3. Stop the worker, register a user, start the worker again. The email arrives late but is not lost. This shows why a queue is useful.
4. Build `notify_new_chapter`, run it twice, and check that nobody is notified twice.

## After version 1

Suggested order: leaderboard (likes already store their date), browser push (Celery is already running), ratings and reviews, Telegram login.

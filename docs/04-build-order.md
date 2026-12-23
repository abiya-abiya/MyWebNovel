# Build order

One milestone at a time. Each ends with something that works, and the next starts only when "Done when" is true.

| # | Milestone | Build | Done when |
|---|---|---|---|
| 0 (built) | Setup | Two folders (`backend`, `frontend`), PostgreSQL in Docker, custom User model, tests on GitHub, interface text in three language files from the first page | An empty site opens in Uzbek, English and Russian and talks to the API |
| 1 (built) | Accounts | Register, verify, login, refresh, logout, reset, change email and password | A new person can register, forget their password and get back in |
| 2 (built) | People and novels | Profiles, genres, languages, novels, editions, authors, translators | Clicking an author's name shows all their works |
| 3 (built) | Writing | My works, chapter editor, paragraph IDs, draft and publish | Every row of the paragraph table in 02 has a passing test |
| 4 | Approval | Submit, approve, reject, rights basis with proof file, hide. Until then, only an admin publishes, in the admin panel | Nothing becomes public without approval, tested by trying to go around it |
| 5 | Reading | Catalogue, search, novel page, reader, language switch | A guest on a phone can find a novel and switch language in the middle |
| 6 | Comments and likes | Slide-in panel, counts, replies, likes | Counts stay correct after adding, deleting and hiding comments |
| 7 | Library and notifications | Library, progress, Redis, Celery, bell | Publishing a chapter notifies each follower exactly once |
| 8 | Launch | Reports, limits, account deletion, legal pages, backups, hosting | A backup was restored successfully and a copyright report was handled from start to finish |

Not in a milestone yet: upload of covers and profile pictures, and merging two profiles in the admin panel.

## Learning Celery

You need it only at milestone 7. Until then, emails are sent directly.

1. Run Redis and one Celery worker on your computer.
2. Move the existing emails into `send_email`. This is small and easy to check.
3. Stop the worker, register a user, start the worker again. The email arrives late but is not lost. This shows why a queue is useful.
4. Build `notify_new_chapter`, run it twice, and check that nobody is notified twice.

## After version 1

Suggested order: leaderboard (likes already store their date), browser push (Celery is already running), ratings and reviews, Telegram login.

# Architecture and database

## 1. Parts of the system

| Part | Choice | Why |
|---|---|---|
| Backend | Django 5.2 LTS, Django REST Framework | Long-term support release, so it gets security fixes for years without big changes. Move to the next LTS later |
| Login tokens | PyJWT, with our own login code | Standard signed JWTs. We write the login, refresh and logout logic ourselves |
| API docs | drf-spectacular | Creates the API documentation from the code |
| Database | PostgreSQL | Reliable, with enough search for version 1 |
| Background jobs | Celery + Redis | Emails and new-chapter notices |
| Frontend | Next.js + TypeScript | It is React. Plain React sends an almost empty page first, which is weak for Google; Next.js sends the full chapter text |
| Site translation | next-intl | Uzbek, English and Russian interface text in three files |
| Editor | TipTap | Can carry a permanent ID on each paragraph |
| Images | A folder on the server (`backend/media`) | Simple, and in the daily backup. Move to S3-compatible storage when the disk becomes too small: only `STORAGES` in the settings changes |

Versions checked on 23 December 2026: DRF 3.18.3, PyJWT 2.15.1, Celery 5.7.0, drf-spectacular 0.30.0, Next.js 16.5.3, React 19.3.1.

```
Browser -> Next.js -> /api/v1 -> Django API -> PostgreSQL
                          |
                          +-> Redis -> Celery worker -> email, notifications
```

**Hosting:** put the website and the API on the same domain. `example.uz` is the website and `example.uz/api/v1` goes to Django. The browser then sees only one site, so the login cookie works without extra rules. Since March 2026 Uzbekistan's personal data law requires local storage only for some categories, such as biometric and genetic data, so foreign hosting looks possible. Confirm the conditions before launch.

## 2. Diagram

```mermaid
erDiagram
    USER |o--|| PROFILE : "has"
    NOVEL ||--|{ NOVEL_AUTHOR : "written by"
    PROFILE ||--o{ NOVEL_AUTHOR : "credited as author"
    NOVEL }o--o{ GENRE : "has"
    NOVEL ||--|{ EDITION : "exists in"
    LANGUAGE ||--o{ EDITION : "is in"
    USER ||--o{ EDITION : "owns"
    EDITION ||--o{ EDITION_TRANSLATOR : "translated by"
    PROFILE ||--o{ EDITION_TRANSLATOR : "credited as translator"
    EDITION ||--o{ CHAPTER : "contains"
    CHAPTER ||--o{ PARAGRAPH : "contains"
    PARAGRAPH ||--o{ COMMENT : "receives"
    COMMENT |o--o{ COMMENT : "has replies"
    USER |o--o{ COMMENT : "writes"
    COMMENT ||--o{ COMMENT_LIKE : "gets"
    USER ||--o{ COMMENT_LIKE : "gives"
    NOVEL ||--o{ NOVEL_LIKE : "gets"
    USER ||--o{ NOVEL_LIKE : "gives"
    USER ||--o{ LIBRARY_ITEM : "saves"
    EDITION ||--o{ LIBRARY_ITEM : "saved as"
    USER ||--o{ NOTIFICATION : "receives"
    USER |o--o{ REPORT : "sends"
```

## 3. Tables

Every table also has `id` and `created_at`.
A column is added in the milestone that first uses it. Not built yet: `avatar`, `cover`, `like_count`.

### People

**User**: `email` (unique, used to log in), `username` (unique), `password`, `is_email_verified`, `site_language`, `is_active`, `is_staff`
Create this custom user model **before the first migration**. Changing it later is painful in Django.

**Profile**: `user` (one-to-one, **may be empty**), `slug` (unique), `display_name`, `avatar`, `bio`, `created_by`
An empty `user` means the person has no account. Credits always point to a Profile, never to a User, so every name is clickable.
Every new user gets a profile at once. The `slug` is made from the name, with Cyrillic letters written in Latin. If the slug is taken, a random end is added.

**RefreshToken**: `user`, `family` (UUID, one per login), `jti` (unique), `expires_at`, `used_at`, `revoked_at`
One row for each refresh token we give out. The token itself is never stored, only its ID.

### Novels

**Language**: `code`, `name`, `is_active`. New languages are a new row, not new code. Novels can be published in active languages (uz, en, ru). The others (zh, ja, ko) can only be the original language of a novel.

**Genre**: `slug`, `name_uz`, `name_en`, `name_ru`

**Novel**: `slug` (unique), `original_title`, `original_language`, `original_url` (optional), `cover`, `status` (ongoing, completed, on_hold), `created_by`, `like_count`

**NovelAuthor**: `novel`, `profile`, `position`. Unique: novel + profile.

**Edition**: `novel`, `language`, `title`, `synopsis`, `owner`, `state`, `rejection_reason`, `rights_basis` (own_work, permission, public_domain, not_confirmed), `rights_proof` (private file), `published_at`
Unique: novel + language, counting only published editions.
The database also refuses a published edition with the rights basis `not_confirmed`.
An edition is the original when its language is the novel's `original_language`, so there is no column for it.
The original edition may be missing. A Chinese novel can have only an Uzbek edition here.

**EditionTranslator**: `edition`, `profile`, `position`. Unique: edition + profile.

Edition states:

| From | To | Who |
|---|---|---|
| draft | pending | Owner. Needs one chapter with text, a confirmed rights basis, and a proof file when the basis is `permission` |
| pending | published | Admin. The same needs are checked again |
| pending | rejected | Admin, with a reason |
| rejected | pending | Owner, after fixing |
| published | hidden | Admin |
| hidden | published | Admin. The same needs are checked again |

No other change is possible. The owner gets an email after "approved" and "rejected", and also sees the reason on the page of the work.

The proof is one PDF, JPG or PNG file of at most 5 MB. It gets a random name in a private folder on the server (`backend/private`), and only the owner and the admins can download it. A new file replaces the old one, and deleting the edition deletes the file.

While an edition is pending, and always after its first publication, only an admin can change its credits and rights. The authors of a novel are locked when any of its editions is locked.
Deleting the last edition of a novel that was never published also deletes the novel.

### Text

**Chapter**: `edition`, `number`, `title`, `state` (draft, published, hidden), `published_at`, `updated_at`. Unique: edition + number.
Language switching uses the same `number` in another edition. A prologue is chapter 0.
Readers see a chapter only when both the chapter and its edition are published. The owner may publish chapters while the edition still waits for approval.
A chapter can be deleted only before its first publication. After that, the owner moves it back to draft. A chapter hidden by an admin can be edited, but the owner cannot publish or delete it.

**Paragraph**: `id` (UUID, **permanent**), `chapter`, `position`, `text`, `comment_count`, `is_removed`

### Reader activity

**Comment**: `paragraph`, `user` (empty after account deletion), `parent` (empty, or a top-level comment on the same paragraph), `body`, `edited_at`, `is_deleted`, `is_hidden`, `like_count`
Only `Comment.set_visibility` deletes, hides or shows a comment, so `comment_count` stays correct. The admin panel uses it too.

**CommentLike**: `user`, `target` (a comment). Unique together.

**NovelLike**: `user`, `target` (a novel). Unique together. `created_at` lets us build a weekly leaderboard later without changing the table.

**LibraryItem**: `user`, `novel`, `edition`, `last_chapter_number`, `notify`. Unique: user + novel.
`edition` must belong to `novel`. It changes when the reader switches language.

**Notification**: `user`, `type` (new_chapter, comment_reply, edition_approved, edition_rejected), `edition`, `chapter`, `comment`, `read_at`
Unique: user + type + chapter for new chapters, so a repeated job cannot notify twice.

**Report**: `reporter` (empty for guests), `reporter_email`, one target (`edition`, `chapter`, `comment` or `profile`), `reason` (copyright, illegal, sexual, harassment, spam, other), `details`, `status` (open, accepted, declined), `handled_by`, `handled_at`, `admin_note`

Email verification and password reset need no tables: Django can create signed links that expire.

## 4. Paragraph rules (the hardest part)

If comments were attached to "paragraph number 5", adding one line at the top would move every comment to the wrong place. So each paragraph has an ID that never changes.

When a chapter is saved, the editor sends the full ordered list of paragraphs with their IDs, and the server does this in one database transaction:

| Change by the author | Result |
|---|---|
| Text edited or paragraph moved | Same ID, comments stay |
| New paragraph | New ID, no comments. The editor makes the ID (a random UUID) |
| Paragraph split in two | The first half keeps the ID and comments |
| Two paragraphs joined | The first ID stays, the second is removed |
| Paragraph deleted, no comments | The row is deleted |
| Paragraph deleted, has comments | `is_removed` is set. Readers no longer see it, but reports and history still work |

An empty line is not a paragraph and is not saved. "Enter" at the start of a paragraph leaves the ID with the text. Cut and paste keeps the ID, and a copy gets a new one. If the author deletes a paragraph with comments and then presses "undo", it comes back with its comments.

The server must reject an ID that belongs to another chapter. Without this check, one author could change another author's text.

The save also sends the chapter's last known `updated_at`. If it is old, the server refuses, so two open browser tabs cannot overwrite each other. Publishing does not change `updated_at`, because it does not change the text.

**Text format:** plain text with only bold and italic marks: `**bold**` and `*italic*`. Each mark switches bold or italic on or off. A real star is saved as `\*` and a real backslash as `\\`. One paragraph has at most 10,000 characters, and one chapter at most 5,000 paragraphs. The website turns those marks into React elements and never inserts raw HTML. This blocks script attacks.

**Counting:** `comment_count` and `like_count` are updated in the same transaction as the comment or like, using a database-level add, so opening a chapter needs no counting. Deleted and hidden comments do not count.

## 5. Login tokens

| Token | Lifetime | Stored where |
|---|---|---|
| Access | 15 minutes | Browser memory only |
| Refresh | 30 days, replaced at each use | HttpOnly, Secure, SameSite=Lax cookie |

- Never store tokens in `localStorage`: any injected script could read them.
- Tokens are signed with HS256 and their own secret key, separate from Django's `SECRET_KEY`. The server accepts only HS256 and checks the expiry and the token type (access or refresh).
- Each refresh gives a new refresh token and marks the old one as used.
- If a used refresh token appears again, it was probably stolen, so the whole family is revoked and that login ends. Two tabs refreshing in the same few seconds are allowed.
- Logout revokes the family of that login.
- Old rows are deleted by `python manage.py clean_tokens`, which runs once a day on the server.
- Every token carries a mark made from the user's password hash. When the password changes in any way, also in the admin panel, all older access and refresh tokens stop working at once.
- A suspended user (`is_active` = false) is refused at the next request, not after the token expires.

## 6. Celery jobs

| Job | Starts when |
|---|---|
| `send_email` | Registration, password reset, email change, approval or rejection |
| `notify_new_chapter` | A chapter is published **for the first time** in a published edition |

`notify_new_chapter` finds everyone who follows the edition with `notify` on, and creates notifications in groups of 1,000. When an edition is approved, chapters that were already waiting do not each send a notice.

Three rules:
1. Start a job only after the database transaction is saved (`transaction.on_commit`).
2. Pass an ID to the job, not a whole object.
3. A job must be safe to run twice.

Every job starts through `start()` in `backend/apps/core/queue.py`. When Redis is down, the visitor's request still works, the job is lost, and the log says so.
`send_email` makes the secret link inside the worker, so no link waits in Redis. When the email service does not answer, it tries again up to 6 times: after 30 seconds, 1 minute, 2 minutes and so on.
Tests run each job at once, without Redis.

## 7. Backups

`scripts/backup.sh <folder>` saves the database, the proof files and the pictures, and deletes backups older than 14 days. Run it once a day with cron, and copy the folder to another computer.
`scripts/restore.sh <backup> <new database>` puts a backup into a new database and a new folder. It never changes the ones in use.

# API, version 1

Base address: `/api/v1/`. JSON, except image and file uploads. Lists have pages of 20 (`?page=2`), except genres, languages, my editions and their chapters.
Access: **G** guest, **U** logged-in user, **V** verified user, **O** edition owner. An admin can do everything O can.

`{lang}` is the reading language (`uz`, `en`, `ru`). The site's own language is handled by the frontend.

## Accounts

| Method and path | Access | What it does |
|---|---|---|
| POST `/auth/register` | G | Create account, log in, send verification email. The user also gets a profile |
| POST `/auth/verify-email` | G | Confirm the email with the link's token |
| POST `/auth/verify-email/resend` | U | Send the link again |
| POST `/auth/login` | G | Return access token, set refresh cookie |
| POST `/auth/refresh` | G | New access token from the cookie. 204 for a guest |
| POST `/auth/logout` | G | Revoke this login's refresh tokens, clear the cookie |
| POST `/auth/password/forgot` | G | Send reset link. Same answer whether or not the email exists |
| POST `/auth/password/reset` | G | Set a new password with the token |
| POST `/auth/password/change` | U | Needs the current password |
| POST `/auth/email/change` | U | Send a link to the new address |
| POST `/auth/email/confirm` | G | Replace the old address |
| GET, PATCH, DELETE `/me` | U | My account: view, change the site language, delete (delete comes in milestone 8) |
| PATCH `/me/profile` | U | Display name and bio. The picture comes later |

## Profiles

| Method and path | Access | What it does |
|---|---|---|
| GET `/profiles?search=` | G | Find a person, also used when adding credits. Without `search` the list is empty |
| POST `/profiles` | V | Create a profile for an author with no account |
| GET `/profiles/{slug}` | G | Public page |
| GET `/profiles/{slug}/works?role=author` | G | Works as `author` (default) or `translator`, published only. Each novel comes once, with its editions |

## Reading

| Method and path | Access | What it does |
|---|---|---|
| GET `/genres`, GET `/languages` | G | Lists for filters. A language with `is_active` false can only be an original language |
| GET `/novels?search=&genre=&language=&status=&sort=` | G | Sort: `new`, `updated`, `likes` |
| GET `/novels/{slug}` | G | Novel, authors, and its published `editions` (language and title). The creator also sees it before publication |
| GET `/novels/{slug}/{lang}` | G | Edition: title, synopsis, translators |
| GET `/novels/{slug}/{lang}/chapters` | G | Chapter list |
| GET `/novels/{slug}/{lang}/chapters/{number}` | G | Chapter text for the reader |

Example of the chapter answer. `languages` contains only editions that have this chapter number.

```json
{
  "number": 57,
  "title": "Tog'dagi uchrashuv",
  "language": "uz",
  "languages": ["uz", "en"],
  "previous": 56,
  "next": 58,
  "paragraphs": [
    {"id": "0c9f6f0e-3a55-4b43-9a4e-0c1d5e0f7a21", "text": "Birinchi xatboshi.", "comment_count": 2},
    {"id": "7be1b8b2-61f4-4e0c-8a3f-9d2b7c4e5f10", "text": "Ikkinchi xatboshi.", "comment_count": 0}
  ]
}
```

## Writing

| Method and path | Access | What it does |
|---|---|---|
| GET `/me/editions` | U | My works, in every state |
| POST `/novels` | V | Create a novel with its first edition, in one flat object. `authors`, `translators` and `genres` are lists of slugs |
| PATCH `/novels/{slug}` | Novel creator | Genres, status, and authors before approval. The cover comes later |
| POST `/novels/{slug}/editions` | V | Add a translation |
| GET, PATCH, DELETE `/editions/{id}` | O | Manage title and synopsis, and translators before approval. Delete only before first publication |
| POST `/editions/{id}/submit` | O | Send to admin review |
| GET, POST `/editions/{id}/chapters` | O | All chapters including drafts, without their text. Or add one: without `number` it gets the next number |
| GET, PUT, DELETE `/chapters/{id}` | O | Edit. PUT sends `number`, `title`, the last known `updated_at` and the full paragraph list (rules in 02). Delete only before first publication |
| POST `/chapters/{id}/publish` | O | Publish. An empty chapter is refused |
| POST `/chapters/{id}/unpublish` | O | Back to draft |

## Comments, likes, library

| Method and path | Access | What it does |
|---|---|---|
| GET `/paragraphs/{id}/comments` | G | Comments for the slide-in panel |
| POST `/paragraphs/{id}/comments` | V | Write a comment. Add `parent` to reply |
| GET `/comments/{id}/replies` | G | Replies |
| PATCH, DELETE `/comments/{id}` | Comment writer | Edit or delete |
| PUT, DELETE `/comments/{id}/like` | V | Like, unlike |
| PUT, DELETE `/novels/{slug}/like` | V | Like, unlike |
| GET `/me/library` | U | Saved novels with last chapter read |
| PUT, PATCH, DELETE `/me/library/{slug}` | V | Save, update progress or notices, remove |

## Notifications and reports

| Method and path | Access | What it does |
|---|---|---|
| GET `/me/notifications` | U | List, newest first |
| GET `/me/notifications/unread-count` | U | Number for the bell. The site asks once a minute |
| POST `/me/notifications/read` | U | Mark some or all as read |
| POST `/reports` | G | Report content. Guests must give an email |

Approving, rejecting, hiding, suspending and merging profiles happen in the Django admin panel, so they need no API.

## Common answers

| Code | Meaning |
|---|---|
| 400 | Wrong data. The answer names each field (see below) |
| 401 | Not logged in, or the token expired |
| 403 | Logged in, but not allowed |
| 404 | Not found. Also used for other people's drafts, so their existence stays private |
| 409 | The chapter was changed in another tab, or that language is already published |
| 429 | Too many requests. Creating profiles, novels and editions: 30 in one hour for each user |

Errors contain codes, not sentences. The website turns each code into Uzbek, English or Russian (`Errors` in `frontend/messages`).

```json
{"code": "invalid", "fields": {"email": ["unique"], "password": ["password_too_short"]}}
```

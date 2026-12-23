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
| GET, PATCH, DELETE `/me` | U | My account: view, change the site language, delete. DELETE needs `current_password`, and `remove_works: true` also deletes the published works. Errors: `last_admin`, `no_admin` |
| PATCH `/me/profile` | U | Display name and bio |
| PUT, DELETE `/me/profile/avatar` | U | My picture (rules below) |

## Profiles

| Method and path | Access | What it does |
|---|---|---|
| GET `/profiles?search=` | G | Find a person, also used when adding credits. Without `search` the list is empty |
| POST `/profiles` | V | Create a profile for an author with no account |
| GET `/profiles/{slug}` | G | Public page |
| GET `/profiles/{slug}/works?role=author` | G | Works as `author` (default) or `translator`, published only. Each novel comes once, with its editions |

## Pictures

A picture is sent as a form (`multipart/form-data`) with one file, `image`: JPG, PNG or WebP, at most 5 MB and 30 million pixels. The answer is `{"image": "/media/..."}`. The server always makes a new WebP file (256 × 256 or 600 × 900), so hidden data such as the place of a photo is removed. Errors: `image_type`, `file_too_big`, `image_too_large`. Everywhere else a picture is an address, or an empty text.

## Reading

| Method and path | Access | What it does |
|---|---|---|
| GET `/genres`, GET `/languages` | G | Lists for filters. A language with `is_active` false can only be an original language |
| GET `/novels?search=&genre=&language=&status=&sort=` | G | Sort: `new`, `updated`, `likes`. The search reads titles and author names. It treats `'`, `ʻ` and `’` as the same letter |
| GET `/novels/{slug}` | G | Novel, authors, and its published `editions` (language and title). The creator also sees it before publication |
| GET `/novels/{slug}/{lang}` | G | Edition: title, synopsis, translators |
| GET `/novels/{slug}/{lang}/chapters` | G | Chapter list, without the text. All chapters at once |
| GET `/novels/{slug}/{lang}/chapters/{number}` | G | Chapter text for the reader |

Example of the chapter answer. `languages` contains only editions that have this chapter number.

```json
{
  "id": 812,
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
| PATCH `/novels/{slug}` | Novel creator | Genres, status, and authors before approval |
| PUT, DELETE `/novels/{slug}/cover` | Novel creator | The cover (see Pictures) |
| POST `/novels/{slug}/editions` | V | Add a translation |
| GET, PATCH, DELETE `/editions/{id}` | O | Manage title and synopsis, and translators and `rights_basis` before approval. Delete only before first publication |
| GET, PUT `/editions/{id}/proof` | O | Proof of the permission. PUT is a form (`multipart/form-data`) with one file, `rights_proof`. Errors: `file_type`, `file_too_big` |
| POST `/editions/{id}/submit` | O, with a verified email | Send to admin review. What is missing comes back in `fields`: `rights_basis`, `rights_proof`, `chapters`. In a wrong state: 409 `wrong_state` |
| GET, POST `/editions/{id}/chapters` | O | All chapters including drafts, without their text. Or add one: without `number` it gets the next number |
| GET, PUT, DELETE `/chapters/{id}` | O | Edit. PUT sends `number`, `title`, the last known `updated_at` and the full paragraph list (rules in 02). Delete only before first publication |
| POST `/chapters/{id}/publish` | O | Publish. An empty chapter is refused |
| POST `/chapters/{id}/unpublish` | O | Back to draft |

## Comments, likes, library

| Method and path | Access | What it does |
|---|---|---|
| GET `/paragraphs/{id}/comments` | G | Comments for the slide-in panel, newest first. A deleted or hidden comment stays in the list only while it has replies, without its text and author |
| POST `/paragraphs/{id}/comments` | V | Write a comment. Add `parent` to reply |
| GET `/comments/{id}/replies` | G | Replies |
| PATCH, DELETE `/comments/{id}` | Comment writer | Edit or delete |
| PUT, DELETE `/comments/{id}/like` | V | Like, unlike |
| PUT, DELETE `/novels/{slug}/like` | V | Like, unlike |
| GET `/novels/{slug}/mine` | U | Did I like this novel, and is it in my library? The pages are built for guests, so the browser asks this |
| GET `/me/library` | U | Saved novels with last chapter read |
| PUT, PATCH, DELETE `/me/library/{slug}` | V | Save, update progress or notices, remove. Fields: `language`, `last_chapter_number`, `notify` |

## Notifications and reports

| Method and path | Access | What it does |
|---|---|---|
| GET `/me/notifications` | U | List, newest first |
| GET `/me/notifications/unread-count` | U | Number for the bell. The site asks once a minute |
| POST `/me/notifications/read` | U | Mark as read: the notices in `ids`, or all without `ids` |
| POST `/reports` | G | Report exactly one `edition`, `chapter`, `comment` (ID) or `profile` (slug) that is public now, with `reason` and `details`. Guests must give `reporter_email` |

Approving, rejecting, hiding, suspending and merging profiles happen in the Django admin panel, so they need no API.

## Common answers

| Code | Meaning |
|---|---|
| 400 | Wrong data. The answer names each field (see below) |
| 401 | Not logged in, or the token expired |
| 403 | Logged in, but not allowed |
| 404 | Not found. Also used for other people's drafts, so their existence stays private |
| 409 | The chapter was changed in another tab, or that language is already published |
| 429 | Too many requests. For each user: 30 new profiles, novels and editions and 60 files in one hour, 20 comments and 60 likes in one minute. Reports: 10 in one hour for each user or guest address |

Errors contain codes, not sentences. The website turns each code into Uzbek, English or Russian (`Errors` in `frontend/messages`).

```json
{"code": "invalid", "fields": {"email": ["unique"], "password": ["password_too_short"]}}
```

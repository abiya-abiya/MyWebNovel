# MyWebNovel: Version 1 requirements

Status: draft 2, 23 December 2026.
"MyWebNovel" is a working name. The public name, logo and design must be our own, because Webnovel is an existing brand.

## 1. What we are building

A website where people read, write and translate web novels, with Uzbek as a first-class language. One novel can exist in several languages, and the reader can switch between them. Readers comment on a paragraph without leaving the text.

## 2. Decisions made

| Topic | Decision |
|---|---|
| Backend | Django + Django REST Framework, PostgreSQL |
| Frontend | React, through Next.js (see 02 for why) |
| Login | Email and password, with JWT built on PyJWT |
| Guests | Can read everything published. An account is needed to comment, like or save |
| Site languages | Uzbek (Latin), English, Russian. Uzbek is the default |
| Novel languages | The same three at launch. An admin can add more |
| Publishing | An admin approves each new novel or translation once. After that, its chapters publish freely |
| Comments | Attached to a paragraph, not to a sentence |
| Background jobs | Celery with Redis |
| Team | One developer, no deadline. We finish one milestone before starting the next |

## 3. Words we use

| Word | Meaning |
|---|---|
| **Novel** | The story itself, in any language |
| **Edition** | One language version of a novel. The original is an edition, and each translation is an edition |
| **Chapter** | Belongs to one edition |
| **Profile** | The public page of a person. It can exist without an account, for example for a foreign author |
| **Owner** | The user who created an edition and can edit it |

## 4. Who can do what

| Action | Guest | User | Edition owner | Admin |
|---|---|---|---|---|
| Read, search, open profiles | Yes | Yes | Yes | Yes |
| Report content | Yes, with an email | Yes | Yes | Yes |
| Like, comment, save to library | No | Yes | Yes | Yes |
| Create a novel or a translation | No | Yes | Yes | Yes |
| Edit an edition and its chapters | No | No | Own only | Yes |
| Change credits or rights after approval | No | No | No | Yes |
| Approve, reject, hide, suspend a user | No | No | No | Yes |

The user who first added a novel can also change its cover, genres and status.

"User" here means the email address is verified. An unverified user can log in and read, but cannot like, comment, save or publish.

## 5. Features

### 5.1 Accounts
- Register with email, username and password. A verification link is sent by email.
- Log in, log out, and stay logged in between visits.
- Reset a forgotten password by email link.
- Change password. Change email: the new address must be confirmed before it replaces the old one.
- Delete account. Comments stay but show "deleted user". The user chooses whether their published editions are removed; if they stay, an admin becomes the owner. Their profile stays only if published works still credit it.

### 5.2 Profiles
- Every user gets a profile: display name, picture, short bio.
- The profile shows two lists: works as **author** and works as **translator**.
- Every author and translator name on a novel page is a link to that profile.
- A profile can be created for someone with no account. If that person registers later, an admin merges the two profiles.

### 5.3 Novels and editions
- A novel has a cover, genres, original language, status (ongoing, completed, on hold) and one or more authors.
- An edition has a language, title, synopsis, zero or more translators, and its own chapters.
- One published edition per language for each novel. A second Uzbek translation of the same novel waits for version 2.

### 5.4 Language switch while reading
- The novel page and the reader show a language menu with only the languages that exist.
- Switching keeps the reader on the same chapter number: Uzbek chapter 57 opens English chapter 57.
- If that chapter is not translated yet, the site says so and opens the edition's chapter list.
- The chapter number always follows the original. Translators may not split or merge chapters in version 1.
- **Site language and reading language are separate.** A reader can use the site in Uzbek and read in English.

### 5.5 Writing
- A private "My works" area lists the user's editions and their state.
- Chapters can be saved as a draft, published or unpublished.
- The editor supports paragraphs, bold and italic. No images inside chapters.
- Editing a published chapter keeps comments on the correct paragraphs (rules in 02).

### 5.6 Publishing and moderation
1. The owner creates an edition and writes at least one chapter.
2. The owner selects the rights basis (section 6) and submits.
3. An admin approves, or rejects with a reason. The owner is notified on the site and by email.
4. After approval the owner publishes chapters without waiting.
5. Any reader can report an edition, chapter, comment or profile. An admin can hide the content and suspend the user.

Admins do this work in Django's built-in admin panel. We do not build a separate one.

### 5.7 Paragraph comments
- A small number after a paragraph shows how many comments it has. No number is shown for zero; the comment button appears when the paragraph is tapped or hovered.
- Pressing it slides a panel in: from the right on a computer, from the bottom on a phone. The reader does not lose their place.
- **There is no limit on how many comments a user can write**, on a paragraph, a chapter or a novel. Only a speed limit exists, to stop bots.
- Users can reply (one level deep) and like any comment. They can edit and delete their own.
- Each language edition has its own comments.

### 5.8 Likes and library
- A user can like as many novels and comments as they want, but can like the same novel or the same comment only once. This keeps like counts honest.
- Saving a novel to the library also follows it. The library remembers the edition and the last chapter read.

### 5.9 Notifications (inside the site)
- New chapter in a followed edition.
- Reply to my comment.
- My edition was approved or rejected.
- A bell shows the unread count. Users can turn off new-chapter notices for each novel.

### 5.10 Finding novels
- Search by title or author name. Filter by genre, language and status.
- Sort by newest, recently updated or most liked. The "most liked" sort is a simple first step towards the leaderboard.

## 6. Content rules

Each edition must have one rights basis before it can be submitted:

| Rights basis | Can be public? |
|---|---|
| My own work | Yes |
| I have the author's permission (proof attached) | Yes |
| Public domain | Yes |
| Not confirmed yet | **No.** It stays a private draft until permission arrives |

This lets translation work start immediately while authors are being contacted. The site owner is the first person a rights holder will complain to, so this rule protects the whole site.

Not allowed: illegal content, sexually explicit content, hate or harassment, spam, and copying another person's work. Copyright reports are handled first, and the content is hidden while it is checked.

Before launch we need a terms of use page, a privacy page and a copyright contact address. A local lawyer should read them.

## 7. Quality rules

- Works well on a phone first. Most reading happens there.
- Published chapter pages are readable by search engines.
- Passwords are stored only as Django's secure hashes. Chapter and comment text is never displayed as raw HTML.
- Limits on login, registration, password reset, comments and reports, to stop bots.
- The forgotten-password form never reveals whether an email is registered.
- Daily database backup, and one real restore test before launch.
- Automated tests for permissions, the publishing flow and paragraph editing.

## 8. Not in version 1

Leaderboard, browser or phone push, ratings and reviews, comments on a whole chapter, payments, mobile app, recommendations, Google or Telegram login, images in chapters, two translations in the same language, several people editing one edition, private messages, Uzbek Cyrillic.

## 9. Still open

1. The public name and domain.
2. Where to host the site and which email service to use.
3. Is violent but legal content allowed with an age warning? Until decided: allowed, with no special label.

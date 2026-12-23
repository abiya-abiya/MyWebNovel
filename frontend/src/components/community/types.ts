import type { Face } from "@/lib/api";

export type Mine = {
  is_liked: boolean;
  library: { language: string; last_chapter_number: number | null; notify: boolean } | null;
};

export type Comment = {
  id: number;
  parent: number | null;
  /** null: a deleted user, or a comment that is gone. */
  author: Face | null;
  body: string;
  /** Deleted or hidden, but it still has answers. */
  is_gone: boolean;
  is_mine: boolean;
  is_liked: boolean;
  like_count: number;
  reply_count: number;
  created_at: string;
  edited_at: string | null;
};

export type LibraryItem = {
  slug: string;
  cover: string;
  title: string;
  language: { code: string; name: string };
  last_chapter_number: number | null;
  /** The newest chapter that readers can open. */
  last_published: number | null;
  notify: boolean;
};

export type Notice = {
  id: number;
  type: "new_chapter" | "comment_reply" | "edition_approved" | "edition_rejected";
  novel: string;
  edition: number;
  language: string;
  title: string;
  number: number | null;
  paragraph: string | null;
  author: string;
  is_read: boolean;
  created_at: string;
};

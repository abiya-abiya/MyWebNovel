import type { Edition } from "@/lib/api";
import type { ApiParagraph } from "@/lib/paragraphs";

export type MyEdition = Edition & {
  id: number;
  novel: string;
  state: "draft" | "pending" | "published" | "rejected" | "hidden";
  published_at: string | null;
};

export type ChapterRow = {
  id: number;
  number: number;
  title: string;
  state: "draft" | "published" | "hidden";
  published_at: string | null;
};

/** updated_at stays a string: a JavaScript Date would cut its last digits. */
export type MyChapter = ChapterRow & { edition: number; updated_at: string; paragraphs: ApiParagraph[] };

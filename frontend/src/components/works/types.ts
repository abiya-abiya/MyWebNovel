import type { Edition } from "@/lib/api";
import type { ApiParagraph } from "@/lib/paragraphs";

export type MyEdition = Edition & {
  id: number;
  novel: string;
  state: "draft" | "pending" | "published" | "rejected" | "hidden";
  /** The words of the admin. An old one stays here after the edition is sent again. */
  rejection_reason: string;
  rights_basis: "own_work" | "permission" | "public_domain" | "not_confirmed";
  has_proof: boolean;
  /** The cover belongs to the novel, so translators share it. */
  cover: string;
  can_change_cover: boolean;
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

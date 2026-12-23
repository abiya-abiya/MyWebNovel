import { defineRouting } from "next-intl/routing";

// The language of the site itself. The language of a novel is separate.
export const routing = defineRouting({
  locales: ["uz", "en", "ru"],
  defaultLocale: "uz",
  localeCookie: { maxAge: 60 * 60 * 24 * 365 },
});

export type SiteLanguage = (typeof routing.locales)[number];

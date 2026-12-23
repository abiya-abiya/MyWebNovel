import type messages from "../../messages/uz.json";
import type { routing } from "./routing";

// Makes TypeScript complain when a page uses a text that does not exist.
declare module "next-intl" {
  interface AppConfig {
    Locale: (typeof routing.locales)[number];
    Messages: typeof messages;
  }
}

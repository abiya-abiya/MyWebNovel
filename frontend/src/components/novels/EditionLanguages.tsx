import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import type { EditionLink } from "@/lib/api";
import styles from "./novels.module.css";

type Props = { slug: string; editions: EditionLink[]; lang: string; chapter?: number };

/** The languages of a novel. In the reader, the chapter number stays the same. */
export function EditionLanguages({ slug, editions, lang, chapter }: Props) {
  const t = useTranslations("Novel");
  if (editions.length < 2) return null;
  return (
    <nav aria-label={t("languages")} className={styles.languages}>
      {editions.map(({ language }) => (
        <Link
          key={language.code}
          href={`/novels/${slug}/${language.code}${chapter === undefined ? "" : `/${chapter}`}`}
          lang={language.code}
          aria-current={language.code === lang ? "page" : undefined}
          // Another language may not have this chapter. Then the answer is a message, not a page to load early.
          prefetch={chapter === undefined ? undefined : false}
        >
          {language.name}
        </Link>
      ))}
    </nav>
  );
}

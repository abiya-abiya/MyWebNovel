import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { type CatalogueNovel, pickEdition } from "@/lib/api";
import { Cover } from "../Pictures";
import styles from "./novels.module.css";

type Props = {
  novels: CatalogueNovel[];
  /** Which edition to open: the chosen language, or the language of the site. */
  language: string;
};

export function NovelList({ novels, language }: Props) {
  const t = useTranslations("Novel");
  return (
    <ul className={styles.cards}>
      {novels.map(({ slug, cover, editions, authors, status, like_count }) => {
        const shown = pickEdition(editions, language);
        return (
          <li key={slug} className={styles.card}>
            <Cover work={{ cover, title: shown.title }} />
            <div className={styles.about}>
              <h2 lang={shown.language.code}>
                <Link href={`/novels/${slug}/${shown.language.code}`}>{shown.title}</Link>
              </h2>
              <p>{authors.map((author) => author.display_name).join(", ")}</p>
              <p>{editions.map((edition) => edition.language.name).join(" · ")}</p>
              <p>
                {t(`status_${status}`)}
                {like_count > 0 && ` · ♥ ${like_count}`}
              </p>
            </div>
          </li>
        );
      })}
    </ul>
  );
}

import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import styles from "./legal.module.css";

type Name = "terms" | "privacy" | "copyright";

export async function legalTitle(name: Name) {
  const t = await getTranslations("Legal");
  return { title: t(`${name}.title`) };
}

export function LegalPage({ name }: { name: Name }) {
  const t = useTranslations("Legal");
  const parts = Object.values(t.raw(`${name}.parts` as never) as Record<string, { title: string; text: string }>);
  const email = process.env.CONTACT_EMAIL;
  return (
    <>
      <h1 className={styles.title}>{t(`${name}.title`)}</h1>
      <p className={styles.draft}>{t("draft")}</p>
      {parts.map((part) => (
        <section key={part.title}>
          <h2 className={styles.subtitle}>{part.title}</h2>
          <p className={styles.text}>{part.text}</p>
        </section>
      ))}
      <h2 className={styles.subtitle}>{t("contact")}</h2>
      <p className={styles.text}>{email ? <a href={`mailto:${email}`}>{email}</a> : t("noContact")}</p>
    </>
  );
}

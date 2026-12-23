import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import styles from "./page.module.css";

export default function NotFound() {
  const t = useTranslations("NotFound");
  return (
    <>
      <h1 className={styles.title}>{t("title")}</h1>
      <p className={styles.text}>{t("text")}</p>
      <Link href="/">{t("home")}</Link>
    </>
  );
}

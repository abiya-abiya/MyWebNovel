import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import styles from "./account.module.css";

type Name =
  | "Login"
  | "Register"
  | "ForgotPassword"
  | "ResetPassword"
  | "VerifyEmail"
  | "ConfirmEmail"
  | "Account"
  | "Works"
  | "NewWork"
  | "Library"
  | "Notices"
  | "Report";

export async function pageTitle(name: Name) {
  const t = await getTranslations(name);
  return { title: t("title") };
}

export function AccountPage({ name, children }: { name: Name; children: React.ReactNode }) {
  const t = useTranslations(name);
  return (
    <>
      <h1 className={styles.title}>{t("title")}</h1>
      {children}
    </>
  );
}

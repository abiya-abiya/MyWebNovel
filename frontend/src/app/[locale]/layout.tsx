import type { Metadata } from "next";
import { hasLocale, NextIntlClientProvider } from "next-intl";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { notFound } from "next/navigation";
import { AccountMenu } from "@/components/AccountMenu";
import { AuthProvider } from "@/components/AuthProvider";
import { LanguageSwitch } from "@/components/LanguageSwitch";
import { Link } from "@/i18n/navigation";
import { routing } from "@/i18n/routing";
import "../globals.css";
import styles from "./layout.module.css";

type Props = {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
};

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  const t = await getTranslations({ locale, namespace: "Site" });
  return { title: { default: t("name"), template: `%s | ${t("name")}` }, description: t("description") };
}

export default async function SiteLayout({ children, params }: Props) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  setRequestLocale(locale);
  const t = await getTranslations("Site");

  return (
    <html lang={locale}>
      <body>
        <NextIntlClientProvider>
          <AuthProvider>
            <header className={styles.header}>
              <Link href="/" className={styles.name}>
                {t("name")}
              </Link>
              <AccountMenu />
              <LanguageSwitch />
            </header>
            <main className={styles.main}>{children}</main>
            <footer className={styles.footer}>
              <Link href="/terms">{t("terms")}</Link>
              <Link href="/privacy">{t("privacy")}</Link>
              <Link href="/copyright">{t("copyright")}</Link>
            </footer>
          </AuthProvider>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}

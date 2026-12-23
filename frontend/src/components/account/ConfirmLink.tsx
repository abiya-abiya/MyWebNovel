"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api-client";
import { useAuth } from "../AuthProvider";
import { tokenFromAddress } from "./emailLink";
import { Form } from "./Form";
import styles from "./account.module.css";

type Props = { page: "VerifyEmail" | "ConfirmEmail"; path: "auth/verify-email" | "auth/email/confirm" };

/** The person presses a button, because some email programs open every link by themselves. */
export function ConfirmLink({ page, path }: Props) {
  const t = useTranslations(page);
  const { reload } = useAuth();
  const [done, setDone] = useState(false);

  if (done) {
    return (
      <>
        <p role="status" className={styles.good}>
          {t("done")}
        </p>
        <Link href="/">{t("home")}</Link>
      </>
    );
  }
  return (
    <>
      <p className={styles.text}>{t("text")}</p>
      <Form
        submitLabel={t("submit")}
        send={() => api("POST", path, { token: tokenFromAddress() })}
        onDone={() => {
          setDone(true);
          void reload();
        }}
      >
        {() => null}
      </Form>
    </>
  );
}

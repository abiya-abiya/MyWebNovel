"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api-client";
import { useAuth } from "../AuthProvider";
import { tokenFromAddress } from "./emailLink";
import { Field, Form } from "./Form";
import styles from "./account.module.css";

export function ResetPasswordForm() {
  const t = useTranslations("ResetPassword");
  const f = useTranslations("Form");
  const { reload } = useAuth();
  const [done, setDone] = useState(false);

  if (done) {
    return (
      <>
        <p role="status" className={styles.good}>
          {t("done")}
        </p>
        <Link href="/login">{t("login")}</Link>
      </>
    );
  }
  return (
    <>
      <Form
        submitLabel={t("submit")}
        send={(values) => api("POST", "auth/password/reset", { ...values, token: tokenFromAddress() })}
        onDone={() => {
          setDone(true);
          void reload(); // Older logins are over, also in this browser.
        }}
      >
        {(errors) => (
          <Field
            name="password"
            type="password"
            label={f("newPassword")}
            hint={f("passwordHint")}
            autoComplete="new-password"
            errors={errors}
          />
        )}
      </Form>
      <p className={styles.links}>
        <Link href="/forgot-password">{t("again")}</Link>
      </p>
    </>
  );
}

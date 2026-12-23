"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { useRouter } from "@/i18n/navigation";
import { api, type LoginAnswer } from "@/lib/api-client";
import { useAuth } from "../AuthProvider";
import { DeleteAccount } from "./DeleteAccount";
import { Field, Form } from "./Form";
import formStyles from "./Form.module.css";
import { ProfileSettings } from "./ProfileSettings";
import styles from "./account.module.css";

export function AccountSettings() {
  const t = useTranslations("Account");
  const f = useTranslations("Form");
  const errors = useTranslations("Errors");
  const router = useRouter();
  const { user, accept, logout } = useAuth();
  const [passwordChanged, setPasswordChanged] = useState(false);
  const [emailSent, setEmailSent] = useState(false);
  const [logoutFailed, setLogoutFailed] = useState(false);

  useEffect(() => {
    if (user === null) router.replace("/login");
  }, [user, router]);

  if (!user) return null;

  return (
    <>
      <p className={styles.text}>
        <strong>{user.username}</strong>
        <br />
        {user.email}
      </p>

      {!user.is_email_verified && (
        <section className={styles.notice}>
          <h2>{t("verifyTitle")}</h2>
          <p>{t("verifyText", { email: user.email })}</p>
          <ResendButton />
        </section>
      )}

      <ProfileSettings slug={user.profile.slug} />

      <section className={styles.section}>
        <h2>{t("passwordTitle")}</h2>
        <Form<LoginAnswer>
          submitLabel={t("passwordSubmit")}
          send={(values) => api("POST", "auth/password/change", values)}
          onDone={(answer) => {
            accept(answer);
            setPasswordChanged(true);
          }}
        >
          {(errors) => (
            <>
              <Field
                name="current_password"
                type="password"
                label={f("currentPassword")}
                autoComplete="current-password"
                errors={errors}
              />
              <Field
                name="password"
                type="password"
                label={f("newPassword")}
                hint={f("passwordHint")}
                autoComplete="new-password"
                errors={errors}
              />
            </>
          )}
        </Form>
        {passwordChanged && (
          <p role="status" className={styles.good}>
            {t("passwordDone")}
          </p>
        )}
      </section>

      <section className={styles.section}>
        <h2>{t("emailTitle")}</h2>
        <Form
          submitLabel={t("emailSubmit")}
          send={(values) => api("POST", "auth/email/change", values)}
          onDone={() => setEmailSent(true)}
        >
          {(errors) => (
            <>
              <Field name="email" type="email" label={f("newEmail")} autoComplete="email" errors={errors} />
              <Field
                name="current_password"
                type="password"
                label={f("currentPassword")}
                autoComplete="current-password"
                errors={errors}
              />
            </>
          )}
        </Form>
        {emailSent && (
          <p role="status" className={styles.good}>
            {t("emailDone")}
          </p>
        )}
      </section>

      <section className={styles.section}>
        <button
          type="button"
          className={styles.quietButton}
          onClick={async () => setLogoutFailed(!(await logout()))}
        >
          {t("logout")}
        </button>
        {logoutFailed && (
          <p role="alert" className={formStyles.error}>
            {errors("network")}
          </p>
        )}
      </section>

      <DeleteAccount />
    </>
  );
}

function ResendButton() {
  const t = useTranslations("Account");
  const [state, setState] = useState<"ready" | "sending" | "sent" | "failed">("ready");

  async function resend() {
    setState("sending");
    const result = await api("POST", "auth/verify-email/resend");
    setState(result.ok ? "sent" : "failed");
  }

  if (state === "sent") return <p role="status">{t("resendDone")}</p>;
  return (
    <>
      <button type="button" className={styles.quietButton} disabled={state === "sending"} onClick={resend}>
        {t("resend")}
      </button>
      {state === "failed" && <p role="alert">{t("resendFailed")}</p>}
    </>
  );
}

"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { api } from "@/lib/api-client";
import { Field, Form } from "../account/Form";
import styles from "../account/account.module.css";
import { useAuth } from "../AuthProvider";

const REASONS = ["copyright", "illegal", "sexual", "harassment", "spam", "other"] as const;

export function ReportForm({ target, id }: { target: string; id: string }) {
  const t = useTranslations("Report");
  const { user } = useAuth();
  const [sent, setSent] = useState(false);

  if (user === undefined) return null;
  if (sent) return <p role="status">{t("sent")}</p>;
  return (
    <>
      <p className={styles.text}>{t(`target_${target}` as never)}</p>
      <Form
        submitLabel={t("submit")}
        send={async (values) => {
          const result = await api("POST", "reports", { ...values, [target]: id });
          // The page is old: the thing was already hidden or deleted.
          if (!result.ok && result.error.fields[target]) result.error.fields.non_field_errors = ["not_found"];
          return result;
        }}
        onDone={() => setSent(true)}
      >
        {(errors) => (
          <>
            <Field
              name="reason"
              label={t("reason")}
              options={[{ value: "", label: t("choose") }, ...REASONS.map((value) => ({ value, label: t(value) }))]}
              errors={errors}
            />
            <Field name="details" label={t("details")} hint={t("detailsHint")} multiline errors={errors} />
            {!user && (
              <Field
                name="reporter_email"
                type="email"
                label={t("email")}
                hint={t("emailHint")}
                autoComplete="email"
                errors={errors}
              />
            )}
          </>
        )}
      </Form>
    </>
  );
}

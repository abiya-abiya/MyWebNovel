import { useTranslations } from "next-intl";
import { useState } from "react";
import { api, type ApiResult } from "@/lib/api-client";
import { Field, Form } from "../account/Form";
import { Problem } from "./Problem";
import type { MyEdition } from "./types";
import styles from "./works.module.css";

const RIGHTS = ["own_work", "permission", "public_domain", "not_confirmed"] as const;
/** The same number is in backend/apps/novels/proofs.py. */
const MAX_SIZE = 5 * 1024 * 1024;

type Props = { edition: MyEdition; onChange: (edition: MyEdition) => void };

/** The rights, the proof file and the button that sends the edition to the admins. */
export function SendForReview({ edition, onChange }: Props) {
  const t = useTranslations("Review");
  const [rights, setRights] = useState<string>(edition.rights_basis);
  const [problem, setProblem] = useState("");
  const path = `editions/${edition.id}`;

  if (edition.state === "pending") {
    return (
      <p role="status" className={styles.notice}>
        {t("waiting")}
      </p>
    );
  }
  if (edition.state !== "draft" && edition.state !== "rejected") return null;

  /** One button, three steps. A step that is done stays done, even if the next one fails. */
  async function send(values: Record<string, string>): Promise<ApiResult<MyEdition>> {
    const file = values.rights_proof as unknown as File | undefined;
    // Next.js cuts a request at 10 MB, and then Django waits for the rest. So a big file must not leave the browser.
    if (file && file.size > MAX_SIZE) {
      return { ok: false, status: 400, error: { code: "invalid", fields: { rights_proof: ["file_too_big"] } } };
    }
    let result: ApiResult<MyEdition> = await api("PATCH", path, { rights_basis: values.rights_basis });
    if (result.ok && file?.size) {
      const body = new FormData();
      body.set("rights_proof", file);
      result = await api("PUT", `${path}/proof`, body);
    }
    if (!result.ok) return result;
    onChange(result.data);
    return api<MyEdition>("POST", `${path}/submit`);
  }

  async function download() {
    const result = await api<Blob>("GET", `${path}/proof`);
    setProblem(result.ok ? "" : result.error.code);
    if (!result.ok) return;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(result.data);
    link.download = `rights-${edition.id}.${result.data.type.split("/")[1]}`;
    link.click();
    // Not at once: Safari on a phone starts the download a little later.
    setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
  }

  return (
    <section>
      <h2 className={styles.subtitle}>{t("title")}</h2>
      {edition.state === "rejected" && (
        <div className={styles.notice}>
          <strong>{t("reason")}</strong>
          <p className={styles.reason}>{edition.rejection_reason}</p>
        </div>
      )}
      <p className={styles.muted}>{t("intro")}</p>
      <Form<MyEdition> submitLabel={t("submit")} send={send} onDone={onChange}>
        {(errors) => (
          <>
            <Field
              name="rights_basis"
              label={t("rights")}
              options={RIGHTS.map((value) => ({ value, label: t(value) }))}
              defaultValue={edition.rights_basis}
              onChange={setRights}
              errors={errors}
            />
            {rights === "permission" && (
              <>
                <Field
                  name="rights_proof"
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png"
                  label={t("proof")}
                  hint={t("proofHint")}
                  errors={errors}
                />
                {edition.has_proof && (
                  <div>
                    <p className={styles.note}>{t("hasProof")}</p>
                    <button type="button" className={styles.quiet} onClick={download}>
                      {t("download")}
                    </button>
                    <Problem code={problem} />
                  </div>
                )}
              </>
            )}
            <Problem code={errors.chapters?.[0] ?? ""} field="chapters" />
          </>
        )}
      </Form>
    </section>
  );
}

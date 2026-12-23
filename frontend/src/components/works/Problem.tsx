import { useErrorText } from "../account/Form";
import styles from "../account/Form.module.css";

export function Problem({ code, field }: { code: string; field?: string }) {
  const errorText = useErrorText();
  if (!code) return null;
  return (
    <p role="alert" className={styles.error}>
      {errorText(code, field)}
    </p>
  );
}

import { LegalPage, legalTitle } from "@/components/legal/LegalPage";

export const generateMetadata = () => legalTitle("terms");

export default function Page() {
  return <LegalPage name="terms" />;
}

import { LegalPage, legalTitle } from "@/components/legal/LegalPage";

export const generateMetadata = () => legalTitle("privacy");

export default function Page() {
  return <LegalPage name="privacy" />;
}

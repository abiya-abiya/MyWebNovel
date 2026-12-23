import { LegalPage, legalTitle } from "@/components/legal/LegalPage";

export const generateMetadata = () => legalTitle("copyright");

export default function Page() {
  return <LegalPage name="copyright" />;
}

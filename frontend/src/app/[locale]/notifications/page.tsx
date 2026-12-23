import { AccountPage, pageTitle } from "@/components/account/AccountPage";
import { Notices } from "@/components/community/Notices";

export const generateMetadata = () => pageTitle("Notices");

export default function Page() {
  return (
    <AccountPage name="Notices">
      <Notices />
    </AccountPage>
  );
}

import { AccountSettings } from "@/components/account/AccountSettings";
import { AccountPage, pageTitle } from "@/components/account/AccountPage";

export const generateMetadata = () => pageTitle("Account");

export default function Page() {
  return (
    <AccountPage name="Account">
      <AccountSettings />
    </AccountPage>
  );
}

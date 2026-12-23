import { ConfirmLink } from "@/components/account/ConfirmLink";
import { AccountPage, pageTitle } from "@/components/account/AccountPage";

export const generateMetadata = () => pageTitle("ConfirmEmail");

export default function Page() {
  return (
    <AccountPage name="ConfirmEmail">
      <ConfirmLink page="ConfirmEmail" path="auth/email/confirm" />
    </AccountPage>
  );
}

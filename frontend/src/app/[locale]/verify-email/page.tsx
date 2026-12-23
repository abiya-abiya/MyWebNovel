import { ConfirmLink } from "@/components/account/ConfirmLink";
import { AccountPage, pageTitle } from "@/components/account/AccountPage";

export const generateMetadata = () => pageTitle("VerifyEmail");

export default function Page() {
  return (
    <AccountPage name="VerifyEmail">
      <ConfirmLink page="VerifyEmail" path="auth/verify-email" />
    </AccountPage>
  );
}

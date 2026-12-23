import { ForgotPasswordForm } from "@/components/account/ForgotPasswordForm";
import { AccountPage, pageTitle } from "@/components/account/AccountPage";

export const generateMetadata = () => pageTitle("ForgotPassword");

export default function Page() {
  return (
    <AccountPage name="ForgotPassword">
      <ForgotPasswordForm />
    </AccountPage>
  );
}

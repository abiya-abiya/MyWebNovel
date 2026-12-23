import { ResetPasswordForm } from "@/components/account/ResetPasswordForm";
import { AccountPage, pageTitle } from "@/components/account/AccountPage";

export const generateMetadata = () => pageTitle("ResetPassword");

export default function Page() {
  return (
    <AccountPage name="ResetPassword">
      <ResetPasswordForm />
    </AccountPage>
  );
}

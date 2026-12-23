import { LoginForm } from "@/components/account/LoginForm";
import { AccountPage, pageTitle } from "@/components/account/AccountPage";

export const generateMetadata = () => pageTitle("Login");

export default function Page() {
  return (
    <AccountPage name="Login">
      <LoginForm />
    </AccountPage>
  );
}

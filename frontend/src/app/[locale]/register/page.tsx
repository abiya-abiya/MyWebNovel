import { RegisterForm } from "@/components/account/RegisterForm";
import { AccountPage, pageTitle } from "@/components/account/AccountPage";

export const generateMetadata = () => pageTitle("Register");

export default function Page() {
  return (
    <AccountPage name="Register">
      <RegisterForm />
    </AccountPage>
  );
}

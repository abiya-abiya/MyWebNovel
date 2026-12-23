import logging

from django.conf import settings
from django.core.mail import send_mail

from . import email_links

logger = logging.getLogger(__name__)

# {name} is the username, {link} is the page to open, {new_email} is the new address.
TEXTS = {
    "verify": {
        "uz": (
            "Emailingizni tasdiqlang",
            "Salom, {name}!\n\nMyWebNovel’da roʻyxatdan oʻtganingiz uchun rahmat. Emailingizni tasdiqlash uchun "
            "havolani oching:\n\n{link}\n\nHavola 3 kun ishlaydi. Agar siz roʻyxatdan oʻtmagan boʻlsangiz, bu xatga eʼtibor bermang.",
        ),
        "en": (
            "Confirm your email",
            "Hello, {name}!\n\nThank you for joining MyWebNovel. Open this link to confirm your email:\n\n{link}\n\n"
            "The link works for 3 days. If you did not register, ignore this email.",
        ),
        "ru": (
            "Подтвердите email",
            "Здравствуйте, {name}!\n\nСпасибо за регистрацию на MyWebNovel. Чтобы подтвердить email, откройте ссылку:\n\n"
            "{link}\n\nСсылка действует 3 дня. Если вы не регистрировались, не обращайте внимания на это письмо.",
        ),
    },
    "reset": {
        "uz": (
            "Parolni tiklash",
            "Salom, {name}!\n\nYangi parol oʻrnatish uchun havolani oching:\n\n{link}\n\nHavola 1 soat ishlaydi. "
            "Agar buni siz soʻramagan boʻlsangiz, hech narsa qilmang: parolingiz oʻzgarmaydi.",
        ),
        "en": (
            "Reset your password",
            "Hello, {name}!\n\nOpen this link to set a new password:\n\n{link}\n\nThe link works for 1 hour. "
            "If you did not ask for this, do nothing: your password stays the same.",
        ),
        "ru": (
            "Сброс пароля",
            "Здравствуйте, {name}!\n\nЧтобы задать новый пароль, откройте ссылку:\n\n{link}\n\nСсылка действует 1 час. "
            "Если вы этого не просили, ничего не делайте: пароль останется прежним.",
        ),
    },
    "change": {
        "uz": (
            "Yangi emailingizni tasdiqlang",
            "Salom, {name}!\n\nMyWebNovel hisobingizda shu emailni ishlatish uchun havolani oching:\n\n{link}\n\n"
            "Havola 1 kun ishlaydi. Agar buni siz soʻramagan boʻlsangiz, bu xatga eʼtibor bermang.",
        ),
        "en": (
            "Confirm your new email",
            "Hello, {name}!\n\nOpen this link to use this email for your MyWebNovel account:\n\n{link}\n\n"
            "The link works for 1 day. If you did not ask for this, ignore this email.",
        ),
        "ru": (
            "Подтвердите новый email",
            "Здравствуйте, {name}!\n\nЧтобы использовать этот email для аккаунта MyWebNovel, откройте ссылку:\n\n{link}\n\n"
            "Ссылка действует 1 день. Если вы этого не просили, не обращайте внимания на это письмо.",
        ),
    },
    "changed": {
        "uz": (
            "Emailingiz oʻzgartirildi",
            "Salom, {name}!\n\nMyWebNovel hisobingiz emaili {new_email} manziliga oʻzgartirildi. "
            "Agar buni siz qilmagan boʻlsangiz, darhol bizga yozing.",
        ),
        "en": (
            "Your email was changed",
            "Hello, {name}!\n\nThe email of your MyWebNovel account was changed to {new_email}. "
            "If this was not you, contact us right away.",
        ),
        "ru": (
            "Ваш email изменён",
            "Здравствуйте, {name}!\n\nEmail вашего аккаунта MyWebNovel изменён на {new_email}. "
            "Если это сделали не вы, сразу напишите нам.",
        ),
    },
}


def _send(kind, user, to, **values):
    subject, body = TEXTS[kind][user.site_language]
    try:
        send_mail(subject, body.format(name=user.username, **values), None, [to])
    except Exception:
        # The account is already saved, and the person can ask for the email again.
        # Celery will send and retry emails from milestone 7.
        logger.exception("Could not send the %s email to user %s", kind, user.pk)


def _link(user, page, token):
    # The token is after "#". Browsers never send that part to a server, so it stays out of logs.
    return f"{settings.FRONTEND_URL}/{user.site_language}/{page}#{token}"


def send_verify_email(user):
    _send("verify", user, user.email, link=_link(user, "verify-email", email_links.make_verify_token(user)))


def send_reset_email(user):
    _send("reset", user, user.email, link=_link(user, "reset-password", email_links.make_reset_token(user)))


def send_change_email(user, new_email):
    token = email_links.make_change_token(user, new_email)
    _send("change", user, new_email, link=_link(user, "confirm-email", token))


def send_changed_notice(user, old_email):
    _send("changed", user, old_email, new_email=user.email)

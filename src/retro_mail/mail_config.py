import json

from dotenv import dotenv_values, find_dotenv

values = dotenv_values(find_dotenv(raise_error_if_not_found=True))
settings: dict[str, str] = {
    key: value for key, value in values.items() if value is not None
}

for key in (
    "MAIL_IP",
    "MAIL_ACCOUNTS",
    "MAIL_PASSWORDS",
    "SMTP_PORT",
    "POP3_PORT",
):
    if not settings.get(key):
        raise ValueError(f"Missing or empty {key} in .env")

HOST = settings["MAIL_IP"]
ACCOUNTS = json.loads(settings["MAIL_ACCOUNTS"])
PASSWORDS = json.loads(settings["MAIL_PASSWORDS"])
SMTP_PORT = int(settings["SMTP_PORT"])
POP3_PORT = int(settings["POP3_PORT"])

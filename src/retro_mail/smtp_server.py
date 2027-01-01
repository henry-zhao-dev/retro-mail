from pathlib import Path
from uuid import uuid4

from aiosmtpd.controller import Controller

from retro_mail.mail_config import ACCOUNTS, HOST, SMTP_PORT


class MailHandler:
    async def handle_DATA(self, server, session, envelope):
        # Check every recipient before writing so an unknown address rejects the whole delivery.
        for recipient in envelope.rcpt_tos:
            if recipient not in ACCOUNTS:
                return "550 Unknown recipient"

        for recipient in envelope.rcpt_tos:
            mailbox = Path("mailbox") / ACCOUNTS[recipient]
            mailbox.mkdir(parents=True, exist_ok=True)

            filename = mailbox / f"{uuid4()}.eml"
            filename.write_bytes(envelope.original_content)

            print(f"From: {envelope.mail_from}")
            print(f"To: {recipient}")
            print(f"Saved: {filename}")

        return "250 OK"


def start_smtp() -> Controller:
    # Controller runs SMTP on its own thread while POP3 serves the main thread.
    controller = Controller(MailHandler(), hostname=HOST, port=SMTP_PORT)
    controller.start()
    print(f"SMTP listening on {HOST}:{SMTP_PORT}")
    return controller

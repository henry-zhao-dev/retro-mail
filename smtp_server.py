from aiosmtpd.controller import Controller
from pathlib import Path
from uuid import uuid4
import time


class MailHandler:
    async def handle_DATA(self, server, session, envelope):
        accounts = {
            "acer@retro.test": "acer",
            "mac@retro.test": "mac"
        }

        for recipient in envelope.rcpt_tos:
            if recipient not in accounts:
                return "550 Unknown recipient"

        for recipient in envelope.rcpt_tos:
            mailbox = Path("mailbox") / accounts[recipient]
            mailbox.mkdir(parents=True, exist_ok=True)

            filename = mailbox / f"{uuid4()}.eml"
            filename.write_bytes(envelope.original_content)

            print(f"From: {envelope.mail_from}")
            print(f"To: {recipient}")
            print(f"Saved: {filename}")

        return "250 OK"


controller = Controller(
    MailHandler(),
    hostname="192.168.2.1",
    port=2525
)

controller.start()

print("Retro Mail Server running")

try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    controller.stop()
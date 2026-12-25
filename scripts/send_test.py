import smtplib
from email.message import EmailMessage

msg = EmailMessage()

msg["From"] = "mac@retro.test"
msg["To"] = "acer@retro.test"
msg["Subject"] = "Greetings from the Mac"

msg.set_content("Hello Acer! Greetings from 2026.")

with smtplib.SMTP("192.168.2.1", 2525) as smtp:
    smtp.send_message(msg)
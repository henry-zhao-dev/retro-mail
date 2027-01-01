from retro_mail.pop3_server import start_pop3
from retro_mail.smtp_server import start_smtp


def main():
    smtp = start_smtp()
    try:
        start_pop3()
    except KeyboardInterrupt:
        print("\nStopping Retro Mail")
    finally:
        smtp.stop()

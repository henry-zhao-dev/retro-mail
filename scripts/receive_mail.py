import poplib
from email import policy
from email.parser import BytesParser

client = poplib.POP3("192.168.2.1", 1110)

try:
    client.user("mac")
    client.pass_("retro")

    count, size = client.stat()
    print(f"{count} messages, {size} octets")

    for number in range(1, count + 1):
        _, lines, _ = client.retr(number)

        content = b"\r\n".join(lines) + b"\r\n"
        message = BytesParser(policy=policy.default).parsebytes(content)

        print("-" * 40)
        print("From:", message["From"])
        print("To:", message["To"])
        print("Subject:", message["Subject"])

        body = message.get_body(preferencelist=("plain",))
        if body is not None:
            print(body.get_content())

finally:
    client.quit()

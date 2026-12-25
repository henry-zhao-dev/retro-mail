from email import policy
from email.parser import BytesParser
from pathlib import Path

for path in Path("mailbox").rglob("*.eml"):
    with path.open("rb") as f:
        msg = BytesParser(policy=policy.default).parse(f)

    print("From:", msg["From"])
    print("To:", msg["To"])
    print("Subject:", msg["Subject"])
    print("Date:", msg["Date"])
    print()

    body = msg.get_body(preferencelist=("plain",))

    if body:
        print(body.get_content())

    print("-" * 40)
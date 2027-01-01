import socket
from pathlib import Path

from retro_mail.mail_config import HOST, PASSWORDS, POP3_PORT


def handle_session(conn: socket.socket, addr: socket._RetAddress):
    print("Connected:", addr)
    conn.sendall(b"+OK Retro POP3 server ready\r\n")

    buffer = bytearray()
    quit_request = False

    username = None
    authenticated = False
    messages: list[Path] | None = None
    deleted: set[int] = set()

    while not quit_request:
        # One TCP read can contain part of a command or several commands.
        data = conn.recv(1024)
        if not data:
            break

        for byte in data:
            # Allow a user typing over a raw socket to correct the current line.
            if byte == 0x08:
                if buffer:
                    buffer.pop()
                continue

            buffer.append(byte)

            # A POP3 request ends with '\r\n'
            if not buffer.endswith(b"\r\n"):
                continue

            line = bytes(buffer[:-2])
            buffer.clear()

            parts = line.decode("ascii").split(" ", 1)
            command = parts[0].upper()
            argument = parts[1] if len(parts) > 1 else None

            print(
                "Command:",
                command,
                argument if command != "PASS" else "********",
            )

            if not authenticated and command not in ("USER", "PASS", "QUIT"):
                conn.sendall(b"-ERR Not authenticated\r\n")

            elif authenticated and command in ("USER", "PASS"):
                conn.sendall(b"-ERR Already authenticated\r\n")

            elif command == "USER":
                if argument in PASSWORDS:
                    conn.sendall(b"+OK User accepted\r\n")
                    username = argument
                else:
                    conn.sendall(b"-ERR Unknown user\r\n")
                    username = None

            elif command == "PASS":
                if username is None:
                    conn.sendall(b"-ERR No username specified\r\n")
                elif argument == PASSWORDS[username]:
                    authenticated = True
                    # Freeze the mailbox order so message numbers stay stable until QUIT.
                    messages = sorted(
                        (Path("mailbox") / username).glob("*.eml")
                    )
                    conn.sendall(b"+OK Mailbox opened\r\n")
                else:
                    conn.sendall(b"-ERR Authentication failed\r\n")

            elif command == "NOOP":
                conn.sendall(b"+OK\r\n")

            elif command == "STAT":
                if messages is None:
                    conn.sendall(b"-ERR Failed to read messages\r\n")
                else:
                    count = len(messages) - len(deleted)
                    total_size = sum(
                        path.stat().st_size
                        for number, path in enumerate(messages, start=1)
                        if number not in deleted
                    )
                    response = f"+OK {count} {total_size}\r\n".encode("ascii")
                    conn.sendall(response)

            elif command == "LIST":
                if messages is None:
                    conn.sendall(b"-ERR Failed to read messages\r\n")
                elif argument is None:
                    count = len(messages) - len(deleted)
                    message_noun = "message" if count == 1 else "messages"
                    response = f"+OK {count} {message_noun}"
                    for number, path in enumerate(messages, start=1):
                        if number not in deleted:
                            response += f"\r\n{number} {path.stat().st_size}"
                    # A multiline POP3 response must end with a line containing
                    # exactly one period (.), followed by CRLF.
                    response += "\r\n.\r\n"
                    conn.sendall(response.encode("ascii"))
                elif not argument.isnumeric():
                    conn.sendall(b"-ERR Invalid argument\r\n")
                elif (
                    not 1 <= int(argument) <= len(messages)
                    or int(argument) in deleted
                ):
                    conn.sendall(b"-ERR No such message\r\n")
                else:
                    index = int(argument) - 1
                    size = messages[index].stat().st_size
                    response = f"+OK {index + 1} {size}\r\n".encode("ascii")
                    conn.sendall(response)

            elif command == "RETR":
                if messages is None:
                    conn.sendall(b"-ERR Failed to read messages\r\n")
                elif argument is None:
                    conn.sendall(b"-ERR Missing argument\r\n")
                elif not argument.isnumeric():
                    conn.sendall(b"-ERR Invalid argument\r\n")
                elif (
                    not 1 <= int(argument) <= len(messages)
                    or int(argument) in deleted
                ):
                    conn.sendall(b"-ERR No such message\r\n")
                else:
                    index = int(argument) - 1
                    path = messages[index]
                    content = path.read_bytes()

                    if not content.endswith(b"\r\n"):
                        content += b"\r\n"

                    size = path.stat().st_size
                    response = f"+OK {size} octets\r\n".encode("ascii")

                    # Skip the empty field after the final CRLF.
                    lines = content.split(b"\r\n")[:-1]
                    for line in lines:
                        # POP3 doubles leading dots so a lone dot can end the response.
                        if line.startswith(b"."):
                            line = b"." + line
                        response += line + b"\r\n"

                    response += b".\r\n"
                    conn.sendall(response)

            elif command == "DELE":
                if messages is None:
                    conn.sendall(b"-ERR Failed to read messages\r\n")
                elif argument is None:
                    conn.sendall(b"-ERR Missing argument\r\n")
                elif not argument.isnumeric():
                    conn.sendall(b"-ERR Invalid argument\r\n")
                elif (
                    not 1 <= int(argument) <= len(messages)
                    or int(argument) in deleted
                ):
                    conn.sendall(b"-ERR No such message\r\n")
                else:
                    # Only QUIT removes files. RSET or a dropped connection cancels the marks.
                    deleted.add(int(argument))
                    response = (
                        f"+OK Message {int(argument)} marked for deletion\r\n"
                    )
                    conn.sendall(response.encode("ascii"))

            elif command == "RSET":
                deleted.clear()
                conn.sendall(b"+OK\r\n")

            elif command == "UIDL":
                # The filename UUID identifies the same message across sessions.
                if messages is None:
                    conn.sendall(b"-ERR Mailbox unavailable\r\n")
                elif argument is None:
                    response = "+OK\r\n"
                    for number, path in enumerate(messages, start=1):
                        if number not in deleted:
                            response += f"{number} {path.stem}\r\n"
                    response += ".\r\n"
                    conn.sendall(response.encode("ascii"))
                elif not argument.isnumeric():
                    conn.sendall(b"-ERR Invalid argument\r\n")
                elif (
                    not 1 <= int(argument) <= len(messages)
                    or int(argument) in deleted
                ):
                    conn.sendall(b"-ERR No such message\r\n")
                else:
                    number = int(argument)
                    uid = messages[number - 1].stem
                    conn.sendall(f"+OK {number} {uid}\r\n".encode("ascii"))

            elif command == "QUIT":
                try:
                    if messages is not None:
                        for number in deleted:
                            messages[number - 1].unlink()

                    conn.sendall(b"+OK Goodbye\r\n")
                except OSError:
                    conn.sendall(b"-ERR Some messages could not be removed\r\n")

                quit_request = True
                break

            else:
                conn.sendall(b"-ERR Unknown command\r\n")


def start_pop3():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        server.bind((HOST, POP3_PORT))
        server.listen()
        print(f"POP3 listening on {HOST}:{POP3_PORT}")

        while True:
            print("Waiting for connection...")
            conn, addr = server.accept()

            with conn:
                handle_session(conn, addr)

            print("Session ended")

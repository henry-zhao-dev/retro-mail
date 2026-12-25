from pathlib import Path
import socket


def handle_session(conn: socket.socket, addr: socket._RetAddress):
    print("Connected:", addr)
    conn.sendall(b"+OK Retro POP3 server ready\r\n")

    buffer = bytearray()
    quit_req = False

    # Usernames and passwords
    accounts = {
        "acer": "retro",
        "mac": "retro"
    }

    username = None
    authenticated = False
    messages: list[Path] | None = None
    deleted: set[int] = set()

    while not quit_req:
        data = conn.recv(1024)
        if not data:
            break

        for byte in data:
            if byte == 0x08:
                if buffer:
                    buffer.pop()
                continue

            buffer.append(byte)

            if not buffer.endswith(b"\r\n"):
                continue

            line = bytes(buffer[:-2])
            buffer.clear()

            parts = line.decode("ascii").split(" ", 1)
            command = parts[0].upper()
            argument = parts[1] if len(parts) > 1 else None

            print("Command:", command, argument if command != "PASS" else "********")

            if not authenticated and command not in ("USER", "PASS", "QUIT"):
                conn.sendall(b"-ERR Not authenticated\r\n")
            
            elif authenticated and command in ("USER", "PASS"):
                conn.sendall(b"-ERR Already authenticated\r\n")
            
            elif command == "USER":
                if argument in accounts:
                    conn.sendall(b"+OK User accepted\r\n")
                    username = argument
                else:
                    conn.sendall(b"-ERR Unknown user\r\n")
                    username = None
            
            elif command == "PASS":
                if username is None:
                    conn.sendall(b"-ERR No username specified\r\n")
                elif argument == accounts[username]:
                    authenticated = True
                    messages = sorted((Path("mailbox") / username).glob("*.eml"))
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
                elif not 1 <= int(argument) <= len(messages) or int(argument) in deleted:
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
                elif not 1 <= int(argument) <= len(messages) or int(argument) in deleted:
                    conn.sendall(b"-ERR No such message\r\n")
                else:
                    index = int(argument) - 1
                    path = messages[index]
                    content = path.read_bytes()

                    if not content.endswith(b"\r\n"):
                        content += b"\r\n"

                    size = path.stat().st_size
                    response = f"+OK {size} octets\r\n".encode("ascii")

                    lines = content.split(b"\r\n")[:-1]
                    for line in lines:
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
                elif not 1 <= int(argument) <= len(messages) or int(argument) in deleted:
                    conn.sendall(b"-ERR No such message\r\n")
                else:
                    deleted.add(int(argument))
                    response = f"+OK Message {int(argument)} marked for deletion\r\n"
                    conn.sendall(response.encode("ascii"))

            elif command == "RSET":
                deleted.clear()
                conn.sendall(b"+OK\r\n")

            elif command == "UIDL":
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
                elif not 1 <= int(argument) <= len(messages) or int(argument) in deleted:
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

                quit_req = True
                break
            
            else:
                conn.sendall(b"-ERR Unknown command\r\n")


if __name__ == "__main__":
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        server.bind(("192.168.2.1", 1110))
        server.listen()

        while True:
            print("Waiting for connection...")
            conn, addr = server.accept()

            with conn:
                handle_session(conn, addr)

            print("Session ended")

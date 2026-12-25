# Retro Mail

A minimal, private email system connecting a Windows 98 SE laptop and a modern MacBook over a local Ethernet network.

Retro Mail combines an SMTP server built with `aiosmtpd` and a POP3 server implemented from scratch using Python sockets. It allows Outlook Express and Apple Mail to exchange messages, replies and attachments without an external mail provider.

The project explores how traditional email protocols work and how applications developed decades apart can remain interoperable.

## How it works

Both servers run on the MacBook, with incoming messages stored locally as `.eml` files.

```mermaid
flowchart LR
    A["Windows 98 SE<br/>Outlook Express"]
    M["macOS<br/>Apple Mail"]

    subgraph Server["Mail server · 192.168.2.1"]
        S["SMTP · 2525"]
        B["Local mailboxes<br/>mailbox/"]
        P["POP3 · 1110"]
        S -->|Store| B
        B -->|Retrieve| P
    end

    A -->|Send| S
    M -->|Send| S
    P --> A
    P --> M
```

SMTP handles message submission and delivery to the appropriate local mailbox. POP3 allows authenticated clients to retrieve messages from their mailboxes.

Every incoming message is assigned a UUID and saved in its original email format:

```text
mailbox/
├── acer/
│   └── <uuid>.eml
└── mac/
    └── <uuid>.eml
```

## Development process

### 1. Sending mail with SMTP

The project began with a basic SMTP server running on macOS. Using Telnet on Windows 98, I manually submitted messages to understand the SMTP command sequence before configuring Outlook Express as a mail client.

The SMTP handler was then extended to store messages on disk and route them according to their envelope recipients. This established the two local mailboxes, `acer@retro.test` and `mac@retro.test`.

Saving the original message bytes also meant that formatting and MIME content could be preserved without implementing a separate message parser on the server.

### 2. Implementing POP3 from scratch

With SMTP working, the next step was to retrieve messages from the server. Rather than using an existing POP3 server library, I implemented the protocol using Python's standard `socket` module.

An early challenge was TCP command framing: a call to `recv()` does not necessarily return an entire command. The server therefore buffers incoming bytes until it encounters a CRLF line ending.

The implementation gradually grew to support authentication, message listing, retrieval and deletion, including multiline responses and dot-stuffing.

| Command        | Description                                  |
| -------------- | -------------------------------------------- |
| `USER`, `PASS` | Authenticate a local user                    |
| `STAT`         | Report message count and total size          |
| `LIST [n]`     | List messages and their sizes                |
| `RETR n`       | Retrieve a message                           |
| `UIDL [n]`     | Return persistent message identifiers        |
| `DELE n`       | Mark a message for deletion                  |
| `RSET`         | Clear pending deletions                      |
| `NOOP`         | Return a successful response                 |
| `QUIT`         | Commit pending deletions and end the session |

Message numbers remain consistent throughout a session. Deletions are deferred until `QUIT`, so a disconnected client does not automatically remove any messages it previously marked for deletion.

### 3. Achieving client interoperability

Outlook Express was able to send and receive mail using the basic implementation, but Apple Mail initially had difficulty retrieving messages correctly.

Inspecting the POP3 command logs revealed that Apple Mail requested `UIDL`, which provides persistent identifiers for messages across sessions. Since each stored message already had a UUID filename, the same identifier could be returned directly to the client.

Adding `UIDL` resolved the retrieval issue without requiring changes to either mail client.

### 4. Replies and attachments

Once bidirectional delivery worked, the system was tested with replies, formatted messages and image attachments.

Attachment support required no additional image-handling logic on the server. MIME metadata and Base64-encoded attachment data were already included in the original message by the sending client. Preserving the complete message allowed the receiving client to interpret and display its contents.

Similarly, reply composition, conversation threading and Sent folders are handled by the mail clients rather than the POP3 server.

## Screenshots

Mail exchanged between Apple Mail on macOS and Outlook Express on Windows 98 SE.

### Sending and receiving messages

| Mac greeting                                              | Acer greeting                                               |
| --------------------------------------------------------- | ----------------------------------------------------------- |
| ![Greeting from the Mac](screenshots/01_Mac_Greeting.png) | ![Greeting from the Acer](screenshots/02_Acer_Greeting.png) |

[View a reply thread](screenshots/03_Math_Question.png).

### Exchanging attachments

| Keyboard Cat                                                          | Spinning Cat                                                           |
| --------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| ![Keyboard Cat email attachment](screenshots/04_Mac_Keyboard_Cat.png) | ![Spinning Cat email attachment](screenshots/05_Acer_Spinning_Cat.png) |

## Getting started

### Requirements

- Python 3.10 or newer on the server host
- A trusted local network
- `aiosmtpd`

### Installation

From the repository root, create a virtual environment and install the dependency:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The default server address is `192.168.2.1`. If using a different local address, update the bind address in both server scripts and the connection address in the relevant test utilities and mail clients.

### Starting the servers

Run the SMTP and POP3 servers in separate terminals, with the virtual environment activated in each:

```bash
python smtp_server.py
```

```bash
python pop3_socket.py
```

Run both scripts from the repository root so they share the same `mailbox/` directory. Mailboxes are created automatically when messages are delivered.

### Configuring a mail client

| Setting                | Outlook Express   | Apple Mail       |
| ---------------------- | ----------------- | ---------------- |
| Email address          | `acer@retro.test` | `mac@retro.test` |
| Incoming protocol      | POP3              | POP3             |
| Incoming server        | `192.168.2.1`     | `192.168.2.1`    |
| Incoming port          | `1110`            | `1110`           |
| Username               | `acer`            | `mac`            |
| Password (lab default) | `retro`           | `retro`          |
| Outgoing server        | `192.168.2.1`     | `192.168.2.1`    |
| Outgoing port          | `2525`            | `2525`           |
| SMTP authentication    | None              | None             |
| SSL / TLS              | Disabled          | Disabled         |

Manual account configuration may be necessary. Depending on the client, disable automatic server settings and permit plaintext authentication on the isolated test network.

The email addresses are local to the project and do not require public DNS or an external mail relay. To retain delivered messages, configure the client to leave copies on the server.

### Test utilities

Run these commands from the repository root:

```bash
python scripts/send_test.py
python scripts/receive_mail.py
python scripts/read_test.py
```

- `send_test.py` submits a sample message from Mac to Acer.
- `receive_mail.py` retrieves messages addressed to Mac without deleting them.
- `read_test.py` inspects stored `.eml` files directly.

For an end-to-end test using only the Python utilities, change the recipient in the send script or the username in the receive script so both target the same account.

## Repository structure

```text
retro-mail/
├── .gitignore
├── README.md
├── requirements.txt
├── smtp_server.py
├── pop3_socket.py
├── scripts/
│   ├── send_test.py
│   ├── receive_mail.py
│   └── read_test.py
└── screenshots/
```

Runtime mailboxes, virtual environments and Python caches are excluded from version control.

## Limitations

Retro Mail is an educational implementation intended for an isolated, trusted local network. It is not a production-ready mail server.

- SMTP is unauthenticated, and POP3 uses hardcoded credentials over plaintext connections.
- The POP3 server handles one client session at a time and does not implement all optional commands, including `CAPA` and `TOP`.
- There is no IMAP, external mail relay, spam filtering or comprehensive error recovery.

Do not expose the server to the public internet or use it for sensitive correspondence.

# Retro Mail

Can Outlook Express on a Windows 98 SE laptop still trade emails with Apple Mail on a modern MacBook? Turns out it can, right down to the cat pictures.

I connected the two machines over Ethernet and built a little mail system to see how it all works. I used `aiosmtpd` for SMTP and wrote the POP3 server from scratch with Python sockets. Everything stays on the local network, so there's no need for an email provider.

![Acer Windows 98 boot screen](screenshots/acer-win98-boot.jpg)

## How it works

Both servers run on the MacBook, with incoming messages stored locally as `.eml` files.

```mermaid
flowchart LR
    A["Windows 98 SE<br/>Outlook Express"]
    M["macOS<br/>Apple Mail"]

    subgraph Server["Mail server · MAIL_IP"]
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

When you hit Send, the SMTP server drops the message into the recipient’s mailbox. When you check for mail, your email app logs in to the POP3 server and downloads the messages.

Each message gets a unique ID (a UUID), which doubles as the filename for the original email.

```text
mailbox/
├── acer/
│   └── <uuid>.eml
└── mac/
    └── <uuid>.eml
```

## How I built it

### 1. Sending mail with SMTP

I started with a basic SMTP server on the Mac. Before setting up Outlook Express, I opened Telnet on Windows 98 and typed the SMTP commands by hand to see what happens when you send an email.

Next, I gave each machine a mailbox, `acer@retro.test` and `mac@retro.test`. The SMTP handler uses the envelope recipient to decide where to save each message. It writes the original bytes straight to disk, which keeps the formatting and MIME content intact.

### 2. Writing a POP3 server from scratch

Now I could send mail, but how would I get it back out of those folders? I used Python’s built-in `socket` module to write a POP3 server.

One of the first things I ran into was that a single call to `recv()` might give me only part of a command. So the server collects bytes until it sees the CRLF line ending that marks the end of the command.

I added support for multiline responses, dot-stuffing and the following commands.

| Command | Description |
| --- | --- |
| `USER`, `PASS` | Authenticate a local user |
| `STAT` | Report message count and total size |
| `LIST [n]` | List messages and their sizes |
| `RETR n` | Retrieve a message |
| `UIDL [n]` | Return persistent message identifiers |
| `DELE n` | Mark a message for deletion |
| `RSET` | Clear pending deletions |
| `NOOP` | Return a successful response |
| `QUIT` | Commit pending deletions and end the session |

Message numbers stay the same for the whole session. If the connection drops after `DELE` but before `QUIT`, the messages are still there the next time you log in.

### 3. Getting Apple Mail to play along

Outlook Express could already send and receive mail, but Apple Mail was having trouble picking up messages.

The POP3 logs gave me a clue. Apple Mail kept asking for `UIDL`, a way to recognize the same message across sessions. I already had a unique ID for every message sitting right there in its filename.

Once I added `UIDL` and returned those UUIDs, Apple Mail picked up the messages too.

### 4. Replies and attachments

With mail flowing both ways, I tried replies, formatted messages and, of course, cat pictures.

The nice surprise was that I didn’t have to write any code to handle images. The sending app had already packed the MIME headers and Base64-encoded attachment into the email. Since the server saved the whole thing, the receiving app had everything it needed to display the picture.

The mail apps also take care of writing replies, grouping conversations and keeping copies in their Sent folders.

## Screenshots

Here’s what the exchange looked like on the MacBook and the Windows 98 laptop, an Acer.

### Sending and receiving a greeting

**Apple Mail — Sent**

![Mac sends a greeting to Acer](screenshots/01-macos-hello-from-mac.png)

**Outlook Express — Inbox**

![Acer receives the greeting from Mac](screenshots/01-win98-hello-from-mac.jpg)

The Acer says hello back.

![Acer's greeting received in Apple Mail](screenshots/02-macos-hello-from-acer.png)

### Replying to a message

**Apple Mail — Conversation**

![Original math question and Acer's reply in Apple Mail](screenshots/03-macos-math-reply.png)

**Outlook Express — Sent Items**

![Acer's math reply and quoted original message in Outlook Express](screenshots/03-win98-math-reply.jpg)

Apple Mail groups the original message and reply into a conversation, while Outlook Express displays the reply with the quoted original message.

### Exchanging image attachments

**Apple Mail**

![Keyboard Cat image sent from Apple Mail](screenshots/04-macos-keyboard-cat.png)

**Outlook Express**

![Keyboard Cat image displayed in Outlook Express](screenshots/04-win98-keyboard-cat.jpg)

Outlook Express displays the embedded image even though its attachment security policy restricts direct access to the file.

The Acer replies to Keyboard Cat with Spinning Cat.

![Spinning Cat attachment received from Acer in Apple Mail](screenshots/05-macos-spinning-cat.png)

## Getting started

### Installation

Install Python 3.11 or newer and Poetry on the server. From the repository root, install the project and its dependencies, then create a local configuration file if one doesn't already exist.

```bash
poetry install
cp -n .env.example .env
```

### Configuration

Edit `.env` before starting the servers. Git ignores this file.

| Variable | Purpose |
| --- | --- |
| `MAIL_IP` | Set this to the server’s LAN address. The template uses the loopback address, which only accepts connections from the server itself. |
| `MAIL_ACCOUNTS` | Map each email address to a mailbox name. The mailbox name is also the POP3 username. |
| `MAIL_PASSWORDS` | Map each mailbox name to a password. Replace the example passwords with ones used only for this project. |

Keep each JSON map on one line. Restart both servers after changing the configuration.

### Starting the servers

From the repository root, start SMTP and POP3 together in one terminal.

```bash
poetry run retro-mail
```

Press Ctrl+C to stop both servers. SMTP creates mailboxes under `mailbox/` in the current working directory when messages arrive.

### Configuring a mail client

The example below uses the accounts from `.env.example`. Use your `MAIL_IP` value for both incoming and outgoing mail.

| Setting | Outlook Express | Apple Mail |
| --- | --- | --- |
| Email address | `acer@retro.test` | `mac@retro.test` |
| Incoming protocol | POP3 | POP3 |
| Incoming server | `MAIL_IP` | `MAIL_IP` |
| Incoming port | `1110` | `1110` |
| Username | `acer` | `mac` |
| Password | Value for `acer` in `.env` | Value for `mac` in `.env` |
| Outgoing server | `MAIL_IP` | `MAIL_IP` |
| Outgoing port | `2525` | `2525` |
| SMTP authentication | None | None |
| SSL / TLS | Disabled | Disabled |

You may need to turn off automatic server settings and enter these details by hand. Only allow plaintext authentication on your isolated test network.

The email addresses are local to the project and do not require public DNS or an external mail relay. To retain delivered messages, configure the client to leave copies on the server.

### Checking delivery

Send a message from Apple Mail to `acer@retro.test`. Check for new mail in Outlook Express, reply to the message, then check for the reply in Apple Mail. If a message is missing, look for its `.eml` file in the recipient’s mailbox to see whether SMTP delivered it.

## Repository structure

```text
retro-mail/
├── .env.example
├── .gitignore
├── README.md
├── poetry.lock
├── pyproject.toml
├── screenshots/
└── src/
    └── retro_mail/
        ├── cli.py
        ├── mail_config.py
        ├── pop3_server.py
        └── smtp_server.py
```

Git ignores `.env`, local mailboxes, virtual environments and Python caches.

## Limitations

I built Retro Mail to learn how email works. Keep it on an isolated local network you trust. It’s not ready for production.

- SMTP is unauthenticated, and POP3 transmits credentials in plaintext.
- The POP3 server handles one client session at a time and does not implement all optional commands, including `CAPA` and `TOP`.
- There is no IMAP, external mail relay, spam filtering or comprehensive error recovery.

Do not expose the server to the public internet or use it for sensitive correspondence.

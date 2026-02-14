# cclsp - A Language Server from Scratch

A minimal Language Server Protocol (LSP) implementation built from the ground
up in Python. No frameworks handle the protocol for you — this project
manually implements JSON-RPC 2.0 message framing, parsing, and dispatch over
stdio, giving full visibility into how editors and language servers communicate.

Built as a [Coding Challenges](https://codingchallenges.fyi/) project.

## What It Does

The server attaches to any editor that speaks LSP (Neovim, VS Code, etc.) and
provides two language features as a demonstration:

**Diagnostics** — scans open documents for specific phrases and underlines
them with feedback:

| Phrase | Severity | Message |
|---|---|---|
| `Watching a Video` | Warning | It's much better to learn by doing! Try Coding Challenges instead. |
| `Coding Challenges` | Hint | This is the way! |

Diagnostics update in real time as you type.

**Code Completion** — offers `CodingChallenges` as a completion item. Start
typing `C`, `Co`, `Cod`, etc. and the autocomplete popup will appear.

## Architecture

The entire server lives in a single file (`language_server/server.py`) and is
structured in four layers:

```
┌─────────────────────────────────────┐
│         Main Loop (serve)           │  Reads messages, dispatches to handlers
├─────────────────────────────────────┤
│        Method Handlers              │  initialize, didOpen, didChange,
│                                     │  completion, shutdown, exit
├─────────────────────────────────────┤
│        Diagnostics Engine           │  Phrase scanning, publishDiagnostics
├─────────────────────────────────────┤
│     JSON-RPC / LSP Transport        │  Content-Length framing, read/write
│           (stdio)                   │  over stdin/stdout
└─────────────────────────────────────┘
```

### LSP Methods Supported

| Method | Type | Description |
|---|---|---|
| `initialize` | Request | Handshake; returns server capabilities |
| `initialized` | Notification | Client confirms init is complete |
| `textDocument/didOpen` | Notification | Client opened a document |
| `textDocument/didChange` | Notification | Document content changed (full sync) |
| `textDocument/completion` | Request | Returns filtered completion items |
| `textDocument/publishDiagnostics` | Server notification | Pushes diagnostics to the client |
| `shutdown` | Request | Client requests graceful shutdown |
| `exit` | Notification | Client tells server to terminate |

### Server Capabilities Advertised

```json
{
  "textDocumentSync": 1,
  "completionProvider": {}
}
```

- `textDocumentSync: 1` — Full document sync. The client sends the entire
  document text on every change.
- `completionProvider: {}` — Completion support enabled with default options.

## Prerequisites

- Python 3.14+
- [Poetry](https://python-poetry.org/) 2.x

## Installation

```bash
git clone <repo-url> "Language Server"
cd "Language Server"
poetry install
```

## Usage

The server communicates over stdio and is meant to be launched by an editor,
not run directly. However, you can verify it starts correctly:

```bash
poetry run python -m language_server.server
```

The server will block waiting for JSON-RPC messages on stdin. Press `Ctrl+C`
to stop.

### Logs

All server activity is logged to `/tmp/language-server.log`. Tail it in a
separate terminal to watch the server in action:

```bash
tail -f /tmp/language-server.log
```

Example output:

```
[cclsp] CC LSP is running
[cclsp] Received method: initialize
[cclsp] Connected to: Neovim 0.11.4
[cclsp] Sent the reply
[cclsp] Received method: initialized
[cclsp] Client confirmed initialization
[cclsp] Received method: textDocument/didOpen
[cclsp] Opened: file:///tmp/test.txt
[cclsp] Publishing 2 diagnostic(s) for file:///tmp/test.txt
[cclsp] Received method: textDocument/completion
[cclsp] Completion at line 0, col 3, prefix: 'Cod'
```

## Editor Setup

### Neovim

Requires Neovim 0.9.0+. Add the following to your Neovim config
(`~/.config/nvim/init.lua`):

```lua
vim.api.nvim_create_autocmd("FileType", {
  pattern = "*",
  callback = function()
    vim.lsp.start({
      name = "cclsp",
      cmd = {
        "/absolute/path/to/Language Server/.venv/bin/python",
        "-m",
        "language_server.server",
        "--stdio",
      },
      root_dir = vim.fs.dirname(
        vim.fs.find({ ".git", "pyproject.toml" }, { upward = true })[1]
      ),
    })
  end,
})
```

Replace the Python path with the absolute path to your project's virtualenv.
Find it with:

```bash
poetry env info --executable
```

Verify the server attached inside Neovim:

```
:LspInfo
```

Restart after code changes:

```
:LspRestart
```

See [NEOVIM_TESTING_GUIDE.md](NEOVIM_TESTING_GUIDE.md) for a detailed
walkthrough including Neovim installation, kickstart.nvim setup, and a
keybinding reference.

### Other Editors

Any editor that supports custom LSP server configuration can use this server.
The launch command is:

```bash
/path/to/.venv/bin/python -m language_server.server --stdio
```

## Protocol Details

This server implements the
[LSP 3.17 specification](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/).

### Message Format

All communication uses JSON-RPC 2.0 over stdio with `Content-Length` header
framing:

```
Content-Length: 52\r\n
\r\n
{"jsonrpc":"2.0","id":1,"method":"initialize",...}
```

### Request/Response Flow

```
Editor                          Server
  │                               │
  │──── initialize (request) ────>│
  │<─── InitializeResult ────────│
  │──── initialized (notif) ────>│
  │                               │
  │──── didOpen (notif) ────────>│
  │<─── publishDiagnostics ──────│
  │                               │
  │──── didChange (notif) ──────>│
  │<─── publishDiagnostics ──────│
  │                               │
  │──── completion (request) ───>│
  │<─── CompletionItem[] ────────│
  │                               │
  │──── shutdown (request) ─────>│
  │<─── null ────────────────────│
  │──── exit (notif) ───────────>│
  │                               │
```

## Project Structure

```
Language Server/
├── language_server/
│   ├── __init__.py
│   └── server.py            # The entire LSP implementation
├── pyproject.toml            # Poetry project config and dependencies
├── poetry.lock
├── NEOVIM_TESTING_GUIDE.md   # Step-by-step Neovim setup guide
└── README.md
```

## License

This project is unlicensed. Use it however you like.

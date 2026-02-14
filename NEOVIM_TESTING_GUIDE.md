# Testing the Language Server in Neovim

This guide walks you through installing Neovim, setting up kickstart.nvim,
and configuring it to use our custom language server.

---

## 1. Install Neovim

On Fedora:

```bash
sudo dnf install neovim
```

Verify:

```bash
nvim --version
```

You need version **0.9.0** or later for kickstart.nvim.

---

## 2. Install kickstart.nvim

kickstart.nvim gives you a solid Neovim config out of the box (LSP support,
autocompletion, fuzzy finder, etc).

**Back up any existing config first:**

```bash
# skip this if you have no existing config
mv ~/.config/nvim ~/.config/nvim.bak
mv ~/.local/share/nvim ~/.local/share/nvim.bak
mv ~/.local/state/nvim ~/.local/state/nvim.bak
mv ~/.cache/nvim ~/.cache/nvim.bak
```

**Clone kickstart.nvim:**

```bash
git clone https://github.com/nvim-lua/kickstart.nvim.git ~/.config/nvim
```

**Launch Neovim once to let it install all plugins:**

```bash
nvim
```

Wait for all plugins to finish installing (you'll see messages at the bottom).
Once done, quit with `:q` and reopen. Everything should be ready.

---

## 3. Configure Neovim to use our Language Server

We need to tell Neovim about our custom language server. Open the kickstart
config file:

```bash
nvim ~/.config/nvim/init.lua
```

### Find the LSP section

In kickstart.nvim, search for the LSP configuration. Press `/` to search,
then type `lspconfig` and press Enter. Press `n` to jump through matches
until you find the section where servers are configured.

### Add our custom server config

Add the following **at the end of the file** (before the last `end` if inside
a function, or just at the very bottom):

```lua
-- Custom Language Server configuration
vim.api.nvim_create_autocmd("FileType", {
  pattern = "*",  -- change to specific filetype like "python" if you prefer
  callback = function()
    vim.lsp.start({
      name = "language-server",
      cmd = {
        "/home/yuvraj/projects/Language Server/.venv/bin/python",
        "-m",
        "language_server.server",
        "--stdio",
      },
      root_dir = vim.fs.dirname(vim.fs.find({ ".git", "pyproject.toml" }, { upward = true })[1]),
    })
  end,
})
```

**Save and quit:** Press `Esc`, then type `:wq` and press Enter.

---

## 4. Test it

### Open any file

```bash
nvim /tmp/test.txt
```

### Check that the LSP attached

Inside Neovim, type:

```
:LspInfo
```

You should see `language-server` listed as an active client attached to the
buffer. If it shows up, the server is running and communicating over stdio.

### Check the LSP log for errors

If something isn't working, check the log:

```
:lua vim.cmd('edit ' .. vim.lsp.get_log_path())
```

This opens the LSP log file where you can see the JSON-RPC messages and any
errors.

---

## 5. Neovim survival guide (basic commands)

Since you're new to Neovim, here are the essentials:

### Modes

| Key      | Action                               |
|----------|--------------------------------------|
| `i`      | Enter **Insert** mode (type text)    |
| `Esc`    | Return to **Normal** mode            |
| `v`      | Enter **Visual** mode (select text)  |
| `:`      | Enter **Command** mode               |

### Navigation (in Normal mode)

| Key      | Action                |
|----------|-----------------------|
| `h`      | Move left             |
| `j`      | Move down             |
| `k`      | Move up               |
| `l`      | Move right            |
| `gg`     | Go to top of file     |
| `G`      | Go to bottom of file  |
| `w`      | Jump forward one word |
| `b`      | Jump back one word    |
| `0`      | Go to start of line   |
| `$`      | Go to end of line     |

### File operations (in Normal mode)

| Command  | Action                          |
|----------|---------------------------------|
| `:w`     | Save file                       |
| `:q`     | Quit                            |
| `:wq`    | Save and quit                   |
| `:q!`    | Quit without saving             |
| `:e <path>` | Open a file                 |

### Search

| Command  | Action                          |
|----------|---------------------------------|
| `/text`  | Search forward for "text"       |
| `?text`  | Search backward for "text"      |
| `n`      | Next search result              |
| `N`      | Previous search result          |

### Undo / Redo

| Key      | Action   |
|----------|----------|
| `u`      | Undo     |
| `Ctrl+r` | Redo     |

### Copy / Paste / Delete

| Key      | Action                          |
|----------|---------------------------------|
| `yy`     | Copy (yank) current line        |
| `dd`     | Delete (cut) current line       |
| `p`      | Paste after cursor              |
| `P`      | Paste before cursor             |
| `x`      | Delete character under cursor   |

### LSP shortcuts (from kickstart.nvim)

| Key           | Action                          |
|---------------|---------------------------------|
| `gd`          | Go to definition                |
| `gr`          | Go to references                |
| `K`           | Hover documentation             |
| `<leader>rn`  | Rename symbol                   |
| `<leader>ca`  | Code action                     |
| `[d`          | Previous diagnostic             |
| `]d`          | Next diagnostic                 |

The `<leader>` key is Space by default in kickstart.nvim.

---

## 6. Development workflow

As you add features to the language server, you need to restart the LSP
client to pick up changes. Inside Neovim:

```
:LspRestart
```

This kills the running server process and starts a new one, picking up
any code changes you've made.

---

## Troubleshooting

**Server doesn't start:**
- Make sure the virtualenv Python path is correct. Run this to verify:
  ```bash
  /home/yuvraj/projects/Language\ Server/.venv/bin/python -m language_server.server --help
  ```
- Check the LSP log inside Neovim: `:lua vim.cmd('edit ' .. vim.lsp.get_log_path())`

**"No active clients" in LspInfo:**
- Make sure the `FileType` autocmd pattern matches the file you opened
- Try `:LspStart` manually
- Check that `root_dir` resolves (create a `.git` dir or `pyproject.toml`
  in the project you're testing with)

**Space in path issues:**
- The Lua config above passes the path as a single argument to `cmd`, so
  spaces are handled correctly. If you modify it, keep each path component
  as a separate string in the table.

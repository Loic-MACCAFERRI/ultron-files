# Ultron on a new PC

A personal copy of [OpenUltron](https://github.com/codeWithNitish01/OpenUltron) (Apache 2.0,
see `LICENSE` and `NOTICE`), based on its commit `997ff41`, with the changes listed below.

## Set it up (Windows 10/11)

1. On this repo's page: **Code > Download ZIP**, then extract it somewhere permanent, such as
   `C:\Users\<you>\Ultron`. Or, with Git: `git clone https://github.com/Loic-MACCAFERRI/ultron-files`
2. Double-click **`Setup Ultron.cmd`**. It installs what is missing, which can take several
   minutes, and adds an **Ultron** shortcut to the desktop. If Windows shows a warning, choose
   **More info > Run anyway**.
3. Notepad opens your key file. Paste your NVIDIA key after `NVIDIA_API_KEY=` and save.
4. Start **Ultron** from the desktop. The first start also downloads the speech models.

Optional, for when the online models are down: install [Ollama](https://ollama.com), then run
`ollama pull qwen3-vl:4b-instruct` (about 3 GB).

## What is not in this repo

Keys, the Gmail app password, chats and settings are in `C:\Users\<you>\.openjarvis` on each PC.
**Never add that folder here: this repo is public.** To take them along, copy the folder yourself,
for example with a USB stick.

## Changes from the original

- Chats: new, delete, and named after the first message
- Hold Ctrl + Fn, circle something, then ask aloud or let go and type; the answer shows in a pill in the theme's colour. "Is it worth buying?" is looked up on the web, and figures the search didn't return are removed
- Follow-up questions are understood, and the question itself is answered first
- "Any new emails?" means recent unread mail, not every unread one
- Faster start, and no waiting for OmniRoute when another provider is used
- NVIDIA models used directly no longer return empty answers (chat and Pilot)
- Pilot switches to the backup model when one goes silent, does only what was asked, and its cursor always starts
- Orb: no dark blocks, no square edge
- The original project's GitHub workflows are left out

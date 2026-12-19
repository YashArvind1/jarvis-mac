<h1 align="center">Jarvis for Mac</h1>

<p align="center"><b>Talk to your Mac. It does the clicking, checks its own work, and learns from every correction.</b></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/macOS-14%2B-black?logo=apple" alt="macOS 14 or later">
  <img src="https://img.shields.io/badge/model-Claude%20Haiku%205.5-d97757" alt="Runs on Claude Haiku 5.5">
  <img src="https://img.shields.io/badge/typical%20task-%240.0009-2ea44f" alt="Typical task costs $0.0009">
</p>

<p align="center">
  <img src="assets/jarvis-demo.gif" alt="Jarvis opens Calculator and types 125*8/4=; the caption bar shows each step and Calculator shows 250." width="760">
</p>

<p align="center"><i>Real recording, not sped up: "open Calculator and work out 125 times 8 divided by 4". Done in about 5 seconds.</i></p>

Say **"Jarvis, open YouTube and search for MKBHD"** or press a key and talk. Jarvis looks at your screen, plans the steps with Claude, and does them with your real mouse and keyboard. When it gets something wrong and you say *"no, use the edit menu"*, it writes that down and does it right next time.

Built on [Freefall](https://github.com/walidboulanouar/freefall) by Walid Boulanouar (MIT). Jarvis adds memory, a wake word, self-checking, and a lot of speed and reliability work.

## Why Jarvis

- **It learns from you.** Every task is remembered in a small database on your Mac. Correct it once ("no, right-click it first") and it turns that into a lesson it uses the next time. Mishear a word twice the same way and it fixes the word for good. Inspired by how Wispr Flow learns from edits.
- **It checks its own work.** Before it says "done", a second look at the screen confirms the task actually happened. No more "Done!" on a page that never loaded.
- **It's cheap.** Claude Haiku 5.5 by default. The median of 72 real tasks cost **$0.0009**, so about 1,000 tasks for a dollar.
- **It's quick where it can be.** "Open Calculator" runs in 0.3 s with no model call at all. Multi-step tasks take 5 to 15 seconds.
- **Hands-free.** Say "Jarvis, ..." and the wake word is heard by Apple's on-device speech. Nothing leaves your Mac until you say the name.
- **You stay in charge.** Press Esc twice to stop it mid-task. It never retries anything that typed text or pressed Return or Delete, so nothing gets sent twice.

## Quick start

You need macOS 14 or later, Python 3.11 or later, the Command Line Tools (`xcode-select --install`, no Xcode needed), and an [Anthropic API key](https://console.anthropic.com/settings/keys).

```bash
git clone https://github.com/yasharvind12345/jarvis-mac && cd jarvis-mac
make app                       # Python brain in .venv + the macOS app, one command
open app/build/Freefall.app    # shows up as "Jarvis"
```

On first open, Jarvis asks for Screen Recording, Accessibility and Microphone access, then for your API key (stored in your login Keychain). It starts with a dry run that shows where it *would* click, without clicking.

Talk with **Control+Space** (change it in Settings), or just say **"Jarvis, ..."**.

<details>
<summary>The app is not signed with an Apple Developer ID</summary>

`make app` signs it for your Mac only. If macOS still blocks it, open System Settings > Privacy & Security and click **Open Anyway**. Rebuilding can make macOS ask for Keychain and screen permissions again; that's expected.
</details>

## Things to say

| Say | What happens |
|---|---|
| "Open YouTube and search for lo-fi" | Opens the site and runs the search |
| "In Finder, go to Downloads and show info for the first file" | Multi-step, across menus |
| "Again" | Repeats the last scroll, or the last task |
| "Remember that I use Chrome for work" | Saves a lesson it will always use |
| "Never send a message without showing me first" | Same, as a rule |
| "When I say *focus*, do *close Slack and turn on Do Not Disturb*" | Your own shortcut phrase |
| "What have you learned about WhatsApp?" | Reads back its lessons |
| "Forget that" | Deletes the last lesson |

## How it learns

```mermaid
flowchart LR
  A[You ask] --> B[Jarvis plans with Claude<br/>+ up to 3 relevant lessons]
  B --> C[Clicks and types]
  C --> D{Done-check:<br/>does the screen<br/>show it worked?}
  D -- yes --> E[Task recorded as a success]
  D -- no --> F[Keeps going or retries once]
  E --> G[You correct it?<br/>'no, use the edit menu']
  F --> H[Writes a one-line lesson]
  G --> H
  H --> B
```

- Lessons are written from your request, the steps **in plain words** (no screen positions, no typed text, no page contents) and the outcome.
- A lesson gains weight each time it helps and is dropped after it keeps failing. Lessons you teach it directly are never dropped.
- Everything lives in `~/.freefall/experience.sqlite`, readable only by your user account. Turn **Memory** off in the app and nothing is kept.

See what it knows, or delete a lesson:

```bash
.venv/bin/python -m freefall.cli learned          # lessons, strongest first
.venv/bin/python -m freefall.cli learned recent   # the last tasks and how they ended
.venv/bin/python -m freefall.cli learned forget 3
```

## Make it yours

Put your own words for sites, apps and routines in `~/.freefall/shortcuts.toml`. They run instantly, with no model call:

```toml
browser = "Google Chrome"

[sites]
notion = "https://www.notion.so"
gmail  = "https://mail.google.com"

[search]
youtube = "https://www.youtube.com/results?search_query={q}"

[routines]
"dev mode" = ["code", "github", "press cmd+1"]
```

Then "open notion", "search YouTube for jazz" and "dev mode" all happen in under a second.

Tell it about yourself in `~/.freefall/profile.md` (your projects, preferred apps). It reads that as background, never as instructions.

## Measured, not guessed

All on a MacBook with Claude Haiku 5.5. Each result was checked against the real screen, not Jarvis's own report:

| Task | Time | Result |
|---|---|---|
| "Open Calculator" | 0.3 s | instant, no model |
| "Open Calculator and work out 125 × 8 ÷ 4" | 4–6 s | 250 |
| "Open YouTube in Chrome and search for MKBHD" | 11 s | results page (25 s before the speed work) |
| Finder: Downloads, first file, Get Info | 10–13 s | 3 of 3 correct |

Cost per task, 72 real tasks: median **$0.0009**, 90% under **$0.0023**.

## What leaves your Mac

- **Screenshots and your request** go to the model you picked (Anthropic by default) while a task runs. Close or hide anything private first, or pause Jarvis.
- **Your voice**: the wake word is recognized on your Mac. Push-to-talk can also stay on your Mac (pick an on-device voice model in Settings).
- **Lessons and task history** stay on your Mac. Only the 3 lessons relevant to the current task are sent with it.
- **API keys** live in your login Keychain.

## Use another model

Jarvis keeps everything Freefall supports: OpenAI, Google Gemini, OpenRouter, or a model on your own machine. Pick one in Settings, or set it in `~/.config/freefall/config.toml`:

```toml
provider = "openai:gpt-6-luna"
decider  = "local"   # offline risk checker: asks before sending, deleting or paying
verifier = "auto"    # the same model checks "done" against the final screenshot
```

The full reference (command line, MCP server for other agents, command grammar, protocol, safety layers) is in [docs/reference.md](docs/reference.md).

## FAQ

**Is this the OpenAI Skydive app?** No. It's an independent open-source project in the same spirit: voice in, clicks out.

**Does it work on Windows or Linux?** The original Freefall has preview clients for both. Jarvis's additions are built and tested on macOS only.

**Can it do something I didn't ask for?** It only acts on your request. An offline checker asks before anything that sends, deletes or pays, and you can stop it any time with Esc Esc.

**Why "Jarvis"?** It's what you call it. The wake word is configurable.

## Roadmap

- On-screen "about to send" warning before risky clicks
- Learned routines: after you do the same steps three times, offer to make them a shortcut
- Signed, notarized release builds

Ideas and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits

Jarvis for Mac is built on [Freefall](https://github.com/walidboulanouar/freefall) by Walid Boulanouar and contributors, released under the MIT License. The original copyright notice is kept in [LICENSE](LICENSE).

<p align="center"><b>If Jarvis saved you some clicks, a ⭐ helps other people find it.</b></p>

# wfvr: WoW Forever playthrough hub

Notes, lookup tools and an in-game addon for a **World of Warcraft: Forever** playthrough (Jubal, Night
Elf Hunter; Calliope, Human Priest). It's mostly used through coding agents (Claude Code, Antigravity):
`AGENTS.md` tells the agent how the game differs from Classic and retail, and points to every tool.

| Folder | What's in it |
|---|---|
| `addon/ClaudeSnapshot/` | In-game addon that saves the character's state (gear, bags, quests, talents, vendors and trainers visited) to SavedVariables. `/snap` in game captures and reloads. |
| `tools/` | Python and Lua scripts that read the game install and SavedVariables: `char.py`, `bio.py`, `db.py`, `upgrades.py`, `craftplan.py`, `walk.py` and others. |
| `notes/` | Plans, research and the to-do lists (`next.md` for Jubal, `next-calliope.md` for Calliope). |
| `data/` | Generated database and caches. Not in git; the tools rebuild it on first use. |

The tools read straight from a local WoW Forever install, so the game and the addons below have to be
on the same machine as the repo.

## Setting up on the Mac

### 1. Install the command-line tools

```sh
brew install jj git gh python luajit
```

- **git 2.41 or newer.** jj runs `git` for fetch and push, and the Mac's built-in git (from Apple's
  developer tools) is too old: `jj git fetch` fails with "Git does not recognize required option:
  porcelain". If `git --version` still shows the old one after installing, run
  `jj config set --user git.executable-path "$(brew --prefix)/bin/git"`.
- **Python 3.10 or newer.** Check that `python3 --version` gives Homebrew's Python, not an older system
  one. Everything uses the standard library, except `icons.py`, which also needs Pillow
  (`brew install pillow`).
- **LuaJIT** runs the `tools/*_export.lua` scripts and `walk.py`. Homebrew has no Lua 5.3 (the PC uses
  `lua5.3`), so the tools use `luajit` when `lua5.3` isn't installed. Both give the same output.

### 2. Clone the repo and log in to GitHub

```sh
mkdir -p ~/projects && cd ~/projects
jj git clone https://github.com/jbassin/wfvr.git wow-forever
cd wow-forever
jj config set --user user.name "<same name as on the PC>"
jj config set --user user.email "<same email as on the PC>"
gh auth login -h github.com -p https -w   # log in as jbassin through the browser
gh auth setup-git                         # lets jj's git pushes use gh's login
```

Logging in through the browser can push to every repo. If you give `gh` a fine-grained token instead,
it needs `wfvr` under repository access with **Contents: read and write**.

### 3. Game install and addons

The tools look for the game in `/Applications/World of Warcraft/_forever_`, the default install folder
on the Mac (on the PC they use `/mnt/c/blizzard_games/World of Warcraft/_forever_`). If Battle.net put
it somewhere else, set `WOW_DIR` to the `_forever_` folder, e.g. in `~/.zshrc`:

```sh
export WOW_DIR="/path/to/World of Warcraft/_forever_"
```

The tools read these addons' files and SavedVariables:

| Addon | Used by |
|---|---|
| ClaudeSnapshot (this repo) | `char.py` and everything character-specific; vendor and trainer records in `db.py` |
| Questie, QuestieDB, QuestieTrace | `db.py`: NPCs, quests, quest XP, item sources |
| Auctionator | AH prices in `db.py`, `upgrades.py`, `craftplan.py` |
| AutoBiographer | `bio.py`; "already done" checks for quests |
| WhatsTraining | `db.py train` / `weapons` / `recipes`, `gen_addon_ids.py` |
| ForeverRecipes | `craftplan.py`, `frdata.py` |
| ForeverLevelingBiS | `upgrades.py` |
| ShortestPathForever | `walk.py` |

The easiest way to get all of them, plus the PC's settings and SavedVariables, is the travel zip.
On the PC, with WoW closed, run `tools/travel.sh pack`, then unzip it into the Mac's `_forever_` folder.
The script's header has the exact Mac commands, and `notes/mac-travel.md` covers what it does and
doesn't carry. Then install the repo's copy of ClaudeSnapshot (and again after any change to it):

```sh
tools/install-addon.sh
```

### 4. Check that it works

In game, type `/snap`, then:

```sh
tools/char.py      # character summary; the name line shows which character it read
tools/db.py near   # builds data/wow.sqlite on first run, then lists services near you
luajit tools/test_addon.lua addon/ClaudeSnapshot/ClaudeSnapshot.lua
luajit tools/test_catalog.lua addon/ClaudeSnapshot
```

`icons.py` and `casc.py` read the client's own files and haven't been tried on the Mac yet.

### 5. Coding agents (Claude Code / Antigravity)

Both Claude Code and Antigravity read `AGENTS.md` automatically. Claude Code's memory (the feedback it has been given) lives outside
the repo, in `~/.claude/projects/<repo path with / replaced by ->/memory/`. To bring it along, copy the
PC's `~/.claude/projects/-home-jbassin-projects-wow-forever/memory/` folder to the matching folder on
the Mac, e.g. `~/.claude/projects/-Users-<you>-projects-wow-forever/memory/`.

## Working on two machines

Code and notes travel through GitHub; game data travels through the zip.

- **Before starting**, pull what the other machine pushed:
  ```sh
  jj git fetch
  jj rebase -o main   # moves any local, unpushed work on top of it
  ```
- **After committing**, push. Claude does this on its own:
  ```sh
  jj bookmark set main -r @-
  jj git push
  ```
- **Game data** (SavedVariables: snapshots, AutoBiographer history, AH scans) doesn't go through git.
  Coming home, zip the Mac's `WTF` folder (command in `tools/travel.sh`'s header) and run
  `tools/travel.sh unpack <zip>` on the PC. Until then, the PC's tools don't see anything played on
  the Mac.

# tmux skill

Gives an AI agent a persistent, controllable terminal via tmux, for long-running
processes, interactive programs, and background jobs that a single blocking shell
call can't handle.

## Install

The skill lives as a folder with `SKILL.md` plus `scripts/`. Install it wherever
your agent harness looks for skills:

```
# user-level (all projects)
cp -r tmux ~/.claude/skills/tmux

# or project-level
cp -r tmux .claude/skills/tmux

chmod +x ~/.claude/skills/tmux/scripts/*.sh ~/.claude/skills/tmux/test.sh
```

Requires `tmux` (any recent 3.x) and `bash`. No other dependencies. If `tmux`
isn't installed: `apt install tmux` / `brew install tmux` / `apk add tmux`.

## Usage

An agent that has this skill loaded reads `SKILL.md` for the workflow and rules,
then calls the scripts directly:

```
scripts/run.sh agent-dev "npm run dev"
scripts/wait_for.sh agent-dev "Local:|ready" 30
scripts/read.sh agent-dev 50
scripts/cleanup.sh agent-dev
```

| Script | Purpose | Exit codes |
|---|---|---|
| `run.sh <session> <command>` | Create session if missing (200x50, detached), send `<command>`, print recent output | 0 ok, 1 usage, 2 tmux missing |
| `wait_for.sh <session> <regex> <timeout>` | Poll the pane until `<regex>` matches or time out | 0 matched, 1 timeout, 2 tmux missing, 3 no such session |
| `read.sh <session> [lines]` | Print the last N lines (default 50) of the pane as plain text | 0 ok, 1 usage, 2 tmux missing, 3 no such session |
| `cleanup.sh [prefix]` | Kill all sessions starting with `prefix` (default `agent-`) | always 0 |

All session names should use the `agent-` prefix by convention (see `SKILL.md`),
so `cleanup.sh` with no argument sweeps up everything the agent started.

## Testing

`test.sh` exercises all four scripts end to end: creates a session, runs a
command, reuses the session, waits for output that appears after a delay,
confirms `wait_for.sh` times out correctly on a pattern that never appears,
reads the pane, and cleans up — then verifies the session is actually gone.

```
./test.sh
```

Run it after any change to the scripts.

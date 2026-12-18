# mcp-timer

Every MCP server you add to Claude Code starts with every session, also when you do not need it. Its tool descriptions take up room in the context, and the server can act on your accounts the whole time.

`mcp-timer` keeps them off. You switch one on when you need it, and it goes off again after a few hours.

    $ python3 mcp_timer.py
    on   n8n  (always)
    off  github
    off  postgres

    $ python3 mcp_timer.py on postgres 2
    postgres is on for 2 h. A session that is open already needs /mcp to see it

## Commands

| | |
|---|---|
| `mcp_timer.py` | what is on, and until when |
| `on NAME [HOURS]` | switch on, 4 hours if you do not say |
| `off NAME`, `off all` | switch off now |
| `keep NAME`, `unkeep NAME` | leave it on for good, or take that back |
| `sweep` | switch off what ran out |

## Set up

Python 3.10 or newer, and Claude Code. No packages.

    python3 mcp_timer.py keep NAME      # the ones you always want
    python3 mcp_timer.py off all        # everything else

Then let `sweep` run every hour. With cron:

    0 * * * * PATH=$HOME/.local/bin:$PATH python3 /path/to/mcp_timer.py sweep

You can also tell Claude about it in your `CLAUDE.md`: "MCP servers are off. If you need one, run `mcp_timer.py on NAME`."

## How it works

- It uses Claude's own commands, `claude mcp remove` and `claude mcp add-json`. The definition of a server is saved before it is removed.
- Definitions can contain keys. They go into `~/.config/mcp-timer/state.json`, which only you can read. Do not share or sync that file.
- `claude mcp add-json` gets the definition on its command line, so while it runs (about a second) other users of the same computer could see it.
- `sweep` looks into Claude's session files to see when a server was last used. One that was used in the last 4 hours stays on.
- Only servers you added for yourself (`-s user`) are touched. Those of a project, a plugin or claude.ai are left alone.
- Signing in to a server through the browser may be needed again after it was off.

Tests: `pip install pytest`, then `pytest`.

Idea and testing: Bence Gregus. The code was written with Claude Code. MIT licence.

# vaula-statusline

A [Claude Code](https://code.claude.com) status line by [Vaula Tecnologia](https://github.com/Vaula-Tecnologia): context, subscription limits, cost, cache and git, with charts in your terminal. One Python file, no dependencies.

**[Leia em português](README.md)**

```
vaula●  Opus 5.6 max  Vaula status line
• CONTEXT   █████████▎            46%  460k  ▇█▅▇▄▅▇█▅▇▄▅▇█▅▇▄▅▇▄  +3.0k/response  full in ~178 responses
• 5H LIMIT  ████████▍│            42%  resets Thu 00:32 (in 2h36)  at this pace: 88%
• 7D LIMIT  ███████████│██▎       71%  runs out Fri 13:09  resets Sat 21:56 (in 3d 0h)  at this pace: 124%
• COST      $71.60 est.  ▂▂▅▅▁▁██▃▃▂▂▅▅▁▁██▃▃ 1h  $20.30/h  session 3h24, API 3h14  +812 −97 lines
• CACHE     98.7% hit rate  warm until 22:46  read 183k, wrote 2.2k  2 misses
• FOLDER    ~/code/vaula-statusline  ⎇ main ~3
```

## Install

You need Python 3.9 or newer and a terminal with 24-bit color (Windows Terminal, iTerm2, Kitty, WezTerm...).

1. Get the project:

   ```
   git clone https://github.com/Vaula-Tecnologia/vaula-statusline.git
   ```

2. Add this block to `~/.claude/settings.json`, using the full path of your clone. If there is already a `statusLine`, replace it.

   macOS and Linux:

   ```json
   "statusLine": {
     "type": "command",
     "command": "python3 \"/path/to/vaula-statusline/statusline.py\"",
     "refreshInterval": 10
   }
   ```

   Windows (use forward slashes in the path):

   ```json
   "statusLine": {
     "type": "command",
     "command": "python \"C:/path/to/vaula-statusline/statusline.py\"",
     "refreshInterval": 10
   }
   ```

The panel appears on the next update. The charts start empty and fill in as you work.

## Language and time zone

The panel is in Portuguese if your system is, and in English otherwise. To choose, add `--lang en` or `--lang pt` to the end of the command:

```json
"command": "python3 \"/path/to/vaula-statusline/statusline.py\" --lang en"
```

Times follow your computer's time zone, including daylight saving time.

## How to read it

| Line | What it shows |
|---|---|
| CONTEXT | % of the way to auto-compact, tokens in context, a chart of what each response added, median growth, and responses left until full |
| 5H / 7D LIMIT | % used. The `│` mark shows how much of the window has passed: a bar beyond the mark means you are using it faster than an even pace. "At this pace" is a linear projection to the end of the window; "runs out" only appears if that goes over 100% |
| COST | estimate at API list prices (not what your subscription charges), the last hour's spend in 3-minute slices, and $/h (after 5 minutes of data) |
| CACHE | session hit rate, how long the cache stays warm, and how much will be rewritten if it went cold |
| FOLDER | folder, branch, `~` changed tracked files, `↑↓` commits ahead/behind, PR |

Limits only appear for Claude subscribers. In a narrow terminal, the less important parts of each line are dropped.

## Privacy

The script makes no network requests and does not read your conversations. It uses the JSON that Claude Code sends it, runs `git status` in the current folder, and writes only:

- Per-session cost and context samples and a git cache, in `%LOCALAPPDATA%\vaula-statusline` (Windows) or `~/.cache/vaula-statusline`. Files unused for 30 days are deleted. Set `VAULA_STATUSLINE_ESTADO` to change the folder.
- `claude-rate-limits.json` in the temp folder: the latest limits reading, for scripts that want to pause before hitting them.

## Develop

```
python -m unittest -v
python test_statusline.py demo 130 en
```

The second command draws the panel with made-up data at the given width and language. The input fields are described in the [status line docs](https://code.claude.com/docs/en/statusline).

## License

[MIT](LICENSE). An independent project, not affiliated with Anthropic.

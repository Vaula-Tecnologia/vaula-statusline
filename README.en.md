# vaula-statusline

A [Claude Code](https://code.claude.com) status line by [Vaula Tecnologia](https://github.com/Vaula-Tecnologia): context, subscription limits, cost, cache and git, with charts in your terminal. One Python file, no dependencies.

**[Leia em português](README.md)**

![Panel with context, limits, cost, cache and folder, in color](docs/statusline-en.png)

## Install

You need Python 3.9 or newer and a terminal with 24-bit color (Windows Terminal, iTerm2, Kitty, WezTerm...).

In Claude Code, run these one at a time:

```
/plugin install vaula-statusline --marketplace Vaula-Tecnologia/vaula-statusline
/reload-plugins
/vaula-statusline:install
```

The last command backs up `settings.json`, copies the script to `~/.claude/vaula-statusline`, and changes only the `statusLine` key. The panel appears on the next update, and the charts fill in as you work.

On Claude Code older than 2.1.275, replace the first line with `/plugin marketplace add Vaula-Tecnologia/vaula-statusline` and `/plugin install vaula-statusline@vaula-statusline`.

- **Update:** update the plugin in `/plugin`, then run `/vaula-statusline:install` again.
- **Remove:** run `/vaula-statusline:uninstall`, which brings back your previous status line, and only then uninstall the plugin.

### Without the plugin

```
git clone https://github.com/Vaula-Tecnologia/vaula-statusline.git
cd vaula-statusline
python3 install.py
```

On Windows, use `python` instead of `python3`. To remove it, run `python3 install.py --remove`.

## Options

Pass options when you install, for example `/vaula-statusline:install --compact`. To change them later, run the command again with every option you want. Without options it keeps the current ones; `--defaults` clears them.

| Option | What it does |
|---|---|
| `--compact` | two lines with the essentials |
| `--lines 5h,7d,cost` | only the lines you choose, in that order: `model`, `context`, `5h`, `7d`, `cost`, `cache`, `folder` |
| `--theme light` or `dark` | colors for a light or dark background |
| `--lang en` or `pt` | language |

**Compact mode.** `→89%` is the forecast for the end of the window. When space runs out, the bars go first and then the model name; the limits stay.

![Compact mode, in two lines](docs/statusline-en-compact.png)

**Light theme.** Without `--theme`, the panel uses light colors if the Claude Code theme in your `settings.json` is a light one. If it is `auto` or a custom theme and your terminal background is light, use `--theme light`.

![Light theme](docs/statusline-en-light.png)

**Language and time zone.** Without `--lang`, the panel is in Portuguese if your system is, and in English otherwise. Times follow your computer's time zone, including daylight saving time.

## How to read it

| Line | What it shows |
|---|---|
| CONTEXT | % of the way to auto-compact, tokens in context, a chart of what each response added, median growth, and responses left until full |
| 5H / 7D LIMIT | % used. The `│` mark shows how much of the window has passed: a bar beyond the mark means you are ahead of an even pace. "At this pace" is the forecast for the end of the window; "runs out" only appears if that goes over 100% |
| COST | estimate at API list prices (not what your subscription charges), the last hour's spend in 3-minute slices, and $/h (after 5 minutes of data) |
| CACHE | session hit rate, how long the cache stays warm, and how much will be rewritten if it went cold |
| FOLDER | folder, branch, `~` changed tracked files, `↑↓` commits ahead/behind, PR |

### How the forecast works

The forecast follows your recent pace: the last hour for the 5-hour limit and the last 24 hours for the weekly one. That way a quiet morning doesn't hide a heavy hour. Until there is enough data, it is blended with the average of the whole window. Readings are shared between sessions, so an idle session also shows current usage.

Limits only appear for Claude subscribers. In a narrow terminal, the less important parts of each line are dropped.

## Privacy

The script makes no network requests and does not read your conversations. It uses the JSON that Claude Code sends it, runs `git status` in the current folder, and writes only:

- Per-session cost and context samples, limit readings and a git cache, in `%LOCALAPPDATA%\vaula-statusline` (Windows) or `~/.cache/vaula-statusline`. Files unused for 30 days are deleted. Set `VAULA_STATUSLINE_ESTADO` to change the folder.
- `claude-rate-limits.json` in the temp folder: the latest limits reading, for scripts that want to pause before hitting them.

## Develop

```
python -m unittest -v
python test_statusline.py demo 130 --compact --lang en
```

`docs/gerar_imagens.py` rebuilds the images in this README. The second command above draws the panel with made-up data at the given width and with the given options. The input fields are described in the [status line docs](https://code.claude.com/docs/en/statusline).

## License

[MIT](LICENSE). An independent project, not affiliated with Anthropic.

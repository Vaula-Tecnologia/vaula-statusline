---
name: install
description: Install or update the Vaula status line in Claude Code settings. Instala ou atualiza a statusline da Vaula.
argument-hint: "[--compact | --lines 5h,7d,cost] [--theme dark|light] [--lang pt|en] [--defaults]"
disable-model-invocation: true
---

Run the installer once, with Python 3.9 or newer:

```
python3 "${CLAUDE_PLUGIN_ROOT}/install.py" $ARGUMENTS
```

On Windows, use `python` instead of `python3`, and `py -3` if that is missing. If no Python 3.9+ is available, say so and stop: do not install Python without asking.

If the user described what they want in words, translate it to these options: `--compact` (two lines), `--lines` with a comma-separated choice of model,context,5h,7d,cost,cache,folder, `--theme dark|light`, `--lang pt|en`. Without options, an update keeps the current ones; `--defaults` clears them.

The installer validates the script, backs up `settings.json` and changes only its `statusLine` key. Do not edit `settings.json` yourself. If it fails, show its message and stop.

Then tell the user, in their language and in a few lines:
- the status line appears on the next update, and the charts fill in as they work;
- where the settings backup is, if one was made;
- after updating the plugin, run `/vaula-statusline:install` again to get the new version;
- `/vaula-statusline:uninstall` brings back the previous status line. Run it before removing the plugin.

---
name: uninstall
description: Remove the Vaula status line and restore the previous one. Remove a statusline da Vaula e devolve a anterior.
disable-model-invocation: true
---

Run once, with Python 3.9 or newer:

```
python3 "${CLAUDE_PLUGIN_ROOT}/install.py" --remove
```

On Windows, use `python` instead of `python3`, and `py -3` if that is missing. Do not edit `settings.json` yourself. If it fails, show its message and stop.

Then tell the user, in their language, whether a previous status line was restored, and that `/plugin uninstall vaula-statusline@vaula-statusline` removes the plugin itself.

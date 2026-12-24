"""Installs the Vaula status line in Claude Code.

python install.py [options]     install, or update an existing install
python install.py --remove      uninstall and bring back the previous status line

Options: --compact | --lines model,context,5h,7d,cost,cache,folder, --lang pt|en, --theme dark|light.
Without options, an update keeps the current ones. --defaults clears them.

Copies statusline.py into the Claude Code config folder, because the folder of a plugin
changes with every version, and points `statusLine` in settings.json to that copy.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.abspath(os.path.expanduser(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude"))
FOLDER = os.path.join(CONFIG, "vaula-statusline")
SCRIPT = os.path.join(FOLDER, "statusline.py")
PREVIOUS = os.path.join(FOLDER, "previous.json")
# realpath: settings.json may be a link into a dotfiles repository.
SETTINGS = os.path.realpath(os.path.join(CONFIG, "settings.json"))


def slashes(path):
    return path.replace("\\", "/")


def python_command():
    """Claude Code runs the command in Git Bash or, without it, in PowerShell.

    PowerShell does not run a quoted path, so a Python path with spaces goes through `py`.
    """
    if os.name != "nt":
        return "python3" if shutil.which("python3") else f'"{sys.executable}"'
    if " " not in sys.executable:
        return slashes(sys.executable)
    return "py -3" if shutil.which("py") else f'"{slashes(sys.executable)}"'


def read_settings():
    if not os.path.exists(SETTINGS):
        return {}
    try:
        with open(SETTINGS, encoding="utf-8-sig") as file:
            settings = json.load(file)
    except ValueError as error:
        sys.exit(f"{SETTINGS} is not valid JSON ({error}). Nothing was changed.")
    if not isinstance(settings, dict):
        sys.exit(f"{SETTINGS} is not a JSON object. Nothing was changed.")
    return settings


def write_settings(settings):
    """Backs up settings.json, then swaps it in one step."""
    backup = None
    if os.path.exists(SETTINGS):
        base = backup = f"{SETTINGS}.bak-vaula-{time.strftime('%Y%m%d-%H%M%S')}"
        number = 1
        while os.path.exists(backup):    # never overwrite an earlier backup
            number += 1
            backup = f"{base}-{number}"
        shutil.copy2(SETTINGS, backup)
    temporary = SETTINGS + ".vaula.tmp"
    with open(temporary, "w", encoding="utf-8", newline="\n") as file:
        json.dump(settings, file, indent=2, ensure_ascii=False)
        file.write("\n")
    if backup:
        shutil.copymode(SETTINGS, temporary)
    os.replace(temporary, SETTINGS)
    return backup


def is_ours(status_line):
    return isinstance(status_line, dict) and slashes(SCRIPT) in slashes(str(status_line.get("command")))


def current_options(status_line):
    """Options of an existing install, so an update does not lose them."""
    return str(status_line["command"]).rsplit('statusline.py"', 1)[-1].split() if is_ours(status_line) else []


def check(script, options):
    """Runs the script once with the same Python, so a broken install never reaches settings.json."""
    result = subprocess.run([sys.executable, script, *options], input=b'{"session_id": "install"}',
                            capture_output=True, timeout=30)
    output = result.stdout.decode("utf-8", "replace")
    if result.returncode or "erro na statusline" in output or "statusline error" in output:
        sys.exit(f"The status line did not run. Nothing was changed.\n{output}{result.stderr.decode(errors='replace')}")


def install(options, defaults):
    settings = read_settings()
    if not options and not defaults:
        options = current_options(settings.get("statusLine"))
    check(os.path.join(HERE, "statusline.py"), options)
    os.makedirs(FOLDER, exist_ok=True)
    shutil.copyfile(os.path.join(HERE, "statusline.py"), SCRIPT)
    current = settings.get("statusLine")
    if not is_ours(current):
        with open(PREVIOUS, "w", encoding="utf-8") as file:
            json.dump(current, file, ensure_ascii=False)
    settings["statusLine"] = {
        "type": "command",
        "command": " ".join([python_command(), f'"{slashes(SCRIPT)}"', *options]),
        "refreshInterval": 10,
    }
    backup = write_settings(settings)
    print(f"Installed: {SCRIPT}")
    print(f"Command: {settings['statusLine']['command']}")
    if backup:
        print(f"Settings backup: {backup}")
    if current and not is_ours(current):
        print("The previous status line was saved and comes back with --remove.")


def remove():
    settings = read_settings()
    if is_ours(settings.get("statusLine")):
        previous = None
        if os.path.exists(PREVIOUS):
            with open(PREVIOUS, encoding="utf-8") as file:
                previous = json.load(file)
        if previous:
            settings["statusLine"] = previous
        else:
            del settings["statusLine"]
        print(f"Settings backup: {write_settings(settings)}")
        print("The previous status line is back." if previous else "There was no previous status line.")
    else:
        print("settings.json does not use this status line, so it was left alone.")
    for path in (SCRIPT, PREVIOUS):
        if os.path.exists(path):
            os.remove(path)
    if os.path.isdir(FOLDER) and not os.listdir(FOLDER):
        os.rmdir(FOLDER)
    print("Removed.")


if __name__ == "__main__":
    if sys.version_info < (3, 9):
        sys.exit("Python 3.9 or newer is required.")
    parser = argparse.ArgumentParser(description="Vaula status line for Claude Code")
    parser.add_argument("--remove", action="store_true", help="uninstall")
    parser.add_argument("--defaults", action="store_true", help="clear the options of an existing install")
    layout = parser.add_mutually_exclusive_group()
    layout.add_argument("--compact", action="store_true", help="two lines")
    layout.add_argument("--lines", metavar="A,B", help="choose from model,context,5h,7d,cost,cache,folder")
    parser.add_argument("--lang", choices=("pt", "en"), help="default: the system language")
    parser.add_argument("--theme", choices=("dark", "light"), help="default: follows the Claude Code theme")
    arguments = parser.parse_args()
    chosen = ["--compact"] if arguments.compact else []
    for name in ("lines", "lang", "theme"):
        if getattr(arguments, name):
            chosen += [f"--{name}", getattr(arguments, name).replace(" ", "")]
    remove() if arguments.remove else install(chosen, arguments.defaults)

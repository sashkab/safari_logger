import json
import subprocess
from pathlib import Path
import tempfile
import sys
from datetime import datetime


js_code = """\
#!/usr/bin/osascript -l JavaScript

function run(input, parameters) {
    var safariWindows = [];
    var safari = Application('Safari');

    safari.windows().forEach(function (window) {
        var tabs = window.tabs();
        if (tabs === null) {
            // closed windows can linger: hidden, not minimized, no tabs
            if (!window.visible() && !window.miniaturized()) return;
            throw new Error("No tab list for window: " + window.name());
        }
        safariWindows.push({
            "id": window.id(),
            "tabs": tabs.map(function (tab) {
                return { "name": tab.name(), "url": tab.url() };  // NB: we can get here duplicate pinned tabs
            })
        });
    });
    return JSON.stringify(safariWindows);
}
"""


def main():
    fd, path = tempfile.mkstemp()
    path = Path(path)
    path.write_text(js_code)
    path.chmod(0o755)

    try:
        out = subprocess.check_output([path], stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as exc:
        print(exc.stderr.decode().strip())
        return 1
    finally:
        path.unlink()

    windows = json.loads(out.decode())
    seen = []

    dte = datetime.now()
    output_path = Path('~/.tmp/safari_git/safari_tabs.md').expanduser()
    (repo_path := output_path.parent).mkdir(parents=True, exist_ok=True)

    with output_path.open("wt") as f:
        # sort by id: Safari's own order changes with focus and would make noisy diffs
        for n, w in enumerate(sorted(windows, key=lambda w: w["id"]), 1):
            tabs = []
            for e in w["tabs"]:
                if e not in seen:
                    seen.append(e)
                    tabs.append(e)
            if not tabs:
                continue
            f.write(f'## Window {n}\n\n')
            for e in tabs:
                f.write(f' - [{e["name"]}]({e["url"]})\n')
            f.write('\n')

    try:
        subprocess.check_output(['git', f'--git-dir={repo_path.joinpath(".git")}', f'--work-tree={repo_path}',
                                 'commit', '-am', f'Safari {dte:%Y.%m.%d %H:%M:%S} -- {len(seen)} tabs open'], stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as exc:
        stdout = exc.stdout.decode().strip()
        if 'nothing to commit, working tree clean' in stdout:
            return 0
        print(stdout)
        return 2


if __name__ == "__main__":
    sys.exit(main())

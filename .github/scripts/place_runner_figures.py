"""Copy the images an audit made on GitHub's runner over the committed ones, for the items whose images the audit
found to differ only because of the machine ('environment') or a revision stamp; an item the code changed, or one
with no difference, is left as committed. Tables are never copied (they may differ in their last digits from one
CPU to another; the release test compares only images). Used by .github/workflows/figures-on-runner.yml (#309;
owner, 2026-12-01: "let the workflow open the PR with the figures").

    python .github/scripts/place_runner_figures.py <audit.md> <runs folder>

Run from the repository root. Prints one line per item and, at the end, the repository paths it overwrote."""
import glob
import os
import shutil
import sys

sys.path.insert(0, os.getcwd())
from lss_toolbox import catalog, runner      # noqa: E402

ACCEPTED = {'environment', 'stamp'}


def kinds(why):
    """{'environment': 4, ...} from the audit table's "Why images differ" cell ('—' when nothing differed)."""
    if why in ('', '—'):
        return {}
    out = {}
    for part in why.split(', '):
        k, n = part.split()
        out[k] = int(n)
    return out


def main(report, runs):
    placed = []
    for line in open(report, encoding='utf-8'):
        if not line.startswith('| ') or line.startswith('| Item ') or line.startswith('|---'):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        item, exit_code, why = cells[0], cells[2], cells[5]
        k = kinds(why)
        if exit_code != '0' or not k or not set(k) <= ACCEPTED:
            print('%s: %s; left as committed' % (item, 'its run failed' if exit_code != '0' else why or 'no difference'))
            continue
        tool = next(t for t in catalog.TOOLS if t.id == item)
        dirs = sorted(d for d in glob.glob(os.path.join(runs, item, '*'))
                      if os.path.isdir(d) and '-at-' not in os.path.basename(d) and not d.endswith('-stamp'))
        if not dirs:
            print('%s: no run folder under %s; left as committed' % (item, runs))
            continue
        new = runner.product_files(tool, dirs[-1])
        old = runner.product_files(tool, 'committed')
        n = 0
        for name, path in sorted(new.items()):
            if os.path.splitext(name)[1].lower() in runner.IMAGES and name in old:
                shutil.copyfile(path, old[name])
                placed.append(os.path.relpath(old[name], os.getcwd()).replace(os.sep, '/'))
                n += 1
        print('%s: %s; %d image%s from the runner' % (item, why, n, '' if n == 1 else 's'))
    for p in placed:
        print(p)
    return placed


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])

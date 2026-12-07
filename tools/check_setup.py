"""Check that this computer has what a task of the face needs, and print the fix for each gap.

    python3 -I tools/check_setup.py [--task build|zeus|watch|all] [--bridge]

Tasks:
    build   make the images and run the checks: Python 3.10, Pillow 9.0.1, numpy, git, Node.js (doc page)
    zeus    the Zeus project in face/: Node.js and npm, `npm ci` done, the local zeus CLI
            (zeus build, zeus dev with the simulator)
    watch   install on a watch: the zeus parts, Linux or macOS (pseudo-terminals), and the zeus login.
            With --bridge also the bridge room (read-only: no connect, no install)
    all     all of the above (the default)

Each line starts with a tag:
    [ok]        the part is there
    [missing]   the task needs the part; the line ends with the fix
    [optional]  the task can do without the part; the line says what changes

Exit code 0 when the asked task has every part it needs, else 1. An [optional] line does not
change the exit code. The tool changes no file of the repository, and it never prints the
login or the account.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
FACE = os.path.join(REPO, 'face')
ZEUS = os.path.join(FACE, 'node_modules', '.bin', 'zeus')
PY_MIN = (3, 10)  # tested with 3.10; Pillow 9.0.1 has wheels up to 3.10, so the build needs 3.10
NODE_MIN = 22  # the `engines` field of @zeppos/zeus-cli
PIP = 'python3 -m pip install -r tools/requirements.txt (in a venv: docs/DEVELOPMENT.md, "Set up for development")'
# The Pillow that made the committed images (tools/requirements.txt). Another version changes some images.
PILLOW = '9.0.1'
# ANSI color codes. zeus colors "logged" in `zeus status` (chalk), for example with FORCE_COLOR set.
ANSI = re.compile(r'\x1b\[[0-9;?]*[A-Za-z]')

missing = 0


def line(tag, msg, fix=None):
    global missing
    if tag == 'missing':
        missing += 1
    print('[%s] %s%s' % (tag, msg, ('  fix: ' + fix) if fix else ''), flush=True)


def run(cmd, **kw):
    """(returncode, stdout) of cmd, or (None, '') if it cannot run."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60, **kw)
        return r.returncode, r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return None, ''


# ---- parts ----

def check_python():
    v = sys.version_info[:3]
    if v[:2] == PY_MIN:
        line('ok', 'Python %d.%d.%d' % v)
    elif v[:2] > PY_MIN:
        line('missing', 'Python %d.%d.%d: Pillow %s (tools/requirements.txt) has no wheel for it' % (v + (PILLOW,)),
             'make the venv with Python 3.10: python3.10 -m venv .venv (docs/DEVELOPMENT.md, "Set up for development")')
    else:
        line('missing', 'Python %d.%d.%d, the tools need %d.%d or later' % (v + PY_MIN),
             'install Python 3.10 (Pillow %s has wheels up to Python 3.10)' % PILLOW)


def check_pillow():
    rc, out = run([sys.executable, '-I', '-c', 'import PIL; print(PIL.__version__)'])
    if rc != 0:
        line('missing', 'Pillow (Python package, for build_assets.py and all drawing tools)', PIP)
    elif out.strip() != PILLOW:
        line('missing', 'Pillow %s: the build draws some images a little differently from the committed '
                        'ones (Pillow %s made them)' % (out.strip(), PILLOW),
             PIP + '; Pillow %s needs Python 3.10 or older' % PILLOW)
    else:
        line('ok', 'Pillow %s (Python package, for build_assets.py and all drawing tools)' % PILLOW)


def check_module(mod, name, needed_by, optional=False):
    # The tools run with `python3 -I`, which ignores the user site-packages. So test the
    # import the same way, with the same interpreter.
    rc, _ = run([sys.executable, '-I', '-c', 'import ' + mod])
    if rc == 0:
        line('ok', '%s (Python package, for %s)' % (name, needed_by))
    elif optional:
        line('optional', '%s (Python package) is not installed: only %s needs it' % (name, needed_by), PIP)
    else:
        line('missing', '%s (Python package, for %s)' % (name, needed_by), PIP)


def check_git():
    if shutil.which('git') is None:
        line('missing', 'git (the checks compare with older commits)', 'install git')
        return
    rc, _ = run(['git', 'rev-parse', '--git-dir'], cwd=REPO)
    if rc == 0:
        line('ok', 'git, and this folder is a git checkout')
    else:
        line('missing', 'this folder is not a git checkout (layout_check.py, doc_page.py --compare and '
                        'deploy.py need one)', 'git clone the repository')


def node_major():
    rc, out = run(['node', '--version'])
    m = re.match(r'v(\d+)', out.strip()) if rc == 0 else None
    return int(m.group(1)) if m else None


def check_node(needed_by, minimum=None):
    major = node_major()
    if major is None:
        line('missing', 'Node.js (for %s)' % needed_by,
             'install Node.js %s or later: https://nodejs.org/' % (minimum or NODE_MIN))
        return False
    if minimum and major < minimum:
        line('missing', 'Node.js %d, %s needs %d or later' % (major, needed_by, minimum),
             'install Node.js %d or later: https://nodejs.org/' % minimum)
        return False
    line('ok', 'Node.js %d (for %s)' % (major, needed_by))
    return True


def check_zeus_project():
    ok = check_node('the zeus CLI', NODE_MIN)
    if shutil.which('npm') is None:
        line('missing', 'npm (comes with Node.js)', 'install Node.js with npm')
        ok = False
    if os.path.isdir(os.path.join(FACE, 'node_modules')) and os.path.exists(ZEUS):
        line('ok', 'npm ci done in face/, local zeus CLI face/node_modules/.bin/zeus')
        return ok
    line('missing', 'the local zeus CLI (face/node_modules/.bin/zeus)', 'cd face && npm ci')
    return False


def check_login(zeus_ok):
    """Only `login status: logged` is read. The output (name and user id) is never printed."""
    if zeus_ok:
        rc, out = run([ZEUS, 'status'], cwd=FACE)
        if rc is not None and 'login status: logged' in ANSI.sub('', out):
            line('ok', 'zeus login')
            return True
    else:
        # The login file (~/.zepp/.zeus) exists also with no login, so only `zeus status` can tell.
        line('missing', 'zeus login not checked: it needs the local zeus CLI', 'fix the Zeus lines above, then run this again')
        return False
    line('missing', 'zeus login (a Zepp account; the same account as the Zepp App on the phone)',
         'cd face && npx zeus login  (in a terminal; docs/DEVELOPMENT.md, "Install on a watch")')
    return False


def check_platform():
    """tools/bridge.py runs `zeus bridge` in a pseudo-terminal (the pty module): Linux or macOS."""
    try:
        import pty  # noqa: F401
        ok = os.name == 'posix'
    except ImportError:
        ok = False
    if ok:
        line('ok', 'pseudo-terminals (%s), for tools/deploy.py and the bridge' % sys.platform)
    else:
        line('missing', 'tools/deploy.py needs Linux or macOS: the bridge runs the zeus CLI in a '
                        'pseudo-terminal, and %s has none' % sys.platform,
             'use Linux, macOS or WSL; or install with `npx zeus preview` (README.md, "Install")')
    return ok


def check_bridge():
    """The bridge room, read-only: open the room, read the client list, end with `exit`
    (Bridge.close(): if the CLI does not end, it closes the terminal and the CLI gets SIGHUP)."""
    sys.path.insert(0, HERE)
    import bridge
    logs = dev_folder()
    os.makedirs(logs, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S') + '-setup'
    b, clients, _ = bridge.open_room(FACE, logs, stamp)
    try:
        if clients is None:
            line('missing', 'the bridge relay sent no client list (see %s)' % b.out.name,
                 'check the network, then run python3 -I tools/deploy.py --check')
            return
        phones = [n for n in bridge.online_debug(clients) if n.lower() != 'simulator']
        if phones:
            line('ok', 'bridge room: %d phone app(s) online' % len(phones))
        else:
            line('missing', 'no phone app in the bridge room of this login',
                 'Zepp App: Profile, the watch, Developer Mode, turn Bridge on (or off and on). '
                 'The Zepp App and zeus login must use the same account. Details: python3 -I tools/deploy.py --check')
    finally:
        b.close()


def dev_folder():
    return os.path.expanduser(os.environ.get('FACE_DEV') or '~/.cache/zepp-watchface')


# The placeholder of FACE_DEV in .claude/settings.local.json.example.
PLACEHOLDER = '/ABSOLUTE/PATH/TO/'


def face_dev_error():
    """What is wrong with the value of FACE_DEV, or None. Not set or empty is good (the default)."""
    raw = os.environ.get('FACE_DEV')
    if raw and raw.startswith(PLACEHOLDER):
        return 'FACE_DEV is the placeholder of .claude/settings.local.json.example (%s)' % raw
    if raw and not os.path.isabs(raw):
        return ('FACE_DEV %s is not an absolute path: the skills and some commands use it as it is, '
                'with no ~ expansion' % raw)
    return None


def check_settings():
    err = face_dev_error()
    if err:
        line('missing', err, 'set FACE_DEV to an absolute path, written out in full: .claude/settings.local.json '
                             'does not expand $HOME or ~ (docs/DEVELOPMENT.md, "Settings")')
    else:
        check_dev_folder()
    check_artifact()


def check_dev_folder():
    dev = dev_folder()
    src = 'FACE_DEV' if os.environ.get('FACE_DEV') else 'default, FACE_DEV not set'
    probe = dev
    while not os.path.exists(probe) and os.path.dirname(probe) != probe:
        probe = os.path.dirname(probe)
    if os.access(probe, os.W_OK):
        line('ok', 'dev folder %s (%s)%s' % (dev, src, '' if os.path.isdir(dev) else ', the tools make it'))
    else:
        line('missing', 'dev folder %s (%s) is not writable' % (dev, src),
             'set FACE_DEV to a writable folder (docs/DEVELOPMENT.md, "Settings")')


def check_artifact():
    if os.environ.get('FACE_DOC_ARTIFACT'):
        line('ok', 'FACE_DOC_ARTIFACT is set: the review skill publishes the documentation page')
    else:
        line('optional', 'FACE_DOC_ARTIFACT is not set: the review skill makes the documentation page '
                         'in the dev folder and does not publish it')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--task', choices=('build', 'zeus', 'watch', 'all'), default='all')
    ap.add_argument('--bridge', action='store_true',
                    help='also check the bridge room (read-only; needs the watch parts)')
    a = ap.parse_args()
    task = a.task
    print('Setup check for task "%s" in %s' % (task, REPO))

    if task in ('build', 'all'):
        print('-- build and checks')
        check_python()
        check_pillow()
        check_module('numpy', 'numpy', 'layout_check.py')
        check_module('fontTools', 'fontTools', 'make_mdi_subset.py', optional=True)
        check_git()
        check_node('doc_page.py, which reads the option lists of index.js')
    zeus_ok = False
    if task in ('zeus', 'watch', 'all'):
        print('-- Zeus project (face/)')
        zeus_ok = check_zeus_project()
    if task in ('watch', 'all'):
        print('-- install on a watch')
        if task == 'watch':
            check_git()
        platform_ok = check_platform()
        logged = check_login(zeus_ok)
        if a.bridge:
            if not platform_ok:
                line('missing', 'bridge room not checked: this system has no pseudo-terminals',
                     'see the line above')
            elif face_dev_error():
                line('missing', 'bridge room not checked: FACE_DEV is not good (see "settings" below)',
                     'fix FACE_DEV first')
            elif zeus_ok and logged:
                check_bridge()
            else:
                line('missing', 'bridge room not checked: the zeus CLI or the login is missing',
                     'fix the lines above first')
        else:
            line('optional', 'bridge room not checked (add --bridge, or run python3 -I tools/deploy.py --check%s)'
                 % ('' if zeus_ok and logged else ', after the fixes above'))
    print('-- settings')
    check_settings()

    if missing:
        print('Result: %d part(s) missing for task "%s". Fix the [missing] lines, then run this again.' % (missing, task))
        sys.exit(1)
    print('Result: task "%s" has every part it needs.' % task)
    sys.exit(0)


if __name__ == '__main__':
    main()

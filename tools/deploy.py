"""Put the face on a watch: checks, then the Developer Bridge, then the QR code as fallback.

    python3 -I tools/deploy.py --check            the checks and the bridge room only, installs nothing
    python3 -I tools/deploy.py                    install through the bridge (the phone app); QR code if that fails
    python3 -I tools/deploy.py --client NAME      install to this bridge client (the name from --check)
    python3 -I tools/deploy.py --qr               QR code only, no bridge
    python3 -I tools/deploy.py --no-qr            no QR code if the bridge fails
    python3 -I tools/deploy.py --screenshot       a watch screenshot only, no install
    python3 -I tools/deploy.py --log SECONDS      install, then keep the bridge session open for SECONDS:
                                                  record the watch log, and take a screenshot each
                                                  time the file $FACE_DEV/shot-now exists
    python3 -I tools/deploy.py --allow-dirty      also install uncommitted changes in face/ or tools/
    python3 -I tools/deploy.py --device NAME      the device name (default "Amazfit T-Rex 3 Pro (48mm)")

Run it from the repository root (Linux or macOS: the bridge needs a pseudo-terminal). It installs
face/ of this repository. First run tools/check_setup.py --task watch.

The checks: the local zeus CLI and its login, DEMO = false in face/watchface/layout.js, and no
uncommitted changes in face/ or tools/ (the build uses the working tree). The bridge room is
checked only when these checks pass (with --check too). The install counts only when the
terminal or the relay says "Install watchface result: success.".

If the bridge install fails, the tool prints a QR code (also with --log: then there is no log).
Exit codes: 0 installed, QR code printed, --check passed or screenshot taken;
1 a check failed; 2 the bridge failed (with --check, --screenshot or --no-qr).

Logs, screenshots and installed.rev go to $FACE_DEV (default ~/.cache/zepp-watchface), never
into face/: `zeus dev` rebuilds on every file there. installed.rev holds the commit on the watch
(`<commit>[+dirty] <time>`); tools/layout_check.py and the review skill compare against it.
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bridge  # noqa: E402
from bridge import say  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FACE = os.path.join(REPO, 'face')
ZEUS = bridge.zeus_bin(FACE)
DEV = os.path.expanduser(os.environ.get('FACE_DEV') or '~/.cache/zepp-watchface')
INSTALLED = os.path.join(DEV, 'installed.rev')
SHOT_NOW = os.path.join(DEV, 'shot-now')
# The -t value of `zeus preview`: a device name, not the app.json target "common".
DEVICE = 'Amazfit T-Rex 3 Pro (48mm)'
# The block characters of the QR code that `zeus preview` prints.
QR_CHARS = set('\u2588\u2584\u2580 ')


# ---- checks ----

def check_zeus():
    if shutil.which('node') is None:
        say('FAIL', 'no `node` on the PATH. Install Node.js 22 or later, then run tools/check_setup.py --task watch.')
        return False
    if not os.path.exists(ZEUS):
        say('FAIL', 'no local zeus CLI (%s). Run `npm ci` in face/.' % os.path.relpath(ZEUS, REPO))
        return False
    return True


def check_login():
    """The userID of the zeus login, or None."""
    try:
        out = subprocess.run([ZEUS, 'status'], cwd=FACE, capture_output=True, text=True,
                             stdin=subprocess.DEVNULL, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired) as e:
        say('FAIL', 'zeus status failed: %s' % e)
        return None
    # zeus colors "logged" and the values (chalk). With FORCE_COLOR set, the text has ANSI codes.
    out = bridge.ANSI.sub(b'', out.encode()).decode(errors='replace')
    if 'login status: logged' not in out:
        say('FAIL', 'zeus is not logged in. Run `cd face && npx zeus login` in a terminal '
                    '(see docs/DEVELOPMENT.md, "Install on a watch").')
        return None
    uid = re.search(r'userID:\s*(\S+)', out)
    say('ok', 'zeus login, userID %s' % (uid.group(1) if uid else '?'))
    return uid.group(1) if uid else '?'


def check_demo():
    with open(os.path.join(FACE, 'watchface', 'layout.js'), encoding='utf-8') as fh:
        src = fh.read()
    m = re.search(r'^export const DEMO = (true|false);', src, re.M)
    if not m:
        say('FAIL', 'no `export const DEMO = ...;` line in face/watchface/layout.js')
        return False
    if m.group(1) == 'true':
        say('FAIL', 'DEMO = true in face/watchface/layout.js: the watch would show sample values. '
                    'Set it to false (the maintainer decides).')
        return False
    say('ok', 'DEMO = false')
    return True


def check_tree(allow_dirty):
    """The build uses the working tree. Another session can have work in progress there."""
    if shutil.which('git') is None:
        say('FAIL', 'no `git` on the PATH. The tool needs git and a git checkout of the repository.')
        return False
    r = subprocess.run(['git', 'status', '--short', '--', 'face', 'tools'], cwd=REPO,
                       capture_output=True, text=True)
    if r.returncode != 0:
        say('FAIL', 'git status failed in %s: %s. The tool needs a git checkout of the repository.'
            % (REPO, r.stderr.strip()))
        return False
    out = r.stdout.strip()
    if not out:
        say('ok', 'face/ and tools/ are committed')
        return True
    if allow_dirty:
        say('note', 'uncommitted changes in face/ or tools/ go to the watch (--allow-dirty):\n' + out)
        return True
    say('FAIL', 'uncommitted changes in face/ or tools/; the build would take them to the watch. '
                'Commit them, or install them on purpose with --allow-dirty:\n' + out)
    return False


def check_tunnel():
    """The simulator link on port 7650 (for `zeus dev` only). Reads the listen table only;
    it does not connect to the simulator."""
    if shutil.which('ss') is None:
        say('note', 'no `ss` command: the simulator port 7650 is not checked (only `zeus dev` needs it)')
        return None
    out = subprocess.run(['ss', '-ltn'], capture_output=True, text=True).stdout
    up = re.search(r'127\.0\.0\.1:7650\b', out) is not None
    say('ok' if up else 'note', 'simulator port 127.0.0.1:7650: %s' % (
        'open (zeus dev can reach the simulator)' if up else
        'closed (only needed for `zeus dev`; the bridge and the QR code do not use it)'))
    return up


# ---- bridge ----

def record_install(dirty):
    rev = subprocess.run(['git', '-C', REPO, 'rev-parse', '--short', 'HEAD'], capture_output=True,
                         text=True).stdout.strip()
    with open(INSTALLED, 'w') as fh:
        fh.write('%s%s %s\n' % (rev, '+dirty' if dirty else '', time.strftime('%Y-%m-%dT%H:%M:%S')))
    say('ok', 'recorded the installed commit in %s: %s%s' % (INSTALLED, rev, ' (+ uncommitted changes)' if dirty else ''))


def record_log(b, stamp, secs, n0):
    """Keep the session open for secs seconds. The terminal goes to the bridge log all the time.
    A screenshot each time SHOT_NOW exists. At the end, write the terminal text and the relay
    messages since n0 to DEV/watchlog-<stamp>.txt. A stop signal (SIGTERM) during the log
    writes the file too."""
    if os.path.exists(SHOT_NOW):
        os.remove(SHOT_NOW)
    say('info', 'recording the watch log for %d s. For a screenshot: touch %s' % (secs, SHOT_NOW))
    end, k = time.time() + secs, 0
    try:
        while time.time() < end:
            b.read_until(bridge.NEVER, 1)
            if b.eof:
                say('note', 'the zeus bridge CLI ended after %d s of the log; see %s'
                    % (secs - (end - time.time()), b.out.name))
                break
            if os.path.exists(SHOT_NOW):
                os.remove(SHOT_NOW)
                k += 1
                bridge.screenshot(b, os.path.join(DEV, 'watch-%s-%d.png' % (stamp, k)))
    finally:
        write_log(b, stamp, n0, k)


def write_log(b, stamp, n0, k):
    """Write the terminal text and the relay messages since n0 to DEV/watchlog-<stamp>.txt."""
    b.out.flush()
    with open(b.out.name, 'rb') as fh:
        term = bridge.ANSI.sub(b'', fh.read()).decode(errors='replace')
    out = os.path.join(DEV, 'watchlog-%s.txt' % stamp)
    with open(out, 'w', encoding='utf-8') as fh:
        fh.write('== terminal ==\n' + term + '\n== relay ==\n')
        for m in b.messages()[n0:]:
            fh.write(json.dumps(m, ensure_ascii=False)[:2000] + '\n')
    say('ok', 'watch log: %s (%d screenshots)' % (out, k))


def bridge_run(stamp, a):
    """The bridge part. True: done (installed, room checked or screenshot taken). False: not done."""
    b, clients, host = bridge.open_room(FACE, DEV, stamp, a.client)
    try:
        if clients is None:
            say('FAIL', 'zeus bridge did not start, or the relay sent no client list in 20 s; see %s and %s'
                % (b.out.name, b.wslog))
            return False
        bridge.show_room(clients, host)
        debug = bridge.online_debug(clients)
        if not debug:
            say('FAIL', 'no phone app and no simulator in the room, on all addresses of the relay. The relay '
                        'answered, so the network to the relay works. The relay groups clients by Zepp account. '
                        'Compare the account ID in the Zepp App (Profile) with the userID above. If they differ, '
                        'log in the CLI again with the account of the app (zeus logout, then zeus login). If they '
                        'are the same, turn Bridge off and on in Developer Mode. Then run this again.')
            return False
        if a.check:
            return True
        name = bridge.pick(debug, a.client)
        if not name:
            say('FAIL', 'cannot choose a client from %s; give --client NAME' % debug)
            return False
        n_connect = len(b.messages())
        if not bridge.connect(b, debug, name):
            return False
        if a.screenshot:
            return bridge.screenshot(b, os.path.join(DEV, 'watch-%s.png' % stamp)) is not None
        n0 = len(b.messages())
        b.send('install --device %s' % re.sub(r'[^a-z0-9]+', '', a.device.lower()))
        line = bridge.install_result(b, n0)
        for msg in b.messages()[n0:]:
            if msg.get('method') in ('sysMessagePush', 'sysSettingPush') or msg.get('error'):
                say('relay', json.dumps(msg)[:400])
        line = line or 'no result in 300 s'
        if not re.match(r'Install [\w ]+ result: success', line):
            say('FAIL', 'install: %s; see %s and %s' % (line, b.out.name, b.wslog))
            return False
        say('ok', 'installed on the watch through %r: "%s"' % (name, line))
        record_install(a.allow_dirty)
        bridge.screenshot(b, os.path.join(DEV, 'watch-%s.png' % stamp))
        if a.log:
            record_log(b, stamp, a.log, n_connect)
        return True
    finally:
        took = b.close()
        if took is not None:
            say('info', 'bridge session ended with `exit` after %.1f s' % took)


def qr(stamp, device):
    log = os.path.join(DEV, 'preview-%s.log' % stamp)
    try:
        with open(log, 'w') as fh:
            r = subprocess.run([ZEUS, 'preview', '-t', device], cwd=FACE, stdin=subprocess.DEVNULL,
                               stdout=fh, stderr=subprocess.STDOUT, timeout=300)
    except subprocess.TimeoutExpired:
        say('FAIL', 'zeus preview gave no QR code in 300 s; see %s' % log)
        return False
    with open(log, encoding='utf-8', errors='replace') as fh:
        text = fh.read()
    if r.returncode != 0 or 'QR code will expire' not in text:
        say('FAIL', 'zeus preview failed; see %s' % log)
        return False
    exp = re.search(r'expire on ([0-9: -]+)', text)
    say('ok', 'QR code, valid until %s. Scan it in the Zepp App: Profile, the watch, Developer Mode, '
              'scan. A phone camera app does not work.' % (exp.group(1).strip() if exp else '?'))
    print('\n'.join(ln for ln in text.splitlines() if ln.strip() and set(ln) <= QR_CHARS))
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='the checks and the bridge room only, no install')
    ap.add_argument('--client', help='bridge client name to install to (default: the one phone app)')
    ap.add_argument('--qr', action='store_true', help='QR code only, no bridge')
    ap.add_argument('--no-qr', action='store_true', help='no QR code if the bridge fails')
    ap.add_argument('--screenshot', action='store_true', help='a watch screenshot only, no install')
    ap.add_argument('--log', type=int, metavar='SECONDS',
                    help='install, then record the watch log for SECONDS; a screenshot when $FACE_DEV/shot-now exists')
    ap.add_argument('--allow-dirty', action='store_true', help='install uncommitted changes in face/ or tools/')
    ap.add_argument('--device', default=DEVICE, help='the device name (default: %(default)s)')
    a = ap.parse_args()
    modes = [n for n in ('check', 'qr', 'screenshot', 'log') if getattr(a, n)]
    if len(modes) > 1:
        ap.error('use only one of --check, --qr, --screenshot, --log')
    if a.log is not None and a.log <= 0:
        ap.error('--log needs a number of seconds above 0')
    # A stop signal ends the bridge session with `exit` too (the finally block in bridge_run).
    # If the CLI does not end after `exit`, Bridge.close() closes its terminal (SIGHUP).
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    signal.signal(signal.SIGHUP, lambda *_: sys.exit(129))
    if not os.path.isdir(FACE):
        say('FAIL', 'no face folder %s' % FACE)
        sys.exit(1)
    raw = os.environ.get('FACE_DEV')
    if raw and (raw.startswith('/ABSOLUTE/PATH/TO/') or not os.path.isabs(raw)):
        say('FAIL', 'FACE_DEV %s is the placeholder of the example file or not an absolute path. Set it to an '
                    'absolute path, then run tools/check_setup.py --task watch.' % raw)
        sys.exit(1)
    os.makedirs(DEV, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')

    if not check_zeus():
        if a.check:
            say('note', 'the bridge room is not checked: fix the [FAIL] lines above, then run --check again')
        sys.exit(1)
    ok = check_login() is not None
    if a.screenshot:
        sys.exit(0 if ok and bridge_run(stamp, a) else (1 if not ok else 2))
    ok = check_demo() and ok
    ok = check_tree(a.allow_dirty or a.check) and ok
    check_tunnel()
    if not ok:
        if a.check:
            say('note', 'the bridge room is not checked: fix the [FAIL] lines above, then run --check again')
        sys.exit(1)
    if a.qr:
        sys.exit(0 if qr(stamp, a.device) else 1)
    done = bridge_run(stamp, a)
    if done:
        sys.exit(0)
    if a.check or a.no_qr:
        sys.exit(2)
    say('info', 'bridge failed: QR code fallback')
    sys.exit(0 if qr(stamp, a.device) else 1)


if __name__ == '__main__':
    main()

"""The Zepp OS Developer Bridge, driven from Python. Used by tools/deploy.py and tools/check_setup.py.

`zeus bridge` is an interactive shell (vorpal). It needs a terminal, so this module runs it in a
pseudo-terminal (Linux and macOS only). tools/wshook.js logs the websocket messages of the
bridge relay to a file, so that the code can read the client list and the install result.

How the bridge works: the zeus CLI, the Zepp App on the phone (Developer Mode, Bridge on) and
the Zepp OS Simulator each connect out to a Zepp cloud relay. The relay puts the clients of one
Zepp account in one room. The CLI sees only its own room. It is not a network link between this
computer and the phone.

The relay host has more than one address, and each address has its own room for the same
account. The phone is in one of them, and DNS gives the CLI a random address. open_room() tries
each address until the room has a client to install to.

End a session with close(): it sends the bridge command `exit` and waits for the CLI to end.
Do not kill the CLI: a killed CLI made the phone leave the room. If the CLI does not end after
`exit`, close() closes the terminal of the CLI. The kernel then sends SIGHUP to the CLI and the
CLI ends. That is not a clean end: the phone can leave the room.
"""
import json
import os
import pty
import re
import select
import shutil
import socket
import time

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, 'wshook.js')
NEVER = rb'(?!x)x'  # a pattern that never matches: read_until(NEVER, n) waits n s
ANSI = re.compile(rb'\x1b\[[0-9;?]*[A-Za-z]')


def say(tag, msg):
    print('[%s] %s' % (tag, msg), flush=True)


def zeus_bin(project):
    """The local zeus CLI of a Zeus project folder (after `npm ci` in it)."""
    return os.path.join(project, 'node_modules', '.bin', 'zeus')


class Bridge:
    """`zeus bridge` in a pseudo-terminal, with the relay messages in a log."""

    def __init__(self, project, logs, stamp, host='', ip=''):
        """project: the Zeus project folder (zeus runs there). logs: the folder for the logs.
        host, ip: connect to this address of the relay host, not to the one that DNS gives."""
        self.wslog = os.path.join(logs, 'bridge-ws-%s.log' % stamp)
        self.out = open(os.path.join(logs, 'bridge-%s.log' % stamp), 'wb')
        self.closed = False
        self.eof = False  # True when the CLI closed the terminal (it ended)
        zeus = zeus_bin(project)
        env = dict(os.environ, WSLOG=self.wslog, RELAY_HOST=host, RELAY_IP=ip,
                   NODE_OPTIONS=(os.environ.get('NODE_OPTIONS', '') + ' --require ' + json.dumps(HOOK)).strip())
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            try:
                os.chdir(project)
                os.execve(zeus, [zeus, 'bridge'], env)
            finally:
                os._exit(127)
        self.buf = b''

    def read_until(self, pattern, timeout):
        """Read the terminal until pattern (bytes regex, on text without ANSI codes) or timeout.
        Returns None at once if the CLI ended (self.eof)."""
        end = time.time() + timeout
        while time.time() < end and not self.eof:
            r, _, _ = select.select([self.fd], [], [], 0.5)
            if not r:
                continue
            try:
                d = os.read(self.fd, 65536)
            except OSError:
                d = b''
            if not d:
                self.eof = True
                return None
            self.buf += d
            self.out.write(d)
            self.out.flush()
            m = re.search(pattern, ANSI.sub(b'', self.buf))
            if m:
                return m
        return None

    def text(self):
        """The terminal text since the last send(), without ANSI codes."""
        return ANSI.sub(b'', self.buf).decode(errors='replace')

    def send(self, line):
        self.buf = b''
        os.write(self.fd, line.encode() + b'\r')

    def key(self, raw):
        os.write(self.fd, raw)

    def messages(self):
        """All relay messages (JSON objects) of this session, in order."""
        out = []
        if os.path.exists(self.wslog):
            with open(self.wslog, encoding='utf-8', errors='replace') as fh:
                for ln in fh:
                    _, ev, data = (ln.rstrip('\n').split('\t', 2) + ['', ''])[:3]
                    if ev == 'message' and data.startswith('{'):
                        try:
                            out.append(json.loads(data))
                        except ValueError:
                            pass
        return out

    def clients(self):
        """The last client list the relay pushed (sysEventPush clientChange), or None."""
        last = None
        for m in self.messages():
            p = m.get('params') or {}
            if m.get('method') == 'sysEventPush' and isinstance(p, dict) and 'clients' in p:
                last = p['clients']
        return last

    def close(self, wait=20):
        """End the session with the bridge command `exit`, and wait up to `wait` s for the CLI
        to end. If it did not end, close the terminal: the CLI then gets SIGHUP and ends (not a
        clean end; the phone can leave the room). Returns the seconds the CLI took to end after
        `exit`, or None if it did not end in `wait` s."""
        if self.closed:
            return None
        self.closed = True
        t0 = time.time()
        took = None
        try:
            os.write(self.fd, b'exit\r')
        except OSError:
            pass
        while time.time() - t0 < wait:
            try:
                pid, _ = os.waitpid(self.pid, os.WNOHANG)
            except ChildProcessError:
                pid = self.pid
            if pid:
                took = time.time() - t0
                break
            self.read_until(NEVER, 0.5)
            if self.eof:
                time.sleep(0.2)
        try:
            os.close(self.fd)
        except OSError:
            pass
        self.out.close()
        if took is None:
            # Closing the terminal sent SIGHUP to the CLI. Collect the ended process.
            hup = False
            for _ in range(25):
                try:
                    hup = os.waitpid(self.pid, os.WNOHANG)[0] != 0
                except ChildProcessError:
                    hup = True
                if hup:
                    break
                time.sleep(0.2)
            say('note', 'zeus bridge did not end %d s after `exit`. The tool closed its terminal: '
                        'the CLI got SIGHUP and %s. The phone can leave the bridge room: run '
                        '`python3 -I tools/deploy.py --check` before the next install. See %s'
                % (wait, 'ended' if hup else 'did not end in 5 s more', self.out.name))
        return took


def relay_host(b):
    """The host name of the relay that the CLI connected to, from the relay log."""
    if not os.path.exists(b.wslog):
        return ''
    with open(b.wslog, encoding='utf-8', errors='replace') as fh:
        opened = [ln.rstrip('\n').split('\t')[2] for ln in fh if '\topen\t' in ln]
    return re.sub(r'^wss?://([^/]+).*', r'\1', opened[0]) if opened else ''


def online_debug(clients):
    """The names of the online debug clients (phone apps, simulator), in relay order."""
    return [c.get('name') for c in clients or [] if c.get('type') == 'debug' and c.get('status') == 'online']


def pick(debug, wanted):
    """The client to install to. debug: names of the online debug clients, in relay order.
    wanted: a name or a part of a name (--client). Without it: the one client that is not the simulator."""
    if wanted:
        hits = [n for n in debug if n.lower() == wanted.lower()] or \
               [n for n in debug if wanted.lower() in n.lower()]
        return hits[0] if len(hits) == 1 else None
    phones = [n for n in debug if n.lower() != 'simulator']
    return phones[0] if len(phones) == 1 else None


def open_room(project, logs, stamp, wanted=None):
    """A Bridge in the relay room that has the phone: (bridge, clients or None, host).

    The relay host has more than one address, and each address has its own room for the same
    account. The phone is in one of them. DNS gives the CLI a random address, so about half of
    the connections see an empty room. So: the address of DNS first, then each address of the
    host, until the room has a client to install to. With none, the last room."""
    host, todo, n = '', [''], 0
    while True:
        ip = todo.pop(0)
        b = Bridge(project, logs, '%s-%d' % (stamp, n) if n else stamp, host, ip)
        n += 1
        try:
            started = b.read_until(rb'bridge\$', 60)
            clients, end = None, time.time() + 20
            while started and clients is None and not b.eof and time.time() < end:
                b.read_until(NEVER, 0.5)
                clients = b.clients()
            if n == 1:
                host = relay_host(b)
                if host:
                    try:
                        todo = sorted({a[4][0] for a in socket.getaddrinfo(host, 443, socket.AF_INET)})
                    except OSError:
                        todo = []
            if pick(online_debug(clients), wanted) or not todo:
                return b, clients, host
        except BaseException:
            b.close()
            raise
        say('info', 'no phone in the room of %s, next relay address' % (ip or 'the first address'))
        b.close()


def show_room(clients, host):
    say('info', 'bridge relay %s, clients in the room of this login:' % host)
    for c in clients:
        say('info', '  name=%r type=%s status=%s%s' % (c.get('name'), c.get('type'), c.get('status'),
                                                      ' (this CLI)' if c.get('own') else ''))


def connect(b, debug, name):
    """Connect the bridge to the client `name`. True if the CLI says it is connected."""
    b.send('connect')
    if len(debug) > 1:
        # More than one client: the CLI shows a list. Move down to the client, then Enter.
        b.read_until(rb'online target', 15)
        for _ in range(debug.index(name)):
            b.key(b'\x1b[B')
            time.sleep(0.2)
        b.key(b'\r')
    if not b.read_until(rb'successfully connected to[^\r\n]*|\d+: [^\r\n]*|No connectable[^\r\n]*', 30):
        say('FAIL', 'no answer to connect; see %s' % b.out.name)
        return False
    if 'successfully connected' not in b.text():
        say('FAIL', 'connect: %s' % b.text().strip()[-200:])
        return False
    say('ok', 'connected to %r' % name)
    return True


def install_result(b, n0, timeout=300):
    """Wait for the install result: the terminal line, or the relay message (sysMessagePush
    "Install watchface result: success."). n0: the number of relay messages before the install.
    Returns the result line, or None after timeout."""
    end = time.time() + timeout
    while time.time() < end:
        m = b.read_until(rb'Install [\w ]+ result: [^\r\n]*|error: [^\r\n]*|No device is connected[^\r\n]*', 2)
        if m:
            return m.group(0).decode(errors='replace').strip()
        for msg in b.messages()[n0:]:
            p = msg.get('params')
            c = str(p.get('content', '')) if isinstance(p, dict) else ''
            if re.match(r'Install [\w ]+ result:', c):
                return c.strip()
        if b.eof:
            return 'the zeus bridge CLI ended before the install result'
    return None


def screenshot(b, dst):
    """A watch screenshot (Zepp OS 2.0 or later), moved to dst. The path of the file if it came, else None.
    The CLI writes the file to ~/Desktop/screenShot.png and prints its path."""
    b.send('screenshot')
    m = b.read_until(rb'screenShot path:[^\r\n]*|screenShot error[^\r\n]*', 30)
    if not (m and b'path:' in m.group(0)):
        say('note', 'no screenshot in 30 s. Look at the watch.')
        return None
    src = m.group(0).decode(errors='replace').split('path:', 1)[1].strip()
    try:
        shutil.move(src, dst)
    except OSError as e:
        say('note', 'screenshot at %s, not moved: %s' % (src, e))
        return src
    say('ok', 'watch screenshot: %s' % dst)
    return dst

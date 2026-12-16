"""A pretend T1 Pro on the PC: the real page (t1/web/index.html) over real HTTP and a real
WebSocket, answered the way TinyLaser / FluidNC 4.1.1 answers. It writes down every command it
gets and every stroke "burnt", and it can misbehave on request (cut the connection, keep quiet,
raise an alarm, refuse a write) - that is what the tests of the connection need.

Answers copied from the real engraver 2026-12-12 ($/tilt, $Tilt/Show, $ST, $A, $E, /upload).
Rules of the firmware kept here:
  - the newest WebSocket of a browser wins, the older one is closed (WSChannel closeSessionChannels);
  - not homed = Alarm 14: moves and jobs get error:9; $H homes, $X unlocks jogs only: G-code motion is Alarm 14 again;
  - a jog only while idle or jogging (else error:8), no G-code while it jogs (error:9);
  - hard limit, soft limit and tilt alarms (1, 2, 13) need a reset (Ctrl-X) before anything else;
  - a G-code line over 127 characters stops the job with ALARM:17, a move off the field with ALARM:2;
  - while it moves, HTTP writes and the local file system answer 503.
"""
import asyncio
import hashlib
import json
import math
import re
import threading
from pathlib import Path
from urllib.parse import unquote

from aiohttp import WSMsgType, web

T1 = Path(__file__).resolve().parents[2]
WEB_DIR = [T1 / 'web']         # conftest --web: another version of the page
LAUKAS = 55.0
MAX_EILUTE = 127
ALIARMAI = ['None', 'Hard Limit', 'Soft Limit', 'Abort Cycle', 'Probe Fail Initial', 'Probe Fail Contact',
            'Homing Fail Reset', 'Homing Fail Door', 'Homing Fail Pulloff', 'Homing Fail Approach',
            'Spindle Control', 'Input Pin Initially On', 'Ambiguous Switch', 'Hard Stop', 'Unhomed', 'Init',
            'Expander Reset', 'GCode Error', 'Probe Hard Limit']
KLAIDOS = ['No error', 'Expected GCodecommand letter', 'Bad GCode number format', 'Invalid $ statement',
           'Negative value', 'Setting disabled', 'Step pulse too short', 'Failed to read settings',
           'Command requires idle state', 'GCode cannot be executed in lock or alarm state',
           'Soft limit error', 'Line too long']
KRITINIAI = (1, 2, 13)


def versija():
    return re.search(r'TINYLASER_VERSION=\\"([^"\\]+)', (T1 / 't1.ini').read_text(encoding='utf-8')).group(1)


def puslapis(ver):
    """The page as t1/web_ui.py puts it into the firmware."""
    html = (WEB_DIR[0] / 'index.html').read_text(encoding='utf-8')
    for js in sorted(WEB_DIR[0].glob('*.js')):
        html = html.replace('<script src="%s"></script>' % js.name, '<script>' + js.read_text(encoding='utf-8') + '</script>')
    cfg = (T1 / 'data' / 'config.yaml').read_text(encoding='utf-8')
    return html.replace('{{TINYLASER_VERSION}}', ver).replace(
        '{{TINYLASER_CONFIG}}', cfg.replace('&', '&amp;').replace('<', '&lt;'))


class Stop(Exception):
    """The running job or move was ended (reset, alarm)."""


class Graveris:
    def __init__(self, greitis=12):
        self.greitis = greitis      # moves run this many times faster than on the T1
        self.greitis0 = greitis
        self.namu_laikas = 0.5      # how long Home takes, s
        self.port = 0
        self.loop = asyncio.new_event_loop()
        self._ready = threading.Event()
        threading.Thread(target=self._serve, daemon=True).start()
        assert self._ready.wait(10), 'the pretend engraver did not start'

    # ---------- test side ----------
    def pradeti(self, kortele=None, paruostas=True):
        """Fresh engraver before a case: homed and idle, or just powered on (Alarm 14)."""
        self._call(self._reset_all(dict(kortele or {}), paruostas))

    def _call(self, coro):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(15)

    async def _reset_all(self, kortele, paruostas):
        self.epoch = getattr(self, 'epoch', 0) + 1
        self.greitis, self.namu_laikas = self.greitis0, 0.5   # a case that slowed it down does not slow the next
        for ws in list(getattr(self, 'conns', {}).values()):
            await ws.close()
        self.conns = {}             # session -> its newest socket
        self.jungtys = 0            # connections so far
        self.kortele = kortele      # TF card: name -> text
        self.flash = {'config.yaml': (T1 / 'data' / 'config.yaml').read_text(encoding='utf-8')}
        self.cfg = dict(i2c_num='0', threshold_deg='15.000000', up_axis='+X', wifi_by_pose='true',
                        wifi_pose_deg='10.000000', ap_side='-Y', reset_by_pose='true', reset_side='-Z')
        self.versija = versija()
        self.rezimas, self.ssid = 'STA', 'BandymuTinklas'
        self.tele = True
        self.sta = {}               # SSID and Password as saved
        self.x = self.y = 0.0
        self.rel = self.on = False
        self.s = self.f = 0
        self.aliarmas = 0 if paruostas else 14
        self.state = 'Idle' if paruostas else 'Alarm'
        self.namai = paruostas
        self.darbas = None          # {'file', 'pct'}
        self.ov = [100, 100, 100]
        self.eile = 0               # moves accepted and not done yet
        self.last = None            # the newest of them
        self.hold = False
        self.komandos = []          # every command line received, in order
        self.realtime = []          # Ctrl-X, !, ~, override bytes
        self.degimai = []           # strokes with the beam on: (x0, y0, x1, y1, s, f)
        self.darbai = []            # files run
        self.http_busena = []           # its state at each of these writes
        self.http = []              # (method, path) of every write
        self.nutildyta = ()         # prefixes of commands that get no answer
        self.atsisakyti = {}        # path prefix -> HTTP status to answer with
        self.laukiama = None        # (version, sha256) after a good $FW/Expect
        self.idiegta = []           # firmware received: (bytes, expected?)
        self.po_diegimo = None      # version it runs after the next update
        self.isjungta = False       # restarting: refuses connections
        self.tinklai = [('BandymuTinklas', 92, '1'), ('Kaimynas', 41, '1'), ('Atviras', 60, '0'), ('Kaimynas', 30, '1')]
        self.tail = asyncio.Lock()

    def nutraukti(self):
        """Wi-Fi drops: every page loses its connection."""
        async def go():
            for ws in list(self.conns.values()):
                await ws.close()
        self._call(go())

    def sukelti(self, nr):
        """An alarm from outside: 1 hard limit, 13 the engraver was tilted."""
        async def go():
            await self._alarm(nr)
        self._call(go())

    def gauta(self, pradzia):
        return [c for c in self.komandos if c.startswith(pradzia)]

    # ---------- server ----------
    def _serve(self):
        asyncio.set_event_loop(self.loop)

        async def up():
            await self._reset_all({}, True)
            app = web.Application(client_max_size=64 * 1024 * 1024)
            app.router.add_route('*', '/{path:.*}', self._http)
            runner = web.AppRunner(app, access_log=None)
            await runner.setup()
            site = web.TCPSite(runner, '127.0.0.1', 0)
            await site.start()
            self.port = site._server.sockets[0].getsockname()[1]
            asyncio.ensure_future(self._reports())
            self._ready.set()
        self.loop.run_until_complete(up())
        self.loop.run_forever()

    async def _http(self, rq):
        path = '/' + rq.match_info['path']
        if self.isjungta:
            rq.transport.close()
            return web.Response(status=503)
        if path == '/' and rq.headers.get('Upgrade', '').lower() == 'websocket':
            return await self._ws(rq)
        if rq.method not in ('GET', 'HEAD'):
            self.http.append((rq.method, path))
            self.http_busena.append(self.state)
        for pre, st in self.atsisakyti.items():
            if path.startswith(pre):
                return web.Response(status=st)
        juda = self.state.split(':')[0] in ('Run', 'Jog', 'Home')
        if path == '/':
            r = web.Response(text=puslapis(self.versija), content_type='text/html')
            if 'sessionId' not in rq.cookies:
                self._sid = getattr(self, '_sid', 0) + 1
                r.set_cookie('sessionId', str(self._sid))
            return r
        if path == '/upload':
            if juda:
                return web.Response(status=503, text='Try again when not moving\n')
            return web.json_response(dict(files=[dict(name=n, shortname=n, size=str(len(t.encode())), datetime='')
                                                 for n, t in self.kortele.items()],
                                          path='', total='3.69 GB', used='1.50 MB', occupation='0', status='Ok'))
        if path.startswith('/sd/') or path.startswith('/flash/'):
            store, n = (self.kortele, path[4:]) if path.startswith('/sd/') else (self.flash, path[7:])
            if rq.method == 'GET':
                return web.Response(text=store[n]) if n in store else web.Response(status=404)
            if juda:
                return web.Response(status=503)
            if rq.method == 'PUT':
                store[n] = (await rq.read()).decode('utf-8')
                return web.Response(status=201)
            if rq.method == 'DELETE':
                return web.Response(status=204) if store.pop(n, None) is not None else web.Response(status=404)
        if path == '/command' and 'ESP410' in rq.query.get('plain', ''):
            return web.json_response(dict(cmd='410', status='ok', data=[dict(SSID=s, SIGNAL=str(q), IS_PROTECTED=p)
                                                                         for s, q, p in self.tinklai]))
        if path == '/updatefw' and rq.method == 'POST':
            return await self._update(rq)
        return web.Response(status=404)

    async def _update(self, rq):
        data = b''
        async for part in await rq.multipart():
            data = bytes(await part.read())
        want, self.laukiama = self.laukiama, None
        if want and hashlib.sha256(data).hexdigest() != want[1]:
            await self._emit('[MSG:INFO: FW: error=the file is not the signed one]')
            return web.json_response(dict(status='1'))
        self.idiegta.append((data, want))
        self.po_diegimo = self.po_diegimo or (want and want[0])
        asyncio.ensure_future(self._restart(0.3))
        return web.json_response(dict(status='3'))

    async def _restart(self, wait=0.1):
        ep = self.epoch
        await asyncio.sleep(wait)
        if ep != self.epoch:
            return
        self.isjungta = True
        for ws in list(self.conns.values()):
            await ws.close()
        await asyncio.sleep(1)
        if ep != self.epoch:
            return
        self.versija, self.po_diegimo = self.po_diegimo or self.versija, None
        self.state, self.aliarmas, self.namai, self.isjungta = 'Alarm', 14, False, False

    # ---------- WebSocket ----------
    async def _ws(self, rq):
        ws = web.WebSocketResponse(protocols=['arduino'])
        await ws.prepare(rq)
        sid = rq.cookies.get('sessionId', '?')
        self.jungtys += 1
        old, self.conns[sid] = self.conns.get(sid), ws
        if old is not None:
            asyncio.ensure_future(old.close())
        buf = ''
        async for m in ws:
            if m.type not in (WSMsgType.TEXT, WSMsgType.BINARY):
                continue
            for ch in (m.data if m.type == WSMsgType.TEXT else m.data.decode('utf-8', 'replace')):
                if ch in '?!~\x18' or ord(ch) >= 0x80:
                    await self._rt(ch, ws)
                elif ch == '\n':
                    if buf.strip():
                        asyncio.ensure_future(self._line(buf.strip(), ws))
                    buf = ''
                else:
                    buf += ch
        if self.conns.get(sid) is ws:
            del self.conns[sid]
        return ws

    async def _say(self, ws, t):
        try:
            if not ws.closed:
                await ws.send_str(t + '\n')
        except (ConnectionError, RuntimeError):
            pass

    async def _emit(self, t):
        for ws in list(self.conns.values()):
            await self._say(ws, t)

    def statusas(self):
        st = 'Hold:0' if self.hold else self.state
        o = '<%s|MPos:%.3f,%.3f,0.000|FS:%d,%d' % (st, self.x, self.y, self.f if self.state in ('Run', 'Jog') and not self.hold else 0,
                                                  0 if self.hold or not self.on else round(self.s * self.ov[2] / 100))
        if self.darbas:
            o += '|SD:%.2f,%s' % (self.darbas['pct'], self.darbas['file'])
        return o + '|Ov:%d,%d,%d>' % tuple(self.ov)

    async def _reports(self):
        last = ''
        while True:
            await asyncio.sleep(0.1)
            s = self.statusas()
            if s != last:
                last = s
                await self._emit(s)

    async def _rt(self, ch, ws):
        if ch == '?':
            return await self._say(ws, self.statusas())
        self.realtime.append(ch)
        if ch in '!\x85' and self.state == 'Jog':
            # FluidNC: a hold or a jog cancel ends a jog at once, the position stays
            self.epoch_move = getattr(self, 'epoch_move', 0) + 1
            self.state = 'Idle'
        elif ch == '!':
            self.hold = self.state == 'Run'
        elif ch == '~':
            self.hold = False
        elif ch == '\x18':
            # a reset once held (Hold:0) keeps the position: FluidNC goes Idle without an alarm
            moving = self.state in ('Run', 'Jog', 'Home') and not self.hold
            if self.hold:
                self.state = 'Idle'
            self.epoch_move = getattr(self, 'epoch_move', 0) + 1
            self.on, self.s, self.hold, self.darbas, self.rel = False, 0, False, None, False
            if moving:
                self.namai = False
                self.state, self.aliarmas = 'Alarm', 3
                await self._emit('ALARM:3')
            elif self.aliarmas in KRITINIAI or not self.namai:
                self.state, self.aliarmas, self.namai = 'Alarm', 14, False
            await asyncio.sleep(0.1)
            await self._emit('Grbl 4.1 [FluidNC v4.1.1 (main-bandymas) (esp32-wifi) \'$\' for help]')
        else:
            b, (i, base) = ord(ch), (0, 0x90) if ord(ch) < 0x99 else (2, 0x99)
            d = {0: None, 1: 10, 2: -10, 3: 1, 4: -1}.get(b - base)
            if b - base == 0:
                self.ov[i] = 100
            elif d:
                self.ov[i] = max(10, min(200, self.ov[i] + d))

    # ---------- commands ----------
    async def _line(self, c, ws):
        async with self.tail:
            self.komandos.append(c)
            out, res = [], 'ok'
            try:
                res = await self._do(c, out) or 'ok'
            except Stop:
                return                       # the reset's start line is the answer
            if c.startswith(tuple(self.nutildyta)):
                return
            for l in out:
                await self._say(ws, l)
            await self._say(ws, res)

    async def _do(self, c, out):
        if c == '$I':
            out += ['[VER:4.1 FluidNC v4.1.1 (main-bandymas) (esp32-wifi) :]', '[OPT:PHS]',
                    '[MSG: Mode=%s:SSID=%s:Status=Connected:IP=%s:MAC=00-00-00-00-00-00]'.replace(': Mode', ':Mode') % (
                        self.rezimas, self.ssid, '192.168.0.1' if self.rezimas == 'AP' else '192.168.1.200')]
        elif c == '$Tilt/Show':
            out.append('[MSG:Tilt: chip 0x44 at 0x19 g=1.009,-0.015,0.020 angle=1.396 threshold=15.000 up=+X homed=%d]' % self.namai)
        elif c == '$/tilt':
            out += ['/tilt:'] + ['  %s: %s' % kv for kv in self.cfg.items()]
        elif c.startswith('$/tilt/'):
            k, v = c[7:].split('=')
            if k not in self.cfg:
                return 'error:3'
            self.cfg[k] = v
        elif c == '$ST':
            out += ['[MSG:Stats: %s]' % s for s in ('run_s=5306', 'laser_s=4471', 'jobs=20', 'jobs_s=4798', 'boots=56',
                                                    'uptime_s=2497', 'reset=restart', 'rssi=-58', 'heap=71344',
                                                    'heap_min=18112', 'heap_block=47092')]
        elif c == '$A':
            out += ['%d: %s' % x for x in enumerate(ALIARMAI)]
        elif c == '$E':
            out += ['%d: %s' % x for x in enumerate(KLAIDOS)]
        elif c == '$LG':
            out += ['[MSG:Log: 0.9 [MSG:INFO: FluidNC v4.1.1]]', '[MSG:Log: 5.0 ALARM:14]',
                    '[MSG:Log: 7.1 [MSG:INFO: SD: card refuses CRC (CMD59), using it without CRC]]']
        elif c.startswith('$TE'):
            if c[3:4] == '=':
                self.tele = c[4:] != '0'
            out.append('[MSG:Telemetry: %s]' % ('on' if self.tele else 'off'))
        elif c.startswith('$FW/Expect='):
            v, sha, sig = c[11:].split(',')
            if sig == 'GERAS':
                self.laukiama = (v, sha)
                out.append('[MSG:INFO: FW: expect ok version=%s]' % v)
            else:
                out.append('[MSG:INFO: FW: error=the signature does not match]')
        elif c == '$Bye':
            asyncio.ensure_future(self._restart())
        elif c.startswith('$Sta/'):                     # ProcessSettings.cpp uriDecode
            k, v = c[5:].split('=', 1)
            self.sta[k] = unquote(v)
        elif c.startswith(('$Report/Interval=', '$CD=', '$WiFi/Mode=')):
            pass
        elif c == '$X':
            if self.aliarmas in KRITINIAI:
                out.append('[MSG:INFO: Reset to continue]')
            elif self.state == 'Alarm':
                self.state, self.aliarmas, self.namai = 'Idle', 0, False
        elif c == '$H':
            if self.aliarmas in KRITINIAI:
                return 'error:9'
            await self._home()
            await self._emit('[MSG:Homed:XY]')
        elif c.startswith('$SD/Run='):
            if self.state != 'Idle':
                return 'error:9' if self.state == 'Alarm' else 'error:8'
            name = unquote(c[9:])                       # FileCommands.cpp runSDFile
            if name not in self.kortele:
                return 'error:61'
            asyncio.ensure_future(self._job(name))
        elif c.startswith('$J='):
            if self.state == 'Alarm':
                return 'error:9'
            if self.state not in ('Idle', 'Jog'):       # Settings.cpp notIdleOrJog
                return 'error:8'
            w = dict(re.findall(r'([XYF])(-?[\d.]+)', c))
            rel = 'G91' in c
            tx = self.x * rel + float(w['X']) if 'X' in w else self.x
            ty = self.y * rel + float(w['Y']) if 'Y' in w else self.y
            tx, ty = (min(LAUKAS, max(0.0, v)) for v in (tx, ty))   # FluidNC shortens a jog at the soft limits
            asyncio.ensure_future(self._jog(tx, ty, float(w['F'])))
        elif c[0] == '$':
            return 'error:3'
        else:
            if self.state in ('Alarm', 'Jog'):          # ProcessSettings.cpp execute_line
                return 'error:9'
            await self._gcode(c, wait=c.startswith(('G4', 'M3', 'M5')))

    # ---------- motion ----------
    def _ep(self):
        return (self.epoch, getattr(self, 'epoch_move', 0))

    async def _pause(self, s, ep):
        """Sleep that a pause stretches and a reset ends."""
        while True:
            await asyncio.sleep(min(s, 0.02))
            if ep != self._ep():
                raise Stop
            if not self.hold:
                s -= 0.02
                if s <= 0:
                    return

    async def _home(self):
        ep = self._ep()
        self.state, self.hold = 'Home', False
        await self._pause(self.namu_laikas, ep)
        self.x = self.y = 0.0
        self.state, self.aliarmas, self.namai = 'Idle', 0, True

    async def _move(self, tx, ty, f, ep):
        d, x0, y0 = math.hypot(tx - self.x, ty - self.y), self.x, self.y
        self.f = round(f)
        t = getattr(self, 'skola', 0) + d / max(f, 1) * 60 / self.greitis
        n = int(t / 0.04)
        self.skola = t - n * 0.04       # strokes shorter than one tick add up, a timer per stroke would be far too slow
        for i in range(1, n + 1):
            await self._pause(0.04, ep)
            self.x, self.y = x0 + (tx - x0) * i / n, y0 + (ty - y0) * i / n
        if ep != self._ep():
            raise Stop
        self.x, self.y = tx, ty

    async def _jog(self, tx, ty, f):
        ep, self.state = self._ep(), 'Jog'
        if self.on and self.s:
            self.degimai.append((self.x, self.y, tx, ty, self.s, f))
        try:
            await self._move(tx, ty, f, ep)
            if self.state == 'Jog':
                self.state = 'Idle'
        except Stop:
            pass

    async def _alarm(self, nr):
        self.epoch_move = getattr(self, 'epoch_move', 0) + 1
        self.on, self.s, self.hold, self.darbas = False, 0, False, None
        self.state, self.aliarmas, self.namai = 'Alarm', nr, False
        await self._emit('ALARM:%d' % nr)

    async def _gcode(self, l, wait=False, job=False):
        """One G-code line. Outside a job it is answered when its move is taken over, as the planner does;
        G4, M3 and M5 wait until everything before them is done."""
        if job and len(l) > MAX_EILUTE:
            await self._alarm(17)
            raise Stop
        l = re.sub(r';.*|\(.*?\)', '', l).strip().upper()
        if not l:
            return
        if wait:
            ep = self._ep()
            while self.eile:
                await asyncio.sleep(0.01)
                if ep != self._ep():
                    raise Stop
        w = {}
        for k, v in re.findall(r'([A-Z])\s*(-?[\d.]+)', l):
            w.setdefault(k, []).append(float(v))
        g, m = w.get('G', []), w.get('M', [])
        self.rel = True if 91 in g else False if 90 in g else self.rel
        self.on = True if 3 in m or 4 in m else False if 5 in m else self.on
        self.s = w['S'][0] if 'S' in w else self.s
        feed = w['F'][0] if 'F' in w else getattr(self, 'feed', 1000)
        self.feed = feed
        if 'X' not in w and 'Y' not in w:
            return
        if not self.namai:
            await self._alarm(14)
            raise Stop
        self.mode = next((int(q) for q in g if q <= 3), getattr(self, 'mode', 0))
        bx, by = (self.planned if self.eile else (self.x, self.y))
        tx = w['X'][0] + (bx if self.rel else 0) if 'X' in w else bx
        ty = w['Y'][0] + (by if self.rel else 0) if 'Y' in w else by
        if not (-0.3 <= tx <= LAUKAS + 0.01 and -0.3 <= ty <= LAUKAS + 0.01):
            await self._alarm(2)
            raise Stop
        rapid, s = self.mode == 0, self.s if self.on else 0
        if s and not rapid:
            self.degimai.append((bx, by, tx, ty, s, feed))
        self.planned = (tx, ty)
        self.eile += 1
        go = self._step(tx, ty, 3000 if rapid else feed * self.ov[0] / 100, self._ep(), job)
        if job:
            await go
        else:
            prev = getattr(self, 'last', None)
            self.last = asyncio.ensure_future(self._after(prev, go))

    async def _after(self, prev, go):
        if prev is not None:
            await asyncio.wait([prev])
        await go

    async def _step(self, tx, ty, f, ep, job):
        try:
            if ep == self._ep():
                self.state = 'Run'
                await self._move(tx, ty, f, ep)
                if self.eile == 1 and not job and self.state == 'Run':
                    self.state = 'Idle'
        except Stop:
            if job:
                raise
        finally:
            if ep[0] == self.epoch:     # a stroke of the case before must not touch this one
                self.eile -= 1

    async def _job(self, name, outer=None):
        """$SD/Run: the file line by line; a file of $SD/Run lines runs those files one after another."""
        self.darbai.append(name)
        txt, ep = self.kortele[name], self._ep()
        lines, size, pos = txt.split('\n'), max(1, len(txt)), 0
        self.state = 'Run'
        try:
            for i, l in enumerate(lines):
                self.darbas = dict(file='/' + name, pct=min(100.0, 100 * pos / size))
                pos += len(l) + 1
                if ep != self._ep():
                    raise Stop
                if l.startswith('$SD/Run='):
                    if await self._job(unquote(l[9:].strip()), outer=name) is False:
                        return False
                    self.darbas = dict(file='/' + name, pct=100.0 * pos / size)
                    self.state = 'Run'
                    await self._pause(0.5, ep)       # between passes the status names the outer file
                    continue
                await self._gcode(l.rstrip('\r'), job=True)
                if i % 50 == 0:
                    await asyncio.sleep(0)
        except Stop:
            return False
        if not outer:
            self.darbas, self.state, self.on, self.s, self.f = None, 'Idle', False, 0, 0
        return True


if __name__ == '__main__':      # look at it by hand: python t1/tests/e2e/graveris.py
    import time
    g = Graveris(greitis=1)
    g.pradeti({p.name: p.read_text(encoding='utf-8') for p in (T1 / 'demo').glob('*.nc')}, paruostas=False)
    print('http://127.0.0.1:%d/' % g.port)
    while True:
        time.sleep(1)

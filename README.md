<div align="center">

```
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║   ██████╗ ██╗███╗   ██╗ █████╗ ███╗   ██╗ ██████╗███████╗    ║
║   ██╔══██╗██║████╗  ██║██╔══██╗████╗  ██║██╔════╝██╔════╝    ║
║   ██████╔╝██║██╔██╗ ██║███████║██╔██╗ ██║██║     █████╗      ║
║   ██╔══██╗██║██║╚██╗██║██╔══██║██║╚██╗██║██║     ██╔══╝      ║
║   ██████╔╝██║██║ ╚████║██║  ██║██║ ╚████║╚██████╗███████╗    ║
║   ╚═════╝ ╚═╝╚═╝  ╚═══╝╚═╝  ╚═╝╚═╝  ╚═══╝ ╚═════╝╚══════╝    ║
║                                                              ║
║        F U T U R E S   A U T O   T R A D I N G   B O T       ║
║              Indicators  ×  AI  ×  Risk Control              ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
```

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![Binance](https://img.shields.io/badge/Binance-USDⓈ--M%20Futures-F0B90B?logo=binance&logoColor=black)
![Telegram](https://img.shields.io/badge/Control-Telegram%20Buttons-26A5E4?logo=telegram&logoColor=white)
![AI](https://img.shields.io/badge/AI-Cerebras%20%7C%20Mistral%20%7C%20Groq-8A2BE2)
![Termux](https://img.shields.io/badge/Runs%20on-Termux%20%2F%20Linux%20%2F%20Windows-2E7D32)
![Deps](https://img.shields.io/badge/Dependencies-numpy%20%2B%20requests-blue)
![Status](https://img.shields.io/badge/Default%20Mode-PAPER-orange)

**Bot trading futures otomatis penuh: scan coin → hitung indikator → saring dengan AI → eksekusi → kunci profit dengan trailing stop. Dikontrol lewat tombol Telegram.**

</div>

---

## ⚠️ Disclaimer

Trading futures dengan leverage berisiko tinggi dan **bisa menghabiskan seluruh modal**. Bot ini adalah alat bantu otomatisasi, **bukan jaminan profit**. Tidak ada angka winrate yang dijanjikan di sini; hasil sebenarnya hanya bisa diketahui dari mode PAPER dan TESTNET. Gunakan hanya uang yang siap hilang. Penulis tidak bertanggung jawab atas kerugian apa pun.

---

## 📑 Daftar Isi

1. [Fitur Utama](#-fitur-utama)
2. [Cara Kerja](#-cara-kerja)
3. [Indikator & Sistem Skor](#-indikator--sistem-skor)
4. [Filter Coin Otomatis](#-filter-coin-otomatis)
5. [Peran AI](#-peran-ai)
6. [Manajemen Risiko](#-manajemen-risiko)
7. [Trailing Stop Bertahap](#-trailing-stop-bertahap)
8. [Tombol Telegram](#-tombol-telegram)
9. [Instalasi](#-instalasi)
10. [Konfigurasi](#-konfigurasi)
11. [Mode PAPER / TESTNET / LIVE](#-mode-paper--testnet--live)
12. [Setup Binance](#-setup-binance)
13. [Struktur File](#-struktur-file)
14. [Contoh Log & Notifikasi](#-contoh-log--notifikasi)
15. [Troubleshooting](#-troubleshooting)
16. [Keterbatasan (Jujur)](#-keterbatasan-jujur)

---

## ✨ Fitur Utama

| Kategori | Fitur |
|---|---|
| 🔎 **Scanner** | Scan seluruh pair Binance Futures, saring otomatis, ranking dengan skor indikator lokal |
| 📊 **Indikator** | RSI, EMA 21/50/200, MACD, Bollinger, Stochastic, CCI, ATR, **ADX (+DI/-DI)**, **OBV**, swing high/low, volume ratio, taker buy ratio, pola candle (angka) |
| ⏱️ **Multi Timeframe** | 15 menit (timing entry), 1 jam (konfirmasi), 4 jam (arah besar) |
| 📖 **Data Pasar** | Order book (kedalaman ±1%), spread, funding rate, open interest, long/short ratio, konteks BTC |
| 🧪 **Backtest Ringan** | Cek seberapa sering setup serupa berhasil pada ~500 candle terakhir sebelum entry |
| 🤖 **Multi AI** | Cerebras → Mistral → Groq, **otomatis pindah** saat limit/error |
| 🛡️ **SL di Exchange** | Stop-loss dipasang langsung di Binance (Algo Order API), tetap aktif walau bot/HP mati |
| 🔒 **Trailing Bertahap** | Profit dikunci bertahap dan terus naik tanpa batas |
| 🧯 **Proteksi** | Batas rugi harian, auto-pause setelah rugi beruntun, isolated margin, batas posisi, timeout posisi |
| 📱 **Telegram** | Kontrol penuh dengan tombol (bukan command), notifikasi trade, laporan berkala |
| 🧪 **Mode PAPER** | Simulasi dengan harga asli dan uang virtual, tanpa API key Binance |
| 💾 **State Tersimpan** | Posisi & statistik tersimpan di file, aman kalau bot restart |
| 🪶 **Ringan** | Hanya butuh `numpy` + `requests`, cocok untuk Termux |

---

## 🧠 Cara Kerja

```
                  ┌──────────────────────────────┐
                  │   SETIAP 60 DETIK            │
                  └──────────────┬───────────────┘
                                 ▼
┌────────────────────────────────────────────────────────────┐
│ TAHAP 0 · FILTER COIN                                      │
│ Semua pair Futures → volume, volatilitas, leverage,        │
│ umur listing, blacklist 75 menit                           │
└──────────────────────────────┬─────────────────────────────┘
                               ▼
┌────────────────────────────────────────────────────────────┐
│ TAHAP 1 · PRE-SCORE LOKAL  (15 coin teratas)               │
│ Indikator 15m + 1h → skor arah 0-100 + filter pengaman     │
│ Ambil 2 coin terbaik dengan skor ≥ 40                      │
└──────────────────────────────┬─────────────────────────────┘
                               ▼
┌────────────────────────────────────────────────────────────┐
│ TAHAP 2 · ANALISA PENUH  (2 coin)                          │
│ 15m + 1h + 4h + order book + sentimen + backtest ringan    │
└──────────────────────────────┬─────────────────────────────┘
                               ▼
┌────────────────────────────────────────────────────────────┐
│ TAHAP 3 · KEPUTUSAN AI                                     │
│ Semua angka mentah → AI → BUY / SELL / SKIP + confidence   │
│ AI HARUS sepakat dengan arah indikator lokal               │
└──────────────────────────────┬─────────────────────────────┘
                               ▼
┌────────────────────────────────────────────────────────────┐
│ TAHAP 4 · GERBANG AKHIR                                    │
│ Confidence = 70% AI + 30% skor lokal                       │
│ ≥ 65% → EKSEKUSI  |  < 65% → SKIP                          │
└──────────────────────────────┬─────────────────────────────┘
                               ▼
┌────────────────────────────────────────────────────────────┐
│ TAHAP 5 · EKSEKUSI & PENGAWALAN                            │
│ Market order → pasang SL di Binance → trailing bertahap    │
│ → tutup otomatis → catat ke trades.csv + notifikasi        │
└────────────────────────────────────────────────────────────┘
```

**Kenapa AI tidak bekerja sendiri?** Model bahasa tidak punya data pasar real-time. Karena itu bot menghitung semua indikator sendiri sebagai **angka mentah**, lalu AI hanya bertugas sebagai *filter keputusan* di atas angka tersebut. AI tidak diberi berita atau tebakan, hanya angka.

---

## 📊 Indikator & Sistem Skor

Skor lokal (0-100) dihitung dari voting berbobot. Setiap indikator memilih **LONG**, **SHORT**, atau netral:

| Indikator | Bobot | LONG jika | SHORT jika |
|---|:---:|---|---|
| Tren EMA 4h | 2 | harga > EMA50 & EMA21 > EMA50 | kebalikannya |
| Tren EMA 1h | 2 | harga > EMA50 & EMA21 > EMA50 | kebalikannya |
| EMA 15m | 1 | EMA21 > EMA50 | EMA21 < EMA50 |
| MACD histogram 15m | 1 | > 0 | < 0 |
| MACD histogram 1h | 1 | > 0 | < 0 |
| Stochastic 15m | 1 | K > D dan K < 80 | K < D dan K > 20 |
| CCI 15m | 1 | > 100 | < -100 |
| OBV (20 candle) | 1 | slope > 0.05 | slope < -0.05 |
| ADX + DI 1h | 1 | +DI > -DI dan ADX > 20 | -DI > +DI dan ADX > 20 |
| Order book (±1%) | 1 | bid/ask > 1.2 | bid/ask < 0.8 |
| Taker buy ratio | 1 | > 0.53 | < 0.47 |
| Volume | +1 | volume > 1.3× rata-rata, memperkuat arah yang sudah ada | |

**Filter pengaman (skor dipotong/di-nol-kan):**

| Kondisi | Efek |
|---|---|
| ADX 1h < 18 (sideways) | skor × 0.5 |
| LONG saat RSI 15m > 75 / SHORT saat RSI < 25 | skor = 0 (jangan kejar harga) |
| Spread order book > 0.15% | skor = 0 (tidak likuid) |
| LONG saat funding > +0.1% / SHORT saat funding < -0.1% | skor = 0 |
| LONG saat BTC turun > 1.5%/jam / SHORT saat BTC naik > 1.5%/jam | skor × 0.5 |

**Backtest ringan:** pada ~500 candle 15m terakhir, bot menghitung seberapa sering setup serupa bergerak +1.5 ATR sebelum -1.5 ATR (maks 32 candle). Jika ada minimal 8 sampel dan hasilnya di bawah 40%, entry dibatalkan. Ini hanya *indikator kualitas sinyal*, bukan bukti profit.

---

## 🎯 Filter Coin Otomatis

Bot tidak memilih coin secara acak. Coin harus lolos semua syarat:

| Syarat | Nilai default |
|---|---|
| Pair perpetual USDT berstatus TRADING | wajib |
| Volume 24 jam | ≥ $50 juta |
| Pergerakan harga 24 jam | 3% – 20% |
| Leverage maksimal coin di Binance | ≥ 25x |
| Bukan big cap | BTC, ETH, BNB, XRP, ADA, DOGE, TRX dikecualikan |
| Umur listing | ≥ 3 hari (coin baru terlalu liar) |
| Blacklist | coin yang baru dianalisa tidak discan lagi 75 menit |
| Sedang punya posisi | dilewati |

---

## 🤖 Peran AI

- **3 provider** dengan urutan prioritas: **Cerebras → Mistral → Groq**
- Saat provider kena limit (HTTP 429), bot membaca `retry-after`, memblokir provider itu sementara, dan **otomatis pindah** ke berikutnya
- Key salah / model tidak ada → provider dinonaktifkan dan dilaporkan di log
- Saat start, bot mengecek daftar model; jika nama model salah, log menampilkan daftar model yang tersedia
- Prompt dikompres (angka saja) supaya hemat token
- Keluaran AI dipaksa JSON: `{"action","confidence","reason"}`

**Aturan keputusan akhir:**

```
AI action ≠ arah indikator lokal   →  SKIP
Confidence = 0.7 × AI + 0.3 × skor lokal
Confidence < 65                    →  SKIP
```

---

## 🛡️ Manajemen Risiko

| Parameter | Default | Keterangan |
|---|---|---|
| `TRADE_AMOUNT` | $1 | margin tetap per trade |
| `SL_USD` | $0.5 | rugi maksimal per trade |
| `MAX_LEVERAGE` | 15x | juga dibatasi leverage maks tiap coin |
| `MAX_OPEN` | 2 | posisi terbuka bersamaan |
| `MAX_DAILY_LOSS` | $2 | rugi **bersih** harian; tercapai → stop buka trade sampai besok |
| `MAX_CONSEC_LOSS` | 3 | rugi beruntun → pause `PAUSE_MINUTES` (60 menit) |
| `MAX_HOLD_HOURS` | 12 | posisi yang tidak pernah profit ditutup (0 = nonaktif) |
| Margin mode | Isolated | otomatis diset per coin |

**Leverage mengikuti confidence:**

| Confidence akhir | Leverage |
|:---:|:---:|
| 65 – 80 | 10x |
| ≥ 81 | 15x |

**Pengaman eksekusi:**

- SL dipasang di **sisi Binance** segera setelah entry. Jika pemasangan SL gagal, posisi **langsung ditutup paksa**
- Pengaman ganda: monitor software juga menutup posisi jika harga menembus SL
- Cek saldo, ukuran minimum, dan min-notional sebelum order
- Menolak berjalan jika akun dalam Hedge Mode

---

## 🔒 Trailing Stop Bertahap

Stop-loss naik mengikuti profit tertinggi. Level default:

| Profit tertinggi | SL dikunci di |
|:---:|:---:|
| +$0.5 | +$0.2 |
| +$0.8 | +$0.5 |
| +$1.0 | +$0.8 |
| +$1.5 | +$1.2 |
| +$2.0 | +$1.7 |
| +$3.0 | +$2.7 |
| +$5.0 | +$4.7 |
| di atas $5 | profit tertinggi − $0.3 (terus naik) |

- Tidak ada Take Profit tetap; profit dibiarkan berjalan sampai trailing kena
- Level pertama mengunci +$0.2 (bukan $0) supaya fee trading tertutup
- Saat SL digeser, order SL baru dipasang **dulu**, baru yang lama dibatalkan, sehingga posisi tidak pernah tanpa SL

---

## 📱 Tombol Telegram

Tidak perlu mengetik command. Kirim pesan apa saja ke bot untuk memunculkan menu.

| Tombol | Fungsi |
|---|---|
| ▶️ **START** | mulai scan & trading |
| ⏹️ **STOP** | berhenti membuka trade baru (posisi lama tetap dipantau) |
| ⏸️ **PAUSE** / ⏯️ **RESUME** | jeda / lanjut |
| 📊 **STATUS** | status bot, AI aktif, PnL hari ini & total, winrate nyata |
| 💰 **BALANCE** | saldo |
| 📈 **POSISI** | posisi terbuka + PnL + level SL terkunci |
| 📋 **HISTORY** | 10 trade terakhir |
| 🔍 **SCAN** | lihat kandidat teratas beserta skor (tanpa memanggil AI) |
| 🤖 **AI** | status tiap provider (siap / limit / jumlah panggilan) |
| 🚨 **TUTUP SEMUA** | tutup semua posisi (dengan konfirmasi) |

**Notifikasi otomatis:** trade dibuka (beserta alasan AI), trade ditutup + PnL, trailing bergeser, daily limit, auto-pause, Binance putus/tersambung, ringkasan harian, laporan tiap 6 jam.

> 🔐 Bot hanya merespons `TG_CHAT_ID` milik kamu. Pesan dari akun lain diabaikan.

---

## 🚀 Instalasi

### Termux (Android / Cloud Phone)

```bash
pkg update && pkg upgrade
pkg install python python-numpy tmux
pip install requests

# letakkan bot.py di satu folder, lalu:
tmux new -s bot
python bot.py
# keluar tanpa mematikan bot: Ctrl+B lalu D
# kembali: tmux attach -t bot
```

### Linux / Windows / VPS

```bash
pip install -r requirements.txt
python bot.py
```

---

## ⚙️ Konfigurasi

Semua pengaturan ada di bagian **CONFIG** paling atas `bot.py`.

**API key yang dibutuhkan:**

| Variabel | Dari mana | Wajib? |
|---|---|:---:|
| `CEREBRAS_API_KEY` | cerebras.ai | min. 1 AI |
| `MISTRAL_API_KEY` | console.mistral.ai | min. 1 AI |
| `GROQ_API_KEY` | console.groq.com | min. 1 AI |
| `BINANCE_API_KEY` / `BINANCE_SECRET_KEY` | Binance → API Management | TESTNET/LIVE |
| `TG_TOKEN` | @BotFather → `/newbot` | ✅ |
| `TG_CHAT_ID` | @userinfobot | ✅ |

> Cukup isi AI yang kamu punya. Provider tanpa key otomatis dilewati.

**Parameter yang paling sering diubah:**

| Parameter | Default | Fungsi |
|---|---|---|
| `MODE` | `PAPER` | `PAPER` / `TESTNET` / `LIVE` |
| `MIN_CONFIDENCE` | 65 | ambang confidence eksekusi |
| `MIN_LOCAL_SCORE` | 40 | skor indikator minimum sebelum tanya AI |
| `SCAN_INTERVAL` | 60 | detik antar scan |
| `COINS_PER_SCAN` | 2 | coin yang dikirim ke AI tiap scan |
| `BLACKLIST_MIN` | 75 | menit coin tidak discan ulang |
| `TRAILING_LEVELS` | lihat tabel | level kunci profit |
| `AI_MODELS` | lihat file | nama model tiap provider |

---

## 🧪 Mode PAPER / TESTNET / LIVE

| Mode | Uang | Data harga | Order | Butuh key Binance |
|---|---|---|---|:---:|
| **PAPER** | virtual ($10) | Binance asli | disimulasikan (fee 0.05% + slippage 0.05%) | ❌ |
| **TESTNET** | virtual Binance | testnet | sungguhan di testnet | ✅ (key testnet) |
| **LIVE** | **asli** | Binance asli | sungguhan | ✅ |

**Urutan yang disarankan:**

```
1. PAPER   → 1-2 minggu. Periksa trades.csv & statistik STATUS.
2. TESTNET → pastikan order, SL exchange, dan trailing berjalan.
3. LIVE    → mulai dengan modal kecil ($10-$50), pantau ketat.
```

---

## 🔧 Setup Binance

1. Daftar dan selesaikan verifikasi, aktifkan **USDⓈ-M Futures**
2. Futures → Preferences → **Position Mode: One-way** (bukan Hedge)
3. Profile → **API Management** → buat key:
   - ✅ Enable Futures
   - ❌ **Jangan** aktifkan Withdraw
   - 🔒 Disarankan: batasi ke IP tertentu
4. Transfer sedikit USDT ke dompet Futures
5. Salin API Key & Secret ke `bot.py`

> Bot otomatis mengatur **Isolated margin** dan leverage per coin.

---

## 📁 Struktur File

```
trading_bot/
├── bot.py            ← seluruh bot (1 file)
├── requirements.txt  ← numpy, requests
├── README.md         ← dokumen ini
├── state.json        ← dibuat otomatis: posisi & statistik
└── trades.csv        ← dibuat otomatis: catatan semua trade
```

`trades.csv` berisi: waktu, mode, simbol, arah, leverage, harga entry, PnL ($), alasan tutup, confidence.

---

## 🖥️ Contoh Log & Notifikasi

Log sengaja dibuat bersih, hanya hal penting:

```
12:00:01 ✅ BOT v2 MODE=PAPER
12:00:03 ✅ CONNECTED BINANCE
12:00:04 ✅ AI: CEREBRAS, MISTRAL, GROQ
12:00:04 ✅ CONNECTED TELEGRAM
12:00:04 ⏳ MENUNGGU START DARI TELEGRAM

12:05:10 ✅ TRADE OPEN
   Coin     : SUIUSDT
   Side     : LONG
   Leverage : 10x
   Entry    : 2.001
   SL       : 1.901 (-$0.5)
   Conf     : 78%

12:41:22 🔒 TRAILING SUIUSDT: SL +$0.5
13:02:48 ✅ TRADE CLOSED [TRAIL]
   Coin : SUIUSDT
   PnL  : +$0.88

13:30:00 ⚠️ CEREBRAS LIMIT
13:30:01 ✅ SWITCHED TO MISTRAL
```

Pesan yang **tidak** muncul: setiap coin yang discan, setiap skip, setiap request AI.

---

## 🩺 Troubleshooting

| Masalah | Penyebab / Solusi |
|---|---|
| `❌ API key Binance belum diisi` | Mode TESTNET/LIVE butuh key; atau ubah ke `PAPER` |
| `Akun Hedge Mode` | Ubah ke One-way Mode di pengaturan Futures |
| `model '...' tidak ada` | Ganti nama di `AI_MODELS`, log menampilkan daftar yang tersedia |
| `API KEY SALAH` (AI) | Periksa key provider tersebut |
| `SEMUA AI LIMIT` | Semua provider kena limit; bot menunggu otomatis |
| Tidak ada trade berjam-jam | Normal. Filter sengaja ketat; pakai tombol **SCAN** untuk melihat kandidat |
| `-1021 timestamp` | Bot sinkron waktu saat start; pastikan internet stabil |
| `-4120` pada stop order | Library lama memakai endpoint SL lama; bot ini sudah memakai Algo Order API |
| Bot mati saat Termux ditutup | Jalankan di `tmux`, matikan battery optimization untuk Termux |

---

## 🔍 Keterbatasan (Jujur)

- **Tidak ada jaminan profit.** Indikator dan AI hanya meningkatkan kualitas penyaringan, bukan menghilangkan risiko.
- Confidence dari AI **tidak terkalibrasi**; karena itu digabung dengan skor indikator dan dibatasi oleh aturan risiko.
- Backtest ringan hanya mengukur kualitas sinyal, tidak mensimulasikan SL, trailing, fee, atau funding secara penuh.
- SL $0.5 dengan leverage 10-15x berarti harga harus bergerak sekitar 3-5% untuk memicu level trailing pertama; **trade bisa jarang**.
- Fee, slippage, dan funding rate menggerus profit kecil; di modal sangat kecil dampaknya besar.
- Stop-loss market bisa tereksekusi lebih buruk dari harga trigger saat pasar bergerak ekstrem.
- Belum ada data on-chain (whale) atau berita real-time.
- Jalur order LIVE/TESTNET harus diuji sendiri di TESTNET sebelum memakai uang asli.

---

<div align="center">

**Mulai dari PAPER. Lanjut hanya jika data kamu sendiri mendukung.**

`Trade smart · Protect capital · Let data decide`

</div>

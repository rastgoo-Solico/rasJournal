"""
داشبورد مالی - فایل یکپارچه نهایی
شامل: نمای کلی، دارایی‌ها، صندوق طلا، دلار، جفت مصنوعی، بازده ماهانه،
پیشنهاد معامله، خروجی داده‌ها، تنظیمات
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import json
import os
import re
import io
import requests
import base64
import gzip
import hashlib
from datetime import datetime, timedelta
import jdatetime

from styles import FONTS, inject_login, inject_app

# ================== ثابت‌های پایه ==================
DEFAULT_NAV_ICONS = {
    "overview": {"icon": "fa-chart-pie", "color": "#3b82f6"},
    "journal": {"icon": "fa-circle-plus", "color": "#10b981"},
    "usd": {"icon": "fa-dollar-sign", "color": "#f59e0b"},
    "gold": {"icon": "fa-coins", "color": "#eab308"},
    "synthetic": {"icon": "fa-arrow-right-arrow-left", "color": "#8b5cf6"},
    "monthly": {"icon": "fa-calendar-days", "color": "#ec4899"},
    "trade": {"icon": "fa-arrow-trend-up", "color": "#f97316"},
    "settings": {"icon": "fa-gear", "color": "#6b7280"},
}
NAV_LABELS = {
    "overview": "نمای کلی", "journal": "افزودن دارایی", "usd": "دلار (تتر)",
    "gold": "صندوق‌های طلا", "synthetic": "جفت مصنوعی",
    "monthly": "بازده ماهانه", "trade": "پیشنهاد معامله",
    "export": "خروجی داده‌ها", "settings": "تنظیمات",
}
NAV_EMOJI = {
    "overview": "📊", "journal": "➕", "usd": "💵", "gold": "🥇",
    "synthetic": "🔀", "monthly": "📅", "trade": "🎯",
    "export": "📤", "settings": "⚙️",
}

ASSET_TYPES = {
    "stock": "📈 سهام", "commodity": "🛢️ کالا", "sector_fund": "📊 صندوق بخشی",
    "currency": "💱 ارز", "commodity_fund": "🥇 صندوق کالا", "other": "📌 سایر",
}

FALLBACK_ICONS = [
    {"class": "fa-folder", "label": "Folder"}, {"class": "fa-coins", "label": "Coins"},
    {"class": "fa-wallet", "label": "Wallet"}, {"class": "fa-money-bill-wave", "label": "Money"},
    {"class": "fa-dollar-sign", "label": "Dollar"}, {"class": "fa-building-columns", "label": "Bank"},
    {"class": "fa-piggy-bank", "label": "Piggy Bank"}, {"class": "fa-vault", "label": "Vault"},
    {"class": "fa-gem", "label": "Gem"}, {"class": "fa-crown", "label": "Crown"},
    {"class": "fa-house", "label": "House"}, {"class": "fa-building", "label": "Building"},
    {"class": "fa-car", "label": "Car"}, {"class": "fa-chart-line", "label": "Chart Line"},
    {"class": "fa-chart-pie", "label": "Chart Pie"}, {"class": "fa-bitcoin-sign", "label": "Bitcoin"},
    {"class": "fa-ethereum", "label": "Ethereum"}, {"class": "fa-landmark", "label": "Landmark"},
    {"class": "fa-industry", "label": "Industry"}, {"class": "fa-seedling", "label": "Seedling"},
    {"class": "fa-briefcase", "label": "Briefcase"}, {"class": "fa-store", "label": "Store"},
    {"class": "fa-sack-dollar", "label": "Sack Dollar"}, {"class": "fa-receipt", "label": "Receipt"},
    {"class": "fa-tag", "label": "Tag"}, {"class": "fa-fire", "label": "Fire"},
    {"class": "fa-bolt", "label": "Bolt"}, {"class": "fa-box", "label": "Box"},
    {"class": "fa-gear", "label": "Gear"}, {"class": "fa-circle-plus", "label": "Circle Plus"},
    {"class": "fa-arrow-right-arrow-left", "label": "Exchange"},
]

CATEGORY_KEYWORDS = {
    "money": ["coin", "dollar", "money", "wallet", "bank", "cash", "currency", "credit-card", "payment", "receipt", "invoice", "sack", "piggy", "vault", "tax", "donate", "hand-holding", "tip", "price-tag", "bitcoin", "ethereum", "euro", "sterling", "yen", "rupee", "ruble", "won", "lira", "peso", "shekel", "tenge", "exchange", "money-bill", "money-check", "arrow-right-arrow-left"],
    "chart": ["chart", "graph", "trend", "analytics", "presentation-chart", "arrow-trend", "magnifying-glass-chart", "square-poll", "ranking", "signal", "wifi", "spinner", "percent"],
    "gems": ["gem", "crown", "diamond", "gift", "award", "medal", "star", "trophy", "ribbon", "certificate"],
    "building": ["building", "house", "home", "office", "factory", "industry", "warehouse", "store", "shop", "landmark", "church", "mosque", "hotel", "school", "hospital", "motel", "tent", "campground"],
    "transport": ["car", "truck", "plane", "ship", "train", "bus", "bike", "motorcycle", "taxi", "rocket", "helicopter", "boat", "tram", "subway", "van", "tractor", "trailer", "wheelchair"],
    "goods": ["box", "package", "shipping", "cart", "basket", "bag-shopping", "boxes", "cubes", "cube"],
    "business": ["briefcase", "handshake", "user-tie", "file-invoice", "file-contract", "clipboard-check", "check-double"],
    "file": ["folder", "file", "save", "download", "upload", "disk", "document", "paper", "clipboard", "notebook", "book", "bookmark", "newspaper", "scroll", "envelope", "mail"],
    "user": ["user", "person", "people", "group", "team", "users"],
    "system": ["gear", "cog", "tool", "wrench", "hammer", "screwdriver", "key", "lock", "shield", "bell", "power-off", "right-from-bracket", "arrow-right-from-bracket", "ellipsis", "bars"],
    "media": ["camera", "photo", "image", "video", "music", "headphone", "play", "pause", "stop", "record", "microphone", "film", "compact-disc", "volume", "speaker"],
    "symbol": ["circle-check", "circle-xmark", "circle-plus", "circle-minus", "circle", "square", "triangle", "heart", "plus", "minus", "equals", "question", "info", "exclamation", "ban", "check"],
    "time": ["clock", "calendar", "time", "hourglass", "stopwatch", "timer", "watch"],
    "nature": ["fire", "bolt", "sun", "leaf", "tree", "seedling", "water", "droplet", "wind", "snow", "cloud", "moon", "snowflake", "mountain"],
}

CATEGORY_LABELS = {
    "money": "💰 پول و ارز", "chart": "📊 سرمایه و نمودار", "gems": "🥇 طلا و جواهر",
    "building": "🏢 ملک و ساختمان", "transport": "🚗 حمل و نقل", "goods": "📦 کالا",
    "business": "💼 کسب و کار", "file": "📁 فایل و سند", "user": "👤 کاربر",
    "system": "⚙️ تنظیمات", "media": "🎬 رسانه", "symbol": "🔷 نماد",
    "time": "⏰ زمان", "nature": "🌿 طبیعت", "other": "📌 سایر",
}

def categorize_icon(icon_class, label):
    text = f"{icon_class} {label}".lower()
    cats = []
    for cat, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                cats.append(cat)
                break
    return cats or ["other"]

# ================== تنظیمات صفحه ==================
st.set_page_config(page_title="داشبورد مالی", layout="wide", initial_sidebar_state="expanded")
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")

APP_PASSWORD = st.secrets.get("APP_PASSWORD", "")
if not APP_PASSWORD:
    st.error("❌ **رمز عبور برنامه تنظیم نشده است.**\n\n"
             "لطفاً `APP_PASSWORD` را در `.streamlit/secrets.toml` (اجرای محلی) یا "
             "Streamlit Cloud Secrets (اجرای ابری) تنظیم کنید.")
    st.stop()

GITHUB_TOKEN = st.secrets.get("GITHUB_TOKEN", "")
GITHUB_REPO = st.secrets.get("GITHUB_REPO", "")
GITHUB_FILE_PATH = "data.json"
GITHUB_BRANCH = "main"

def get_auth_token():
    return hashlib.sha256((APP_PASSWORD + "_salt_v2_2024").encode()).hexdigest()

AUTH_TOKEN = get_auth_token()

# ================== آیکون‌ها ==================
@st.cache_data(ttl=86400, show_spinner=False)
def load_fa_icons(cache_v="v7"):
    try:
        r = requests.get("https://raw.githubusercontent.com/FortAwesome/Font-Awesome/6.x/metadata/icons.json", timeout=15)
        if r.status_code == 200:
            meta = r.json()
            icons = []
            for name, info in meta.items():
                if "solid" not in info.get("free", []):
                    continue
                label = info.get("label", name)
                icons.append({"class": f"fa-{name}", "label": label,
                              "categories": categorize_icon(f"fa-{name}", label)})
            if icons:
                return sorted(icons, key=lambda x: x["label"].lower())
    except Exception:
        pass
    return [{"class": ic["class"], "label": ic["label"],
             "categories": categorize_icon(ic["class"], ic["label"])} for ic in FALLBACK_ICONS]

def icon_emoji(fa_class):
    _EMOJI = {
        "fa-folder": "📁", "fa-coins": "🪙", "fa-wallet": "👛", "fa-dollar-sign": "💲",
        "fa-building-columns": "🏦", "fa-gem": "💎", "fa-crown": "👑", "fa-house": "🏠",
        "fa-car": "🚗", "fa-chart-line": "📈", "fa-chart-pie": "📊", "fa-bitcoin-sign": "₿",
        "fa-briefcase": "💼", "fa-store": "🏪", "fa-sack-dollar": "💰", "fa-fire": "🔥",
        "fa-bolt": "⚡", "fa-box": "📦", "fa-gear": "⚙️", "fa-circle-plus": "➕",
        "fa-arrow-right-arrow-left": "🔀", "fa-arrow-trend-up": "🎯",
    }
    return _EMOJI.get(fa_class, "📁")

# ================== توابع تاریخ ==================
def today_jalali_str():
    return jdatetime.date.today().strftime("%Y/%m/%d")

def iso_to_jalali(iso_str, with_time=True):
    if not iso_str: return "—"
    try:
        dt = datetime.fromisoformat(iso_str)
        j = jdatetime.datetime.fromgregorian(datetime=dt)
        return j.strftime("%Y/%m/%d - %H:%M") if with_time else j.strftime("%Y/%m/%d")
    except Exception:
        return "—"

def parse_jalali(s):
    try:
        s = s.strip().replace("-", "/").replace(".", "/")
        parts = s.split("/")
        if len(parts) != 3: return None
        y, m, d = map(int, parts)
        return jdatetime.date(y, m, d)
    except Exception:
        return None

def jalali_to_gregorian_iso(jdate, time_str="00:00"):
    g = jdate.togregorian()
    return f"{g.strftime('%Y-%m-%d')}T{time_str}:00"

def fmt_num(x, max_dec=4):
    try:
        f = float(x)
        if f == int(f):
            return f"{int(f):,}"
        s = f"{f:,.{max_dec}f}".rstrip('0').rstrip('.')
        return s
    except Exception:
        return str(x)

def fmt_qty(x):
    return fmt_num(x, max_dec=4)

def _compact_json(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))

def _decompress_if_needed(raw_bytes):
    if len(raw_bytes) >= 2 and raw_bytes[:2] == b"\x1f\x8b":
        try:
            return gzip.decompress(raw_bytes)
        except Exception:
            pass
    return raw_bytes

def _short_id():
    return str(int(datetime.now().timestamp() * 1000))

def _rate_at(data, date_str):
    if not date_str:
        return None
    rate = None
    for item in sorted(data.get("usd_rates", []), key=lambda row: row.get("created_at", "")):
        item_ts = item.get("created_at", "")
        if not item_ts:
            continue
        if len(date_str) > 10 and len(item_ts) > 10:
            matches = item_ts <= date_str
        else:
            matches = item_ts[:10] <= date_str[:10]
        if matches:
            try:
                value = float(item.get("rate", 0) or 0)
                if value > 0:
                    rate = value
            except (TypeError, ValueError):
                continue
        else:
            break
    return rate

def _apply_chart_style(fig, dark, height=360):
    fig.update_layout(
        height=height,
        font=dict(family="Vazirmatn, Tahoma", size=13,
                  color="#e6edf3" if dark else "#1f2937"),
        paper_bgcolor="rgba(0,0,0,0)" if dark else "white",
        plot_bgcolor="rgba(0,0,0,0)" if dark else "white",
        legend=dict(orientation="h", yanchor="bottom", y=-0.25,
                    xanchor="center", x=0.5),
        margin=dict(t=30, b=20, l=10, r=10),
        hovermode="x unified",
    )
    return fig

def optimize_xaxis(fig, n_points, tickangle=-45):
    """بهینه‌سازی چگالی برچسب‌های محور X بر اساس تعداد نقاط"""
    if n_points <= 6:
        nticks = n_points
    elif n_points <= 15:
        nticks = 8
    elif n_points <= 30:
        nticks = 10
    elif n_points <= 60:
        nticks = 12
    elif n_points <= 180:
        nticks = 12
    else:
        nticks = 10
    fig.update_xaxes(nticks=nticks, tickangle=tickangle, tickfont=dict(size=10))
    return fig

def _cleanup_synthetic_pairs(data, removed_instrument_ids):
    if not data.get("synthetic_pairs"):
        return 0
    before = len(data["synthetic_pairs"])
    data["synthetic_pairs"] = [
        p for p in data["synthetic_pairs"]
        if p.get("left") not in removed_instrument_ids
        and p.get("right") not in removed_instrument_ids
    ]
    return before - len(data["synthetic_pairs"])

# ================== احراز هویت ==================
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if not st.session_state.authenticated:
    qp_auth = st.query_params.get("auth")
    if qp_auth and qp_auth == AUTH_TOKEN:
        st.session_state.authenticated = True

if not st.session_state.authenticated:
    inject_login()
    st.markdown("<div style='height: 6vh;'></div>", unsafe_allow_html=True)
    _, col_c, _ = st.columns([1, 2, 1])
    with col_c:
        st.markdown("""
        <div style="text-align:center; padding: 24px 0 16px 0; direction: rtl;">
            <div style="font-size: 3.2rem; line-height: 1; margin-bottom: 8px;">🔐</div>
            <h1 style="margin: 0; color: #1e40af;">داشبورد مالی</h1>
            <p style="color: #6b7280; margin-top: 8px;">لطفاً رمز عبور را وارد کنید</p>
        </div>
        """, unsafe_allow_html=True)
        with st.container(border=True):
            with st.form("login_form"):
                password = st.text_input("رمز", type="password", placeholder="••••••••", label_visibility="collapsed")
                if st.form_submit_button("🚪 ورود", use_container_width=True):
                    if password == APP_PASSWORD:
                        st.session_state.authenticated = True
                        st.query_params["auth"] = AUTH_TOKEN
                        st.rerun()
                    else:
                        st.error("❌ رمز عبور اشتباه است.")
    st.stop()

# ================== GitHub API ==================
def github_headers():
    return {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}

@st.cache_data(ttl=60, show_spinner=False)
def check_github_status(token, repo):
    if not token and not repo: return "no_config", "تنظیم نشده"
    if not token: return "no_token", "توکن ندارد"
    if not repo: return "no_repo", "مخزن ندارد"
    try:
        r = requests.get(f"https://api.github.com/repos/{repo}",
                         headers={"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}, timeout=8)
        if r.status_code == 200: return "ok", f"متصل به {repo}"
        if r.status_code == 401: return "error", "توکن نامعتبر (401)"
        if r.status_code == 404: return "error", "مخزن یافت نشد (404)"
        return "error", f"HTTP {r.status_code}"
    except Exception as e:
        return "error", f"خطای شبکه: {str(e)[:40]}"

def load_local_file():
    try:
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, "rb") as f:
                raw = f.read()
            decompressed = _decompress_if_needed(raw)
            return json.loads(decompressed.decode("utf-8"))
    except Exception:
        pass
    return None

def save_local_file(data):
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            f.write(_compact_json(data))
        return True
    except Exception:
        return False

def load_github_file():
    if not GITHUB_TOKEN or not GITHUB_REPO: return None
    api_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE_PATH}?ref={GITHUB_BRANCH}"
    try:
        r = requests.get(api_url, headers=github_headers(), timeout=20)
        if r.status_code != 200: return None
        info = r.json()
        content_b64 = info.get("content", "")
        if not content_b64:
            raw_url = info.get("download_url") or f"https://raw.githubusercontent.com/{GITHUB_REPO}/{GITHUB_BRANCH}/{GITHUB_FILE_PATH}"
            raw_resp = requests.get(raw_url, timeout=30)
            if raw_resp.status_code != 200: return None
            content_bytes = raw_resp.content
        else:
            content_bytes = base64.b64decode(content_b64)
        decompressed = _decompress_if_needed(content_bytes)
        return json.loads(decompressed.decode("utf-8"))
    except Exception:
        return None

def save_github_file(data):
    if not GITHUB_TOKEN or not GITHUB_REPO: return False, "GitHub تنظیم نشده"
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE_PATH}"
    sha = None
    try:
        r = requests.get(url, headers=github_headers(), timeout=15)
        if r.status_code == 200: sha = r.json()["sha"]
        elif r.status_code == 401: return False, "توکن نامعتبر (401)"
    except Exception as e:
        return False, f"خطای شبکه: {str(e)[:50]}"
    raw = _compact_json(data).encode("utf-8")
    compressed = gzip.compress(raw, mtime=0)
    encoded = base64.b64encode(compressed).decode()
    payload = {
        "message": f"update {today_jalali_str()} {datetime.now().strftime('%H:%M')} ({len(compressed):,}B gz)",
        "content": encoded, "branch": GITHUB_BRANCH,
    }
    if sha: payload["sha"] = sha
    try:
        r = requests.put(url, headers=github_headers(), json=payload, timeout=30)
        if r.status_code in (200, 201): return True, ""
        if r.status_code == 401: return False, "توکن نامعتبر (401)"
        if r.status_code == 403: return False, "دسترسی write ندارد (403)"
        if r.status_code == 404: return False, "مخزن یافت نشد (404)"
        if r.status_code == 409: return False, "تضاد SHA (409)"
        return False, f"HTTP {r.status_code}"
    except Exception as e:
        return False, f"خطای شبکه: {str(e)[:50]}"

def verify_github_save(expected_data):
    if not GITHUB_TOKEN or not GITHUB_REPO: return False, "GitHub تنظیم نشده", None
    api_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE_PATH}?ref={GITHUB_BRANCH}"
    try:
        r = requests.get(api_url, headers=github_headers(), timeout=20)
        if r.status_code != 200: return False, f"HTTP {r.status_code}", None
        info = r.json()
        sha = info.get("sha", "")[:8]
        size_bytes = info.get("size", 0)
        content_b64 = info.get("content", "")
        if not content_b64:
            raw_url = info.get("download_url") or f"https://raw.githubusercontent.com/{GITHUB_REPO}/{GITHUB_BRANCH}/{GITHUB_FILE_PATH}"
            raw_resp = requests.get(raw_url, timeout=30)
            if raw_resp.status_code != 200: return False, "خواندن ناموفق", sha
            content_bytes = raw_resp.content
        else:
            content_bytes = base64.b64decode(content_b64)
        decompressed = _decompress_if_needed(content_bytes)
        gh_data = json.loads(decompressed.decode("utf-8"))
        if gh_data.get("last_saved") != expected_data.get("last_saved"):
            return False, "timestamp متفاوت", sha
        kind = "gzip" if content_bytes[:2] == b"\x1f\x8b" else "plain"
        return True, f"تأیید شد — {size_bytes:,}B ({kind})", sha
    except Exception as e:
        return False, str(e)[:50], None

# ================== مهاجرت ==================
def migrate_data(data):
    if not isinstance(data, dict) or not data:
        return {"assets": [], "usd_rates": [], "gold_funds": [], "synthetic_pairs": [], "settings": {
            "font": "vazirmatn", "nav_icons": DEFAULT_NAV_ICONS.copy(),
            "custom_fonts": {}, "dark_mode": False}}
    if "usd_rates" not in data or not isinstance(data.get("usd_rates"), list):
        old = data.get("usd_rate")
        data["usd_rates"] = []
        if old:
            data["usd_rates"].append({"id": _short_id(), "rate": old, "note": "منتقل‌شده",
                                     "created_at": datetime.now().isoformat(),
                                     "created_at_jalali": today_jalali_str()})
        data.pop("usd_rate", None)
    if "journals" in data and isinstance(data.get("journals"), list):
        if "assets" not in data or not isinstance(data.get("assets"), list): data["assets"] = []
        for j in data.get("journals", []):
            aid = j.get("id") or _short_id()
            ciso = j.get("created_at_gregorian") or j.get("created_at") or datetime.now().isoformat()
            cjal = j.get("created_at_jalali") or iso_to_jalali(ciso, with_time=False)
            data["assets"].append({
                "id": aid, "name": j.get("asset_name", "بدون نام"), "icon": "fa-folder",
                "color": "#3b82f6", "overview_emoji": "", "currency": j.get("currency", "IRR"),
                "asset_type": None, "market_caps": [],
                "created_at_gregorian": ciso, "created_at_jalali": cjal,
                "records": [{"id": aid + "_r", "date_gregorian": ciso, "date_jalali": cjal,
                            "quantity": j.get("amount", 0), "unit_price": 1, "note": "منتقل‌شده"}]})
        data.pop("journals", None)
    if "assets" not in data or not isinstance(data.get("assets"), list): data["assets"] = []
    if "usd_rates" not in data or not isinstance(data.get("usd_rates"), list): data["usd_rates"] = []
    if "gold_funds" not in data or not isinstance(data.get("gold_funds"), list): data["gold_funds"] = []
    if "synthetic_pairs" not in data or not isinstance(data.get("synthetic_pairs"), list):
        data["synthetic_pairs"] = []
    if "settings" not in data or not isinstance(data.get("settings"), dict):
        data["settings"] = {"font": "vazirmatn", "nav_icons": DEFAULT_NAV_ICONS.copy(),
                            "custom_fonts": {}, "dark_mode": False}
    data["settings"].setdefault("font", "vazirmatn")
    data["settings"].setdefault("dark_mode", False)
    if "nav_icons" not in data["settings"]: data["settings"]["nav_icons"] = DEFAULT_NAV_ICONS.copy()
    for k, v in DEFAULT_NAV_ICONS.items(): data["settings"]["nav_icons"].setdefault(k, v.copy())
    if "custom_fonts" not in data["settings"]: data["settings"]["custom_fonts"] = {}
    seen = set(); unique = []
    for a in data["assets"]:
        if a.get("id") and a["id"] not in seen:
            seen.add(a["id"]); unique.append(a)
    data["assets"] = unique
    for a in data["assets"]:
        if not isinstance(a.get("icon"), str) or not a["icon"].startswith("fa-"): a["icon"] = "fa-folder"
        a.setdefault("color", "#3b82f6")
        a.setdefault("overview_emoji", "")
        a.setdefault("asset_type", None)
        a.setdefault("market_caps", [])
    seen_g = set(); unique_g = []
    for gf in data["gold_funds"]:
        if gf.get("id") and gf["id"] not in seen_g:
            seen_g.add(gf["id"]); unique_g.append(gf)
    data["gold_funds"] = unique_g
    valid_ids = {f"asset:{a['id']}" for a in data["assets"]}
    valid_ids |= {f"gold:{g['id']}" for g in data["gold_funds"]}
    if data.get("usd_rates"):
        valid_ids.add("usd")
    data["synthetic_pairs"] = [
        p for p in data["synthetic_pairs"]
        if p.get("left") in valid_ids and p.get("right") in valid_ids
    ]
    return data

def load_all():
    local = load_local_file()
    gh = load_github_file()
    l_has = local and (local.get("assets") or local.get("usd_rates") or local.get("gold_funds"))
    g_has = gh and (gh.get("assets") or gh.get("usd_rates") or gh.get("gold_funds"))
    if l_has and g_has:
        l_saved = local.get("last_saved", ""); g_saved = gh.get("last_saved", "")
        chosen = (local if l_saved > g_saved else gh) if (l_saved and g_saved) else gh
        save_local_file(chosen); return migrate_data(chosen)
    if g_has: save_local_file(gh); return migrate_data(gh)
    if l_has: return migrate_data(local)
    return migrate_data({})

def save_all(data, verify=True):
    data["last_saved"] = datetime.now().isoformat()
    data["last_saved_jalali"] = jdatetime.datetime.fromgregorian(datetime=datetime.now()).strftime("%Y/%m/%d - %H:%M")
    local_ok = save_local_file(data)
    gh_ok, gh_err = save_github_file(data)
    if gh_ok:
        if verify:
            v_ok, v_msg, _ = verify_github_save(data)
            if v_ok: st.toast("✅ ذخیره و تأیید شد", icon="✅"); return True
            st.warning(f"⚠️ ذخیره شد ولی تأیید ناقص: {v_msg}"); return False
        st.toast("✅ ذخیره شد"); return True
    else:
        if local_ok:
            st.error(f"❌ **ذخیره GitHub ناموفق!** {gh_err}\n\n"
                     "⚠️ داده‌ها فقط در حافظه موقت — با ری‌استارت از دست می‌روند!")
        else:
            st.error(f"❌ **هیچ جا ذخیره نشد!** {gh_err}")
        return False

def _save_and_rerun(data):
    st.session_state.data = data
    if save_all(data):
        st.rerun()

# ================== توابع کمکی ==================
def get_settings(data):
    s = data.get("settings") or {}
    return {"font": s.get("font", "vazirmatn"),
            "nav_icons": s.get("nav_icons", DEFAULT_NAV_ICONS),
            "custom_fonts": s.get("custom_fonts", {}) or {},
            "dark_mode": bool(s.get("dark_mode", False))}

def get_all_fonts(data):
    fonts = {}
    for k, (name, url) in FONTS.items(): fonts[k] = {"name": name, "family": name, "builtin": True}
    custom = (data.get("settings") or {}).get("custom_fonts", {}) or {}
    for k, info in custom.items(): fonts[k] = {"name": info.get("display_name", k), "family": k, "builtin": False}
    return fonts

def asset_icon(asset):
    ic = asset.get("icon", "fa-folder")
    return ic if isinstance(ic, str) and ic.startswith("fa-") else "fa-folder"

def asset_color(asset): return asset.get("color", "#3b82f6")

def asset_overview_emoji(asset):
    custom = (asset.get("overview_emoji") or "").strip()
    return custom if custom else icon_emoji(asset_icon(asset))

def get_current_usd_rate(data):
    rates = data.get("usd_rates", [])
    if not rates: return None, None
    latest = max(rates, key=lambda x: x.get("created_at", ""))
    return latest["rate"], latest.get("created_at_jalali", "—")

def latest_record(asset):
    records = asset.get("records", [])
    if not records: return None
    return max(records, key=lambda r: (r.get("date_gregorian", ""), r.get("id", "")))

def compute_asset_value(asset, usd_rate):
    rec = latest_record(asset)
    if not rec: return 0, None, None
    value = rec["quantity"] * rec["unit_price"]
    if asset["currency"] == "IRR":
        usd = (value / usd_rate) if (usd_rate and usd_rate > 0) else None
    else:
        usd = value
    return value, usd, rec

def compute_gold_fund_value(fund, usd_rate):
    records = fund.get("records", [])
    recs_with_qty = [r for r in records
                     if "quantity" in r and float(r.get("unit_price", 0) or 0) > 0]
    if not recs_with_qty:
        return 0, 0, None
    latest = max(recs_with_qty, key=lambda r: (r.get("date_gregorian", ""), r.get("id", "")))
    qty = float(latest.get("quantity", 0) or 0)
    if qty <= 0:
        return 0, 0, latest
    value_irr = qty * float(latest["unit_price"])
    value_usd = (value_irr / usd_rate) if (usd_rate and usd_rate > 0) else 0
    return value_irr, value_usd, latest

def currency_label(cur): return "ریال" if cur == "IRR" else "دلار"

def get_version(key):
    if key not in st.session_state: st.session_state[key] = 0
    return st.session_state[key]

def bump_version(key): st.session_state[key] = st.session_state.get(key, 0) + 1

# ================== توابع مارکت کپ و مالکیت ==================
def get_current_market_cap(asset):
    caps = asset.get("market_caps", [])
    if not caps:
        return None
    return max(caps, key=lambda x: (x.get("date_gregorian", ""), x.get("id", "")))

def get_market_cap_at(asset, date_str):
    if not date_str:
        return None
    caps = sorted(asset.get("market_caps", []),
                  key=lambda x: (x.get("date_gregorian", ""), x.get("id", "")))
    active = None
    for mc in caps:
        if mc.get("date_gregorian", "")[:10] <= date_str[:10]:
            active = mc
        else:
            break
    return active

def compute_ownership_pct(quantity, market_cap):
    if not market_cap:
        return None
    total = float(market_cap.get("total_shares", 0) or 0)
    if total <= 0:
        return None
    return (float(quantity or 0) / total) * 100

def compute_record_usd_value(record, asset, data):
    if not record:
        return None
    qty = float(record.get("quantity", 0) or 0)
    price = float(record.get("unit_price", 0) or 0)
    value = qty * price
    if value <= 0:
        return None
    if asset["currency"] == "IRR":
        rate = _rate_at(data, record.get("date_gregorian", "")[:10])
        if rate and rate > 0:
            return value / rate
        return None
    return value

# ================== توابع صندوق طلا ==================
def _last_qty_for_records(records):
    for _r in sorted(records, key=lambda x: (x.get("date_gregorian", ""), x.get("id", "")), reverse=True):
        if "quantity" in _r:
            return float(_r.get("quantity", 0) or 0)
    return 0.0

def _latest_ounce(data):
    latest_ounce = None
    latest_date = ""
    for fund in data.get("gold_funds", []):
        for rec in fund.get("records", []):
            if float(rec.get("ounce_price_usd", 0) or 0) > 0:
                d = rec.get("date_gregorian", "")
                if d > latest_date:
                    latest_date = d
                    latest_ounce = float(rec["ounce_price_usd"])
    return latest_ounce

def sync_usd_rates_to_gold_funds(data):
    rates = sorted(data.get("usd_rates", []), key=lambda x: x.get("created_at", ""))
    updated = 0; missing = 0
    for gf in data.get("gold_funds", []):
        for rec in gf.get("records", []):
            rec_date = rec.get("date_gregorian", "")[:10]
            if not rec_date: continue
            rate_at = None
            for ur in rates:
                if ur.get("created_at", "")[:10] <= rec_date: rate_at = ur["rate"]
                else: break
            if rate_at is not None:
                if rec.get("usd_rate_used") != rate_at:
                    rec["usd_rate_used"] = rate_at; updated += 1
            else: missing += 1
    return updated, missing

def build_portfolio_timeline(data):
    assets = data.get("assets", [])
    gold_funds = data.get("gold_funds", [])
    usd_rates = sorted(data.get("usd_rates", []), key=lambda x: x.get("created_at", ""))
    all_dates = set()
    for a in assets:
        for r in a.get("records", []):
            if r.get("date_gregorian"): all_dates.add(r["date_gregorian"][:10])
    for f in gold_funds:
        for r in f.get("records", []):
            if r.get("date_gregorian"): all_dates.add(r["date_gregorian"][:10])
    for r in usd_rates:
        if r.get("created_at"): all_dates.add(r["created_at"][:10])
    if not all_dates: return pd.DataFrame()
    rows = []
    for d in sorted(all_dates):
        rate_at = None
        for ur in usd_rates:
            if ur.get("created_at", "")[:10] <= d: rate_at = ur["rate"]
            else: break
        t_irr = 0.0; t_usd = 0.0
        for a in assets:
            recs = [r for r in a.get("records", []) if r.get("date_gregorian", "")[:10] <= d]
            if not recs: continue
            latest = max(recs, key=lambda r: (r.get("date_gregorian", ""), r.get("id", "")))
            val = latest["quantity"] * latest["unit_price"]
            if a["currency"] == "IRR":
                t_irr += val
                if rate_at and rate_at > 0: t_usd += val / rate_at
            else:
                t_usd += val
                if rate_at and rate_at > 0: t_irr += val * rate_at
        for f in gold_funds:
            recs = [r for r in f.get("records", [])
                    if "quantity" in r and r.get("date_gregorian", "")[:10] <= d
                    and float(r.get("unit_price", 0) or 0) > 0]
            if not recs: continue
            latest = max(recs, key=lambda r: (r.get("date_gregorian", ""), r.get("id", "")))
            qty = float(latest.get("quantity", 0) or 0)
            if qty <= 0: continue
            val = qty * float(latest["unit_price"])
            t_irr += val
            if rate_at and rate_at > 0: t_usd += val / rate_at
        try:
            dt = datetime.fromisoformat(d + "T00:00:00")
            jd = jdatetime.datetime.fromgregorian(datetime=dt).strftime("%Y/%m/%d")
        except Exception: jd = d
        rows.append({"date_gregorian": d, "date_jalali": jd, "total_irr": t_irr, "total_usd": t_usd})
    return pd.DataFrame(rows)

def filter_timeline_by_days(timeline_df, days):
    """فیلتر تایم‌لاین بر اساس N روز آخر"""
    if days is None or timeline_df.empty:
        return timeline_df
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    return timeline_df[timeline_df["date_gregorian"] >= cutoff].copy()

def render_html_table(df, dark=False):
    bg_head = "#161b22" if dark else "#f3f4f6"
    bg_odd = "#0d1117" if dark else "#f9fafb"
    bg_even = "#161b22" if dark else "#ffffff"
    border = "#30363d" if dark else "#e5e7eb"
    text_col = "#e6edf3" if dark else "#1f2937"
    html = (f'<div style="overflow-x:auto; margin:8px 0;">'
            f'<table style="width:100%; border-collapse:collapse; direction:rtl; '
            f'font-family:inherit; font-size:0.9rem; color:{text_col};">')
    html += f'<thead><tr style="background:{bg_head}; font-weight:bold;">'
    for col in df.columns:
        html += f'<th style="padding:10px 12px; text-align:right; border-bottom:2px solid {border}; white-space:nowrap;">{col}</th>'
    html += '</tr></thead><tbody>'
    for idx, row in df.iterrows():
        bg = bg_odd if idx % 2 == 0 else bg_even
        html += f'<tr style="background:{bg};">'
        for val in row:
            html += f'<td style="padding:8px 12px; text-align:right; border-bottom:1px solid {border};">{val}</td>'
        html += '</tr>'
    html += '</tbody></table></div>'
    st.markdown(html, unsafe_allow_html=True)

# ================== تحلیل صندوق طلا ==================
def unit_usd_equivalent(record):
    rate = record.get("usd_rate_used", 0)
    if rate <= 0: return None
    return record["unit_price"] / rate

def gold_gram_per_unit(record):
    if record.get("ounce_price_usd", 0) <= 0 or record.get("usd_rate_used", 0) <= 0 or record.get("unit_price", 0) <= 0:
        return None
    return (record["unit_price"] * 31.1035) / (record["ounce_price_usd"] * record["usd_rate_used"])

def gold_fund_analytics(fund):
    records = sorted(fund.get("records", []), key=lambda r: (r.get("date_gregorian", ""), r.get("id", "")))
    if not records: return []
    rows = []
    first_usd = None
    for i, r in enumerate(records):
        usd_eq = unit_usd_equivalent(r)
        if first_usd is None and usd_eq: first_usd = usd_eq
        ounce_change = None; usd_change = None
        if i > 0:
            prev = records[i-1]
            if prev.get("ounce_price_usd", 0) > 0:
                ounce_change = (r["ounce_price_usd"] / prev["ounce_price_usd"] - 1) * 100
            if prev.get("usd_rate_used", 0) > 0 and r.get("usd_rate_used", 0) > 0:
                usd_change = (r["usd_rate_used"] / prev["usd_rate_used"] - 1) * 100
        usd_return = None
        if first_usd and usd_eq: usd_return = (usd_eq / first_usd - 1) * 100
        gram = gold_gram_per_unit(r)
        rows.append({"record": r, "usd_equivalent": usd_eq, "usd_return_pct": usd_return,
                     "ounce_change_pct": ounce_change, "usd_change_pct": usd_change,
                     "gram_per_unit": gram})
    return rows

def dollar_trap_analysis(fund, days=30):
    records = sorted(fund.get("records", []), key=lambda r: (r.get("date_gregorian", ""), r.get("id", "")))
    if len(records) < 2: return None
    last = records[-1]
    last_date_str = last.get("date_gregorian", "")[:10]
    if not last_date_str: return None
    try:
        dt_last = datetime.fromisoformat(last_date_str + "T00:00:00")
        cutoff = (dt_last - timedelta(days=days)).strftime("%Y-%m-%d")
    except Exception: return None
    older = None
    for r in records:
        if r.get("date_gregorian", "")[:10] >= cutoff:
            older = r; break
    if not older or older.get("id") == last.get("id"): return None
    ounce_change = 0; usd_change = 0
    if older.get("ounce_price_usd", 0) > 0:
        ounce_change = (last["ounce_price_usd"] / older["ounce_price_usd"] - 1) * 100
    if older.get("usd_rate_used", 0) > 0:
        usd_change = (last["usd_rate_used"] / older["usd_rate_used"] - 1) * 100
    return {"usd_change": usd_change, "ounce_change": ounce_change,
            "gap": usd_change - ounce_change, "days": days,
            "older_date": older.get("date_jalali"), "last_date": last.get("date_jalali")}

def ounce_signal(fund, days=90):
    records = sorted(fund.get("records", []), key=lambda r: (r.get("date_gregorian", ""), r.get("id", "")))
    if len(records) < 3: return "⚪ داده کافی نیست"
    last = records[-1]
    last_date_str = last.get("date_gregorian", "")[:10]
    if not last_date_str: return "⚪"
    try:
        dt_last = datetime.fromisoformat(last_date_str + "T00:00:00")
        cutoff = (dt_last - timedelta(days=days)).strftime("%Y-%m-%d")
    except Exception:
        return "⚪"
    recent = [r for r in records if r.get("date_gregorian", "")[:10] >= cutoff and r.get("ounce_price_usd", 0) > 0]
    if len(recent) < 3:
        recent = [r for r in records if r.get("ounce_price_usd", 0) > 0]
    if not recent: return "⚪ داده انس کافی نیست"
    avg = sum(r["ounce_price_usd"] for r in recent) / len(recent)
    current = last.get("ounce_price_usd", 0)
    if current <= 0 or avg <= 0: return "⚪ داده معتبر نیست"
    diff = (current / avg - 1) * 100
    if diff > 5: return f"🔴 انس {diff:+.1f}% بالای میانگین {days}روزه — فروش"
    elif diff > 0: return f"🟡 انس {diff:+.1f}% بالای میانگین — کمی فروش"
    elif diff > -5: return f"🟢 انس {diff:+.1f}% زیر میانگین — کمی خرید"
    else: return f"🟢🟢 انس {diff:+.1f}% زیر میانگین — خرید قوی"

# ================== 🧠 Smart Money Oscillator (SMO) ==================
def _flow_pct_for_record(r, currency="IRR", data=None):
    if (r.get("money_inflow_milliard_rial") is None
            or float(r.get("shares_traded", 0) or 0) <= 0
            or float(r.get("unit_price", 0) or 0) <= 0
            or not r.get("date_gregorian")):
        return None
    net_rial = float(r["money_inflow_milliard_rial"]) * 1e9
    price_rial = float(r["unit_price"])
    if currency == "USD":
        if data is None:
            return None
        rate = _rate_at(data, r["date_gregorian"][:10])
        if not rate or rate <= 0:
            return None
        price_rial = price_rial * rate
    trading_rial = price_rial * float(r["shares_traded"])
    if trading_rial <= 0:
        return None
    return (net_rial / trading_rial) * 100

def _smo_quality(df):
    n = len(df)
    if n < 5:
        return "limited", "بسیار محدود", "#ef4444"
    elif n < 20:
        return "preliminary", "مقدماتی", "#f59e0b"
    elif n < 60:
        return "descriptive", "توصیفی", "#3b82f6"
    else:
        return "statistical", "آماری", "#10b981"

def compute_smo(records, ema_span=3, threshold=30, currency="IRR", data=None,
                divergence_days=5, divergence_lookback=3):
    valid = []
    for r in records:
        flow_pct = _flow_pct_for_record(r, currency=currency, data=data)
        if flow_pct is None:
            continue
        valid.append({
            "date": r.get("date_jalali") or r["date_gregorian"][:10],
            "date_greg": r["date_gregorian"],
            "price": float(r["unit_price"]),
            "raw_ratio": flow_pct / 100,
            "flow_pct": flow_pct,
            "net_flow_billion": float(r["money_inflow_milliard_rial"]),
            "shares": int(r["shares_traded"]),
            "trading_value_irr": float(r["unit_price"]) * float(r["shares_traded"]),
        })
    if len(valid) < 2:
        return pd.DataFrame()
    df = pd.DataFrame(valid).sort_values("date_greg").reset_index(drop=True)
    df["smo"] = df["flow_pct"].ewm(span=ema_span, adjust=False).mean()
    df["csmo_rial"] = df["net_flow_billion"].cumsum()
    df["csmo_pct"] = df["flow_pct"].cumsum()
    df["csmo"] = df["csmo_rial"]
    df = _detect_smo_divergences(df, lookback=divergence_lookback,
                                  min_smo_change=10, days=divergence_days)
    return df

def _detect_smo_divergences(df, lookback=3, min_smo_change=10, days=5):
    df["divergence"] = None
    if len(df) < 2:
        return df
    date_valid = True
    try:
        parsed_dates = pd.to_datetime(df["date_greg"])
    except Exception:
        date_valid = False
    for i in range(1, len(df)):
        if date_valid:
            current_date = parsed_dates.iloc[i]
            prev_idx = None
            for j in range(i - 1, -1, -1):
                if (current_date - parsed_dates.iloc[j]).days >= days:
                    prev_idx = j
                    break
            if prev_idx is None:
                continue
        else:
            if i < lookback:
                continue
            prev_idx = i - lookback
        price_change = df.loc[i, "price"] - df.loc[prev_idx, "price"]
        smo_change = df.loc[i, "smo"] - df.loc[prev_idx, "smo"]
        if price_change < 0 and smo_change > min_smo_change:
            df.loc[i, "divergence"] = "bullish"
        elif price_change > 0 and smo_change < -min_smo_change:
            df.loc[i, "divergence"] = "bearish"
    return df

def interpret_smo_signal(df, threshold=30):
    if df.empty:
        return None, None
    last = df.iloc[-1]
    smo = float(last["smo"])
    if smo >= threshold:
        return "🟢🟢", f"ورود پول قوی (SMO: {smo:+.1f})"
    elif smo >= threshold / 3:
        return "🟢", f"ورود پول (SMO: {smo:+.1f})"
    elif smo <= -threshold:
        return "🔴🔴", f"خروج پول قوی (SMO: {smo:+.1f})"
    elif smo <= -threshold / 3:
        return "🔴", f"خروج پول (SMO: {smo:+.1f})"
    else:
        return "⚪", f"خنثی (SMO: {smo:+.1f})"

def _signal_from_flow_pct(flow_pct, threshold=30):
    if flow_pct >= threshold:
        return "🟢🟢 ورود پول قوی", "#10b981"
    elif flow_pct >= threshold / 3:
        return "🟢 ورود پول", "#10b981"
    elif flow_pct <= -threshold:
        return "🔴🔴 خروج پول قوی", "#ef4444"
    elif flow_pct <= -threshold / 3:
        return "🔴 خروج پول", "#ef4444"
    else:
        return "⚪ خنثی", "#6b7280"

def render_smo_chart(df, dark, threshold=30):
    fig = go.Figure()
    colors = ["#10b981" if v >= 0 else "#ef4444" for v in df["flow_pct"]]
    fig.add_trace(go.Bar(
        x=df["date"], y=df["flow_pct"],
        name="جریان خام (%)",
        marker_color=colors, opacity=0.45,
        hovertemplate="%{x}<br>جریان خام: %{y:+.2f}%<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["smo"],
        mode="lines+markers", name="SMO (EMA)",
        line=dict(color="#8b5cf6", width=3),
        marker=dict(size=8, color="#8b5cf6", symbol="diamond"),
        hovertemplate="%{x}<br>SMO: %{y:+.2f}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["csmo_rial"],
        mode="lines+markers", name="CSMO (میلیارد ریال)",
        line=dict(color="#f59e0b", width=2, dash="dot"),
        marker=dict(size=5),
        yaxis="y2",
        hovertemplate="%{x}<br>CSMO: %{y:+,.0f} میلیارد ریال<extra></extra>",
    ))
    fig.add_hline(y=0, line_color="#6b7280", line_width=1)
    fig.add_hline(y=threshold, line_color="#10b981",
                  line_width=1, line_dash="dash", opacity=0.6)
    fig.add_hline(y=-threshold, line_color="#ef4444",
                  line_width=1, line_dash="dash", opacity=0.6)
    fig.add_hrect(y0=threshold, y1=115, fillcolor="#10b981",
                  opacity=0.07, line_width=0)
    fig.add_hrect(y0=-115, y1=-threshold, fillcolor="#ef4444",
                  opacity=0.07, line_width=0)
    for _, row in df[df["divergence"].notna()].iterrows():
        is_bull = row["divergence"] == "bullish"
        fig.add_trace(go.Scatter(
            x=[row["date"]], y=[row["smo"]],
            mode="markers",
            marker=dict(
                size=15,
                color="#10b981" if is_bull else "#ef4444",
                symbol="triangle-up" if is_bull else "triangle-down",
                line=dict(color="white", width=2),
            ),
            name="واگرایی صعودی 📈" if is_bull else "واگرایی نزولی 📉",
            hovertemplate=(
                f"%{{x}}<br>{'📈 واگرایی صعودی' if is_bull else '📉 واگرایی نزولی'}"
                f"<br>SMO: %{{y:+.2f}}<extra></extra>"
            ),
        ))
    text_col = "#e6edf3" if dark else "#1f2937"
    fig.update_layout(
        height=420,
        font=dict(family="Vazirmatn, Tahoma", size=12, color=text_col),
        paper_bgcolor="rgba(0,0,0,0)" if dark else "white",
        plot_bgcolor="rgba(0,0,0,0)" if dark else "white",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=-0.22,
                    xanchor="center", x=0.5),
        margin=dict(t=30, b=20, l=10, r=60),
        yaxis=dict(title="SMO / جریان خام (%)",
                   range=[-115, 115], tickformat="+.0f"),
        yaxis2=dict(title="CSMO (میلیارد ریال)", overlaying="y",
                    side="right", showgrid=False),
        xaxis=dict(title="تاریخ"),
    )
    return fig

def render_smo_section(records, dark, currency="IRR", data=None, show_help=True):
    _smo_df = compute_smo(records, currency=currency, data=data)
    if _smo_df.empty:
        flow_records = []
        for r in records:
            fp = _flow_pct_for_record(r, currency=currency, data=data)
            if fp is not None:
                flow_records.append((r, fp))
        if len(flow_records) == 0:
            return None
        r, flow_pct = flow_records[0]
        sig_text, sig_color = _signal_from_flow_pct(flow_pct)
        st.markdown("---")
        st.markdown("**🧠 اوسیلاتور پول هوشمند (SMO)**")
        st.markdown(
            f'### <span style="color:{sig_color};">{sig_text}</span> '
            f'— جریان خام: **{flow_pct:+.2f}%**',
            unsafe_allow_html=True,
        )
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("📊 جریان خام", f"{flow_pct:+.2f}%")
        c2.metric("💰 ورود/خروج خالص",
                  f"{float(r['money_inflow_milliard_rial']):+,.0f} میلیارد ریال")
        c3.metric("📈 تعداد سهام", f"{int(r['shares_traded']):,}")
        c4.metric("📅 تاریخ", r.get("date_jalali", "—"))
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=[r.get("date_jalali", "—")],
            y=[flow_pct],
            marker_color=sig_color,
            text=[f"{flow_pct:+.2f}%"],
            textposition="outside",
            hovertemplate="%{x}<br>جریان خام: %{y:+.2f}%<extra></extra>",
        ))
        fig.add_hline(y=0, line_color="#6b7280", line_width=1)
        fig.add_hline(y=30, line_color="#10b981", line_width=1,
                      line_dash="dash", opacity=0.5)
        fig.add_hline(y=-30, line_color="#ef4444", line_width=1,
                      line_dash="dash", opacity=0.5)
        fig.update_layout(
            height=320,
            font=dict(family="Vazirmatn, Tahoma", size=12,
                      color="#e6edf3" if dark else "#1f2937"),
            paper_bgcolor="rgba(0,0,0,0)" if dark else "white",
            plot_bgcolor="rgba(0,0,0,0)" if dark else "white",
            margin=dict(t=30, b=20, l=10, r=10),
            yaxis=dict(title="جریان خام (%)", range=[-115, 115],
                       tickformat="+.0f"),
            xaxis=dict(title="تاریخ"),
            showlegend=False,
        )
        st.plotly_chart(fig, use_container_width=True)
        st.info(
            "💡 **فقط ۱ رکورد** با داده جریان پول دارید. "
            "برای مشاهده اوسیلاتور کامل (خط SMO + تشخیص واگرایی + CSMO تجمعی)، "
            "حداقل **۱ رکورد دیگر** در تاریخ متفاوت با داده جریان پول ثبت کنید."
        )
        return None
    st.markdown("---")
    st.markdown("**🧠 اوسیلاتور پول هوشمند (SMO)**")
    quality_key, quality_label, quality_color = _smo_quality(_smo_df)
    st.caption(
        f"📊 کیفیت داده: **{len(_smo_df)}** رکورد — سطح: "
        f"<span style='color:{quality_color}; font-weight:600;'>{quality_label}</span>",
        unsafe_allow_html=True,
    )
    _level, _text = interpret_smo_signal(_smo_df)
    if _level:
        st.markdown(f"### {_level} {_text}")
    if show_help:
        st.caption(
            "**SMO** = میانگین متحرک نمایی از «ورود پول خالص ÷ ارزش معاملات × ۱۰۰» "
            "(بازه [-۱۰۰, +۱۰۰]). بالاتر از **+۳۰** = تجمیع (ورود پول)، "
            "پایین‌تر از **-۳۰** = توزیع (خروج پول). "
            "**CSMO** = مجموع میلیارد ریال تجمعی (معنادار مالی). "
            "**واگرایی**: مقایسه با رکورد ≥ ۵ روز قبل."
        )
    st.plotly_chart(render_smo_chart(_smo_df, dark), use_container_width=True)
    _divs = _smo_df[_smo_df["divergence"].notna()]
    if not _divs.empty:
        _last = _divs.iloc[-1]
        if _last["divergence"] == "bullish":
            st.success(
                f"📈 **واگرایی صعودی** در {_last['date']} — "
                f"قیمت نزولی ولی جریان پول صعودی (احتمال برگشت)"
            )
        else:
            st.warning(
                f"📉 **واگرایی نزولی** در {_last['date']} — "
                f"قیمت صعودی ولی جریان پول نزولی (احتمال توزیع)"
            )
    with st.expander("📊 جدول جزئیات SMO"):
        _tbl = _smo_df[["date", "price", "net_flow_billion", "shares",
                       "flow_pct", "smo", "csmo_rial", "csmo_pct"]].copy()
        _tbl["net_flow_billion"] = _tbl["net_flow_billion"].apply(lambda x: f"{x:+,.0f}")
        _tbl["flow_pct"] = _tbl["flow_pct"].apply(lambda x: f"{x:+.2f}%")
        _tbl["smo"] = _tbl["smo"].apply(lambda x: f"{x:+.2f}")
        _tbl["csmo_rial"] = _tbl["csmo_rial"].apply(lambda x: f"{x:+,.0f}")
        _tbl["csmo_pct"] = _tbl["csmo_pct"].apply(lambda x: f"{x:+.1f}")
        _tbl["shares"] = _tbl["shares"].apply(lambda x: f"{x:,}")
        _tbl["price"] = _tbl["price"].apply(fmt_num)
        _tbl.columns = ["تاریخ", "قیمت", "ورود خالص (میلیارد)", "سهام",
                       "جریان خام", "SMO", "CSMO (میلیارد ریال)", "CSMO (%)"]
        render_html_table(_tbl.sort_values("تاریخ", ascending=False), dark=dark)
    return _smo_df

# ================== محاسبه بازده ماهانه ==================
def compute_monthly_returns(data, year_jalali):
    usd_rates_sorted = sorted(data.get("usd_rates", []), key=lambda x: x.get("created_at", ""))
    def get_rate_at(date_str):
        rate = None
        for ur in usd_rates_sorted:
            if ur.get("created_at", "")[:10] <= date_str:
                try:
                    candidate = float(ur.get("rate", 0) or 0)
                    if candidate > 0: rate = candidate
                except (TypeError, ValueError): continue
            else: break
        return rate
    def price_irr_for_record(record, item_type, item_currency):
        try: unit_price = float(record.get("unit_price", 0) or 0)
        except (TypeError, ValueError): return None
        if unit_price <= 0: return None
        if item_type == "gold" or item_currency == "IRR": return unit_price
        date_str = record.get("date_gregorian", "")[:10]
        rate = get_rate_at(date_str)
        return unit_price * rate if rate and rate > 0 else None
    items = []
    for asset in data.get("assets", []):
        items.append({"id": f"asset_{asset['id']}", "name": asset["name"], "type": "asset",
                      "currency": asset.get("currency", "IRR"), "records": asset.get("records", [])})
    for fund in data.get("gold_funds", []):
        items.append({"id": f"gold_{fund['id']}", "name": f"🥇 {fund['name']}", "type": "gold",
                      "currency": "IRR", "records": fund.get("records", [])})
    results = {}
    for item in items:
        records = sorted(item["records"], key=lambda r: (r.get("date_gregorian", ""), r.get("id", "")))
        monthly = {}
        for month in range(1, 13):
            try:
                start_boundary = jdatetime.date(year_jalali, month, 1)
                end_boundary = (jdatetime.date(year_jalali + 1, 1, 1) if month == 12
                                else jdatetime.date(year_jalali, month + 1, 1))
                start_g = start_boundary.togregorian().strftime("%Y-%m-%d")
                end_g = end_boundary.togregorian().strftime("%Y-%m-%d")
            except Exception:
                monthly[month] = None; continue
            month_records = [r for r in records if start_g <= r.get("date_gregorian", "")[:10] < end_g]
            if not month_records:
                monthly[month] = None; continue
            start_candidates = [r for r in records if r.get("date_gregorian", "")[:10] < start_g]
            start_rec = start_candidates[-1] if start_candidates else month_records[0]
            end_rec = month_records[-1]
            if start_rec is end_rec:
                monthly[month] = None; continue
            start_price_irr = price_irr_for_record(start_rec, item["type"], item["currency"])
            end_price_irr = price_irr_for_record(end_rec, item["type"], item["currency"])
            if start_price_irr is None or end_price_irr is None or start_price_irr <= 0:
                monthly[month] = None; continue
            return_pct = ((end_price_irr / start_price_irr) - 1) * 100
            try: start_quantity = float(start_rec.get("quantity", 0) or 0)
            except (TypeError, ValueError): start_quantity = 0.0
            profit_irr = (end_price_irr - start_price_irr) * start_quantity
            monthly[month] = {"return_pct": return_pct, "profit_irr": profit_irr,
                              "start_price_irr": start_price_irr, "end_price_irr": end_price_irr,
                              "start_quantity": start_quantity}
        results[item["id"]] = {"name": item["name"], "monthly": monthly, "type": item["type"]}
    return results

def render_monthly_returns_page(data):
    st.header("📅 بازده ماهانه")
    st.caption(
        "⚠️ **توجه:** این بازده **قیمت دارایی** است، نه بازده واقعی سرمایه‌گذار. "
        "بازده بر مبنای درصد تغییر ارزش هر واحد در هر ماه محاسبه می‌شود؛ "
        "واریز/برداشت، کارمزد و سود نقدی لحاظ نمی‌شود."
    )
    _dark = get_settings(data)["dark_mode"]
    all_dates = []
    for asset in data.get("assets", []):
        for record in asset.get("records", []):
            if record.get("date_jalali"):
                all_dates.append(record["date_jalali"])
    for fund in data.get("gold_funds", []):
        for record in fund.get("records", []):
            if record.get("date_jalali"):
                all_dates.append(record["date_jalali"])
    years = sorted(set(int(d[:4]) for d in all_dates if d[:4].isdigit()), reverse=True)
    if not years:
        st.info("هنوز داده‌ای ثبت نشده.")
        return
    month_names_full = [
        "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
        "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"
    ]
    c1, c2, c3, c4 = st.columns(4)
    selected_year = c1.selectbox("سال (شمسی)", years, key="mr_year")
    type_filter = c2.selectbox("نوع", ["همه", "دارایی‌ها", "صندوق‌های طلا"], key="mr_type")
    month_from = c3.selectbox("از ماه", month_names_full, index=0, key="mr_from")
    month_to = c4.selectbox("تا ماه", month_names_full, index=11, key="mr_to")
    from_idx = month_names_full.index(month_from) + 1
    to_idx = month_names_full.index(month_to) + 1
    if from_idx > to_idx:
        st.warning("ماه شروع باید قبل از ماه پایان باشد.")
        return
    results = compute_monthly_returns(data, selected_year)
    if type_filter == "دارایی‌ها":
        results = {k: v for k, v in results.items() if v["type"] == "asset"}
    elif type_filter == "صندوق‌های طلا":
        results = {k: v for k, v in results.items() if v["type"] == "gold"}
    if not results:
        st.info("داده‌ای برای این انتخاب وجود ندارد.")
        return
    month_labels = month_names_full[from_idx - 1:to_idx]
    plot_data = {}
    for item_id, info in results.items():
        monthly_values = [info["monthly"].get(m) for m in range(from_idx, to_idx + 1)]
        if any(value is not None for value in monthly_values):
            plot_data[info["name"]] = monthly_values
    if not plot_data:
        st.info("برای این بازه، بازده قابل محاسبه‌ای وجود ندارد.")
        return
    portfolio_values = []
    for m_idx in range(len(month_labels)):
        total_profit = 0.0
        total_start_value = 0.0
        for values in plot_data.values():
            v = values[m_idx]
            if v is None:
                continue
            total_profit += v["profit_irr"]
            total_start_value += v["start_price_irr"] * v["start_quantity"]
        if total_start_value > 0:
            portfolio_values.append((total_profit / total_start_value) * 100)
        else:
            portfolio_values.append(None)
    fig = go.Figure()
    for name, values in plot_data.items():
        y_vals = [v["return_pct"] if v is not None else 0 for v in values]
        text_vals = [f'{v["return_pct"]:+.2f}%' if v is not None else "—" for v in values]
        fig.add_trace(go.Bar(
            name=name, x=month_labels, y=y_vals, text=text_vals,
            textposition="outside",
            hovertemplate="%{x}<br>%{fullData.name}<br>%{text}<extra></extra>",
        ))
    fig.add_trace(go.Scatter(
        name="📈 بازده سبد", x=month_labels, y=portfolio_values,
        mode="lines+markers",
        line=dict(color="#8b5cf6", width=3),
        marker=dict(size=13, color="#8b5cf6", symbol="diamond",
                    line=dict(color="white", width=2)),
        connectgaps=False,
        hovertemplate="%{x}<br>📈 بازده سبد: %{y:+.2f}%<extra></extra>",
    ))
    fig.update_layout(
        barmode="group",
        title=f"بازده قیمت ماهانه سال {selected_year} — درصد رشد یا افت",
        xaxis_title="ماه", yaxis_title="بازده قیمت (%)",
        font=dict(family="Vazirmatn, Tahoma", size=12,
                  color="#e6edf3" if _dark else "#1f2937"),
        paper_bgcolor="rgba(0,0,0,0)" if _dark else "white",
        plot_bgcolor="rgba(0,0,0,0)" if _dark else "white",
        hovermode="x unified", height=520,
        legend=dict(orientation="h", yanchor="bottom", y=-0.25,
                    xanchor="center", x=0.5),
    )
    st.plotly_chart(fig, use_container_width=True)
    st.subheader("📋 جدول بازده ماهانه")
    df_table = pd.DataFrame({"ماه": month_labels})
    for name, values in plot_data.items():
        df_table[name] = [
            f'{v["return_pct"]:+.2f}%' if v is not None else "—" for v in values
        ]
    df_table["📈 بازده سبد"] = [
        f'{v:+.2f}%' if v is not None else "—" for v in portfolio_values
    ]
    render_html_table(df_table, dark=_dark)
    st.subheader("📊 خلاصه بازده در بازه انتخابی")
    summary_rows = []
    for name, values in plot_data.items():
        valid = [v for v in values if v is not None]
        if not valid:
            continue
        cumulative = 1.0
        for value in valid:
            cumulative *= 1 + value["return_pct"] / 100
        pct_values = [v["return_pct"] for v in valid]
        summary_rows.append({
            "نام": name,
            "بازده کل بازه": f"{(cumulative - 1) * 100:+.2f}%",
            "میانگین ماهانه": f"{sum(pct_values) / len(pct_values):+.2f}%",
            "بهترین ماه": f"{max(pct_values):+.2f}%",
            "بدترین ماه": f"{min(pct_values):+.2f}%",
            "تعداد ماه": len(valid),
        })
    valid_portfolio = [v for v in portfolio_values if v is not None]
    if valid_portfolio:
        cumulative = 1.0
        for v in valid_portfolio:
            cumulative *= 1 + v / 100
        summary_rows.append({
            "نام": "📈 بازده کل سبد",
            "بازده کل بازه": f"{(cumulative - 1) * 100:+.2f}%",
            "میانگین ماهانه": f"{sum(valid_portfolio) / len(valid_portfolio):+.2f}%",
            "بهترین ماه": f"{max(valid_portfolio):+.2f}%",
            "بدترین ماه": f"{min(valid_portfolio):+.2f}%",
            "تعداد ماه": len(valid_portfolio),
        })
    if summary_rows:
        render_html_table(pd.DataFrame(summary_rows), dark=_dark)

# ================== 🔀 جفت ارز مصنوعی ==================
def get_synthetic_instruments(data):
    instruments = []
    for asset in data.get("assets", []):
        records = [row for row in asset.get("records", []) if float(row.get("unit_price", 0) or 0) > 0]
        if not records:
            continue
        instruments.append({
            "id": f"asset:{asset['id']}",
            "label": f"{asset_overview_emoji(asset)} {asset.get('name', 'بدون نام')}",
            "kind": "asset", "color": asset.get("color", "#3b82f6"),
            "records": records, "currency": asset.get("currency", "IRR"),
        })
    for fund in data.get("gold_funds", []):
        records = [row for row in fund.get("records", []) if float(row.get("unit_price", 0) or 0) > 0]
        if not records:
            continue
        instruments.append({
            "id": f"gold:{fund['id']}",
            "label": f"{fund.get('icon', '🥇')} {fund['name']}",
            "kind": "gold", "color": "#eab308",
            "records": records, "currency": "IRR",
        })
    if data.get("usd_rates"):
        instruments.append({
            "id": "usd", "label": "💵 دلار (تتر)",
            "kind": "usd", "color": "#f59e0b",
            "records": data["usd_rates"], "currency": "IRR",
        })
    return instruments

def _price_history(data, instrument_id):
    kind, _, raw_id = instrument_id.partition(":")
    rows = []
    if instrument_id == "usd":
        for item in data.get("usd_rates", []):
            rate = float(item.get("rate", 0) or 0)
            if rate > 0:
                rows.append((item.get("created_at", "")[:10], rate))
    elif kind == "gold":
        fund = next((item for item in data.get("gold_funds", []) if item["id"] == raw_id), None)
        for record in (fund or {}).get("records", []):
            price = float(record.get("unit_price", 0) or 0)
            if price > 0:
                rows.append((record.get("date_gregorian", "")[:10], price))
    else:
        asset = next((item for item in data.get("assets", []) if item["id"] == raw_id), None)
        for record in (asset or {}).get("records", []):
            unit = float(record.get("unit_price", 0) or 0)
            if unit <= 0:
                continue
            rate = _rate_at(data, record.get("date_gregorian", "")[:10])
            price = unit if (asset or {}).get("currency", "IRR") != "USD" else unit * (rate or 0)
            if price > 0:
                rows.append((record.get("date_gregorian", "")[:10], price))
    return sorted(rows, key=lambda item: item[0])

def _price_on_with_date(history, date_str):
    value = None
    actual_date = None
    for date, price in history:
        if date <= date_str:
            value = price
            actual_date = date
        else:
            break
    return value, actual_date

def _price_on(history, date_str):
    price, _ = _price_on_with_date(history, date_str)
    return price

def build_pair_series(data, left_id, right_id):
    left = _price_history(data, left_id)
    right = _price_history(data, right_id)
    dates = sorted({date for date, _ in left} | {date for date, _ in right})
    rows = []
    for date in dates:
        left_price, left_date = _price_on_with_date(left, date)
        right_price, right_date = _price_on_with_date(right, date)
        if not left_price or not right_price or left_price <= 0 or right_price <= 0:
            continue
        rows.append({
            "date": date,
            "left": left_price,
            "right": right_price,
            "ratio": left_price / right_price,
            "left_date": left_date,
            "right_date": right_date,
        })
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    base = frame.iloc[0]
    frame["left_index"] = frame["left"] / base["left"] * 100
    frame["right_index"] = frame["right"] / base["right"] * 100
    frame["ratio_index"] = frame["ratio"] / base["ratio"] * 100
    usd_history = _price_history(data, "usd")
    pair_start_date = frame.iloc[0]["date"]
    usd_base, usd_base_actual = _price_on_with_date(usd_history, pair_start_date) if usd_history else (None, None)
    if usd_base and usd_base > 0:
        usd_values = []
        usd_dates = []
        for date in frame["date"]:
            val, actual_date = _price_on_with_date(usd_history, date)
            usd_values.append(val)
            usd_dates.append(actual_date)
        frame["usd_rate"] = usd_values
        frame["usd_date"] = usd_dates
        frame["usd_index"] = [
            (v / usd_base * 100) if v is not None else None
            for v in usd_values
        ]
    else:
        frame["usd_rate"] = None
        frame["usd_date"] = None
        frame["usd_index"] = None
    frame["label"] = frame["date"].map(lambda v: iso_to_jalali(v + "T00:00:00", with_time=False))
    return frame

def render_synthetic_page(data, dark):
    st.header("🔀 جفت ارز مصنوعی")
    st.caption(
        "نسبت قیمت دو ابزار. **هشدار:** اگر تاریخ‌های قیمت دو ابزار متفاوت باشد، "
        "آخرین قیمت در دسترس استفاده می‌شود (forward-fill). "
        "ستون‌های «تاریخ واقعی» این را شفاف می‌کنند."
    )
    instruments = get_synthetic_instruments(data)
    if len(instruments) < 2:
        st.info("برای ساخت جفت، دست‌کم دو ابزار دارای داده لازم است. "
                "یک دارایی، صندوق طلا یا نرخ دلار ثبت کنید.")
        return
    labels = {item["id"]: item["label"] for item in instruments}
    with st.container(border=True):
        st.subheader("➕ ساخت جفت جدید")
        c1, c2 = st.columns(2)
        left_id = c1.selectbox("سمت اول (صورت)", list(labels), format_func=labels.get, key="pair_left")
        right_id = c2.selectbox("سمت دوم (مخرج)", list(labels),
                                index=min(1, len(labels) - 1),
                                format_func=labels.get, key="pair_right")
        duplicate = any(
            pair.get("left") == left_id and pair.get("right") == right_id
            for pair in data.get("synthetic_pairs", [])
        )
        if st.button("🔀 ساخت جفت مصنوعی", use_container_width=True,
                     disabled=(left_id == right_id or duplicate), key="create_pair_btn"):
            data.setdefault("synthetic_pairs", []).append({
                "id": _short_id(),
                "left": left_id, "right": right_id,
                "name": f"{labels[left_id]} / {labels[right_id]}",
                "created_at": datetime.now().isoformat(),
            })
            _save_and_rerun(data)
        if left_id == right_id:
            st.caption("دو سمت باید متفاوت باشند.")
        elif duplicate:
            st.caption("این جفت قبلاً ساخته شده است.")
    pairs = data.get("synthetic_pairs", [])
    if not pairs:
        st.info("هنوز جفتی نساخته‌اید.")
        return
    pair_labels = {pair["id"]: pair.get("name", "") for pair in pairs}
    selected_pair_id = st.selectbox("جفت‌های ذخیره‌شده", list(pair_labels),
                                    format_func=pair_labels.get, key="pair_select")
    pair = next(item for item in pairs if item["id"] == selected_pair_id)
    left_label = labels.get(pair.get("left"), pair.get("left", ""))
    right_label = labels.get(pair.get("right"), pair.get("right", ""))
    frame = build_pair_series(data, pair.get("left"), pair.get("right"))
    c1, c2, c3, c4 = st.columns(4)
    if frame.empty:
        c1.metric("نسبت فعلی", "—")
        c2.metric("تغییر نسبت", "—")
        c3.metric("تغییر شاخص دلار", "—")
        c4.metric("تعداد نقاط", "0")
        st.warning("داده‌ای برای این جفت موجود نیست؛ ممکن است منبع حذف شده باشد.")
    else:
        last = frame.iloc[-1]
        has_usd = frame["usd_index"].notna().any() if isinstance(frame["usd_index"], pd.Series) else False
        c1.metric("نسبت فعلی", f"{last['ratio']:,.5f}",
                  help=f"{left_label} ÷ {right_label}")
        c2.metric("تغییر نسبت از ابتدا", f"{last['ratio_index'] - 100:+.2f}٪")
        if has_usd:
            usd_valid = frame.loc[frame["usd_index"].notna(), "usd_index"]
            if not usd_valid.empty:
                last_usd_idx = usd_valid.iloc[-1]
                c3.metric("💵 تغییر شاخص دلار", f"{last_usd_idx - 100:+.2f}٪",
                          help="رشد یا افت نرخ دلار از ابتدای جفت (مرجع)")
            else:
                c3.metric("💵 تغییر شاخص دلار", "—")
        else:
            c3.metric("💵 تغییر شاخص دلار", "—",
                      help="نرخ دلار در تاریخ شروع جفت موجود نیست")
        c4.metric("تعداد نقاط", f"{len(frame):,}")
        last_row = frame.iloc[-1]
        if "left_date" in frame.columns and "right_date" in frame.columns:
            if last_row["left_date"] != last_row["right_date"]:
                st.warning(
                    f"⚠️ **تاریخ قیمت‌ها متفاوت است:** "
                    f"{left_label} از **{iso_to_jalali(last_row['left_date'] + 'T00:00:00', with_time=False)}**، "
                    f"{right_label} از **{iso_to_jalali(last_row['right_date'] + 'T00:00:00', with_time=False)}**. "
                    f"نسبت محاسبه‌شده ترکیبی از دو تاریخ مختلف است."
                )
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=frame["label"], y=frame["ratio"], mode="lines+markers",
            name="نسبت مصنوعی", line={"color": "#8b5cf6", "width": 3},
            fill="tozeroy"))
        fig.update_layout(yaxis_title="نسبت", xaxis_title="تاریخ")
        _apply_chart_style(fig, dark, height=400)
        optimize_xaxis(fig, len(frame))
        st.plotly_chart(fig, use_container_width=True)
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(
            x=frame["label"], y=frame["left_index"], mode="lines+markers",
            name=left_label, line={"color": "#3b82f6", "width": 3},
            marker={"size": 6}))
        fig2.add_trace(go.Scatter(
            x=frame["label"], y=frame["right_index"], mode="lines+markers",
            name=right_label, line={"color": "#10b981", "width": 3},
            marker={"size": 6}))
        if has_usd:
            fig2.add_trace(go.Scatter(
                x=frame["label"], y=frame["usd_index"], mode="lines+markers",
                name="💵 شاخص دلار (مرجع)",
                line={"color": "#f59e0b", "width": 2, "dash": "dot"},
                marker={"size": 5}))
        fig2.update_layout(yaxis_title="شاخص (پایه = ۱۰۰)")
        _apply_chart_style(fig2, dark, height=380)
        optimize_xaxis(fig2, len(frame))
        st.plotly_chart(fig2, use_container_width=True)
        if has_usd:
            last_ratio_change = frame["ratio_index"].iloc[-1] - 100
            usd_valid = frame.loc[frame["usd_index"].notna(), "usd_index"]
            last_usd_change = (usd_valid.iloc[-1] - 100) if not usd_valid.empty else 0
            st.caption(
                f"📊 تغییر نسبت مصنوعی: **{last_ratio_change:+.2f}٪** | "
                f"💵 تغییر شاخص دلار: **{last_usd_change:+.2f}٪**"
            )
            if abs(last_usd_change) > 5 and abs(last_ratio_change) < 3:
                direction = "رشد" if last_usd_change > 0 else "افت"
                st.info(
                    f"💡 نسبت تقریباً ثابت مانده در حالی که دلار {last_usd_change:+.1f}٪ {direction} کرده — "
                    f"حرکت هر دو ابزار عمدتاً ناشی از دلار بوده."
                )
            elif abs(last_ratio_change) > 10:
                winner = left_label if last_ratio_change > 0 else right_label
                loser = right_label if last_ratio_change > 0 else left_label
                st.success(
                    f"📈 نسبت {abs(last_ratio_change):.1f}٪ تغییر کرده — "
                    f"**{winner}** نسبت به **{loser}** قوی‌تر عمل کرده."
                )
            elif abs(last_ratio_change) < 1 and abs(last_usd_change) < 1:
                st.caption("⚪ هر دو شاخص تقریباً ثابت مانده‌اند.")
        table_cols = ["label", "left", "right", "ratio", "ratio_index"]
        table_names = ["تاریخ جفت", left_label, right_label, "نسبت", "شاخص نسبت"]
        if has_usd:
            table_cols.append("usd_index")
            table_names.append("💵 شاخص دلار")
        if "left_date" in frame.columns:
            table_cols.extend(["left_date", "right_date"])
            table_names.extend(["تاریخ واقعی چپ", "تاریخ واقعی راست"])
        table = frame[table_cols].copy()
        table.columns = table_names
        for col in ["تاریخ واقعی چپ", "تاریخ واقعی راست"]:
            if col in table.columns:
                table[col] = table[col].map(
                    lambda v: iso_to_jalali(v + "T00:00:00", with_time=False) if v else "—"
                )
        render_html_table(table.sort_values("تاریخ جفت", ascending=False).head(15), dark=dark)
        with st.expander("🗑️ حذف این جفت"):
            if st.button("حذف جفت مصنوعی", key=f"del_pair_{pair['id']}", use_container_width=True):
                data["synthetic_pairs"] = [item for item in pairs if item["id"] != pair["id"]]
                _save_and_rerun(data)

# ================== 🎯 صفحه پیشنهاد معامله ==================
def get_all_tradeable_instruments(data):
    instruments = []
    for asset in data.get("assets", []):
        history = _price_history(data, f"asset:{asset['id']}")
        if len(history) < 2:
            continue
        instruments.append({
            "id": f"asset:{asset['id']}",
            "label": f"{asset_overview_emoji(asset)} {asset['name']}",
            "kind": "asset",
            "history": history,
        })
    for fund in data.get("gold_funds", []):
        history = _price_history(data, f"gold:{fund['id']}")
        if len(history) < 2:
            continue
        instruments.append({
            "id": f"gold:{fund['id']}",
            "label": f"{fund.get('icon', '🥇')} {fund['name']}",
            "kind": "gold",
            "history": history,
        })
    if data.get("usd_rates"):
        history = _price_history(data, "usd")
        if len(history) >= 2:
            instruments.append({
                "id": "usd",
                "label": "💵 تتر",
                "kind": "usd",
                "history": history,
            })
    return instruments

def compute_instrument_metrics(history, lookback_days):
    if not history or len(history) < 2:
        return None
    last_date, last_price = history[-1]
    if last_price <= 0:
        return None
    try:
        last_dt = datetime.fromisoformat(last_date + "T00:00:00")
        target_dt = last_dt - timedelta(days=lookback_days)
        target_str = target_dt.strftime("%Y-%m-%d")
    except Exception:
        return None
    old_price = None
    for d, p in history:
        if d <= target_str:
            old_price = p
        else:
            break
    return_pct = None
    if old_price and old_price > 0:
        return_pct = (last_price / old_price - 1) * 100

    window = [(d, p) for d, p in history if d >= target_str]
    volatility = None
    if len(window) >= 3:
        returns = []
        for i in range(1, len(window)):
            prev = window[i - 1][1]
            curr = window[i][1]
            if prev > 0:
                returns.append((curr / prev - 1) * 100)
        if returns:
            mean_r = sum(returns) / len(returns)
            variance = sum((r - mean_r) ** 2 for r in returns) / len(returns)
            volatility = variance ** 0.5

    prices_window = [p for _, p in window] if window else [p for _, p in history]
    drawdown_pct = None
    if prices_window:
        max_price = max(prices_window)
        if max_price > 0:
            drawdown_pct = (last_price / max_price - 1) * 100

    rsi = None
    if len(window) >= 2:
        pos_count = 0
        total_count = 0
        for i in range(1, len(window)):
            if window[i - 1][1] > 0:
                total_count += 1
                if window[i][1] > window[i - 1][1]:
                    pos_count += 1
        if total_count > 0:
            rsi = (pos_count / total_count) * 100

    return {
        "last_date": last_date,
        "last_price": last_price,
        "return_pct": return_pct,
        "volatility": volatility,
        "drawdown_pct": drawdown_pct,
        "rsi": rsi,
        "data_points": len(window),
    }

def compute_pair_signal_from_histories(left_hist, right_hist, lookback_days=30):
    dates = sorted({d for d, _ in left_hist} | {d for d, _ in right_hist})
    ratios = []
    for d in dates:
        lp = _price_on(left_hist, d)
        rp = _price_on(right_hist, d)
        if lp and rp and lp > 0 and rp > 0:
            ratios.append((d, lp / rp))
    if len(ratios) < 5:
        return None
    current_date, current_ratio = ratios[-1]
    try:
        current_dt = datetime.fromisoformat(current_date + "T00:00:00")
        cutoff = (current_dt - timedelta(days=lookback_days)).strftime("%Y-%m-%d")
    except Exception:
        return None
    window_ratios = [r for d, r in ratios if d >= cutoff]
    if len(window_ratios) < 5:
        return None
    mean_r = sum(window_ratios) / len(window_ratios)
    variance = sum((r - mean_r) ** 2 for r in window_ratios) / len(window_ratios)
    sd = variance ** 0.5
    if sd <= 0:
        return None
    z_score = (current_ratio - mean_r) / sd
    old_ratio = window_ratios[0]
    momentum_pct = (current_ratio / old_ratio - 1) * 100 if old_ratio > 0 else None

    signals = []
    if z_score > 1.5:
        mr_dir = "sell_left"
        mr_text = f"نسبت گران‌تر از حد معمول (Z={z_score:+.2f}) — احتمال برگشت به میانگین"
    elif z_score < -1.5:
        mr_dir = "sell_right"
        mr_text = f"نسبت ارزان‌تر از حد معمول (Z={z_score:+.2f}) — احتمال برگشت به میانگین"
    else:
        mr_dir = "neutral"
        mr_text = f"نسبت در محدوده معمول (Z={z_score:+.2f})"
    signals.append(("mean_reversion", mr_dir, mr_text))

    mom_dir = "neutral"
    if momentum_pct is not None:
        if momentum_pct > 5:
            mom_dir = "sell_right"
            mom_text = f"روند نسبت صعودی ({momentum_pct:+.1f}%) — ادامه محتمل"
        elif momentum_pct < -5:
            mom_dir = "sell_left"
            mom_text = f"روند نسبت نزولی ({momentum_pct:+.1f}%) — ادامه محتمل"
        else:
            mom_text = f"روند نسبت خنثی ({momentum_pct:+.1f}%)"
        signals.append(("momentum", mom_dir, mom_text))
    conflict = (mr_dir != "neutral" and mom_dir != "neutral" and mr_dir != mom_dir)

    return {
        "current_ratio": current_ratio,
        "current_date": current_date,
        "mean": mean_r,
        "sd": sd,
        "z_score": z_score,
        "momentum_pct": momentum_pct,
        "signals": signals,
        "conflict": conflict,
        "window_size": len(window_ratios),
    }

def simulate_rotation(data, from_id, to_id, units, lookback_days,
                      fee_buy_pct=0.5, fee_sell_pct=0.5, usd_spread_pct=1.0):
    instruments = {i["id"]: i for i in get_all_tradeable_instruments(data)}
    if from_id not in instruments or to_id not in instruments:
        return None
    from_hist = instruments[from_id]["history"]
    to_hist = instruments[to_id]["history"]
    if not from_hist or not to_hist:
        return None
    latest_date = max(from_hist[-1][0], to_hist[-1][0])
    try:
        latest_dt = datetime.fromisoformat(latest_date + "T00:00:00")
        start_str = (latest_dt - timedelta(days=lookback_days)).strftime("%Y-%m-%d")
    except Exception:
        return None
    from_start = _price_on(from_hist, start_str)
    to_start = _price_on(to_hist, start_str)
    from_end = from_hist[-1][1]
    to_end = to_hist[-1][1]
    if not all([from_start, to_start, from_end, to_end]):
        return None
    if from_start <= 0 or to_start <= 0:
        return None
    sell_fee = fee_sell_pct / 100
    buy_fee = fee_buy_pct / 100
    spread = usd_spread_pct / 100

    from_sell_price = from_start
    if from_id == "usd":
        from_sell_price = from_start * (1 - spread)
    net_irr = units * from_sell_price * (1 - sell_fee)

    to_buy_price = to_start
    if to_id == "usd":
        to_buy_price = to_start * (1 + spread)
    effective_to_price = to_buy_price * (1 + buy_fee)
    if effective_to_price <= 0:
        return None
    units_bought = net_irr / effective_to_price

    rotation_value = units_bought * to_end
    bh_value = units * from_end
    rotation_return_pct = (rotation_value / (units * from_start) - 1) * 100
    bh_return_pct = (bh_value / (units * from_start) - 1) * 100
    difference_pct = rotation_return_pct - bh_return_pct
    return {
        "start_date": start_str,
        "end_date": latest_date,
        "from_start_price": from_start,
        "to_start_price": to_start,
        "from_end_price": from_end,
        "to_end_price": to_end,
        "units_to_bought": units_bought,
        "rotation_current_value": rotation_value,
        "bh_current_value": bh_value,
        "rotation_return_pct": rotation_return_pct,
        "bh_return_pct": bh_return_pct,
        "difference_pct": difference_pct,
        "winner": "rotation" if difference_pct > 0 else "hold",
    }

def compute_all_pairs_signals(instruments, lookback_days=30):
    results = []
    for i, left in enumerate(instruments):
        for right in instruments[i + 1:]:
            signal = compute_pair_signal_from_histories(
                left["history"], right["history"], lookback_days
            )
            if signal:
                results.append({
                    "left_id": left["id"],
                    "right_id": right["id"],
                    "left_label": left["label"],
                    "right_label": right["label"],
                    **signal,
                })
    results.sort(key=lambda r: abs(r["z_score"]), reverse=True)
    return results

def _safe_label(label):
    return str(label).replace("<", "‹").replace(">", "›")

def _direction_label(direction, left_label, right_label, as_html=False):
    l = _safe_label(left_label)
    r = _safe_label(right_label)
    bold = (lambda s: f'<b>{s}</b>') if as_html else (lambda s: f'**{s}**')
    if direction == "sell_left":
        return f'🔴 فروش {bold(l)} / 🟢 خرید {bold(r)}'
    elif direction == "sell_right":
        return f'🔴 فروش {bold(r)} / 🟢 خرید {bold(l)}'
    else:
        return "⚪ خنثی"

def render_trade_scanner_tab(instruments, dark):
    st.subheader("🔍 اسکنر قدرت نسبی")
    st.caption("مقایسه همه ابزارها بر اساس بازده، نوسان، افت از سقف، و RSI. "
               "همه قیمت‌ها به ریال تبدیل شده‌اند.")
    if len(instruments) < 2:
        st.info("حداقل دو ابزار با داده قیمت لازم است.")
        return
    c1, _ = st.columns([1, 3])
    with c1:
        lookback = st.selectbox("دوره بازگشت (روز)", [7, 14, 30, 60, 90],
                                 index=2, key="scan_lookback")
    rows = []
    for inst in instruments:
        metrics = compute_instrument_metrics(inst["history"], lookback)
        if not metrics:
            continue
        rows.append({
            "_id": inst["id"],
            "_sort": metrics["return_pct"] if metrics["return_pct"] is not None else -9999,
            "ابزار": inst["label"],
            "تاریخ آخر": iso_to_jalali(metrics["last_date"] + "T00:00:00", with_time=False),
            f"بازده {lookback}روزه": metrics["return_pct"],
            "نوسان": metrics["volatility"],
            "افت از سقف": metrics["drawdown_pct"],
            "RSI": metrics["rsi"],
            "نقاط": metrics["data_points"],
        })
    if not rows:
        st.info("داده کافی برای محاسبه نیست.")
        return
    df = pd.DataFrame(rows).sort_values("_sort", ascending=False).reset_index(drop=True)

    if len(df) >= 2:
        top = df.iloc[0]
        bottom = df.iloc[-1]
        g1, g2 = st.columns(2)
        g1.metric(f"🟢 قوی‌ترین ({lookback} روز)", top["ابزار"],
                  delta=f"{top[f'بازده {lookback}روزه']:+.2f}%" if top[f'بازده {lookback}روزه'] is not None else None)
        g2.metric(f"🔴 ضعیف‌ترین ({lookback} روز)", bottom["ابزار"],
                  delta=f"{bottom[f'بازده {lookback}روزه']:+.2f}%" if bottom[f'بازده {lookback}روزه'] is not None else None)

    disp = df.drop(columns=["_id", "_sort"]).copy()
    disp[f"بازده {lookback}روزه"] = disp[f"بازده {lookback}روزه"].apply(
        lambda x: f"{x:+.2f}%" if pd.notna(x) else "—"
    )
    disp["نوسان"] = disp["نوسان"].apply(lambda x: f"{x:.2f}%" if pd.notna(x) else "—")
    disp["افت از سقف"] = disp["افت از سقف"].apply(lambda x: f"{x:+.2f}%" if pd.notna(x) else "—")
    disp["RSI"] = disp["RSI"].apply(lambda x: f"{x:.0f}" if pd.notna(x) else "—")
    render_html_table(disp, dark=dark)
    st.caption("⚠️ نوسان و RSI با تعداد رکورد کم ممکن است معنی‌دار نباشند. "
               "تعداد «نقاط» را ببینید — کمتر از ۱۰ = تفسیر محدود.")

def render_trade_pair_signal_tab(instruments, dark):
    st.subheader("🔀 سیگنال جفت")
    st.caption("نسبت قیمت دو ابزار را با Z-Score (Mean Reversion) و مومنتوم "
               "(ادامه روند) تحلیل می‌کند. اگر این دو در تضاد باشند، هشدار می‌دهد.")
    if len(instruments) < 2:
        st.info("حداقل دو ابزار لازم است.")
        return
    labels = {i["id"]: i["label"] for i in instruments}
    c1, c2, c3 = st.columns([2, 2, 1])
    left_id = c1.selectbox("سمت اول (صورت)", list(labels), format_func=labels.get, key="ps_left")
    right_id = c2.selectbox("سمت دوم (مخرج)", list(labels),
                            index=min(1, len(labels) - 1),
                            format_func=labels.get, key="ps_right")
    lookback = c3.selectbox("دوره (روز)", [14, 30, 60, 90], index=1, key="ps_lookback")
    if left_id == right_id:
        st.warning("دو سمت باید متفاوت باشند.")
        return
    left_inst = next(i for i in instruments if i["id"] == left_id)
    right_inst = next(i for i in instruments if i["id"] == right_id)
    signal = compute_pair_signal_from_histories(left_inst["history"], right_inst["history"], lookback)
    if not signal:
        st.info(f"داده کافی نیست. برای Z-Score حداقل ۵ نقطه در بازه {lookback} روزه لازم است.")
        return

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("نسبت فعلی", f"{signal['current_ratio']:,.5f}")
    m2.metric("Z-Score", f"{signal['z_score']:+.2f}",
              help="بالاتر از +۲ = گران، پایین‌تر از -۲ = ارزان")
    m3.metric(f"مومنتوم {lookback}روزه",
              f"{signal['momentum_pct']:+.2f}%" if signal["momentum_pct"] is not None else "—")
    m4.metric("نقاط در بازه", f"{signal['window_size']}")

    st.markdown("### 📊 تفسیر سیگنال")
    for kind, direction, description in signal["signals"]:
        kind_label = "🔁 بازگشت به میانگین" if kind == "mean_reversion" else "📈 مومنتوم"
        st.markdown(f"- **{kind_label}:** {description}")

    if signal["conflict"]:
        st.warning(
            "⚠️ **تضاد سیگنال‌ها:** مومنتوم و Mean Reversion جهت مخالف می‌دهند. "
            "این یعنی بازار در ناحیه عدم قطعیت است. **تصمیم با شماست.**"
        )
    else:
        st.success("✅ سیگنال‌ها هم‌جهت هستند (یا هر دو خنثی).")

    st.markdown("### 🎬 اقدام پیشنهادی (بر اساس هر سیگنال)")
    for kind, direction, _ in signal["signals"]:
        kind_label = "🔁 Mean Reversion" if kind == "mean_reversion" else "📈 Momentum"
        action = _direction_label(direction, left_inst["label"], right_inst["label"], as_html=False)
        st.markdown(f"- **{kind_label}:** {action}")

    dates = sorted({d for d, _ in left_inst["history"]} | {d for d, _ in right_inst["history"]})
    ratios = []
    for d in dates:
        lp = _price_on(left_inst["history"], d)
        rp = _price_on(right_inst["history"], d)
        if lp and rp and lp > 0 and rp > 0:
            ratios.append((d, lp / rp))
    if len(ratios) >= 2:
        df_chart = pd.DataFrame(ratios, columns=["date", "ratio"])
        df_chart["label"] = df_chart["date"].map(
            lambda v: iso_to_jalali(v + "T00:00:00", with_time=False)
        )
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=df_chart["label"], y=df_chart["ratio"],
            mode="lines+markers", name="نسبت",
            line=dict(color="#8b5cf6", width=3),
            marker=dict(size=6),
        ))
        fig.add_hline(y=signal["mean"], line_color="#6b7280",
                      line_dash="dash", opacity=0.7,
                      annotation_text="میانگین", annotation_position="right")
        if signal["sd"] > 0:
            fig.add_hline(y=signal["mean"] + 2 * signal["sd"], line_color="#ef4444",
                          line_dash="dot", opacity=0.6,
                          annotation_text="+2σ", annotation_position="right")
            fig.add_hline(y=signal["mean"] - 2 * signal["sd"], line_color="#10b981",
                          line_dash="dot", opacity=0.6,
                          annotation_text="-2σ", annotation_position="right")
        fig.update_layout(
            height=420,
            font=dict(family="Vazirmatn, Tahoma", size=12,
                      color="#e6edf3" if dark else "#1f2937"),
            paper_bgcolor="rgba(0,0,0,0)" if dark else "white",
            plot_bgcolor="rgba(0,0,0,0)" if dark else "white",
            hovermode="x unified",
            margin=dict(t=30, b=60, l=10, r=80),
            yaxis=dict(title=f"نسبت {left_inst['label']} ÷ {right_inst['label']}"),
            xaxis=dict(title="تاریخ"),
        )
        optimize_xaxis(fig, len(df_chart))
        st.plotly_chart(fig, use_container_width=True)
        st.caption("خطوط نقطه‌چین ±۲σ = نواحی غیرعادی. برگشت به میانگین محتمل است، "
                   "ولی مومنتوم قوی می‌تواند هفته‌ها در این ناحیه بماند.")

def render_trade_backtest_tab(data, instruments, dark):
    st.subheader("🔄 بازآزمون چرخش")
    st.caption("سناریوی «اگر N روز پیش از یک ابزار به ابزار دیگر مهاجرت می‌کردم» "
               "را با Buy & Hold مقایسه می‌کند. هزینه کارمزد و اسپرد لحاظ می‌شود.")
    if len(instruments) < 2:
        st.info("حداقل دو ابزار لازم است.")
        return
    labels = {i["id"]: i["label"] for i in instruments}
    c1, c2 = st.columns(2)
    from_id = c1.selectbox("🔴 از (فروش)", list(labels), format_func=labels.get, key="rot_from")
    to_id = c2.selectbox("🟢 به (خرید)", list(labels),
                         index=min(1, len(labels) - 1),
                         format_func=labels.get, key="rot_to")
    c3, c4 = st.columns(2)
    units = c3.number_input("تعداد فروش (واحد/سهم)", min_value=1.0,
                            value=100.0, step=1.0, key="rot_units")
    lookback = c4.selectbox("چند روز پیش؟", [7, 14, 30, 60, 90, 180],
                            index=2, key="rot_lookback")
    st.markdown("**💸 هزینه‌ها (پیش‌فرض‌های واقع‌بینانه)**")
    f1, f2, f3 = st.columns(3)
    fee_buy = f1.number_input("کارمزد خرید (%)", min_value=0.0,
                              value=0.5, step=0.1, key="rot_fee_buy")
    fee_sell = f2.number_input("کارمزد فروش (%)", min_value=0.0,
                               value=0.5, step=0.1, key="rot_fee_sell")
    usd_spread = f3.number_input("اسپرد دلار (% هر طرف)", min_value=0.0,
                                 value=1.0, step=0.1, key="rot_usd_spread")
    if from_id == to_id:
        st.warning("دو سمت باید متفاوت باشند.")
        return
    result = simulate_rotation(data, from_id, to_id, units, lookback,
                               fee_buy, fee_sell, usd_spread)
    if not result:
        st.info("داده کافی برای این بازه نیست. یا قیمت در بازه موجود نبود.")
        return
    st.markdown(f"### 📊 سناریو: {lookback} روز پیش")
    st.caption(f"از {iso_to_jalali(result['start_date'] + 'T00:00:00', with_time=False)} "
               f"تا {iso_to_jalali(result['end_date'] + 'T00:00:00', with_time=False)}")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**🔄 اگر مهاجرت می‌کردید**")
        st.metric("قیمت فروش مبدأ", f"{fmt_num(result['from_start_price'])} ریال")
        st.metric("قیمت خرید مقصد", f"{fmt_num(result['to_start_price'])} ریال")
        st.metric("واحد مقصد پس از خرید", fmt_qty(result["units_to_bought"]))
        st.metric("ارزش امروز", f"{fmt_num(result['rotation_current_value'])} ریال")
        st.metric("بازده", f"{result['rotation_return_pct']:+.2f}%")
    with c2:
        st.markdown("**🏠 اگر نگه می‌داشتید**")
        st.metric("قیمت شروع", f"{fmt_num(result['from_start_price'])} ریال")
        st.metric("قیمت امروز", f"{fmt_num(result['from_end_price'])} ریال")
        st.metric("تعداد", fmt_qty(units))
        st.metric("ارزش امروز", f"{fmt_num(result['bh_current_value'])} ریال")
        st.metric("بازده", f"{result['bh_return_pct']:+.2f}%")
    st.divider()
    if result["winner"] == "rotation":
        st.success(f"🏆 **برنده: مهاجرت** — تفاوت **{result['difference_pct']:+.2f}%** "
                   f"به نفع مهاجرت. (ارزش بیشتر: {fmt_num(result['rotation_current_value'])} ریال)")
    else:
        st.error(f"🏆 **برنده: نگهداری (Buy & Hold)** — تفاوت **{abs(result['difference_pct']):.2f}%** "
                 f"به نفع نگهداری. (ارزش بیشتر: {fmt_num(result['bh_current_value'])} ریال)")
    st.caption("⚠️ این یک **بازآزمون** روی داده گذشته است. عملکرد آینده تضمین‌شده نیست. "
               "اگر نتیجه «نگهداری برنده» است، یعنی آن چرخش در آن بازه اشتباه بود.")

def render_trade_summary_tab(instruments, dark):
    st.subheader("🎯 خلاصه پیشنهادها")
    st.caption("همه جفت‌ها بر اساس |Z-Score| رتبه‌بندی شده‌اند. "
               "جفت‌هایی که Z-score بزرگ‌تر دارند، فرصت «بازگشت به میانگین» قوی‌تری نشان می‌دهند.")
    if len(instruments) < 2:
        st.info("حداقل دو ابزار لازم است.")
        return
    c1, _ = st.columns([1, 3])
    with c1:
        lookback = st.selectbox("دوره تحلیل (روز)", [14, 30, 60, 90],
                                index=1, key="sum_lookback")
    all_pairs = compute_all_pairs_signals(instruments, lookback)
    if not all_pairs:
        st.info("داده کافی برای هیچ جفتی نیست. حداقل ۵ نقطه در بازه لازم است.")
        return
    st.markdown(f"**{len(all_pairs)} جفت تحلیل شد.** "
                f"نمایش {min(10, len(all_pairs))} جفت برتر بر اساس |Z-Score|:")
    rows = []
    for p in all_pairs[:10]:
        action_mr = "—"
        if p["signals"]:
            action_mr = _direction_label(p["signals"][0][1], p["left_label"], p["right_label"], as_html=True)
        action_mom = "—"
        if len(p["signals"]) > 1:
            action_mom = _direction_label(p["signals"][1][1], p["left_label"], p["right_label"], as_html=True)
        rows.append({
            "جفت": f"{p['left_label']} / {p['right_label']}",
            "نسبت": f"{p['current_ratio']:,.5f}",
            "Z-Score": f"{p['z_score']:+.2f}",
            "مومنتوم": f"{p['momentum_pct']:+.1f}%" if p["momentum_pct"] is not None else "—",
            "🔁 پیشنهاد MR": action_mr,
            "📈 پیشنهاد مومنتوم": action_mom,
            "⚠️": "⚠️ تضاد" if p["conflict"] else "✅",
            "نقاط": p["window_size"],
        })
    df = pd.DataFrame(rows)
    render_html_table(df, dark=dark)
    top = all_pairs[0]
    if abs(top["z_score"]) >= 1.5:
        st.markdown("### 🎯 قوی‌ترین فرصت فعلی")
        action = _direction_label(top["signals"][0][1], top["left_label"], top["right_label"], as_html=False)
        st.info(
            f"**جفت:** {top['left_label']} / {top['right_label']} | "
            f"**Z={top['z_score']:+.2f}** | "
            f"**مومنتوم:** {top['momentum_pct']:+.1f}%\n\n"
            f"**سیگنال Mean Reversion:** {action}"
        )
        if top["conflict"]:
            st.warning("⚠️ **تضاد:** مومنتوم جهت مخالف می‌دهد. "
                       "یعنی بازار در ناحیه عدم قطعیت است — صبر کنید.")
        else:
            st.success("✅ مومنتوم و Mean Reversion هم‌جهت هستند.")
    conflicts = [p for p in all_pairs if p["conflict"]]
    if conflicts:
        with st.expander(f"⚠️ {len(conflicts)} جفت با تضاد سیگنال"):
            for c in conflicts[:10]:
                st.caption(
                    f"**{c['left_label']} / {c['right_label']}** — "
                    f"Z={c['z_score']:+.2f}, مومنتوم={c['momentum_pct']:+.1f}%"
                )

def render_trade_suggestion_page(data, dark):
    st.header("🎯 پیشنهاد معامله و مهاجرت")
    st.warning(
        "⚠️ **توجه:** این بخش سیگنال‌های تحلیلی مبتنی بر داده تاریخی است، "
        "نه پیش‌بینی آینده. هر تصمیم معامله مسئولیت خودتان است. "
        "هزینه معامله (کارمزد ~۰٫۵٪ هر طرف + اسپرد دلار) در سیگنال‌ها لحاظ شده — "
        "هر چرخش حدود ۲-۳٪ هزینه دارد."
    )
    instruments = get_all_tradeable_instruments(data)
    if len(instruments) < 2:
        st.info("برای این صفحه حداقل دو ابزار با داده قیمت (۲+ نقطه) لازم است.")
        return
    st.caption(f"ابزارهای قابل تحلیل: **{len(instruments)}** — "
               f"{', '.join(i['label'] for i in instruments[:6])}"
               f"{' و ...' if len(instruments) > 6 else ''}")
    t1, t2, t3, t4 = st.tabs([
        "🔍 اسکنر قدرت",
        "🔀 سیگنال جفت",
        "🔄 بازآزمون چرخش",
        "🎯 خلاصه پیشنهادها",
    ])
    with t1:
        render_trade_scanner_tab(instruments, dark)
    with t2:
        render_trade_pair_signal_tab(instruments, dark)
    with t3:
        render_trade_backtest_tab(data, instruments, dark)
    with t4:
        render_trade_summary_tab(instruments, dark)

# ================== 📤 خروجی داده‌ها ==================
def _safe_sheet_name(name):
    clean = re.sub(r'[\\/*?:\[\]]', '_', str(name))
    return clean[:31] or "Sheet"

def generate_excel_export(data, sections):
    """تولید فایل اکسل از بخش‌های انتخابی"""
    output = io.BytesIO()
    rate, _ = get_current_usd_rate(data)
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        if "summary" in sections:
            rows = []
            for a in data.get("assets", []):
                value, usd_val, rec = compute_asset_value(a, rate)
                rows.append({
                    "نام": a["name"],
                    "نوع": ASSET_TYPES.get(a.get("asset_type"), "—") if a.get("asset_type") else "—",
                    "ارز": currency_label(a["currency"]),
                    "تعداد": rec["quantity"] if rec else 0,
                    "قیمت واحد": rec["unit_price"] if rec else 0,
                    "ارزش": value,
                    "معادل دلاری": usd_val,
                    "آخرین تاریخ": rec["date_jalali"] if rec else "—",
                })
            for f in data.get("gold_funds", []):
                value_irr, value_usd, latest = compute_gold_fund_value(f, rate)
                rows.append({
                    "نام": f["name"], "نوع": "صندوق طلا", "ارز": "ریال",
                    "تعداد": float(latest.get("quantity", 0) or 0) if latest else 0,
                    "قیمت واحد": float(latest["unit_price"]) if latest else 0,
                    "ارزش": value_irr, "معادل دلاری": value_usd,
                    "آخرین تاریخ": latest.get("date_jalali", "—") if latest else "—",
                })
            if rows:
                pd.DataFrame(rows).to_excel(writer, sheet_name="خلاصه", index=False)
        if "assets" in sections:
            for a in data.get("assets", []):
                if a.get("records"):
                    df = pd.DataFrame(a["records"])
                    cols = [c for c in ["date_jalali", "quantity", "unit_price", "note",
                                        "money_inflow_milliard_rial", "shares_traded"]
                            if c in df.columns]
                    if cols:
                        df[cols].to_excel(writer, sheet_name=_safe_sheet_name(f"دارایی_{a['name']}"), index=False)
        if "gold" in sections:
            for f in data.get("gold_funds", []):
                if f.get("records"):
                    df = pd.DataFrame(f["records"])
                    cols = [c for c in ["date_jalali", "quantity", "unit_price",
                                        "ounce_price_usd", "usd_rate_used", "note",
                                        "money_inflow_milliard_rial", "shares_traded"]
                            if c in df.columns]
                    if cols:
                        df[cols].to_excel(writer, sheet_name=_safe_sheet_name(f"طلا_{f['name']}"), index=False)
        if "usd" in sections and data.get("usd_rates"):
            df = pd.DataFrame(data["usd_rates"])
            cols = [c for c in ["created_at_jalali", "rate", "note"] if c in df.columns]
            if cols:
                df[cols].to_excel(writer, sheet_name="نرخ_دلار", index=False)
        if "synthetic" in sections and data.get("synthetic_pairs"):
            df = pd.DataFrame(data["synthetic_pairs"])
            cols = [c for c in ["name", "left", "right", "created_at"] if c in df.columns]
            if cols:
                df[cols].to_excel(writer, sheet_name="جفت_مصنوعی", index=False)
        if "market_caps" in sections:
            mc_rows = []
            for a in data.get("assets", []):
                for mc in a.get("market_caps", []):
                    mc_rows.append({
                        "دارایی": a["name"], "تاریخ": mc.get("date_jalali", ""),
                        "کل سهام": mc.get("total_shares", 0),
                        "شناوری %": mc.get("free_float_pct", 0),
                        "توضیح": mc.get("note", ""),
                    })
            if mc_rows:
                pd.DataFrame(mc_rows).to_excel(writer, sheet_name="مارکت_کپ", index=False)
    return output.getvalue()

def _df_to_html_table(df, title):
    html = f'<div class="section"><h2>{title}</h2><table><thead><tr>'
    for col in df.columns:
        html += f'<th>{col}</th>'
    html += '</tr></thead><tbody>'
    for _, row in df.iterrows():
        html += '<tr>'
        for val in row:
            html += f'<td>{val}</td>'
        html += '</tr>'
    html += '</tbody></table></div>'
    return html

def generate_html_export(data, sections):
    """تولید گزارش HTML (قابل چاپ به PDF در مرورگر)"""
    rate, rate_date = get_current_usd_rate(data)
    html_parts = ["""<!DOCTYPE html>
<html dir="rtl" lang="fa"><head><meta charset="UTF-8">
<title>گزارش مالی</title>
<style>
@page { size: A4 landscape; margin: 1cm; }
body { font-family: 'Vazirmatn', Tahoma, sans-serif; direction: rtl; font-size: 10pt; color: #1f2937; }
h1 { color: #1e40af; border-bottom: 2px solid #1e40af; padding-bottom: 8px; }
h2 { color: #1e40af; margin-top: 20px; font-size: 13pt; }
table { width: 100%; border-collapse: collapse; margin: 10px 0; font-size: 9pt; }
th, td { border: 1px solid #cbd5e1; padding: 5px 8px; text-align: right; }
th { background: #eff6ff; font-weight: bold; }
tr:nth-child(even) { background: #f8fafc; }
.section { page-break-inside: avoid; margin-bottom: 16px; }
.meta { color: #6b7280; font-size: 9pt; margin-bottom: 16px; }
</style></head><body>"""]
    html_parts.append("<h1>📊 گزارش مالی</h1>")
    html_parts.append(
        f'<div class="meta">تاریخ تولید: {today_jalali_str()} | '
        f'نرخ دلار: {fmt_num(rate) if rate else "—"} ریال ({rate_date or "—"})</div>'
    )
    if "summary" in sections:
        rows = []
        for a in data.get("assets", []):
            value, usd_val, rec = compute_asset_value(a, rate)
            rows.append({
                "نام": a["name"],
                "نوع": ASSET_TYPES.get(a.get("asset_type"), "—") if a.get("asset_type") else "—",
                "تعداد": fmt_num(rec["quantity"]) if rec else "—",
                "قیمت واحد": fmt_num(rec["unit_price"]) if rec else "—",
                "ارزش": f"{fmt_num(value)} {currency_label(a['currency'])}" if value else "—",
                "معادل دلاری": f"${fmt_num(usd_val, max_dec=2)}" if usd_val else "—",
                "آخرین تاریخ": rec["date_jalali"] if rec else "—",
            })
        for f in data.get("gold_funds", []):
            value_irr, value_usd, latest = compute_gold_fund_value(f, rate)
            rows.append({
                "نام": f["name"], "نوع": "صندوق طلا",
                "تعداد": fmt_num(latest.get("quantity", 0)) if latest else "—",
                "قیمت واحد": fmt_num(latest["unit_price"]) if latest else "—",
                "ارزش": f"{fmt_num(value_irr)} ریال" if value_irr else "—",
                "معادل دلاری": f"${fmt_num(value_usd, max_dec=2)}" if value_usd else "—",
                "آخرین تاریخ": latest.get("date_jalali", "—") if latest else "—",
            })
        if rows:
            html_parts.append(_df_to_html_table(pd.DataFrame(rows), "خلاصه دارایی‌ها"))
    if "assets" in sections:
        for a in data.get("assets", []):
            if a.get("records"):
                df = pd.DataFrame(a["records"])
                cols = [c for c in ["date_jalali", "quantity", "unit_price", "note"] if c in df.columns]
                df = df[cols].copy()
                df.columns = ["تاریخ", "تعداد", "قیمت واحد", "توضیح"][:len(cols)]
                html_parts.append(_df_to_html_table(df.iloc[::-1], f"📁 {a['name']}"))
    if "gold" in sections:
        for f in data.get("gold_funds", []):
            if f.get("records"):
                df = pd.DataFrame(f["records"])
                cols = [c for c in ["date_jalali", "quantity", "unit_price",
                                    "ounce_price_usd", "usd_rate_used", "note"]
                        if c in df.columns]
                df = df[cols].copy()
                new_names = {"date_jalali": "تاریخ", "quantity": "تعداد",
                             "unit_price": "قیمت واحد", "ounce_price_usd": "انس",
                             "usd_rate_used": "نرخ دلار", "note": "توضیح"}
                df.columns = [new_names.get(c, c) for c in cols]
                html_parts.append(_df_to_html_table(df.iloc[::-1], f"🥇 {f['name']}"))
    if "usd" in sections and data.get("usd_rates"):
        df = pd.DataFrame(data["usd_rates"])
        cols = [c for c in ["created_at_jalali", "rate", "note"] if c in df.columns]
        df = df[cols].copy()
        df.columns = ["تاریخ", "نرخ (ریال)", "توضیح"][:len(cols)]
        html_parts.append(_df_to_html_table(df.iloc[::-1], "💵 نرخ دلار"))
    if "market_caps" in sections:
        mc_rows = []
        for a in data.get("assets", []):
            for mc in a.get("market_caps", []):
                mc_rows.append({
                    "دارایی": a["name"], "تاریخ": mc.get("date_jalali", ""),
                    "کل سهام": f"{float(mc.get('total_shares', 0)):,.0f}",
                    "شناوری %": f"{float(mc.get('free_float_pct', 0)):.1f}%",
                    "توضیح": mc.get("note", ""),
                })
        if mc_rows:
            html_parts.append(_df_to_html_table(pd.DataFrame(mc_rows), "📈 مارکت کپ"))
    html_parts.append("</body></html>")
    return "".join(html_parts).encode("utf-8")

def render_export_page(data):
    st.header("📤 خروجی داده‌ها")
    st.caption(
        "داده‌ها را برای تحلیل هوش مصنوعی یا متخصص به فرمت اکسل یا HTML "
        "(قابل چاپ به PDF از مرورگر) دانلود کنید."
    )
    section_options = {
        "summary": "📊 خلاصه دارایی‌ها",
        "assets": "📁 جزئیات دارایی‌ها",
        "gold": "🥇 صندوق‌های طلا",
        "usd": "💵 نرخ دلار",
        "synthetic": "🔀 جفت‌های مصنوعی",
        "market_caps": "📈 مارکت کپ",
    }
    st.markdown("### 📋 انتخاب بخش‌ها")
    selected_sections = []
    _cols = st.columns(3)
    for i, (key, label) in enumerate(section_options.items()):
        with _cols[i % 3]:
            if st.checkbox(label, value=True, key=f"export_{key}"):
                selected_sections.append(key)
    if not selected_sections:
        st.warning("حداقل یک بخش را انتخاب کنید.")
        return
    st.markdown("---")
    st.markdown("### 📥 دانلود")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**📊 فرمت اکسل (Excel)**")
        st.caption("برای تحلیل داده‌ای و هوش مصنوعی — شامل همه فیلدها")
        try:
            import openpyxl  # noqa: F401
            excel_bytes = generate_excel_export(data, selected_sections)
            st.download_button(
                "📥 دانلود اکسل",
                data=excel_bytes,
                file_name=f"financial_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True, key="download_excel",
            )
        except ImportError:
            st.error("کتابخانه openpyxl نصب نیست. `pip install openpyxl`")
        except Exception as e:
            st.error(f"خطا: {e}")
    with c2:
        st.markdown("**📄 فرمت HTML (قابل چاپ به PDF)**")
        st.caption("در مرورگر باز کنید و Ctrl+P → Save as PDF (فارسی کامل)")
        try:
            html_bytes = generate_html_export(data, selected_sections)
            st.download_button(
                "📥 دانلود HTML",
                data=html_bytes,
                file_name=f"financial_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html",
                mime="text/html", use_container_width=True,
                key="download_html",
            )
        except Exception as e:
            st.error(f"خطا: {e}")
    st.markdown("---")
    st.markdown("### 📊 پیش‌نمایش خلاصه")
    _rate, _ = get_current_usd_rate(data)
    _rows = []
    for a in data.get("assets", []):
        value, usd_val, rec = compute_asset_value(a, _rate)
        _rows.append({
            "نام": a["name"],
            "ارزش": f"{fmt_num(value)} {currency_label(a['currency'])}" if value else "—",
            "معادل دلاری": f"${fmt_num(usd_val, max_dec=2)}" if usd_val else "—",
            "آخرین تاریخ": rec["date_jalali"] if rec else "—",
        })
    if _rows:
        render_html_table(pd.DataFrame(_rows), dark=_dark)
    else:
        st.info("داده‌ای برای پیش‌نمایش وجود ندارد.")

# ================== مقداردهی ==================
if "data" not in st.session_state:
    st.session_state.data = load_all()
st.session_state.data = migrate_data(st.session_state.data)
data = st.session_state.data
data.setdefault("assets", []); data.setdefault("usd_rates", [])
data.setdefault("gold_funds", []); data.setdefault("synthetic_pairs", [])

inject_app(data)
_dark = get_settings(data)["dark_mode"]
assets = data.get("assets", [])

# ================== سایدبار ==================
with st.sidebar:
    c_date, c_mode, c_logout = st.columns([3, 1, 1])
    with c_date: st.markdown(f"### 🗓️ {today_jalali_str()}")
    with c_mode:
        if st.button("☀️" if _dark else "🌙", key="dark_toggle_btn", help="روز/شب", use_container_width=True):
            data["settings"]["dark_mode"] = not _dark
            _save_and_rerun(data)
    with c_logout:
        if st.button("🚪", key="logout_btn", help="خروج", use_container_width=True):
            st.session_state.authenticated = False
            st.session_state.pop("data", None)
            st.query_params.clear(); st.rerun()
    st.divider()

    rate, rate_date = get_current_usd_rate(data)
    if rate:
        bg_card = "#1f6feb" if _dark else "#3b82f6"
        bg_grad = "linear-gradient(135deg, #1a2332 0%, #1f2937 100%)" if _dark else "linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%)"
        title_col = "#8b949e" if _dark else "#6b7280"
        value_col = "#58a6ff" if _dark else "#1e40af"
        st.markdown(f"""
        <div style="background: {bg_grad}; padding: 14px 16px; border-radius: 10px; border-right: 4px solid {bg_card}; margin-bottom: 12px; direction: rtl; text-align: right;">
            <div style="font-size: 0.82rem; color: {title_col}; margin-bottom: 6px;">💵 نرخ فعلی دلار (تتر)</div>
            <div style="font-size: 1.5rem; font-weight: 700; color: {value_col};">{rate:,.0f}<span style="font-size: 0.95rem; color: {title_col};"> ریال</span></div>
            <div style="font-size: 0.72rem; color: {title_col}; margin-top: 6px;">آخرین: {rate_date}</div>
        </div>
        """, unsafe_allow_html=True)
    else: st.info("💡 هنوز نرخی ثبت نشده.")

    st.divider()
    st.markdown("**💾 وضعیت ذخیره‌سازی**")
    if data.get("last_saved"): st.caption(f"✅ آخرین ذخیره: {data.get('last_saved_jalali', '—')}")
    else: st.caption("⚠️ هنوز ذخیره نشده")
    local_ok = os.path.exists(DATA_FILE)
    gh_status, gh_message = check_github_status(GITHUB_TOKEN, GITHUB_REPO)
    c1, c2 = st.columns(2)
    c1.caption(f"{'✅' if local_ok else '❌'} محلی")
    c2.caption(f"{'✅' if gh_status == 'ok' else '❌'} GitHub")
    if gh_status != "ok": st.error(f"⚠️ {gh_message}")
    if st.button("💾 ذخیره فوری + تأیید", use_container_width=True, key="force_save"):
        if save_all(data): st.rerun()

    st.divider()
    with st.expander("📥 پشتیبان / 📤 بازیابی", expanded=False):
        st.download_button("📥 دانلود JSON", data=json.dumps(data, ensure_ascii=False, indent=2),
                          file_name=f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                          mime="application/json", use_container_width=True)
        uploaded = st.file_uploader("📤 آپلود JSON", type=["json"], key="uploader")
        if uploaded is not None:
            try:
                imported = migrate_data(json.loads(uploaded.read().decode("utf-8")))
                if st.button("✅ اعمال", use_container_width=True):
                    st.session_state.data = imported
                    if save_all(imported): st.rerun()
            except Exception as e: st.error(f"فایل معتبر نیست: {e}")

# ================== ناوبری ==================
nav_options = (
    ["overview", "journal", "usd", "gold", "synthetic", "monthly", "trade", "export"]
    + [f"asset_{a['id']}" for a in assets]
    + ["settings"]
)
nav_labels = {
    "overview": f"{NAV_EMOJI['overview']} {NAV_LABELS['overview']}",
    "journal": f"{NAV_EMOJI['journal']} {NAV_LABELS['journal']}",
    "usd": f"{NAV_EMOJI['usd']} {NAV_LABELS['usd']}",
    "gold": f"{NAV_EMOJI['gold']} {NAV_LABELS['gold']}",
    "synthetic": f"{NAV_EMOJI['synthetic']} {NAV_LABELS['synthetic']}",
    "monthly": f"{NAV_EMOJI['monthly']} {NAV_LABELS['monthly']}",
    "trade": f"{NAV_EMOJI['trade']} {NAV_LABELS['trade']}",
    "export": f"{NAV_EMOJI['export']} {NAV_LABELS['export']}",
    "settings": f"{NAV_EMOJI['settings']} {NAV_LABELS['settings']}",
}
for a in assets: nav_labels[f"asset_{a['id']}"] = f"{asset_overview_emoji(a)} {a['name']}"

if "nav_version" not in st.session_state: st.session_state.nav_version = 0
if "pending_nav" in st.session_state:
    pending = st.session_state.pending_nav
    del st.session_state.pending_nav
    if pending in nav_options:
        st.session_state.nav_version += 1
        st.session_state[f"nav_pills_v{st.session_state.nav_version}"] = pending

_widget_key = f"nav_pills_v{st.session_state.nav_version}"
if _widget_key not in st.session_state: st.session_state[_widget_key] = "overview"
if st.session_state[_widget_key] not in nav_options: st.session_state[_widget_key] = "overview"

if hasattr(st, "pills"):
    selected = st.pills("ناوبری", options=nav_options, format_func=lambda x: nav_labels.get(x, x),
                       selection_mode="single", label_visibility="collapsed", key=_widget_key)
    if selected is None: selected = st.session_state[_widget_key]
else:
    selected = st.radio("ناوبری", options=nav_options, format_func=lambda x: nav_labels.get(x, x),
                       horizontal=True, label_visibility="collapsed", key=_widget_key + "_radio")

# ================== صفحه تنظیمات ==================
def render_settings_page(data):
    st.header("⚙️ تنظیمات")
    settings = get_settings(data)
    all_fonts = get_all_fonts(data)
    dark = settings["dark_mode"]
    t_font, t_nav, t_assets, t_emoji, t_lib, t_verify, t_storage = st.tabs([
        "🔤 فونت", "🎨 آیکون منو", "📦 آیکون دارایی", "😀 ایموجی", "📚 کتابخانه", "🔍 تأیید ذخیره", "💾 وضعیت"])

    with t_font:
        st.subheader("🔤 فونت برنامه")
        font_keys = list(all_fonts.keys())
        cur_font = settings["font"] if settings["font"] in font_keys else "vazirmatn"
        c1, c2 = st.columns([3, 1])
        new_font = c1.selectbox("فونت", font_keys, index=font_keys.index(cur_font),
                               format_func=lambda k: all_fonts[k]["name"] + (" (سفارشی)" if not all_fonts[k]["builtin"] else ""),
                               key="font_select_v2")
        if c2.button("💾 ذخیره فونت", use_container_width=True, key="apply_font_btn"):
            data["settings"]["font"] = new_font
            _save_and_rerun(data)
        preview_family = all_fonts[new_font]["family"]
        bg_prev = "#161b22" if dark else "#f9fafb"; border_prev = "#30363d" if dark else "#3b82f6"
        st.markdown(
            f'<div style="padding:20px; border:2px solid {border_prev}; border-radius:10px; margin:16px 0; background:{bg_prev}; direction:rtl;">'
            f'<div style="font-family:\'{preview_family}\', Tahoma; font-size:1.8rem;">داشبورد مالی — ۱۲۳۴۵</div>'
            f'<div style="font-family:\'{preview_family}\', Tahoma; font-size:1.05rem;">متن نمونه: ۱۲۳۴۵۶۷۸۹۰ | 1234567890</div></div>',
            unsafe_allow_html=True)
        st.divider()
        st.subheader("📤 بارگذاری فونت سفارشی")
        st.caption("TTF, OTF, WOFF, WOFF2 — حداکثر ۱۰MB")
        with st.form("upload_font_form", clear_on_submit=True):
            uploaded_file = st.file_uploader("فایل", type=["ttf", "otf", "woff", "woff2"], key="custom_font_uploader")
            display_name = st.text_input("نام نمایشی")
            if st.form_submit_button("📤 بارگذاری", use_container_width=True):
                if uploaded_file is None: st.error("فایل انتخاب کنید.")
                elif uploaded_file.size > 10 * 1024 * 1024: st.error("حجم بیش از ۱۰MB.")
                else:
                    try:
                        fb = uploaded_file.read()
                        ext = uploaded_file.name.lower().rsplit(".", 1)[-1]
                        fmap = {"ttf": "truetype", "otf": "opentype", "woff": "woff", "woff2": "woff2"}
                        mmap = {"ttf": "font/ttf", "otf": "font/otf", "woff": "font/woff", "woff2": "font/woff2"}
                        base_name = uploaded_file.name.rsplit(".", 1)[0]
                        safe = re.sub(r"[^a-z0-9_]", "_", base_name.lower())[:40]
                        fkey = f"custom_{safe}"; c = 1; orig = fkey
                        existing = data["settings"].get("custom_fonts", {})
                        while fkey in existing: c += 1; fkey = f"{orig}_{c}"
                        data["settings"].setdefault("custom_fonts", {})[fkey] = {
                            "display_name": (display_name.strip() or base_name)[:60],
                            "data": base64.b64encode(fb).decode(),
                            "format": fmap.get(ext, "truetype"), "mime": mmap.get(ext, "font/ttf"),
                            "filename": uploaded_file.name, "size_bytes": len(fb),
                            "uploaded_at": datetime.now().isoformat()}
                        st.success("✅ بارگذاری شد.")
                        _save_and_rerun(data)
                    except Exception as e: st.error(f"خطا: {e}")
        custom_fonts = data["settings"].get("custom_fonts", {})
        if custom_fonts:
            st.divider(); st.subheader("📚 فونت‌های سفارشی")
            for key, info in list(custom_fonts.items()):
                with st.container(border=True):
                    c1, c2, c3, c4 = st.columns([1, 3, 2, 1])
                    c1.markdown(f'<div style="text-align:center; font-family:\'{key}\', Tahoma; font-size:2.2rem; color:#3b82f6;">آ</div>', unsafe_allow_html=True)
                    c2.markdown(f"**{info.get('display_name', key)}**")
                    c2.caption(f"{info.get('size_bytes', 0) // 1024:,} KB")
                    c3.success("✅ فعال") if settings["font"] == key else c3.caption(f"`{key[:25]}`")
                    if c4.button("🗑️", key=f"del_font_{key}"):
                        del data["settings"]["custom_fonts"][key]
                        if data["settings"]["font"] == key: data["settings"]["font"] = "vazirmatn"
                        _save_and_rerun(data)

    with t_nav:
        st.subheader("🎨 آیکون منو")
        st.caption("روی هر آیکون کلیک کنید. ✅ = فعلی")
        for nav_key in ["overview", "journal", "usd", "gold", "synthetic", "monthly", "trade", "settings"]:
            cfg = settings["nav_icons"].get(nav_key, DEFAULT_NAV_ICONS[nav_key])
            with st.container(border=True):
                c1, c2 = st.columns([1, 4])
                with c1:
                    st.markdown(f'<div style="text-align:center; padding:10px;"><i class="fa-solid {cfg["icon"]}" style="color:{cfg["color"]}; font-size:2.5rem;"></i></div>', unsafe_allow_html=True)
                with c2:
                    st.markdown(f"**{NAV_LABELS[nav_key]}**")
                    new_color = st.color_picker("رنگ", value=cfg["color"], key=f"color_nav_{nav_key}")
                with st.expander("🖼️ انتخاب آیکون از گرید"):
                    def _save_nav(icon_class, _k=nav_key):
                        current_color = data["settings"]["nav_icons"].get(_k, DEFAULT_NAV_ICONS[_k])["color"]
                        data["settings"]["nav_icons"][_k] = {"icon": icon_class, "color": current_color}
                        st.session_state.data = data; save_all(data)
                    _icon_grid_picker(f"nav_{nav_key}", cfg["icon"], _save_nav)
                if st.button("💾 ذخیره رنگ", key=f"save_nav_{nav_key}", use_container_width=True):
                    data["settings"]["nav_icons"][nav_key] = {"icon": cfg["icon"], "color": new_color}
                    _save_and_rerun(data)

    with t_assets:
        st.subheader("📦 آیکون دارایی‌ها")
        if not assets: st.info("هنوز دارایی‌ای ثبت نشده.")
        else:
            for a in assets:
                cur_ic, cur_col = asset_icon(a), asset_color(a)
                with st.container(border=True):
                    c1, c2 = st.columns([1, 4])
                    with c1:
                        st.markdown(f'<div style="text-align:center; padding:10px;"><i class="fa-solid {cur_ic}" style="color:{cur_col}; font-size:2.5rem;"></i></div>', unsafe_allow_html=True)
                    with c2:
                        st.markdown(f"**{a['name']}**")
                        new_color = st.color_picker("رنگ", value=cur_col, key=f"color_asset_{a['id']}")
                    with st.expander("🖼️ انتخاب آیکون از گرید"):
                        def _save_asset(icon_class, _id=a["id"]):
                            for i, x in enumerate(data["assets"]):
                                if x["id"] == _id: data["assets"][i]["icon"] = icon_class; break
                            st.session_state.data = data; save_all(data)
                        _icon_grid_picker(f"asset_{a['id']}", cur_ic, _save_asset)
                    if st.button("💾 ذخیره رنگ", key=f"save_asset_{a['id']}", use_container_width=True):
                        for i, x in enumerate(data["assets"]):
                            if x["id"] == a["id"]: data["assets"][i]["color"] = new_color; break
                        _save_and_rerun(data)

    with t_emoji:
        st.subheader("😀 ایموجی نمای کلی")
        if not assets: st.info("هنوز دارایی‌ای ثبت نشده.")
        else:
            for a in assets:
                with st.container(border=True):
                    c1, c2 = st.columns([1, 4])
                    with c1:
                        st.markdown(f'<div style="text-align:center; font-size:2.8rem; padding:8px;">{asset_overview_emoji(a)}</div>', unsafe_allow_html=True)
                    with c2:
                        status = f"`{a['overview_emoji']}`" if a.get("overview_emoji") else "خودکار"
                        st.markdown(f"**{a['name']}** — {status}")
                    with st.expander("🖼️ انتخاب ایموجی"):
                        def _save_em(v, _id=a["id"]):
                            for i, x in enumerate(data["assets"]):
                                if x["id"] == _id: data["assets"][i]["overview_emoji"] = v; break
                            st.session_state.data = data; save_all(data)
                        _emoji_grid_picker(f"emoji_{a['id']}", a.get("overview_emoji", ""), _save_em)

    with t_lib:
        icons = load_fa_icons()
        st.caption(f"**{len(icons)}** آیکون FA")
        s = st.text_input("🔍 جستجو", key="fa_lib_search")
        filtered = [ic for ic in icons if s.lower() in ic["label"].lower() or s.lower() in ic["class"].lower()] if s else icons
        display = filtered[:120]
        for i in range(0, len(display), 8):
            cols = st.columns(8)
            for j, ic in enumerate(display[i:i + 8]):
                with cols[j]:
                    st.markdown(
                        f'<div style="text-align:center; padding:8px; border:1px solid #e5e7eb; border-radius:6px;" title="{ic["class"]}">'
                        f'<i class="fa-solid {ic["class"]}" style="font-size:1.4rem; color:#3b82f6;"></i>'
                        f'<div style="font-size:0.6rem; color:#6b7280; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">{ic["label"]}</div></div>',
                        unsafe_allow_html=True)

    with t_verify:
        st.subheader("🔍 تأیید ذخیره")
        if data.get("last_saved"): st.info(f"📅 آخرین: {data.get('last_saved_jalali', '—')}")
        else: st.warning("هنوز ذخیره‌ای انجام نشده")
        st.divider()
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("🔍 تأیید", use_container_width=True, key="verify_gh_btn"):
                v_ok, v_msg, sha = verify_github_save(data)
                (st.success if v_ok else st.error)(f"{'✅' if v_ok else '❌'} {v_msg}")
        with col2:
            if st.button("🔄 بارگذاری از GitHub", use_container_width=True, key="force_load_btn"):
                gh = load_github_file()
                if gh:
                    st.session_state.data = migrate_data(gh)
                    save_local_file(st.session_state.data)
                    st.success("✅ بارگذاری شد"); st.rerun()
                else: st.error("❌ ناموفق")
        with col3:
            if st.button("💾 ذخیره فوری", use_container_width=True, key="force_save_btn"):
                if save_all(data): st.rerun()
        st.divider()
        gh = load_github_file()
        if gh:
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**حافظه:**")
                st.caption(f"دارایی: {len(data.get('assets', []))}")
                st.caption(f"صندوق طلا: {len(data.get('gold_funds', []))}")
                st.caption(f"جفت مصنوعی: {len(data.get('synthetic_pairs', []))}")
                st.caption(f"last_saved: {data.get('last_saved', '—')[:19]}")
            with c2:
                st.markdown("**GitHub:**")
                st.caption(f"دارایی: {len(gh.get('assets', []))}")
                st.caption(f"صندوق طلا: {len(gh.get('gold_funds', []))}")
                st.caption(f"جفت مصنوعی: {len(gh.get('synthetic_pairs', []))}")
                st.caption(f"last_saved: {gh.get('last_saved', '—')[:19]}")
            if data.get("last_saved") == gh.get("last_saved"): st.success("✅ یکسان")
            else: st.warning("⚠️ متفاوت — ذخیره فوری بزنید")

    with t_storage:
        st.subheader("💾 وضعیت")
        local_ok = os.path.exists(DATA_FILE)
        if local_ok:
            _sz = os.path.getsize(DATA_FILE); _sz_kb = _sz / 1024; _est_gz = _sz_kb * 0.1
            if _sz_kb > 10240: st.error(f"⚠️ فایل {_sz_kb:,.0f} KB — بسیار بزرگ! GitHub gz: ~{_est_gz:,.0f} KB")
            elif _sz_kb > 5120: st.warning(f"⚠️ فایل {_sz_kb:,.0f} KB — بزرگ. GitHub gz: ~{_est_gz:,.0f} KB")
            else: st.info(f"📦 فایل محلی: **{_sz_kb:,.1f} KB** — GitHub gz تخمینی: **~{_est_gz:,.1f} KB**")
        gh_status, gh_msg = check_github_status(GITHUB_TOKEN, GITHUB_REPO)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**📁 محلی**")
            st.success(f"✅ ({os.path.getsize(DATA_FILE):,} بایت)") if local_ok else st.error("❌ یافت نشد")
        with c2:
            st.markdown("**☁️ GitHub (gzip)**")
            st.success(f"✅ {gh_msg}") if gh_status == "ok" else st.error(f"❌ {gh_msg}")
        st.divider()
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("دارایی‌ها", len(data.get("assets", [])))
        c2.metric("رکوردها", sum(len(a.get("records", [])) for a in data.get("assets", [])))
        c3.metric("نرخ دلار", len(data.get("usd_rates", [])))
        c4.metric("صندوق طلا", len(data.get("gold_funds", [])))
        c5.metric("جفت مصنوعی", len(data.get("synthetic_pairs", [])))

# ================== صفحه نمای کلی ==================
if selected == "overview":
    st.header("🥧 نمای کلی دارایی‌ها")
    rate, _ = get_current_usd_rate(data)
    gold_funds = data.get("gold_funds", [])
    if not assets and not gold_funds:
        st.info("هنوز دارایی‌ای ثبت نشده.")
    else:
        rows = []; total_usd = 0.0
        for a in assets:
            value, usd_val, rec = compute_asset_value(a, rate)
            if usd_val is not None: total_usd += usd_val
            rows.append({"دارایی": f"{asset_overview_emoji(a)} {a['name']}",
                         "ماهیت": ASSET_TYPES.get(a.get("asset_type"), "—") if a.get("asset_type") else "—",
                         "ارز": currency_label(a["currency"]),
                         "تعداد": rec["quantity"] if rec else 0, "قیمت واحد": rec["unit_price"] if rec else 0,
                         "ارزش": value, "معادل_دلاری": usd_val, "آخرین_تاریخ": rec["date_jalali"] if rec else "—"})
        for f in gold_funds:
            value_irr, value_usd, latest = compute_gold_fund_value(f, rate)
            if value_usd: total_usd += value_usd
            rows.append({
                "دارایی": f"{f.get('icon', '🥇')} {f['name']}",
                "ماهیت": ASSET_TYPES["commodity_fund"],
                "ارز": "ریال",
                "تعداد": float(latest.get("quantity", 0) or 0) if latest else 0,
                "قیمت واحد": float(latest["unit_price"]) if latest else 0,
                "ارزش": value_irr if value_irr else None,
                "معادل_دلاری": value_usd if value_usd else None,
                "آخرین_تاریخ": latest.get("date_jalali", "—") if latest else "—",
            })
        df = pd.DataFrame(rows)
        c1, c2, c3 = st.columns(3)
        c1.metric("💰 کل ارزش (دلاری)", f"${fmt_num(total_usd, max_dec=2)}")
        c2.metric("📁 دارایی‌ها", len(assets) + len(gold_funds))
        c3.metric("💵 نرخ دلار (تتر)", f"{rate:,.0f} ریال" if rate else "ثبت نشده")
        ounce = _latest_ounce(data)
        if ounce and rate and total_usd > 0:
            total_grams = total_usd / ounce * 31.1035
            st.metric("🥇 ارزش به گرم طلا", f"{total_grams:,.2f} گرم",
                      help=f"قدرت خرید واقعی نسبت به طلای جهانی (اونس ${ounce:,.0f})")
        # ⬇️ آیکون «ترکیب» به آیکون مالی (کیف‌پول) تغییر یافت
        st.subheader("💼 ترکیب")
        pie_df = df.dropna(subset=["معادل_دلاری"]); pie_df = pie_df[pie_df["معادل_دلاری"] > 0]
        if not pie_df.empty:
            fig = px.pie(pie_df, values="معادل_دلاری", names="دارایی", hole=0.4,
                        color_discrete_sequence=px.colors.qualitative.Set3)
            fig.update_layout(font=dict(family="Vazirmatn, Tahoma", size=14, color="#e6edf3" if _dark else "#1f2937"),
                             legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5),
                             margin=dict(t=20, b=20, l=10, r=10),
                             paper_bgcolor="rgba(0,0,0,0)" if _dark else "white",
                             plot_bgcolor="rgba(0,0,0,0)" if _dark else "white")
            st.plotly_chart(fig, use_container_width=True)
        st.subheader("📈 روند رشد")
        growth_range_options = {
            "۳۰ روز": 30, "۶۰ روز": 60, "۹۰ روز": 90,
            "۶ ماه": 180, "۱ سال": 365, "همه": None,
        }
        _gc1, _ = st.columns([1, 3])
        with _gc1:
            selected_growth_range = st.selectbox(
                "بازه زمانی", list(growth_range_options.keys()),
                index=1, key="growth_range_select",
                help="بازه نمایش روند رشد (پیش‌فرض: ۶۰ روز آخر)",
            )
        growth_days = growth_range_options[selected_growth_range]
        timeline = build_portfolio_timeline(data)
        timeline = filter_timeline_by_days(timeline, growth_days)
        if len(timeline) >= 2:
            for metric_key, title, color in [
                ("total_usd", "💵 ارزش به دلار", "#3b82f6"),
                ("total_irr", "🇮🇷 ارزش به ریال", "#10b981"),
            ]:
                fig = px.line(timeline, x="date_jalali", y=metric_key, markers=True,
                             labels={"date_jalali": "تاریخ", metric_key: title},
                             color_discrete_sequence=[color])
                fig.update_traces(line=dict(width=3), marker=dict(size=7))
                optimize_xaxis(fig, len(timeline))
                fig.update_layout(
                    font=dict(family="Vazirmatn, Tahoma", size=13,
                              color="#e6edf3" if _dark else "#1f2937"),
                    yaxis=dict(tickformat=",.0f"), xaxis=dict(title="تاریخ"),
                    margin=dict(t=30, b=60), hovermode="x unified",
                    paper_bgcolor="rgba(0,0,0,0)" if _dark else "white",
                    plot_bgcolor="rgba(0,0,0,0)" if _dark else "white",
                    title=dict(text=title, font=dict(size=14)),
                )
                st.plotly_chart(fig, use_container_width=True)
            fu, lu = timeline["total_usd"].iloc[0], timeline["total_usd"].iloc[-1]
            fi, li = timeline["total_irr"].iloc[0], timeline["total_irr"].iloc[-1]
            g1, g2 = st.columns(2)
            g1.metric("تغییر دلاری", f"${lu:,.2f}", delta=f"{lu-fu:+,.2f}")
            g2.metric("تغییر ریالی", f"{li:,.0f}", delta=f"{li-fi:+,.0f}")
        elif len(timeline) > 0:
            st.info(f"در بازه «{selected_growth_range}» حداقل دو رکورد لازم است.")
        else:
            st.info("در بازه انتخابی داده‌ای وجود ندارد. بازه بزرگ‌تری انتخاب کنید.")
        st.subheader("📋 جدول دارایی‌ها")
        disp = df.copy()
        disp["تعداد"] = disp["تعداد"].apply(fmt_num)
        disp["قیمت واحد"] = disp.apply(lambda r: f"{fmt_num(r['قیمت واحد'])} {r['ارز']}" if r['قیمت واحد'] else "—", axis=1)
        disp["ارزش"] = disp.apply(lambda r: f"{fmt_num(r['ارزش'])} {r['ارز']}" if r['ارزش'] else "—", axis=1)
        disp["معادل_دلاری"] = disp["معادل_دلاری"].apply(lambda x: f"${fmt_num(x, max_dec=2)}" if pd.notna(x) else "—")
        disp = disp[["دارایی", "ماهیت", "تعداد", "قیمت واحد", "ارزش", "معادل_دلاری", "آخرین_تاریخ"]]
        disp.columns = ["دارایی", "ماهیت", "تعداد", "قیمت واحد", "ارزش", "معادل دلاری", "آخرین بروزرسانی"]
        render_html_table(disp, dark=_dark)
        st.caption("⚠️ این جدول **دارایی ناخالص** است. بدهی و خالص ثروت در نسخه فعلی محاسبه نمی‌شود.")

# ================== صفحه افزودن دارایی ==================
elif selected == "journal":
    st.header("+ افزودن دارایی")
    all_icons = load_fa_icons()
    all_classes = [ic["class"] for ic in all_icons]
    labels_map = {ic["class"]: f'{ic["label"]} ({ic["class"]})' for ic in all_icons}
    with st.container(border=True):
        st.subheader("➕ ثبت دارایی جدید")
        with st.form("add_asset_form", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns([3, 2, 2, 2])
            name = c1.text_input("نام", placeholder="طلا، سهام...")
            cur = c2.selectbox("ارز", ["IRR", "USD"], format_func=lambda x: "ریال" if x == "IRR" else "دلار")
            init_icon = c3.selectbox("آیکون", all_classes,
                                     index=all_classes.index("fa-coins") if "fa-coins" in all_classes else 0,
                                     format_func=lambda c: labels_map.get(c, c), key="new_asset_icon")
            init_type = c4.selectbox("ماهیت", list(ASSET_TYPES.keys()),
                                     format_func=lambda k: ASSET_TYPES[k],
                                     index=list(ASSET_TYPES.keys()).index("other"))
            init_color = st.color_picker("رنگ آیکون", value="#3b82f6", key="new_asset_color")
            st.markdown("**📝 رکورد اولیه (اختیاری)**")
            c6, c7, c8 = st.columns([2, 2, 3])
            q0 = c6.number_input("تعداد", min_value=0.0, format="%.10g", step=1.0)
            _p0_fmt = "%.0f" if cur == "IRR" else "%.4f"
            _p0_step = 1000.0 if cur == "IRR" else 1.0
            p0 = c7.number_input("قیمت واحد", min_value=0.0, format=_p0_fmt, step=_p0_step)
            note0 = c8.text_input("توضیح")
            if st.form_submit_button("💾 ایجاد", use_container_width=True):
                if not name.strip(): st.error("نام را وارد کنید.")
                else:
                    aid = _short_id()
                    records = []
                    if q0 > 0 and p0 > 0:
                        records.append({"id": aid + "_r0", "date_gregorian": datetime.now().isoformat(), "date_jalali": today_jalali_str(),
                                       "quantity": q0, "unit_price": p0, "note": note0.strip() or "رکورد اولیه"})
                    data.setdefault("assets", []).append({
                        "id": aid, "name": name.strip(), "icon": init_icon, "color": init_color,
                        "overview_emoji": "", "currency": cur,
                        "asset_type": init_type, "market_caps": [],
                        "created_at_gregorian": datetime.now().isoformat(), "created_at_jalali": today_jalali_str(),
                        "records": records})
                    st.session_state.pending_nav = f"asset_{aid}"
                    _save_and_rerun(data)
    if assets:
        st.subheader("📝 لیست دارایی‌ها")
        rate, _ = get_current_usd_rate(data)
        for a in assets:
            value, _, rec = compute_asset_value(a, rate)
            with st.container(border=True):
                c1, c2, c3, c4, c5, c6 = st.columns([3, 2, 2, 3, 2, 1])
                c1.markdown(f'**<i class="fa-solid {asset_icon(a)}" style="color:{asset_color(a)};"></i> {a["name"]}**', unsafe_allow_html=True)
                c2.caption(ASSET_TYPES.get(a.get("asset_type"), "—") if a.get("asset_type") else "—")
                c3.caption(currency_label(a["currency"]))
                c4.caption(f"آخرین: {rec['date_jalali'] if rec else '—'}")
                c5.write(f"{fmt_num(value)} {currency_label(a['currency'])}" if value else "—")
                if c6.button("🗑️", key=f"del_asset_{a['id']}"):
                    data["assets"] = [x for x in data["assets"] if x["id"] != a["id"]]
                    _cleanup_synthetic_pairs(data, {f"asset:{a['id']}"})
                    st.session_state.pending_nav = "overview"
                    _save_and_rerun(data)

# ================== صفحه دلار ==================
elif selected == "usd":
    st.header("💵 نرخ دلار (تتر)")
    st.caption(f"📅 {today_jalali_str()} | منبع: صرافی‌های ارز دیجیتال (نوبیتکس، والکس)")
    with st.container(border=True):
        st.subheader("➕ ثبت نرخ")
        with st.form("usd_rate_form", clear_on_submit=True):
            c1, c2 = st.columns([2, 3])
            new_rate = c1.number_input("نرخ (ریال)", min_value=0, step=1000, format="%d")
            note = c2.text_input("توضیح (صرافی: Nobitex / Wallex / …)")
            if st.form_submit_button("💾 ثبت", use_container_width=True):
                if new_rate > 0:
                    now = datetime.now().isoformat()
                    data.setdefault("usd_rates", []).append({
                        "id": _short_id(), "rate": new_rate, "note": note.strip(),
                        "created_at": now, "created_at_jalali": today_jalali_str()})
                    _u, _m = sync_usd_rates_to_gold_funds(data)
                    if _u > 0: st.toast(f"🔄 {_u} رکورد صندوق طلا همگام شد", icon="✅")
                    _save_and_rerun(data)
    rates = data.get("usd_rates", [])
    if rates:
        sorted_r = sorted(rates, key=lambda x: x.get("created_at", ""))
        current, current_date = get_current_usd_rate(data)
        c1, c2, c3 = st.columns(3)
        c1.metric("نرخ فعلی", f"{current:,.0f} ریال")
        c2.metric("تعداد", len(rates))
        c3.metric("آخرین", current_date or "—")
        st.subheader("📈 روند")
        chart_df = pd.DataFrame(sorted_r); chart_df["تاریخ"] = chart_df["created_at_jalali"]
        fig = px.line(chart_df, x="تاریخ", y="rate", markers=True, labels={"تاریخ": "تاریخ", "rate": "نرخ"})
        fig.update_layout(font=dict(family="Vazirmatn, Tahoma", size=13, color="#e6edf3" if _dark else "#1f2937"),
                         margin=dict(t=20, b=20),
                         paper_bgcolor="rgba(0,0,0,0)" if _dark else "white",
                         plot_bgcolor="rgba(0,0,0,0)" if _dark else "white")
        optimize_xaxis(fig, len(chart_df))
        st.plotly_chart(fig, use_container_width=True)
        st.subheader("📋 تاریخچه")
        for r in reversed(sorted_r):
            with st.container(border=True):
                c1, c2, c3, c4, c5, c6 = st.columns([2, 2, 3, 3, 1, 1])
                c1.markdown(f"**{r['rate']:,.0f} ریال**")
                c2.caption(f"📅 {r.get('created_at_jalali', '—')}")
                c3.caption(r.get("note", "—") or "—")
                c4.caption(iso_to_jalali(r.get("created_at", ""), with_time=True))
                if c5.button("✏️", key=f"edit_btn_rate_{r['id']}"):
                    st.session_state[f"edit_open_rate_{r['id']}"] = not st.session_state.get(f"edit_open_rate_{r['id']}", False)
                if c6.button("🗑️", key=f"delrate_{r['id']}"):
                    data["usd_rates"] = [x for x in data["usd_rates"] if x["id"] != r["id"]]
                    if not data["usd_rates"]:
                        _cleanup_synthetic_pairs(data, {"usd"})
                    _u, _m = sync_usd_rates_to_gold_funds(data)
                    if _u > 0: st.toast(f"🔄 {_u} رکورد صندوق طلا بازمحاسبه شد", icon="✅")
                    if _m > 0: st.warning(f"⚠️ {_m} رکورد صندوق طلا بدون نرخ معتبر")
                    _save_and_rerun(data)
                if st.session_state.get(f"edit_open_rate_{r['id']}", False):
                    vk = f"v_rate_{r['id']}"
                    fk = f"edit_rate_{r['id']}_v{get_version(vk)}"
                    with st.form(fk):
                        ec1, ec2 = st.columns([2, 3])
                        er_date = ec1.text_input("تاریخ", value=r.get("created_at_jalali", today_jalali_str()))
                        er_rate = ec2.number_input("نرخ", value=int(r["rate"]), min_value=1, step=1000, format="%d")
                        er_note = st.text_input("توضیح", value=r.get("note", ""))
                        if st.form_submit_button("💾 ذخیره", use_container_width=True):
                            jd = parse_jalali(er_date)
                            if jd and er_rate > 0:
                                tp = r["created_at"][11:16] if len(r.get("created_at", "")) >= 16 else "00:00"
                                giso = jalali_to_gregorian_iso(jd, tp)
                                for i, x in enumerate(data["usd_rates"]):
                                    if x["id"] == r["id"]:
                                        data["usd_rates"][i] = {"id": r["id"], "rate": er_rate, "note": er_note.strip(),
                                                               "created_at": giso, "created_at_jalali": jd.strftime("%Y/%m/%d")}
                                        break
                                _u, _m = sync_usd_rates_to_gold_funds(data)
                                if _u > 0: st.toast(f"🔄 {_u} رکورد صندوق طلا همگام شد", icon="✅")
                                if _m > 0: st.warning(f"⚠️ {_m} رکورد بدون نرخ معتبر")
                                st.session_state[f"edit_open_rate_{r['id']}"] = False
                                bump_version(vk)
                                _save_and_rerun(data)

# ================== 🥇 صفحه صندوق‌های طلا ==================
elif selected == "gold":
    st.header("🥇 صندوق‌های طلا")
    st.caption(f"📅 {today_jalali_str()}")
    st.markdown('<style>[data-testid="stMainBlockContainer"] [data-testid="stMetricValue"],[data-testid="stMainBlockContainer"] [data-testid="stMetricValue"] *,[data-testid="stMainBlockContainer"] [data-testid="stMetricValue"] p{font-size:1.2rem!important;line-height:1.2!important;font-weight:600!important;}[data-testid="stMainBlockContainer"] [data-testid="stMetricLabel"],[data-testid="stMainBlockContainer"] [data-testid="stMetricLabel"] *,[data-testid="stMainBlockContainer"] [data-testid="stMetricLabel"] p{font-size:0.8rem!important;font-weight:500!important;}[data-testid="stMainBlockContainer"] [data-testid="stMetricDelta"],[data-testid="stMainBlockContainer"] [data-testid="stMetricDelta"] *,[data-testid="stMainBlockContainer"] [data-testid="stMetricDelta"] p{font-size:0.72rem!important;}</style>', unsafe_allow_html=True)
    _sync_u, _sync_m = sync_usd_rates_to_gold_funds(data)
    if _sync_u > 0:
        st.session_state.data = data
    if _sync_m > 0:
        st.warning(f"⚠️ {_sync_m} رکورد تاریخشان قبل از اولین نرخ دلار ثبت شده است.")
    with st.container(border=True):
        st.subheader("➕ افزودن صندوق جدید")
        with st.form("add_gold_fund_form", clear_on_submit=True):
            c1, c2 = st.columns([3, 2])
            fund_name = c1.text_input("نام صندوق", placeholder="طلا، عیار، لوتوس، ...")
            fund_icon = c2.text_input("ایموجی", value="🥇", max_chars=4)
            if st.form_submit_button("💾 ایجاد صندوق", use_container_width=True):
                if not fund_name.strip():
                    st.error("نام صندوق را وارد کنید.")
                else:
                    fid = _short_id()
                    data.setdefault("gold_funds", []).append({
                        "id": fid, "name": fund_name.strip(),
                        "icon": (fund_icon.strip() or "🥇")[:4],
                        "created_at": datetime.now().isoformat(), "records": []})
                    _save_and_rerun(data)
    gold_funds = data.get("gold_funds", [])
    usd_rate_current, usd_rate_date = get_current_usd_rate(data)
    if not gold_funds:
        st.info("هنوز صندوقی اضافه نشده.")
    else:
        for fund in gold_funds:
            st.markdown(f"### {fund.get('icon', '🥇')} {fund['name']}")
            records = fund.get("records", [])
            _has_qty = any("quantity" in r for r in records)
            if _has_qty:
                _v_irr, _v_usd, _latest_q = compute_gold_fund_value(fund, usd_rate_current)
                _q_display = float(_latest_q.get("quantity", 0) or 0) if _latest_q else 0
                st.markdown("**🏦 هولدینگ فعلی**")
                h1, h2, h3 = st.columns(3)
                h1.metric("📦 تعداد واحد", fmt_qty(_q_display))
                h2.metric("💰 ارزش ریالی", f"{fmt_num(_v_irr)} ریال")
                h3.metric("💵 ارزش دلاری", f"${fmt_num(_v_usd, max_dec=2)}" if _v_usd else "—")
            else:
                st.info("💡 برای اینکه این صندوق به عنوان دارایی در نظر گرفته شود، "
                        "مقدار (تعداد واحد) را در یک رکورد ثبت کنید.")
            _trap = dollar_trap_analysis(fund, days=30)
            if _trap and _trap["gap"] > 10:
                st.warning(f"⚠️ **هشدار تله دلار** — در {_trap['days']} روز گذشته ({_trap['older_date']} تا {_trap['last_date']}): نرخ دلار **{_trap['usd_change']:+.1f}%**، انس طلا **{_trap['ounce_change']:+.1f}%**، شکاف **{_trap['gap']:+.1f}%**. 🔴 اگر الان صندوق را بفروشی و دلار نخری، سود دلاری‌ات از بین می‌رود. *(این یک تحلیل توصیفی است، نه فرمان قطعی.)*")
            analytics = gold_fund_analytics(fund)
            prices = [r["unit_price"] for r in records if r.get("unit_price", 0) > 0]
            units_list = []
            for r in records:
                if r.get("unit_price", 0) > 0 and r.get("usd_rate_used", 0) > 0 and r.get("ounce_price_usd", 0) > 0:
                    units_list.append((r["ounce_price_usd"] * r["usd_rate_used"]) / r["unit_price"])
            if prices:
                st.markdown("**💰 قیمت واحد صندوق**")
                mc1, mc2, mc3, mc4 = st.columns(4)
                mc1.metric("📉 کمترین قیمت", f"{fmt_num(min(prices))} ریال")
                mc2.metric("📊 میانگین قیمت", f"{fmt_num(sum(prices) / len(prices))} ریال")
                mc3.metric("📈 بیشترین قیمت", f"{fmt_num(max(prices))} ریال")
                mc4.metric("📋 تعداد رکورد", len(records))
                if units_list:
                    st.markdown("**📦 تعداد واحد مورد نیاز (برای یک انس)**")
                    u1, u2, u3, u4 = st.columns(4)
                    u1.metric("📉 کمترین واحد", fmt_num(min(units_list)))
                    u2.metric("📊 میانگین واحد", fmt_num(sum(units_list) / len(units_list)))
                    u3.metric("📈 بیشترین واحد", fmt_num(max(units_list)))
                    avg_price = sum(prices) / len(prices)
                    avg_units = sum(units_list) / len(units_list)
                    u4.metric("📊 میانگین ارزش", f"{fmt_num(avg_units * avg_price)} ریال", help="میانگین واحد × میانگین قیمت")
                if analytics and analytics[-1]["usd_equivalent"] is not None:
                    st.markdown("**💵 تحلیل دلاری**")
                    a1, a2, a3, a4 = st.columns(4)
                    last_a = analytics[-1]
                    first_usd = analytics[0]["usd_equivalent"]
                    a1.metric("💵 معادل دلاری فعلی", f"${last_a['usd_equivalent']:,.4f}")
                    if last_a["usd_return_pct"] is not None:
                        a2.metric("📈 بازده دلاری از شروع رصد", f"{last_a['usd_return_pct']:+.1f}%",
                                  delta=f"${last_a['usd_equivalent'] - first_usd:+.4f}" if first_usd else None,
                                  help="از اولین رکورد معتبر (نه لزوماً اولین خرید)")
                    if last_a["gram_per_unit"]:
                        avg_gram = sum([r["gram_per_unit"] for r in analytics if r["gram_per_unit"]]) / len([r for r in analytics if r["gram_per_unit"]])
                        premium_pct = (last_a["gram_per_unit"] / avg_gram - 1) * 100 if avg_gram else 0
                        a3.metric("⚖️ گرم/واحد", f"{last_a['gram_per_unit']*1000:.3f} mg",
                                  delta=f"{premium_pct:+.1f}% vs avg")
                    a4.metric("📊 سیگنال انس", ounce_signal(fund).split("—")[0].strip())
                    st.caption(f"**سیگنال فعلی:** {ounce_signal(fund)} *(آستانه ±۵٪ بدون بک‌تست — فقط توصیفی)*")
            else:
                st.caption("هنوز رکوردی ثبت نشده.")
            if len(records) >= 1:
                with st.expander("🧮 ماشین‌حساب سناریوی جابه‌جایی دلاری"):
                    if usd_rate_current is None:
                        st.warning("ابتدا نرخ دلار را در صفحه «💵 دلار» ثبت کنید.")
                    else:
                        st.caption(f"💵 نرخ فعلی دلار (خرید USD): **{usd_rate_current:,.0f} ریال**")
                        st.markdown("**📥 فروش صندوق و خرید دلار**")
                        calc_c1, calc_c2, calc_c3, calc_c4 = st.columns(4)
                        calc_units = calc_c1.number_input("تعداد واحد", min_value=0.0, value=1.0, step=1.0, key=f"calc_units_{fund['id']}")
                        calc_sell = calc_c2.number_input("قیمت فروش صندوق (ریال)", min_value=0.0, value=float(records[-1]["unit_price"]), step=1000.0, key=f"calc_sell_{fund['id']}")
                        calc_rebuy_rate = calc_c3.number_input("نرخ دلار پیش‌بینی (فروش آتی USD)", min_value=0.0, value=float(usd_rate_current), step=1000.0, key=f"calc_rebuy_rate_{fund['id']}",
                                                              help="نرخ دلار در زمان فروش USD به ریال — باید با نرخ فعلی متفاوت باشد")
                        calc_rebuy = calc_c4.number_input("قیمت خرید مجدد صندوق (ریال)", min_value=0.0, value=float(records[-1]["unit_price"]), step=1000.0, key=f"calc_rebuy_{fund['id']}")
                        fee_c1, fee_c2, fee_c3 = st.columns(3)
                        fee_sell_pct = fee_c1.number_input("کارمزد فروش صندوق (%)", min_value=0.0, value=0.5, step=0.1, key=f"fee_sell_{fund['id']}")
                        fee_usd_pct = fee_c2.number_input("اسپرد دلار (% هر طرف)", min_value=0.0, value=1.0, step=0.1, key=f"fee_usd_{fund['id']}")
                        fee_buy_pct = fee_c3.number_input("کارمزد خرید صندوق (%)", min_value=0.0, value=0.5, step=0.1, key=f"fee_buy_{fund['id']}")
                        if calc_units > 0 and calc_sell > 0 and calc_rebuy_rate > 0 and calc_rebuy > 0:
                            sell_fee = fee_sell_pct / 100
                            buy_fee = fee_buy_pct / 100
                            spread = fee_usd_pct / 100
                            net_irr_after_sell = calc_units * calc_sell * (1 - sell_fee)
                            usd_buy_rate = usd_rate_current * (1 + spread)
                            dollars_bought = net_irr_after_sell / usd_buy_rate
                            usd_sell_rate = calc_rebuy_rate * (1 - spread)
                            irr_back = dollars_bought * usd_sell_rate
                            new_units = irr_back / (calc_rebuy * (1 + buy_fee))
                            net_units = new_units - calc_units
                            net_irr_value = net_units * calc_rebuy
                            st.divider()
                            st.caption(f"💵 نرخ مؤثر خرید دلار: **{usd_buy_rate:,.0f}** | 🔮 نرخ مؤثر فروش دلار: **{usd_sell_rate:,.0f}**")
                            r1, r2, r3 = st.columns(3)
                            r1.metric("💵 دلار به‌دست‌آمده", f"${dollars_bought:,.4f}")
                            r2.metric("📦 واحد پس از خرید مجدد", fmt_qty(new_units))
                            if net_units > 0:
                                r3.metric("✅ سود خالص", f"+{fmt_qty(net_units)} واحد", delta=f"{net_irr_value:+,.0f} ریال")
                                st.success(f"✅ سودآور: **{fmt_qty(net_units)} واحد** بیشتر")
                            else:
                                r3.metric("❌ ضرر خالص", f"{fmt_qty(net_units)} واحد", delta=f"{net_irr_value:+,.0f} ریال")
                                st.error(f"❌ ضرر: {fmt_qty(abs(net_units))} واحد")
                            if 0 < net_units < calc_units * 0.05:
                                st.info("💡 سود کمتر از ۵٪ — ارزش ریسک ندارد.")
                            st.caption("⚠️ این یک **سناریوی فرضی** است — نتیجه به نرخ دلار پیش‌بینی وابسته است.")
            with st.expander(f"➕ افزودن رکورد برای {fund['name']}", expanded=(len(records) == 0)):
                if usd_rate_current is None:
                    st.warning("⚠️ ابتدا نرخ دلار را در صفحه «💵 دلار» ثبت کنید.")
                else:
                    st.caption(f"نرخ دلار فعلی: **{usd_rate_current:,.0f} ریال** ({usd_rate_date})")
                    _last_qty = _last_qty_for_records(records)
                    cg1, cg2, cg3, cg4 = st.columns([2, 1.6, 2, 2])
                    g_date = cg1.text_input("تاریخ (شمسی)", value=today_jalali_str(), key=f"gdate_{fund['id']}")
                    g_qty = cg2.number_input("مقدار (تعداد واحد)", min_value=0.0, format="%.10g",
                                             value=_last_qty, step=1.0, key=f"gqty_{fund['id']}",
                                             help="آخرین مقدار ثبت‌شده به‌صورت خودکار پر می‌شود")
                    g_price = cg3.number_input("قیمت واحد (ریال)", min_value=0.0, format="%.0f", step=1000.0, key=f"gprice_{fund['id']}")
                    g_ounce = cg4.number_input("انس طلا (دلار)", min_value=0.0, format="%.2f", step=1.0, value=2000.0, key=f"gounce_{fund['id']}")
                    g_note = st.text_input("توضیح (اختیاری)", key=f"gnote_{fund['id']}")
                    if g_price > 0 and g_ounce > 0:
                        units_needed = (g_ounce * usd_rate_current) / g_price
                        usd_equiv = g_price / usd_rate_current if usd_rate_current > 0 else 0
                        st.success(f"📊 **واحد برای ۱ انس:** {fmt_num(units_needed)} واحد | **معادل دلاری واحد:** ${usd_equiv:.4f}")
                        if g_qty > 0:
                            total_val = g_qty * g_price
                            total_usd = total_val / usd_rate_current if usd_rate_current > 0 else 0
                            st.info(f"🏦 **هولدینگ:** {fmt_qty(g_qty)} واحد = **{fmt_num(total_val)} ریال** (~${total_usd:,.2f})")
                    st.divider()
                    st.markdown("**🧠 تحلیل جریان پول هوشمند (اختیاری)**")
                    st.caption("اگر داده‌ای ندارید، گزینه «بدون داده» را انتخاب کرده و مقادیر را صفر بگذارید.")
                    fc1, fc2, fc3 = st.columns([1.6, 1.4, 1.6])
                    flow_dir = fc1.radio(
                        "جریان پول", ["بدون داده", "🟢 ورود", "🔴 خروج"],
                        horizontal=True, key=f"flow_dir_{fund['id']}",
                    )
                    flow_amount = fc2.number_input(
                        "مقدار (میلیارد ریال)", min_value=0.0, step=1.0, format="%.2f",
                        key=f"flow_amt_{fund['id']}", help="۰ اگر داده ندارید",
                    )
                    shares_traded = fc3.number_input(
                        "تعداد سهام معامله شده", min_value=0, step=1000, format="%d",
                        key=f"flow_shares_{fund['id']}", help="۰ اگر داده ندارید",
                    )
                    if flow_dir != "بدون داده" and flow_amount > 0 and shares_traded > 0 and g_price > 0:
                        net_rial = flow_amount * 1e9 * (1 if flow_dir == "🟢 ورود" else -1)
                        trading_rial = g_price * shares_traded
                        ratio_pct = (net_rial / trading_rial) * 100
                        if abs(ratio_pct) > 105:
                            st.warning(
                                f"⚠️ نسبت **{ratio_pct:+.1f}%** خارج از بازه منطقی [-۱۰۰, +۱۰۰] است. "
                                "بررسی کنید: آیا مقدار ورود پول و تعداد سهام درست وارد شده؟"
                            )
                        else:
                            st.caption(
                                f"📊 نسبت جریان خام: **{ratio_pct:+.2f}%** "
                                f"({flow_dir.split()[1]} پول ÷ ارزش معاملات)"
                            )
                    if st.button("💾 ثبت رکورد", key=f"gsave_{fund['id']}", use_container_width=True):
                        jd = parse_jalali(g_date)
                        if jd is None:
                            st.error("تاریخ نامعتبر.")
                        elif g_price <= 0 or g_ounce <= 0:
                            st.error("مقادیر باید > 0 باشند.")
                        else:
                            giso = jalali_to_gregorian_iso(jd, datetime.now().strftime("%H:%M"))
                            if flow_dir == "بدون داده" or flow_amount <= 0 or shares_traded <= 0:
                                flow_signed = None
                                shares_val = None
                            elif flow_dir == "🟢 ورود":
                                flow_signed = float(flow_amount)
                                shares_val = int(shares_traded)
                            else:
                                flow_signed = -float(flow_amount)
                                shares_val = int(shares_traded)
                            fund.setdefault("records", []).append({
                                "id": _short_id(), "date_gregorian": giso,
                                "date_jalali": jd.strftime("%Y/%m/%d"),
                                "quantity": g_qty,
                                "unit_price": g_price, "ounce_price_usd": g_ounce,
                                "usd_rate_used": usd_rate_current, "note": g_note.strip(),
                                "money_inflow_milliard_rial": flow_signed,
                                "shares_traded": shares_val,
                            })
                            sync_usd_rates_to_gold_funds(data)
                            for k in [f"gdate_{fund['id']}", f"gprice_{fund['id']}",
                                      f"gounce_{fund['id']}", f"gnote_{fund['id']}",
                                      f"flow_dir_{fund['id']}", f"flow_amt_{fund['id']}",
                                      f"flow_shares_{fund['id']}", f"gqty_{fund['id']}"]:
                                st.session_state.pop(k, None)
                            _save_and_rerun(data)
            if len(records) >= 2 and analytics:
                st.markdown("**📈 نمودار مقایسه‌ای (نرمال‌شده به ۱۰۰)**")
                valid = [a for a in analytics if a["usd_equivalent"] is not None and a["record"].get("ounce_price_usd", 0) > 0]
                if len(valid) >= 2:
                    base_irr = valid[0]["record"]["unit_price"]
                    base_usd = valid[0]["usd_equivalent"]
                    base_ounce = valid[0]["record"]["ounce_price_usd"]
                    dates = [a["record"]["date_jalali"] for a in valid]
                    irr_index = [(a["record"]["unit_price"] / base_irr) * 100 for a in valid]
                    usd_index = [(a["usd_equivalent"] / base_usd) * 100 for a in valid]
                    ounce_index = [(a["record"]["ounce_price_usd"] / base_ounce) * 100 for a in valid]
                    fig = go.Figure()
                    fig.add_trace(go.Scatter(x=dates, y=irr_index, mode="lines+markers", name="قیمت ریالی",
                                             line=dict(color="#3b82f6", width=3), marker=dict(size=7)))
                    fig.add_trace(go.Scatter(x=dates, y=usd_index, mode="lines+markers", name="معادل دلاری",
                                             line=dict(color="#10b981", width=3), marker=dict(size=7)))
                    fig.add_trace(go.Scatter(x=dates, y=ounce_index, mode="lines+markers", name="انس طلا",
                                             line=dict(color="#f59e0b", width=2, dash="dot"), marker=dict(size=6)))
                    fig.update_layout(
                        font=dict(family="Vazirmatn, Tahoma", size=13, color="#e6edf3" if _dark else "#1f2937"),
                        yaxis=dict(title="شاخص (پایه=۱۰۰)", tickformat=".0f"),
                        xaxis=dict(title="تاریخ"), margin=dict(t=30, b=60),
                        hovermode="x unified",
                        paper_bgcolor="rgba(0,0,0,0)" if _dark else "white",
                        plot_bgcolor="rgba(0,0,0,0)" if _dark else "white",
                        legend=dict(orientation="h", yanchor="bottom", y=-0.25, xanchor="center", x=0.5))
                    optimize_xaxis(fig, len(valid))
                    st.plotly_chart(fig, use_container_width=True)
                    last_irr = irr_index[-1]
                    last_usd = usd_index[-1]
                    if last_irr > 105 and last_usd < 95:
                        st.error(f"🔴 **هشدار تله دلار:** ریالی {last_irr-100:+.1f}% ولی دلاری {last_usd-100:+.1f}%")
                    elif last_usd > 105:
                        st.success(f"🟢 **سود دلاری واقعی:** {last_usd-100:+.1f}%")
            render_smo_section(records, _dark, currency="IRR")
            if records and analytics:
                st.markdown("**📋 تاریخچه رکوردها**")
                hc = st.columns([1.7, 1.3, 1.5, 1.6, 1.3, 1.3, 1.3, 1.3, 1.3, 0.6, 0.6])
                hc[0].caption("**تاریخ**")
                hc[1].caption("**تعداد**")
                hc[2].caption("**قیمت واحد**")
                hc[3].caption("**ارزش**")
                hc[4].caption("**انس**")
                hc[5].caption("**دلار**")
                hc[6].caption("**واحد/انس**")
                hc[7].caption("**بازده دلاری**")
                hc[8].caption("**جریان خام**")
                hc[9].caption("**✏️**")
                hc[10].caption("**🗑️**")
                st.divider()
                _smo_lookup = {}
                for _r in records:
                    _fp = _flow_pct_for_record(_r, currency="IRR")
                    if _fp is not None:
                        _smo_lookup[_r.get("date_gregorian", "")] = _fp
                for a in list(reversed(analytics)):
                    r = a["record"]
                    usd_ret = a["usd_return_pct"]
                    ounce_ch = a["ounce_change_pct"]
                    usd_ch = a["usd_change_pct"]
                    _qty = float(r.get("quantity", 0) or 0)
                    _has_qty_field = "quantity" in r
                    _val = (_qty * float(r["unit_price"])) if _has_qty_field else None
                    units_for_ounce = 0
                    if r.get("unit_price", 0) > 0 and r.get("usd_rate_used", 0) > 0:
                        units_for_ounce = (r["ounce_price_usd"] * r["usd_rate_used"]) / r["unit_price"]
                    rc = st.columns([1.7, 1.3, 1.5, 1.6, 1.3, 1.3, 1.3, 1.3, 1.3, 0.6, 0.6])
                    rc[0].markdown(f"📅 {r['date_jalali']}")
                    rc[1].markdown(f"**{fmt_qty(_qty)}**" if _has_qty_field else "—")
                    rc[2].markdown(fmt_num(r['unit_price']))
                    rc[3].markdown(f"**{fmt_num(_val)}**" if _val else "—")
                    ounce_base = f"${r['ounce_price_usd']:,.0f}"
                    if ounce_ch is not None and abs(ounce_ch) >= 0.05:
                        color = "#10b981" if ounce_ch > 0 else "#ef4444"
                        arrow = "↑" if ounce_ch > 0 else "↓"
                        rc[4].markdown(f'{ounce_base} <span style="color:{color};font-size:0.85em;">{arrow}{abs(ounce_ch):.1f}%</span>', unsafe_allow_html=True)
                    else:
                        rc[4].markdown(ounce_base)
                    usd_base = f"{r.get('usd_rate_used', 0):,.0f}"
                    if usd_ch is not None and abs(usd_ch) >= 0.05:
                        color = "#10b981" if usd_ch > 0 else "#ef4444"
                        arrow = "↑" if usd_ch > 0 else "↓"
                        rc[5].markdown(f'{usd_base} <span style="color:{color};font-size:0.85em;">{arrow}{abs(usd_ch):.1f}%</span>', unsafe_allow_html=True)
                    else:
                        rc[5].markdown(usd_base)
                    rc[6].markdown(f"**{fmt_num(units_for_ounce)}**" if units_for_ounce else "—")
                    rc[7].markdown(f"{usd_ret:+.1f}%" if usd_ret is not None else "—")
                    _flow_pct_r = _smo_lookup.get(r.get("date_gregorian", ""))
                    if _flow_pct_r is not None:
                        _fc = "#10b981" if _flow_pct_r > 0 else "#ef4444"
                        rc[8].markdown(
                            f'<span style="color:{_fc}; font-weight:600;">{_flow_pct_r:+.1f}%</span>',
                            unsafe_allow_html=True,
                        )
                    else:
                        rc[8].markdown("—")
                    if rc[9].button("✏️", key=f"edit_gold_{r['id']}"):
                        st.session_state[f"edit_open_gold_{r['id']}"] = not st.session_state.get(f"edit_open_gold_{r['id']}", False)
                    if rc[10].button("🗑️", key=f"delgold_{r['id']}"):
                        fund["records"] = [x for x in fund["records"] if x["id"] != r["id"]]
                        _save_and_rerun(data)
                    if st.session_state.get(f"edit_open_gold_{r['id']}", False):
                        vk = f"v_gold_{r['id']}"
                        fk = f"edit_gold_{r['id']}_v{get_version(vk)}"
                        with st.form(fk):
                            ec1, ec2, ec3, ec4 = st.columns(4)
                            eg_date = ec1.text_input("تاریخ", value=r.get("date_jalali", today_jalali_str()))
                            eg_qty = ec2.number_input("مقدار", value=float(r.get("quantity", 0) or 0),
                                                     min_value=0.0, format="%.10g", step=1.0)
                            eg_price = ec3.number_input("قیمت واحد", value=float(r.get("unit_price", 0) or 0),
                                                       min_value=0.0, format="%.0f", step=1000.0)
                            eg_ounce = ec4.number_input("انس", value=float(r.get("ounce_price_usd", 0) or 0),
                                                       min_value=0.0, format="%.2f", step=1.0)
                            ec5, ec6 = st.columns(2)
                            eg_usd = ec5.number_input("نرخ دلار", value=float(r.get("usd_rate_used", 0) or 0),
                                                     min_value=0.0, format="%.0f", step=1000.0)
                            eg_note = ec6.text_input("توضیح", value=r.get("note", ""))
                            st.divider()
                            st.markdown("**🧠 جریان پول (اختیاری)**")
                            st.caption("اگر داده‌ای ندارید، گزینه «بدون داده» را انتخاب کرده و مقادیر را صفر بگذارید.")
                            fc1, fc2, fc3 = st.columns([1.6, 1.4, 1.6])
                            existing_flow = r.get("money_inflow_milliard_rial")
                            if existing_flow is None:
                                default_dir = "بدون داده"
                            elif existing_flow > 0:
                                default_dir = "🟢 ورود"
                            else:
                                default_dir = "🔴 خروج"
                            eg_flow_dir = fc1.radio(
                                "جریان پول", ["بدون داده", "🟢 ورود", "🔴 خروج"],
                                index=["بدون داده", "🟢 ورود", "🔴 خروج"].index(default_dir),
                                horizontal=True, key=f"eflow_dir_{r['id']}",
                            )
                            eg_flow_amt = fc2.number_input(
                                "مقدار (میلیارد ریال)",
                                value=abs(float(existing_flow)) if existing_flow else 0.0,
                                min_value=0.0, step=1.0, format="%.2f",
                                key=f"eflow_amt_{r['id']}",
                            )
                            eg_shares = fc3.number_input(
                                "تعداد سهام",
                                value=int(r.get("shares_traded", 0) or 0),
                                min_value=0, step=1000, format="%d",
                                key=f"eflow_shares_{r['id']}",
                            )
                            if st.form_submit_button("💾 ذخیره", use_container_width=True):
                                jd = parse_jalali(eg_date)
                                if jd and eg_price > 0:
                                    giso = jalali_to_gregorian_iso(jd, r["date_gregorian"][11:16] if len(r.get("date_gregorian", "")) >= 16 else "00:00")
                                    if eg_flow_dir == "بدون داده" or eg_flow_amt <= 0 or eg_shares <= 0:
                                        flow_signed = None
                                        shares_val = None
                                    elif eg_flow_dir == "🟢 ورود":
                                        flow_signed = float(eg_flow_amt)
                                        shares_val = int(eg_shares)
                                    else:
                                        flow_signed = -float(eg_flow_amt)
                                        shares_val = int(eg_shares)
                                    for i, x in enumerate(fund["records"]):
                                        if x["id"] == r["id"]:
                                            fund["records"][i] = {
                                                "id": r["id"],
                                                "date_gregorian": giso,
                                                "date_jalali": jd.strftime("%Y/%m/%d"),
                                                "quantity": eg_qty,
                                                "unit_price": eg_price,
                                                "ounce_price_usd": eg_ounce,
                                                "usd_rate_used": eg_usd if eg_usd > 0 else r.get("usd_rate_used", 0),
                                                "note": eg_note.strip(),
                                                "money_inflow_milliard_rial": flow_signed,
                                                "shares_traded": shares_val,
                                            }
                                            break
                                    sync_usd_rates_to_gold_funds(data)
                                    st.session_state[f"edit_open_gold_{r['id']}"] = False
                                    st.session_state.pop(f"gqty_{fund['id']}", None)
                                    bump_version(vk)
                                    _save_and_rerun(data)
            with st.expander(f"🗑️ حذف صندوق {fund['name']}"):
                if st.button(f"حذف کامل صندوق", key=f"del_fund_{fund['id']}", use_container_width=True):
                    data["gold_funds"] = [x for x in data["gold_funds"] if x["id"] != fund["id"]]
                    _cleanup_synthetic_pairs(data, {f"gold:{fund['id']}"})
                    _save_and_rerun(data)
            st.divider()

# ================== 📦 صفحه جزئیات دارایی ==================
elif selected.startswith("asset_"):
    asset_id = selected.split("_", 1)[1]
    asset = next((a for a in assets if a["id"] == asset_id), None)
    if not asset:
        st.error("دارایی یافت نشد.")
    else:
        st.header(f'{asset_overview_emoji(asset)} {asset["name"]}')
        asset_type = asset.get("asset_type")
        type_label = ASSET_TYPES.get(asset_type, "📌 تعیین نشده") if asset_type else "📌 تعیین نشده"
        st.caption(f"**ماهیت:** {type_label} | **ارز:** {currency_label(asset['currency'])} "
                   f"| **ایجاد:** {asset.get('created_at_jalali', '—')}")

        with st.expander("🎯 ویرایش ماهیت دارایی"):
            type_keys = list(ASSET_TYPES.keys())
            current_idx = type_keys.index(asset_type) if asset_type in type_keys else type_keys.index("other")
            new_type = st.selectbox("ماهیت دارایی", type_keys, index=current_idx,
                                    format_func=lambda k: ASSET_TYPES[k],
                                    key=f"asset_type_sel_{asset['id']}")
            if st.button("💾 ذخیره ماهیت", key=f"save_asset_type_{asset['id']}",
                         use_container_width=True):
                for i, x in enumerate(data["assets"]):
                    if x["id"] == asset["id"]:
                        data["assets"][i]["asset_type"] = new_type
                        break
                _save_and_rerun(data)

        rate, rate_date = get_current_usd_rate(data)
        value, usd_val, latest_rec = compute_asset_value(asset, rate)

        with st.expander("📊 مارکت کپ و شناوری", expanded=bool(asset.get("market_caps"))):
            current_mc = get_current_market_cap(asset)
            if current_mc:
                total_shares = float(current_mc.get("total_shares", 0) or 0)
                free_float_pct = float(current_mc.get("free_float_pct", 0) or 0)
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("📊 کل سهام", f"{total_shares:,.0f}",
                          help=f"ثبت‌شده از {current_mc.get('date_jalali', '—')}")
                c2.metric("🔓 شناوری", f"{free_float_pct:.1f}%")
                if latest_rec:
                    last_price = float(latest_rec.get("unit_price", 0) or 0)
                    mc_value = total_shares * last_price
                    float_value = total_shares * free_float_pct / 100 * last_price
                    c3.metric("💰 مارکت کپ", f"{fmt_num(mc_value)} {currency_label(asset['currency'])}")
                    ownership = compute_ownership_pct(latest_rec.get("quantity", 0), current_mc)
                    if ownership is not None:
                        float_ownership = (ownership / (free_float_pct / 100)) if free_float_pct > 0 else None
                        help_txt = f"{fmt_num(latest_rec.get('quantity', 0))} از {total_shares:,.0f} سهم"
                        if float_ownership is not None:
                            help_txt += f" | معادل {float_ownership:.4f}% از شناوری"
                        c4.metric("🎯 مالکیت شما", f"{ownership:.4f}%", help=help_txt)
                    caption_parts = []
                    if rate and rate > 0 and asset["currency"] == "IRR":
                        caption_parts.append(f"💵 مارکت کپ دلاری: **${fmt_num(mc_value / rate, max_dec=0)}**")
                    caption_parts.append(
                        f"🔓 ارزش شناوری: **{fmt_num(float_value)} {currency_label(asset['currency'])}**"
                    )
                    if rate and rate > 0 and asset["currency"] == "IRR":
                        caption_parts.append(f"(~${fmt_num(float_value / rate, max_dec=0)})")
                    st.caption(" | ".join(caption_parts))
            else:
                st.info("هنوز مارکت کپی ثبت نشده. برای محاسبه درصد مالکیت، مارکت کپ را وارد کنید.")

            st.markdown("**➕ ثبت مارکت کپ جدید**")
            st.caption("⚠️ مارکت کپ از تاریخ ثبت به بعد اعمال می‌شود؛ تاریخچه قبلی دست‌نخورده می‌ماند.")
            with st.form(f"add_mc_{asset['id']}", clear_on_submit=True):
                mc_c1, mc_c2, mc_c3, mc_c4 = st.columns([2, 2, 2, 3])
                mc_date = mc_c1.text_input("تاریخ (شمسی)", value=today_jalali_str())
                mc_shares = mc_c2.number_input("کل سهام", min_value=0.0, format="%.0f",
                                               step=1000000.0, key=f"mc_shares_{asset['id']}")
                mc_float = mc_c3.number_input("شناوری (%)", min_value=0.0, max_value=100.0,
                                              value=100.0, step=1.0, key=f"mc_float_{asset['id']}")
                mc_note = mc_c4.text_input("توضیح", key=f"mc_note_{asset['id']}")
                if st.form_submit_button("💾 ثبت مارکت کپ", use_container_width=True):
                    jd = parse_jalali(mc_date)
                    if jd is None:
                        st.error("تاریخ نامعتبر.")
                    elif mc_shares <= 0:
                        st.error("تعداد کل سهام باید > ۰ باشد.")
                    else:
                        giso = jalali_to_gregorian_iso(jd, datetime.now().strftime("%H:%M"))
                        asset.setdefault("market_caps", []).append({
                            "id": _short_id(),
                            "date_gregorian": giso,
                            "date_jalali": jd.strftime("%Y/%m/%d"),
                            "total_shares": mc_shares,
                            "free_float_pct": mc_float,
                            "note": mc_note.strip(),
                        })
                        _save_and_rerun(data)

            if asset.get("market_caps"):
                st.markdown("**📋 تاریخچه مارکت کپ**")
                for mc in sorted(asset["market_caps"],
                                 key=lambda x: (x.get("date_gregorian", ""), x.get("id", "")),
                                 reverse=True):
                    with st.container(border=True):
                        mc1, mc2, mc3, mc4, mc5 = st.columns([1.5, 1.5, 1.5, 2.5, 0.5])
                        mc1.markdown(f"📅 {mc.get('date_jalali', '—')}")
                        mc2.markdown(f"**{float(mc.get('total_shares', 0)):,.0f}** سهم")
                        mc3.markdown(f"🔓 {float(mc.get('free_float_pct', 0)):.1f}%")
                        mc4.caption(mc.get("note", "") or "—")
                        if mc5.button("🗑️", key=f"del_mc_{mc['id']}"):
                            asset["market_caps"] = [x for x in asset["market_caps"] if x["id"] != mc["id"]]
                            _save_and_rerun(data)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric(f"💰 ارزش فعلی ({currency_label(asset['currency'])})",
                  fmt_num(value) if value else "—")
        c2.metric("💵 معادل دلاری", f"${fmt_num(usd_val, max_dec=2)}" if usd_val else "—")
        c3.metric("📋 تعداد رکورد", len(asset.get("records", [])))
        c4.metric("📅 آخرین بروزرسانی", latest_rec["date_jalali"] if latest_rec else "—")

        _records = asset.get("records", [])
        render_smo_section(_records, _dark, currency=asset["currency"], data=data)

        # ---------- نمودار قیمت با انتخاب بازه ----------
        if len(_records) >= 2:
            st.markdown("---")
            st.markdown("**📈 نمودار قیمت**")
            chart_range_options = {
                "۳۰ روز": 30, "۶۰ روز": 60, "۹۰ روز": 90,
                "۶ ماه": 180, "۱ سال": 365, "همه": None,
            }
            _cr1, _ = st.columns([1, 3])
            with _cr1:
                selected_chart_range = st.selectbox(
                    "بازه زمانی نمودار", list(chart_range_options.keys()),
                    index=1, key=f"chart_range_{asset['id']}",
                    help="بازه نمایش نمودار قیمت (پیش‌فرض: ۶۰ روز آخر)",
                )
            chart_days = chart_range_options[selected_chart_range]
            _sorted_recs = sorted(_records, key=lambda r: (r.get("date_gregorian", ""), r.get("id", "")))
            if chart_days is not None:
                _cutoff = (datetime.now() - timedelta(days=chart_days)).strftime("%Y-%m-%d")
                _sorted_recs = [r for r in _sorted_recs if r.get("date_gregorian", "")[:10] >= _cutoff]

            if len(_sorted_recs) < 2:
                st.info(f"در بازه «{selected_chart_range}» حداقل دو رکورد لازم است. بازه بزرگ‌تری انتخاب کنید.")
            else:
                _dates = [r["date_jalali"] for r in _sorted_recs]
                _prices = [float(r.get("unit_price", 0) or 0) for r in _sorted_recs]
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=_dates, y=_prices, mode="lines+markers",
                    name="قیمت واحد", line=dict(color="#3b82f6", width=3),
                    marker=dict(size=7),
                    hovertemplate="%{x}<br>قیمت: %{y:,.4f}<extra></extra>",
                ))
                optimize_xaxis(fig, len(_sorted_recs))
                fig.update_layout(
                    height=360,
                    font=dict(family="Vazirmatn, Tahoma", size=12,
                              color="#e6edf3" if _dark else "#1f2937"),
                    paper_bgcolor="rgba(0,0,0,0)" if _dark else "white",
                    plot_bgcolor="rgba(0,0,0,0)" if _dark else "white",
                    hovermode="x unified",
                    margin=dict(t=20, b=60, l=10, r=10),
                    yaxis=dict(title=f"قیمت ({currency_label(asset['currency'])})"),
                    xaxis=dict(title="تاریخ"),
                )
                st.plotly_chart(fig, use_container_width=True)

        with st.expander("➕ افزودن رکورد جدید", expanded=(len(_records) == 0)):
            _last_qty_asset = _last_qty_for_records(_records)
            with st.form(f"add_asset_record_{asset['id']}", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                date_str = c1.text_input("تاریخ (شمسی)", value=today_jalali_str(),
                                         key=f"ar_date_{asset['id']}")
                qty = c2.number_input("تعداد", min_value=0.0, format="%.10g", step=1.0,
                                      value=_last_qty_asset, key=f"ar_qty_{asset['id']}",
                                      help="آخرین مقدار ثبت‌شده به‌صورت خودکار پر می‌شود")
                if asset["currency"] == "IRR":
                    price = c3.number_input("قیمت واحد (ریال)", min_value=0.0, format="%.0f",
                                            step=1000.0, key=f"ar_price_{asset['id']}")
                else:
                    price = c3.number_input("قیمت واحد (دلار)", min_value=0.0, format="%.4f",
                                            step=1.0, key=f"ar_price_{asset['id']}")
                note = st.text_input("توضیح (اختیاری)", key=f"ar_note_{asset['id']}")
                st.divider()
                st.markdown("**🧠 تحلیل جریان پول هوشمند (اختیاری)**")
                st.caption("اگر داده‌ای ندارید، گزینه «بدون داده» را انتخاب کرده و مقادیر را صفر بگذارید.")
                fc1, fc2, fc3 = st.columns([1.6, 1.4, 1.6])
                flow_dir = fc1.radio(
                    "جریان پول", ["بدون داده", "🟢 ورود", "🔴 خروج"],
                    horizontal=True, key=f"aflow_dir_{asset['id']}",
                )
                flow_amount = fc2.number_input(
                    "مقدار (میلیارد ریال)", min_value=0.0, step=1.0, format="%.2f",
                    key=f"aflow_amt_{asset['id']}", help="۰ اگر داده ندارید",
                )
                shares_traded = fc3.number_input(
                    "تعداد سهام معامله شده", min_value=0, step=1000, format="%d",
                    key=f"aflow_shares_{asset['id']}", help="۰ اگر داده ندارید",
                )
                if flow_dir != "بدون داده" and flow_amount > 0 and shares_traded > 0 and price > 0:
                    net_rial = flow_amount * 1e9 * (1 if flow_dir == "🟢 ورود" else -1)
                    price_for_calc = price
                    if asset["currency"] == "USD" and rate:
                        price_for_calc = price * rate
                    trading_rial = price_for_calc * shares_traded
                    if trading_rial > 0:
                        ratio_pct = (net_rial / trading_rial) * 100
                        if abs(ratio_pct) > 105:
                            st.warning(f"⚠️ نسبت **{ratio_pct:+.1f}%** خارج از بازه منطقی [-۱۰۰, +۱۰۰] است.")
                        else:
                            st.caption(f"📊 نسبت جریان خام: **{ratio_pct:+.2f}%** "
                                       f"({flow_dir.split()[1]} پول ÷ ارزش معاملات)")
                if st.form_submit_button("💾 ثبت رکورد", use_container_width=True):
                    jd = parse_jalali(date_str)
                    if jd is None:
                        st.error("تاریخ نامعتبر.")
                    elif price <= 0:
                        st.error("قیمت باید > 0 باشد.")
                    else:
                        giso = jalali_to_gregorian_iso(jd, datetime.now().strftime("%H:%M"))
                        if flow_dir == "بدون داده" or flow_amount <= 0 or shares_traded <= 0:
                            flow_signed = None
                            shares_val = None
                        elif flow_dir == "🟢 ورود":
                            flow_signed = float(flow_amount)
                            shares_val = int(shares_traded)
                        else:
                            flow_signed = -float(flow_amount)
                            shares_val = int(shares_traded)
                        asset.setdefault("records", []).append({
                            "id": _short_id(),
                            "date_gregorian": giso,
                            "date_jalali": jd.strftime("%Y/%m/%d"),
                            "quantity": qty,
                            "unit_price": price,
                            "note": note.strip(),
                            "money_inflow_milliard_rial": flow_signed,
                            "shares_traded": shares_val,
                        })
                        st.session_state.pop(f"ar_qty_{asset['id']}", None)
                        _save_and_rerun(data)

        if _records:
            st.markdown("---")
            st.markdown("**📋 تاریخچه رکوردها**")
            range_options = {"۷ روز": 7, "۱۴ روز": 14, "۳۰ روز": 30, "۶۰ روز": 60,
                             "۹۰ روز": 90, "۱۸۰ روز": 180, "همه": None}
            fc1, fc2 = st.columns([1, 4])
            selected_range = fc1.selectbox("بازه تاریخی", list(range_options.keys()),
                                           index=2, key=f"asset_range_{asset['id']}")
            days = range_options[selected_range]
            if days is not None:
                cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
                filtered_records = [r for r in _records
                                    if r.get("date_gregorian", "")[:10] >= cutoff]
            else:
                filtered_records = list(_records)
            fc2.caption(f"نمایش **{len(filtered_records)}** از **{len(_records)}** رکورد")
            if not filtered_records:
                st.info(f"در بازه «{selected_range}» رکوردی ثبت نشده.")
            else:
                hc = st.columns([1.5, 1.1, 1.2, 1.3, 1.3, 1.1, 1.0, 0.5, 0.5])
                hc[0].caption("**تاریخ**")
                hc[1].caption("**تعداد**")
                hc[2].caption("**قیمت واحد**")
                hc[3].caption("**ارزش**")
                hc[4].caption("**معادل دلاری**")
                hc[5].caption("**مالکیت**")
                hc[6].caption("**جریان خام**")
                hc[7].caption("**✏️**")
                hc[8].caption("**🗑️**")
                st.divider()
                _smo_lookup = {}
                for _r in _records:
                    _fp = _flow_pct_for_record(_r, currency=asset["currency"], data=data)
                    if _fp is not None:
                        _smo_lookup[_r.get("date_gregorian", "")] = _fp
                for r in reversed(sorted(filtered_records,
                                         key=lambda x: (x.get("date_gregorian", ""), x.get("id", "")))):
                    _qty = float(r.get("quantity", 0) or 0)
                    _val = _qty * float(r.get("unit_price", 0) or 0)
                    _usd_val = compute_record_usd_value(r, asset, data)
                    _mc_at = get_market_cap_at(asset, r.get("date_gregorian", ""))
                    _ownership = compute_ownership_pct(_qty, _mc_at)
                    rc = st.columns([1.5, 1.1, 1.2, 1.3, 1.3, 1.1, 1.0, 0.5, 0.5])
                    rc[0].markdown(f"📅 {r['date_jalali']}")
                    rc[1].markdown(f"**{fmt_qty(_qty)}**")
                    rc[2].markdown(fmt_num(r['unit_price']))
                    rc[3].markdown(f"**{fmt_num(_val)}**")
                    rc[4].markdown(f"${fmt_num(_usd_val, max_dec=2)}" if _usd_val else "—")
                    if _ownership is not None:
                        if _ownership >= 1.0:
                            _own_color = "#10b981"
                        elif _ownership >= 0.1:
                            _own_color = "#3b82f6"
                        else:
                            _own_color = "#6b7280"
                        rc[5].markdown(
                            f'<span style="color:{_own_color}; font-weight:600;">{_ownership:.4f}%</span>',
                            unsafe_allow_html=True,
                        )
                    else:
                        rc[5].markdown("—")
                    _flow_pct_r = _smo_lookup.get(r.get("date_gregorian", ""))
                    if _flow_pct_r is not None:
                        _fc = "#10b981" if _flow_pct_r > 0 else "#ef4444"
                        rc[6].markdown(
                            f'<span style="color:{_fc}; font-weight:600;">{_flow_pct_r:+.1f}%</span>',
                            unsafe_allow_html=True,
                        )
                    else:
                        rc[6].markdown("—")
                    if rc[7].button("✏️", key=f"edit_asset_rec_{r['id']}"):
                        st.session_state[f"edit_open_asset_rec_{r['id']}"] = \
                            not st.session_state.get(f"edit_open_asset_rec_{r['id']}", False)
                    if rc[8].button("🗑️", key=f"del_asset_rec_{r['id']}"):
                        asset["records"] = [x for x in asset["records"] if x["id"] != r["id"]]
                        _save_and_rerun(data)
                    if st.session_state.get(f"edit_open_asset_rec_{r['id']}", False):
                        vk = f"v_asset_rec_{r['id']}"
                        fk = f"edit_asset_rec_{r['id']}_v{get_version(vk)}"
                        with st.form(fk):
                            ec1, ec2, ec3 = st.columns(3)
                            er_date = ec1.text_input("تاریخ", value=r.get("date_jalali", today_jalali_str()))
                            er_qty = ec2.number_input("تعداد", value=float(r.get("quantity", 0) or 0),
                                                      min_value=0.0, format="%.10g", step=1.0)
                            if asset["currency"] == "IRR":
                                er_price = ec3.number_input("قیمت واحد (ریال)",
                                                            value=float(r.get("unit_price", 0) or 0),
                                                            min_value=0.0, format="%.0f", step=1000.0)
                            else:
                                er_price = ec3.number_input("قیمت واحد (دلار)",
                                                            value=float(r.get("unit_price", 0) or 0),
                                                            min_value=0.0, format="%.4f", step=1.0)
                            er_note = st.text_input("توضیح", value=r.get("note", ""))
                            st.divider()
                            st.markdown("**🧠 جریان پول (اختیاری)**")
                            st.caption("اگر داده‌ای ندارید، گزینه «بدون داده» را انتخاب کرده و مقادیر را صفر بگذارید.")
                            fc1, fc2, fc3 = st.columns([1.6, 1.4, 1.6])
                            existing_flow = r.get("money_inflow_milliard_rial")
                            if existing_flow is None:
                                default_dir = "بدون داده"
                            elif existing_flow > 0:
                                default_dir = "🟢 ورود"
                            else:
                                default_dir = "🔴 خروج"
                            er_flow_dir = fc1.radio(
                                "جریان پول", ["بدون داده", "🟢 ورود", "🔴 خروج"],
                                index=["بدون داده", "🟢 ورود", "🔴 خروج"].index(default_dir),
                                horizontal=True, key=f"eflow_dir_a_{r['id']}",
                            )
                            er_flow_amt = fc2.number_input(
                                "مقدار (میلیارد ریال)",
                                value=abs(float(existing_flow)) if existing_flow else 0.0,
                                min_value=0.0, step=1.0, format="%.2f",
                                key=f"eflow_amt_a_{r['id']}",
                            )
                            er_shares = fc3.number_input(
                                "تعداد سهام",
                                value=int(r.get("shares_traded", 0) or 0),
                                min_value=0, step=1000, format="%d",
                                key=f"eflow_shares_a_{r['id']}",
                            )
                            if st.form_submit_button("💾 ذخیره", use_container_width=True):
                                jd = parse_jalali(er_date)
                                if jd and er_price > 0:
                                    giso = jalali_to_gregorian_iso(
                                        jd,
                                        r["date_gregorian"][11:16] if len(r.get("date_gregorian", "")) >= 16 else "00:00"
                                    )
                                    if er_flow_dir == "بدون داده" or er_flow_amt <= 0 or er_shares <= 0:
                                        flow_signed = None
                                        shares_val = None
                                    elif er_flow_dir == "🟢 ورود":
                                        flow_signed = float(er_flow_amt)
                                        shares_val = int(er_shares)
                                    else:
                                        flow_signed = -float(er_flow_amt)
                                        shares_val = int(er_shares)
                                    for i, x in enumerate(asset["records"]):
                                        if x["id"] == r["id"]:
                                            asset["records"][i] = {
                                                "id": r["id"],
                                                "date_gregorian": giso,
                                                "date_jalali": jd.strftime("%Y/%m/%d"),
                                                "quantity": er_qty,
                                                "unit_price": er_price,
                                                "note": er_note.strip(),
                                                "money_inflow_milliard_rial": flow_signed,
                                                "shares_traded": shares_val,
                                            }
                                            break
                                    st.session_state[f"edit_open_asset_rec_{r['id']}"] = False
                                    st.session_state.pop(f"ar_qty_{asset['id']}", None)
                                    bump_version(vk)
                                    _save_and_rerun(data)

        with st.expander(f"🗑️ حذف دارایی {asset['name']}"):
            if st.button("حذف کامل دارایی", key=f"del_asset_from_page_{asset['id']}",
                         use_container_width=True):
                data["assets"] = [x for x in data["assets"] if x["id"] != asset["id"]]
                _cleanup_synthetic_pairs(data, {f"asset:{asset['id']}"})
                st.session_state.pending_nav = "overview"
                _save_and_rerun(data)

# ================== 🔀 صفحه جفت مصنوعی ==================
elif selected == "synthetic":
    render_synthetic_page(data, _dark)

# ================== 📅 صفحه بازده ماهانه ==================
elif selected == "monthly":
    render_monthly_returns_page(data)

# ================== 🎯 صفحه پیشنهاد معامله ==================
elif selected == "trade":
    render_trade_suggestion_page(data, _dark)

# ================== 📤 صفحه خروجی داده‌ها ==================
elif selected == "export":
    render_export_page(data)

# ================== ⚙️ صفحه تنظیمات ==================
elif selected == "settings":
    render_settings_page(data)

# ============================================================
# PERSONAL WEALTH DASHBOARD V2
# Streamlit | GitHub | Persian Financial Analytics
# ============================================================

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

import json
import os
import re
import io
import math
import gzip
import base64
import hashlib
import hmac
import uuid
import copy
import tempfile
import time

import requests
import jdatetime

from datetime import datetime, date, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from threading import RLock
from urllib.parse import quote

from styles import FONTS, inject_login, inject_app


# ============================================================
# 01 - PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="مدیریت ثروت شخصی",
    page_icon="💎",
    layout="wide",
    initial_sidebar_state="expanded",
)

VERSION = "2.0"
SCHEMA_VERSION = 2

ROOT = Path(__file__).resolve().parent

try:
    TZ = ZoneInfo("Asia/Tehran")
except Exception:
    TZ = timezone(timedelta(hours=3, minutes=30))

MAX_DATA_SIZE = 30 * 1024 * 1024

MONTHS = [
    "فروردین", "اردیبهشت", "خرداد",
    "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر",
    "دی", "بهمن", "اسفند",
]

DEFAULT_ICONS = {
    "overview": {"icon": "fa-chart-pie", "color": "#3b82f6"},
    "journal": {"icon": "fa-circle-plus", "color": "#10b981"},
    "usd": {"icon": "fa-dollar-sign", "color": "#f59e0b"},
    "gold": {"icon": "fa-coins", "color": "#eab308"},
    "synthetic": {
        "icon": "fa-arrow-right-arrow-left",
        "color": "#8b5cf6",
    },
    "monthly": {"icon": "fa-calendar-days", "color": "#ec4899"},
    "settings": {"icon": "fa-gear", "color": "#6b7280"},
}

PAGES = {
    "overview": "🏠 نمای کلی",
    "journal": "💼 مدیریت دارایی‌ها",
    "usd": "💵 دلار و ارز",
    "gold": "🥇 صندوق‌های طلا",
    "transactions": "📒 دفتر معاملات",
    "cash": "💳 واریز و برداشت",
    "debt": "🏦 بدهی و اعتبار",
    "synthetic": "⚖️ جفت مصنوعی",
    "strength": "📊 قدرت نسبی",
    "rotation": "🔄 جابه‌جایی سرمایه",
    "flow": "🧠 جریان پول",
    "monthly": "📅 بازده ماهانه",
    "performance": "📈 ارزیابی عملکرد",
    "benchmark": "🎯 مقایسه با نگهداری",
    "risk": "🛡️ مدیریت ریسک",
    "decisions": "📝 ژورنال تصمیمات",
    "settings": "⚙️ تنظیمات",
}


# ============================================================
# 02 - GENERAL HELPERS
# ============================================================

def now():
    return datetime.now(TZ)


def uid():
    return uuid.uuid4().hex


def today():
    return now().date().isoformat()


def jalali(value):
    try:
        if isinstance(value, str):
            value = date.fromisoformat(value[:10])
        elif isinstance(value, datetime):
            value = value.date()

        return jdatetime.date.fromgregorian(
            date=value
        ).strftime("%Y/%m/%d")
    except Exception:
        return "—"


def parse_date(value):
    try:
        value = value.strip()
        value = value.replace("-", "/").replace(".", "/")
        y, m, d = map(int, value.split("/"))

        return jdatetime.date(
            y, m, d
        ).togregorian().isoformat()
    except Exception:
        return None


def date_field(label, key, default=None):
    return st.text_input(
        label,
        value=jalali(default or today()),
        key=key,
        help="مثال: 1405/09/30",
    )


def stamp(day):
    return day + "T" + now().strftime("%H:%M:%S.%f")


def num(value, default=0.0):
    try:
        result = float(value)
        return result if math.isfinite(result) else default
    except Exception:
        return default


def fmt(value, decimals=2):
    if value is None:
        return "—"

    try:
        value = float(value)

        if not math.isfinite(value):
            return "—"

        if decimals == 0:
            return f"{value:,.0f}"

        return f"{value:,.{decimals}f}".rstrip("0").rstrip(".")
    except Exception:
        return "—"


def pct(value):
    if value is None or pd.isna(value):
        return "—"

    return f"{float(value):+,.2f}%"


def change(start, end):
    if start is None or end is None:
        return None

    if pd.isna(start) or pd.isna(end) or start <= 0:
        return None

    return (end / start - 1) * 100


def divide(a, b):
    if b is None or pd.isna(b) or b == 0:
        return None

    if a is None or pd.isna(a):
        return None

    return a / b


def require(condition, message):
    if not condition:
        st.error(message)
        st.stop()


def check_day(value):
    day = parse_date(value)

    require(day is not None, "تاریخ شمسی معتبر نیست.")

    return day


def number(label, key, value=0.0, minimum=0.0, step=1.0):
    return st.number_input(
        label,
        value=float(value),
        min_value=float(minimum),
        step=float(step),
        format="%.8f",
        key=key,
    )


def money(label, key, value=0):
    return st.number_input(
        label,
        min_value=0.0,
        value=float(value),
        step=1000.0,
        format="%.0f",
        key=key,
    )


def table(rows):
    df = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)

    if df.empty:
        st.info("اطلاعاتی برای نمایش وجود ندارد.")
        return

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
    )


def compact(obj):
    return json.dumps(
        obj,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def digest(obj):
    return hashlib.sha256(
        compact(obj).encode("utf-8")
    ).hexdigest()


def record_day(record):
    return str(
        record.get("date_gregorian")
        or record.get("created_at")
        or record.get("date")
        or ""
    )[:10]


def sorted_records(records):
    return sorted(
        records,
        key=lambda r: (
            r.get("date_gregorian")
            or r.get("created_at")
            or r.get("date")
            or "",
            r.get("sequence", 0),
        ),
    )


def latest(records, day=None):
    rows = [
        r for r in records
        if day is None or record_day(r) <= day
    ]

    return sorted_records(rows)[-1] if rows else None


def rate_at(data, day):
    row = latest(data.get("usd_rates", []), day)

    if not row:
        return None

    rate = num(row.get("rate"))

    return rate if rate > 0 else None


def last_quantity(records, day=None):
    rows = [
        r for r in records
        if r.get("quantity") is not None
        and (day is None or record_day(r) <= day)
    ]

    row = latest(rows)

    return num(row.get("quantity")) if row else 0.0


def get_instruments(data):
    result = {}

    for a in data["assets"]:
        result["asset:" + a["id"]] = a

    for f in data["gold_funds"]:
        result["gold:" + f["id"]] = f

    return result


def instrument_name(data, key):
    if key == "usd":
        return data["settings"].get(
            "usd_label", "دلار"
        )

    item = get_instruments(data).get(key)

    return item["name"] if item else "دارایی حذف‌شده"


def instrument_currency(key, item):
    if key.startswith("gold:"):
        return "IRR"

    return item.get("currency", "IRR")


def instrument_options(data, include_usd=False):
    result = {
        key: obj["name"]
        for key, obj in get_instruments(data).items()
    }

    if include_usd and data["usd_rates"]:
        result["usd"] = instrument_name(data, "usd")

    return result


def choose_asset(data, label, key, include_usd=False, index=0):
    options = instrument_options(data, include_usd)

    if not options:
        st.info("ابتدا یک دارایی ثبت کنید.")
        st.stop()

    return st.selectbox(
        label,
        list(options),
        index=min(index, len(options) - 1),
        format_func=lambda x: options[x],
        key=key,
    )


# ============================================================
# 03 - AUTHENTICATION
# ============================================================

try:
    APP_PASSWORD = st.secrets.get("APP_PASSWORD", "")
    TOKEN = st.secrets.get("GITHUB_TOKEN", "")
    REPO = st.secrets.get("GITHUB_REPO", "")
    BRANCH = st.secrets.get("GITHUB_BRANCH", "main")
    FILE_PATH = st.secrets.get("GITHUB_FILE_PATH", "data.json")
    ALLOW_WRITE = st.secrets.get("ALLOW_WRITE", False) is True
    LOCAL_MODE = st.secrets.get("LOCAL_MODE", False) is True
except Exception:
    st.error("تنظیمات Streamlit Secrets در دسترس نیست.")
    st.stop()

if not APP_PASSWORD or not isinstance(APP_PASSWORD, str):
    st.error("APP_PASSWORD در Secrets تنظیم نشده است.")
    st.stop()

if "auth" in st.query_params:
    del st.query_params["auth"]

ss = st.session_state

if "authenticated_v2" not in ss:
    ss.authenticated_v2 = False

if ss.authenticated_v2:
    if time.time() - ss.get("last_activity_v2", 0) > 3600:
        ss.clear()
        st.rerun()

if not ss.authenticated_v2:
    inject_login()

    st.markdown("## 🔐 مدیریت ثروت شخصی")
    st.caption("ورود به داشبورد مالی")

    with st.form("login_v2", clear_on_submit=True):
        password = st.text_input(
            "رمز عبور",
            type="password",
        )

        login = st.form_submit_button(
            "ورود",
            use_container_width=True,
        )

    if login:
        wait_until = ss.get("blocked_until", 0)

        if time.time() < wait_until:
            st.warning("کمی صبر کنید و دوباره تلاش کنید.")

        elif hmac.compare_digest(
            password.encode("utf-8"),
            APP_PASSWORD.encode("utf-8"),
        ):
            ss.authenticated_v2 = True
            ss.last_activity_v2 = time.time()
            ss.login_attempts = 0
            st.rerun()

        else:
            ss.login_attempts = ss.get("login_attempts", 0) + 1

            if ss.login_attempts >= 5:
                ss.blocked_until = time.time() + 60
                ss.login_attempts = 0

            st.error("رمز عبور نادرست است.")

    st.stop()

ss.last_activity_v2 = time.time()


# ============================================================
# 04 - DATA VALIDATION AND MIGRATION
# ============================================================

LIST_KEYS = [
    "assets",
    "gold_funds",
    "usd_rates",
    "synthetic_pairs",
    "transactions",
    "cash_flows",
    "liabilities",
    "liability_payments",
    "rotations",
    "decision_journal",
    "market_data",
]

FONT_TYPES = {
    "ttf": ("truetype", "font/ttf"),
    "otf": ("opentype", "font/otf"),
    "woff": ("woff", "font/woff"),
    "woff2": ("woff2", "font/woff2"),
}


def valid_number(value, positive=False):
    if isinstance(value, bool):
        return False

    try:
        x = float(value)

        if not math.isfinite(x):
            return False

        return x > 0 if positive else True
    except Exception:
        return False


def validate_day(value):
    date.fromisoformat(str(value)[:10])


def unique_ids(rows, name):
    ids = set()

    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("ساختار نامعتبر: " + name)

        key = row.get("id")

        if not isinstance(key, str) or not key:
            raise ValueError("شناسه نامعتبر: " + name)

        if key in ids:
            raise ValueError("شناسه تکراری: " + name)

        ids.add(key)


def safe_fonts(data):
    custom = data["settings"].get("custom_fonts", {})
    result = {}

    if not isinstance(custom, dict):
        raise ValueError("ساختار فونت‌ها معتبر نیست.")

    for key, info in custom.items():
        if not re.fullmatch(r"[a-zA-Z0-9_]{1,100}", key):
            raise ValueError("نام داخلی فونت معتبر نیست.")

        if not isinstance(info, dict):
            raise ValueError("فونت نامعتبر است.")

        fmt_name = info.get("format", "truetype")
        mime = info.get("mime", "font/ttf")

        if (fmt_name, mime) not in FONT_TYPES.values():
            raise ValueError("نوع فونت غیرمجاز است.")

        encoded = info.get("data", "")

        raw = base64.b64decode(encoded, validate=True)

        if len(raw) > 10 * 1024 * 1024:
            raise ValueError("حجم فونت بیش از حد مجاز است.")

        result[key] = info

    return result


def migrate(source):
    if not isinstance(source, dict):
        raise ValueError("ساختار اصلی فایل باید JSON Object باشد.")

    if not any(
        k in source
        for k in ["assets", "gold_funds", "usd_rates", "journals", "usd_rate"]
    ):
        raise ValueError("فایل پشتیبان شناخته نشد.")

    d = copy.deepcopy(source)

    if int(d.get("schema_version", 1)) > SCHEMA_VERSION:
        raise ValueError("نسخه فایل از نسخه برنامه جدیدتر است.")

    for key in LIST_KEYS:
        d.setdefault(key, [])

        if not isinstance(d[key], list):
            raise ValueError("ساختار نامعتبر بخش " + key)

    d.setdefault("settings", {})

    if not isinstance(d["settings"], dict):
        raise ValueError("تنظیمات فایل نامعتبر است.")

    settings = d["settings"]

    settings.setdefault("font", "vazirmatn")
    settings.setdefault("custom_fonts", {})
    settings.setdefault("nav_icons", {})
    settings.setdefault("dark_mode", False)
    settings.setdefault("usd_label", "دلار")
    settings.setdefault("smo_span", 3)
    settings.setdefault("smo_threshold", 30)
    settings.setdefault("stale_days", 5)

    if not isinstance(settings["nav_icons"], dict):
        raise ValueError("ساختار آیکون‌ها معتبر نیست.")

    for key, value in DEFAULT_ICONS.items():
        settings["nav_icons"].setdefault(key, value.copy())

    safe_fonts(d)

    if d.get("usd_rate") and not d["usd_rates"]:
        d["usd_rates"].append({
            "id": uid(),
            "rate": d["usd_rate"],
            "created_at": now().isoformat(),
            "created_at_jalali": jalali(today()),
            "note": "نرخ انتقال‌یافته از نسخه قدیمی",
        })

        d.pop("usd_rate", None)

    if "journals" in d:
        if not isinstance(d["journals"], list):
            raise ValueError("ساختار ژورنال قدیمی معتبر نیست.")

        for j in d["journals"]:
            item_id = str(j.get("id") or uid())

            created = (
                j.get("created_at_gregorian")
                or j.get("created_at")
                or now().isoformat()
            )

            d["assets"].append({
                "id": item_id,
                "name": j.get("asset_name", "بدون نام"),
                "currency": j.get("currency", "IRR"),
                "icon": "fa-folder",
                "records": [{
                    "id": item_id + "_legacy",
                    "date_gregorian": created,
                    "date_jalali": jalali(created),
                    "quantity": j.get("amount", 0),
                    "unit_price": 1,
                    "note": "انتقال از نسخه قدیمی",
                }],
            })

        d.pop("journals")

    for key in LIST_KEYS:
        if key != "market_data":
            unique_ids(d[key], key)

    for key in ["assets", "gold_funds"]:
        for item in d[key]:
            if not isinstance(item.get("name"), str):
                raise ValueError("نام دارایی معتبر نیست.")

            if item.get("currency", "IRR") not in ["IRR", "USD"]:
                raise ValueError("ارز دارایی معتبر نیست.")

            item.setdefault("records", [])
            item.setdefault("color", "#3b82f6")
            item.setdefault("overview_emoji", "")

            if not isinstance(item["records"], list):
                raise ValueError("تاریخچه دارایی معتبر نیست.")

            unique_ids(item["records"], item["name"])

            for r in item["records"]:
                validate_day(r["date_gregorian"])

                if not valid_number(r.get("unit_price"), True):
                    raise ValueError(
                        "قیمت نامعتبر در " + item["name"]
                    )

                if r.get("quantity") is not None:
                    if (
                        not valid_number(r["quantity"])
                        or float(r["quantity"]) < 0
                    ):
                        raise ValueError("تعداد نامعتبر است.")

                for field in [
                    "money_inflow_milliard_rial",
                    "shares_traded",
                    "trading_value_rial",
                    "ounce_price_usd",
                    "nav",
                ]:
                    if r.get(field) is not None:
                        if not valid_number(r[field]):
                            raise ValueError("عدد نامعتبر: " + field)

    for r in d["usd_rates"]:
        validate_day(r["created_at"])

        if not valid_number(r.get("rate"), True):
            raise ValueError("نرخ دلار نامعتبر است.")

    for key in [
        "cash_flows",
        "transactions",
        "liabilities",
        "liability_payments",
        "decision_journal",
    ]:
        for row in d[key]:
            validate_day(row["date"])

    for key in ["cash_flows", "liabilities", "liability_payments"]:
        for row in d[key]:
            if not valid_number(row.get("amount"), True):
                raise ValueError("مبلغ نامعتبر در " + key)

    debt_ids = {r["id"] for r in d["liabilities"]}

    for debt in d["liabilities"]:
        if debt.get("due"):
            validate_day(debt["due"])

    for payment in d["liability_payments"]:
        if payment.get("liability_id") not in debt_ids:
            raise ValueError("بازپرداخت بدون بدهی مرتبط.")

    for debt in d["liabilities"]:
        payments = [
            p for p in d["liability_payments"]
            if p["liability_id"] == debt["id"]
        ]

        if any(p["date"] < debt["date"] for p in payments):
            raise ValueError("تاریخ بازپرداخت نامعتبر است.")

        if sum(num(p["amount"]) for p in payments) > num(debt["amount"]):
            raise ValueError("بازپرداخت بیشتر از اصل بدهی است.")

    for t in d["transactions"]:
        if t.get("asset_id") not in get_instruments(d):
            raise ValueError("معامله بدون دارایی مرتبط.")

        if t.get("type") not in [
            "BUY", "SELL", "OPENING", "BONUS", "DIVIDEND"
        ]:
            raise ValueError("نوع معامله معتبر نیست.")

        for field in ["quantity", "price", "fee"]:
            if not valid_number(t.get(field)) or num(t[field]) < 0:
                raise ValueError("اطلاعات معامله معتبر نیست.")

    d["schema_version"] = SCHEMA_VERSION

    return d


# ============================================================
# 05 - STORAGE
# ============================================================

def decode_data(raw):
    if len(raw) > MAX_DATA_SIZE:
        raise ValueError("حجم فایل بیش از حد مجاز است.")

    if raw[:2] == b"\x1f\x8b":
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as file:
            raw = file.read(MAX_DATA_SIZE + 1)

    if len(raw) > MAX_DATA_SIZE:
        raise ValueError("حجم اطلاعات بازشده بیش از حد مجاز است.")

    return json.loads(raw.decode("utf-8-sig"))


def github_headers(raw=False):
    accept = (
        "application/vnd.github.raw+json"
        if raw
        else "application/vnd.github+json"
    )

    return {
        "Authorization": "Bearer " + TOKEN,
        "Accept": accept,
        "X-GitHub-Api-Version": "2022-11-28",
    }


def github_url():
    return (
        "https://api.github.com/repos/"
        + REPO
        + "/contents/"
        + quote(FILE_PATH, safe="/")
    )


def github_read():
    response = requests.get(
        github_url(),
        params={"ref": BRANCH},
        headers=github_headers(),
        timeout=25,
    )

    if response.status_code != 200:
        raise RuntimeError(
            f"خواندن GitHub ناموفق: HTTP {response.status_code}"
        )

    info = response.json()

    if not isinstance(info, dict) or not info.get("sha"):
        raise RuntimeError("پاسخ GitHub معتبر نیست.")

    content = info.get("content", "")

    if content:
        raw = base64.b64decode(content)
    else:
        blob_url = (
            "https://api.github.com/repos/"
            + REPO
            + "/git/blobs/"
            + info["sha"]
        )

        blob = requests.get(
            blob_url,
            headers=github_headers(raw=True),
            timeout=30,
        )

        if blob.status_code != 200:
            raise RuntimeError("دریافت فایل کامل ناموفق بود.")

        raw = blob.content

    return decode_data(raw), info["sha"]


@st.cache_resource
def local_lock():
    return RLock()


def local_path():
    path = (ROOT / FILE_PATH).resolve()

    if ROOT not in path.parents:
        raise ValueError("مسیر فایل محلی مجاز نیست.")

    return path


def read_store():
    if LOCAL_MODE:
        path = local_path()

        if not path.exists():
            raise RuntimeError("فایل محلی پیدا نشد.")

        raw = path.read_bytes()

        return decode_data(raw), hashlib.sha256(raw).hexdigest()

    if not TOKEN or not REPO:
        raise RuntimeError(
            "تنظیمات GitHub ناقص است."
        )

    return github_read()


def write_store(data, expected_sha):
    raw = compact(data).encode("utf-8")

    if len(raw) > MAX_DATA_SIZE:
        raise ValueError("حجم اطلاعات بیش از حد مجاز است.")

    if LOCAL_MODE:
        with local_lock():
            path = local_path()

            current = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()

            if current != expected_sha:
                raise RuntimeError("تعارض نسخه فایل محلی.")

            temp_name = None

            try:
                with tempfile.NamedTemporaryFile(
                    dir=path.parent,
                    delete=False,
                ) as tmp:
                    temp_name = tmp.name
                    tmp.write(raw)
                    tmp.flush()
                    os.fsync(tmp.fileno())

                os.replace(temp_name, path)
            finally:
                if temp_name and os.path.exists(temp_name):
                    os.unlink(temp_name)

            return hashlib.sha256(raw).hexdigest()

    compressed = gzip.compress(raw, mtime=0)

    payload = {
        "message": "Wealth Dashboard V2 | " + jalali(today()),
        "branch": BRANCH,
        "sha": expected_sha,
        "content": base64.b64encode(compressed).decode(),
    }

    response = requests.put(
        github_url(),
        headers=github_headers(),
        json=payload,
        timeout=35,
    )

    if response.status_code in [409, 422]:
        raise RuntimeError(
            "تداخل ذخیره؛ فایل تغییر کرده است. "
            "ابتدا پیش‌نویس را دانلود و سپس نسخه جدید را بارگذاری کنید."
        )

    if response.status_code not in [200, 201]:
        raise RuntimeError(
            f"ذخیره GitHub ناموفق: HTTP {response.status_code}"
        )

    return response.json()["content"]["sha"]


def load_session():
    try:
        raw, sha = read_store()

        ss.original_data = copy.deepcopy(raw)
        ss.data_v2 = migrate(raw)
        ss.store_sha = sha
        ss.store_digest = digest(raw)
        ss.pop("save_error", None)
        ss.pop("pending_data", None)

    except Exception as exc:
        st.error("بارگذاری فایل مالی ناموفق بود.")
        st.error(str(exc))

        st.warning(
            "برای جلوگیری از حذف اطلاعات، برنامه فایل خالی ایجاد نکرد."
        )

        if st.button("تلاش مجدد"):
            st.rerun()

        st.stop()


def sync_gold(data):
    for fund in data["gold_funds"]:
        for r in fund["records"]:
            rate = rate_at(data, record_day(r))

            if rate is not None:
                r["usd_rate_used"] = rate
            else:
                r["usd_rate_used"] = None


def commit(candidate):
    if not ALLOW_WRITE:
        st.error(
            "حالت فقط‌خواندنی فعال است. "
            "برای ذخیره ALLOW_WRITE را true کنید."
        )
        st.stop()

    if ss.get("pending_data") is not None:
        st.error("ابتدا وضعیت ذخیره قبلی را تعیین تکلیف کنید.")
        st.stop()

    candidate = copy.deepcopy(candidate)

    try:
        candidate = migrate(candidate)
        sync_gold(candidate)

        candidate["last_saved"] = now().isoformat()

        candidate["last_saved_jalali"] = (
            jalali(today()) + " - " + now().strftime("%H:%M")
        )

        ss.pending_data = candidate

        new_sha = write_store(candidate, ss.store_sha)

        verified, verified_sha = read_store()

        if (
            verified_sha != new_sha
            or digest(verified) != digest(candidate)
        ):
            raise RuntimeError(
                "درخواست ذخیره ارسال شد ولی تأیید کامل انجام نشد."
            )

        ss.store_sha = verified_sha
        ss.store_digest = digest(verified)
        ss.original_data = copy.deepcopy(verified)
        ss.data_v2 = migrate(verified)
        ss.pop("pending_data", None)
        ss.pop("save_error", None)

        ss.save_success = True

    except Exception as exc:
        ss.save_error = str(exc)

    st.rerun()


if "data_v2" not in ss:
    load_session()

data = copy.deepcopy(ss.data_v2)

settings = data["settings"]

inject_app(data)

dark = settings.get("dark_mode", False)

st.markdown(
    """
    <style>
    [data-testid="stMetric"] {
        border:1px solid rgba(127,127,127,0.22);
        padding:13px;
        border-radius:14px;
        margin-bottom:8px;
    }
    [data-testid="stMetricValue"] {
        font-size:1.28rem !important;
        direction:ltr;
        text-align:right;
        white-space:normal;
        overflow-wrap:anywhere;
    }
    .stButton button {
        border-radius:10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# 06 - CHARTS
# ============================================================

def show_chart(fig, height=390):
    fig.update_layout(
        height=height,
        template="plotly_dark" if dark else "plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hovermode="x unified",
        font={
            "family": "Vazirmatn, Tahoma",
            "size": 12,
        },
        margin={"t": 35, "b": 45, "l": 20, "r": 20},
        legend={
            "orientation": "h",
            "y": -0.22,
            "x": 0.5,
            "xanchor": "center",
        },
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
    )


def line_chart(df, columns, title=""):
    if df.empty:
        return

    fig = go.Figure()

    for key, label in columns.items():
        if key not in df.columns:
            continue

        fig.add_trace(go.Scatter(
            x=[jalali(x) for x in df.index],
            y=df[key],
            mode="lines+markers",
            name=label,
            connectgaps=False,
        ))

    fig.update_layout(title=title)
    show_chart(fig)


# ============================================================
# 07 - PORTFOLIO ENGINE
# ============================================================

def all_dates(data):
    dates = set()

    for item in get_instruments(data).values():
        for r in item["records"]:
            dates.add(record_day(r))

    for key in [
        "usd_rates",
        "cash_flows",
        "liabilities",
        "liability_payments",
    ]:
        for row in data[key]:
            dates.add(record_day(row))

    return sorted(d for d in dates if d)


def debt_balance(data, debt, day):
    if debt["date"] > day:
        return 0.0

    paid = sum(
        num(p["amount"])
        for p in data["liability_payments"]
        if p["liability_id"] == debt["id"]
        and p["date"] <= day
    )

    return max(0.0, num(debt["amount"]) - paid)


def portfolio_at(data, day):
    rate = rate_at(data, day)

    rows = []

    gross = 0.0
    complete = True

    for key, item in get_instruments(data).items():
        rec = latest(item["records"], day)

        if not rec:
            continue

        qty = last_quantity(item["records"], day)
        price = num(rec["unit_price"])
        native = qty * price
        currency = instrument_currency(key, item)

        if currency == "USD":
            value = native * rate if rate else (
                0.0 if native == 0 else None
            )
        else:
            value = native

        if value is None:
            complete = False
        else:
            gross += value

        rows.append({
            "key": key,
            "name": item["name"],
            "currency": currency,
            "quantity": qty,
            "price": price,
            "value_irr": value,
            "value_usd": divide(value, rate),
            "date": record_day(rec),
        })

    debt = sum(
        debt_balance(data, d, day)
        for d in data["liabilities"]
    )

    if not complete:
        gross = None

    net = gross - debt if gross is not None else None

    return {
        "date": day,
        "rate": rate,
        "gross": gross,
        "debt": debt,
        "net": net,
        "usd": divide(net, rate),
        "rows": rows,
    }


def external_flow(data, day):
    return sum(
        num(row["amount"]) * (
            1 if row["type"] == "IN" else -1
        )
        for row in data["cash_flows"]
        if row["date"] == day
    )


def timeline(data):
    rows = []

    for day in all_dates(data):
        result = portfolio_at(data, day)

        rows.append({
            "date": day,
            "gross": result["gross"],
            "debt": result["debt"],
            "net": result["net"],
            "usd": result["usd"],
            "rate": result["rate"],
            "flow": external_flow(data, day),
        })

    if not rows:
        return pd.DataFrame()

    return pd.DataFrame(rows).set_index("date").sort_index()


def observed_prices(data, key):
    if key == "usd":
        records = sorted_records(data["usd_rates"])

        prices = {
            record_day(r): num(r["rate"])
            for r in records
        }

    else:
        item = get_instruments(data).get(key)

        if not item:
            return pd.Series(dtype=float)

        prices = {
            record_day(r): num(r["unit_price"])
            for r in sorted_records(item["records"])
        }

    return pd.Series(prices, dtype=float).sort_index()


def price_series(data, key, dates=None):
    observed = observed_prices(data, key)

    if observed.empty:
        return observed

    if dates is None:
        dates = list(observed.index)

    index = sorted(set(dates) | set(observed.index))

    result = observed.reindex(index).ffill().reindex(dates)

    if key != "usd":
        item = get_instruments(data)[key]

        if instrument_currency(key, item) == "USD":
            fx = observed_prices(data, "usd")

            fx_index = sorted(set(index) | set(fx.index))

            rates = fx.reindex(fx_index).ffill().reindex(dates)

            result = result * rates

    return result


def price_on(data, key, day):
    values = price_series(data, key, [day])

    if values.empty or pd.isna(values.iloc[0]):
        return None

    return float(values.iloc[0])


def source_day(data, key, day):
    observed = observed_prices(data, key)

    observed = observed[observed.index <= day]

    return observed.index[-1] if not observed.empty else None


def latest_ounce(data, day):
    rows = []

    for fund in data["gold_funds"]:
        rows.extend([
            r for r in fund["records"]
            if record_day(r) <= day
            and num(r.get("ounce_price_usd")) > 0
        ])

    r = latest(rows)

    return num(r["ounce_price_usd"]) if r else None


# ============================================================
# 08 - FINANCIAL PERFORMANCE
# ============================================================

def performance_frame(data, currency="IRR"):
    df = timeline(data)

    if df.empty:
        return df

    if currency == "USD":
        df["wealth"] = df["usd"]
        df["cash"] = df["flow"] / df["rate"]
    else:
        df["wealth"] = df["net"]
        df["cash"] = df["flow"]

    return df


def twr_series(df):
    if len(df) < 2:
        return None

    if df[["wealth", "cash"]].isna().any().any():
        return None

    previous = df["wealth"].shift(1)

    if (previous.iloc[1:] <= 0).any():
        return None

    returns = (
        (df["wealth"] - df["cash"]) / previous - 1
    )

    returns.iloc[0] = 0.0

    if (returns < -1).any():
        return None

    return (1 + returns).cumprod()


def xirr(flows):
    grouped = {}

    for day, amount in flows:
        grouped[day] = grouped.get(day, 0.0) + amount

    values = sorted(
        (date.fromisoformat(d), v)
        for d, v in grouped.items()
        if v != 0
    )

    if len(values) < 2:
        return None

    if not any(v < 0 for _, v in values):
        return None

    if not any(v > 0 for _, v in values):
        return None

    first = values[0][0]

    def npv(rate):
        try:
            return sum(
                amount / (
                    (1 + rate) ** ((day - first).days / 365.0)
                )
                for day, amount in values
            )
        except (OverflowError, ZeroDivisionError):
            return float("nan")

    grid = [
        -0.9999, -0.99, -0.95, -0.90, -0.80,
        -0.60, -0.40, -0.20, -0.10,
        0, 0.05, 0.10, 0.20, 0.30, 0.50,
        1, 2, 5, 10, 25, 50, 100, 500,
        1000, 10000, 100000,
    ]

    roots = []

    for lo, hi in zip(grid[:-1], grid[1:]):
        a, b = npv(lo), npv(hi)

        if not math.isfinite(a) or not math.isfinite(b):
            continue

        if a == 0:
            roots.append(lo)
            continue

        if a * b > 0:
            continue

        for _ in range(110):
            mid = (lo + hi) / 2
            c = npv(mid)

            if not math.isfinite(c):
                break

            if abs(c) < 0.000001:
                lo = hi = mid
                break

            if a * c <= 0:
                hi = mid
                b = c
            else:
                lo = mid
                a = c

        roots.append((lo + hi) / 2)

    roots = sorted(set(round(x, 9) for x in roots))

    return roots[0] if len(roots) == 1 else None


def investor_xirr(df):
    if len(df) < 2:
        return None

    if df[["wealth", "cash"]].isna().any().any():
        return None

    if df["wealth"].iloc[0] <= 0:
        return None

    flows = [
        (df.index[0], -float(df["wealth"].iloc[0]))
    ]

    for day, row in df.iloc[1:].iterrows():
        if row["cash"] != 0:
            flows.append((day, -float(row["cash"])))

    flows.append((
        df.index[-1],
        float(df["wealth"].iloc[-1]),
    ))

    return xirr(flows)


# ============================================================
# 09 - SMART MONEY
# ============================================================

def flow_frame(data, key):
    obj = get_instruments(data)[key]
    currency = instrument_currency(key, obj)

    by_day = {}

    for r in sorted_records(obj["records"]):
        if r.get("money_inflow_milliard_rial") is None:
            continue

        day = record_day(r)

        net = num(r["money_inflow_milliard_rial"])
        trading = num(r.get("trading_value_rial"))
        shares = num(r.get("shares_traded"))

        method = "واقعی"

        if trading <= 0:
            method = "تخمینی"
            price = num(r["unit_price"])

            if currency == "USD":
                fx = rate_at(data, day)

                if not fx:
                    continue

                price *= fx

            trading = price * shares

        if trading <= 0:
            continue

        by_day[day] = {
            "date": day,
            "price": num(r["unit_price"]),
            "net": net,
            "volume": shares,
            "trading": trading,
            "method": method,
            "flow_pct": 100 * net * 1e9 / trading,
        }

    if not by_day:
        return pd.DataFrame()

    df = pd.DataFrame(
        list(by_day.values())
    ).set_index("date").sort_index()

    span = max(1, int(settings.get("smo_span", 3)))

    df["smo"] = df["flow_pct"].ewm(
        span=span,
        adjust=False,
    ).mean()

    df["csmo"] = df["flow_pct"].cumsum()
    df["cumulative"] = df["net"].cumsum()

    mean = df["flow_pct"].rolling(20).mean()

    sd = df["flow_pct"].rolling(20).std(ddof=0)

    df["z"] = (df["flow_pct"] - mean) / sd.where(sd > 0)

    df["divergence"] = ""

    lows = []
    highs = []

    prices = df["price"].tolist()
    values = df["smo"].tolist()

    for i in range(2, len(df) - 2):
        window = prices[i - 2:i + 3]

        if prices[i] == min(window) and window.count(prices[i]) == 1:
            if lows:
                j = lows[-1]

                if prices[i] < prices[j] and values[i] > values[j]:
                    df.loc[df.index[i + 2], "divergence"] = (
                        "واگرایی صعودی تأییدشده"
                    )

            lows.append(i)

        if prices[i] == max(window) and window.count(prices[i]) == 1:
            if highs:
                j = highs[-1]

                if prices[i] > prices[j] and values[i] < values[j]:
                    df.loc[df.index[i + 2], "divergence"] = (
                        "واگرایی نزولی تأییدشده"
                    )

            highs.append(i)

    return df


def render_flow(data, key):
    df = flow_frame(data, key)

    st.subheader("🧠 تحلیل جریان پول")

    if df.empty:
        st.info("هنوز داده معتبر جریان پول وجود ندارد.")
        return

    last = df.iloc[-1]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("جریان خام", pct(last["flow_pct"]))
    c2.metric("SMO", fmt(last["smo"]))
    c3.metric("خالص میلیارد ریال", fmt(last["net"]))
    c4.metric("تجمعی میلیارد ریال", fmt(last["cumulative"]))

    if len(df) < 5:
        st.warning(
            "داده بسیار محدود است؛ نتایج فقط توصیفی هستند."
        )
    elif len(df) < 20:
        st.info("تعداد مشاهدات برای تحلیل آماری محدود است.")
    elif len(df) < 60:
        st.info("تحلیل آماری اولیه؛ قدرت پیش‌بینی تأیید نشده است.")
    else:
        st.caption("امکان بررسی آماری گسترده‌تر وجود دارد.")

    if (df["flow_pct"].abs() > 105).any():
        st.warning(
            "حداقل یک نسبت جریان پول بیش از ۱۰۵ درصد است. "
            "واحد مبلغ و ارزش معاملات را بررسی کنید."
        )

    threshold = num(settings.get("smo_threshold"), 30)

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=[jalali(d) for d in df.index],
        y=df["flow_pct"],
        name="جریان خام",
        marker_color=[
            "#10b981" if x >= 0 else "#ef4444"
            for x in df["flow_pct"]
        ],
        opacity=0.6,
    ))

    fig.add_trace(go.Scatter(
        x=[jalali(d) for d in df.index],
        y=df["smo"],
        name="SMO",
        mode="lines+markers",
        line={"color": "#8b5cf6", "width": 3},
    ))

    fig.add_hline(y=0, line_color="#888888")
    fig.add_hline(y=threshold, line_dash="dash")
    fig.add_hline(y=-threshold, line_dash="dash")

    show_chart(fig)

    line_chart(
        df,
        {"cumulative": "ورود و خروج تجمعی، میلیارد ریال"},
    )

    if len(df) >= 20:
        line_chart(df, {"z": "Z-Score جریان پول"})

    display = df.copy().reset_index()
    display["date"] = display["date"].map(jalali)

    display = display.rename(columns={
        "date": "تاریخ",
        "price": "قیمت",
        "net": "خالص میلیارد",
        "volume": "حجم",
        "trading": "ارزش معاملات",
        "method": "نوع محاسبه",
        "flow_pct": "جریان درصد",
        "cumulative": "تجمعی میلیارد",
        "divergence": "واگرایی",
    })

    with st.expander("جزئیات جریان پول"):
        table(display.iloc[::-1])

    st.caption(
        "CSMO جمع درصدهاست و با مبلغ واقعی تجمعی تفاوت دارد. "
        "واگرایی پس از دو مشاهده بعدی تأیید می‌شود."
    )


# ============================================================
# 10 - RECORD MANAGEMENT
# ============================================================

def flow_inputs(prefix, record):
    current = record.get("money_inflow_milliard_rial")

    direction = st.selectbox(
        "جریان پول",
        ["بدون داده", "ورود", "خروج", "خنثی"],
        index=(
            0 if current is None
            else 1 if num(current) > 0
            else 2 if num(current) < 0
            else 3
        ),
        key=prefix + "_direction",
    )

    amount = number(
        "مبلغ جریان پول، میلیارد ریال",
        prefix + "_flow",
        abs(num(current)),
    )

    shares = money(
        "حجم معاملات بازار",
        prefix + "_shares",
        num(record.get("shares_traded")),
    )

    trading = money(
        "ارزش واقعی معاملات، ریال (اختیاری)",
        prefix + "_trading",
        num(record.get("trading_value_rial")),
    )

    if direction == "بدون داده":
        signed = None
    elif direction == "خنثی":
        signed = 0.0
    else:
        signed = amount * (1 if direction == "ورود" else -1)

    return signed, shares, trading


def render_record_editor(data, key):
    obj = get_instruments(data)[key]
    records = obj["records"]

    is_gold = key.startswith("gold:")
    currency = instrument_currency(key, obj)

    options = {"new": "➕ رکورد جدید"}

    for r in reversed(sorted_records(records)):
        options[r["id"]] = (
            jalali(record_day(r))
            + " | "
            + fmt(r["unit_price"], 4)
            + " | "
            + r["id"][-6:]
        )

    selected_id = st.selectbox(
        "افزودن یا ویرایش رکورد",
        list(options),
        format_func=options.get,
        key="record_choice_" + key,
    )

    old = next(
        (r for r in records if r["id"] == selected_id),
        {},
    )

    prefix = "record_" + key + "_" + selected_id

    with st.form(prefix, clear_on_submit=False):
        day_text = date_field(
            "تاریخ شمسی",
            prefix + "_day",
            record_day(old) if old else today(),
        )

        price = number(
            "قیمت واحد " + currency,
            prefix + "_price",
            num(old.get("unit_price")),
        )

        has_quantity = st.checkbox(
            "ثبت تعداد موجودی",
            value=(
                old.get("quantity") is not None
                if old
                else not is_gold
                or any(r.get("quantity") is not None for r in records)
            ),
            key=prefix + "_has_quantity",
        )

        quantity = number(
            "تعداد موجودی",
            prefix + "_quantity",
            num(
                old.get("quantity"),
                last_quantity(records),
            ),
        )

        if is_gold:
            ounce = number(
                "قیمت اونس جهانی به دلار",
                prefix + "_ounce",
                num(old.get("ounce_price_usd")),
            )

            nav = money(
                "NAV هر واحد، ریال (اختیاری)",
                prefix + "_nav",
                num(old.get("nav")),
            )

        note = st.text_input(
            "یادداشت",
            value=old.get("note", "") or "",
            key=prefix + "_note",
        )

        st.markdown("**اطلاعات اختیاری جریان پول**")

        signed, shares, trading = flow_inputs(prefix, old)

        submitted = st.form_submit_button(
            "💾 ذخیره رکورد",
            use_container_width=True,
        )

    if submitted:
        day = check_day(day_text)

        require(price > 0, "قیمت باید مثبت باشد.")

        if signed is not None:
            require(
                shares > 0 or trading > 0,
                "حجم یا ارزش معاملات را وارد کنید.",
            )

        r = copy.deepcopy(old)

        r["id"] = old.get("id") or uid()

        old_stamp = old.get("date_gregorian", "")

        r["date_gregorian"] = (
            day + old_stamp[10:]
            if len(old_stamp) > 10
            else stamp(day)
        )

        r["date_jalali"] = jalali(day)
        r["unit_price"] = price
        r["note"] = note.strip()

        if has_quantity:
            r["quantity"] = quantity
        else:
            r.pop("quantity", None)

        r["money_inflow_milliard_rial"] = signed
        r["shares_traded"] = shares or None
        r["trading_value_rial"] = trading or None

        if is_gold:
            require(ounce > 0, "قیمت اونس را وارد کنید.")

            r["ounce_price_usd"] = ounce
            r["nav"] = nav or None
            r["usd_rate_used"] = rate_at(data, day)

        if old:
            index = next(
                i for i, row in enumerate(records)
                if row["id"] == selected_id
            )

            records[index] = r

        else:
            records.append(r)

        commit(data)

    if old:
        confirm = st.checkbox(
            "حذف این رکورد را تأیید می‌کنم",
            key=prefix + "_confirm",
        )

        if st.button(
            "🗑️ حذف رکورد",
            disabled=not confirm,
            key=prefix + "_delete",
        ):
            obj["records"] = [
                r for r in records
                if r["id"] != selected_id
            ]

            commit(data)


def render_history(data, key):
    obj = get_instruments(data)[key]
    rows = []

    for r in reversed(sorted_records(obj["records"])):
        qty = r.get("quantity")
        price = num(r["unit_price"])

        row = {
            "تاریخ": jalali(record_day(r)),
            "قیمت": price,
            "تعداد": qty,
            "ارزش": num(qty) * price if qty is not None else None,
            "جریان میلیارد": r.get("money_inflow_milliard_rial"),
            "حجم بازار": r.get("shares_traded"),
            "ارزش معاملات": r.get("trading_value_rial"),
            "یادداشت": r.get("note", ""),
        }

        if key.startswith("gold:"):
            row["اونس"] = r.get("ounce_price_usd")
            row["نرخ دلار"] = rate_at(data, record_day(r))
            row["NAV"] = r.get("nav")

        rows.append(row)

    table(rows)


# ============================================================
# 11 - GOLD ANALYTICS
# ============================================================

def gold_analytics(data, key):
    fund = get_instruments(data)[key]

    rows = {}

    for r in sorted_records(fund["records"]):
        day = record_day(r)

        fx = rate_at(data, day)
        price = num(r["unit_price"])
        ounce = num(r.get("ounce_price_usd"))
        nav = num(r.get("nav"))

        usd = divide(price, fx)

        mg = (
            price * 31.1034768 * 1000 / (fx * ounce)
            if fx and ounce > 0
            else None
        )

        rows[day] = {
            "price": price,
            "fx": fx,
            "ounce": ounce if ounce > 0 else None,
            "usd": usd,
            "mg": mg,
            "units_ounce": (
                fx * ounce / price
                if fx and ounce > 0
                else None
            ),
            "premium": change(nav, price) if nav > 0 else None,
        }

    if not rows:
        return pd.DataFrame()

    return pd.DataFrame.from_dict(
        rows, orient="index"
    ).sort_index()


def gold_calculator(data, key, last_price):
    fx = rate_at(data, "9999-12-31")

    if not fx:
        st.warning("نرخ دلار ثبت نشده است.")
        return

    with st.expander("🧮 ماشین‌حساب جابه‌جایی دلاری"):
        units = number("تعداد واحد", "gc_units_" + key, 1000)
        sell = money("قیمت فروش صندوق", "gc_sell_" + key, last_price)

        current_fx = money(
            "نرخ فعلی دلار",
            "gc_current_" + key,
            fx,
        )

        future_fx = money(
            "نرخ آینده دلار",
            "gc_future_" + key,
            fx,
        )

        rebuy = money(
            "قیمت خرید مجدد صندوق",
            "gc_rebuy_" + key,
            last_price,
        )

        sell_fee = st.number_input(
            "کارمزد فروش درصد",
            0.0, 99.0, 0.5,
            key="gc_sf_" + key,
        ) / 100

        buy_fee = st.number_input(
            "کارمزد خرید درصد",
            0.0, 99.0, 0.5,
            key="gc_bf_" + key,
        ) / 100

        spread = st.number_input(
            "اسپرد دلار هر طرف، درصد",
            0.0, 99.0, 1.0,
            key="gc_sp_" + key,
        ) / 100

        if min(units, sell, current_fx, future_fx, rebuy) > 0:
            net_irr = units * sell * (1 - sell_fee)

            dollars = net_irr / (current_fx * (1 + spread))

            irr_back = dollars * future_fx * (1 - spread)

            new_units = irr_back / (rebuy * (1 + buy_fee))

            difference = new_units - units

            breakeven = irr_back / (units * (1 + buy_fee))

            c1, c2, c3 = st.columns(3)

            c1.metric("دلار خریداری‌شده", fmt(dollars, 4))

            c2.metric(
                "واحد قابل بازخرید",
                fmt(new_units, 4),
                delta=fmt(difference, 4),
            )

            c3.metric(
                "قیمت سربه‌سر",
                fmt(breakeven, 0),
            )

            st.metric(
                "تغییر تعداد واحدها",
                pct(change(units, new_units)),
            )

            st.caption(
                "نتیجه یک سناریو است. "
                "امکان خرید واحد کسری فرض شده است."
            )


def render_gold(data, key):
    df = gold_analytics(data, key)

    if df.empty:
        return

    last = df.iloc[-1]

    st.subheader("🥇 تحلیل ارزش صندوق")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("قیمت ریالی", fmt(last["price"], 0))
    c2.metric("معادل دلاری", fmt(last["usd"], 6))
    c3.metric("میلی‌گرم معادل", fmt(last["mg"], 4))
    c4.metric("حباب نسبت به NAV", pct(last["premium"]))

    st.caption(
        "میلی‌گرم معادل، ارزش بازار صندوق بر حسب طلای جهانی است؛ "
        "مقدار واقعی پشتوانه صندوق نیست."
    )

    valid = df.dropna(subset=["price", "usd", "ounce", "fx"])

    if len(valid) >= 2:
        first = valid.iloc[0]
        end = valid.iloc[-1]

        fx_return = change(first["fx"], end["fx"])
        ounce_return = change(first["ounce"], end["ounce"])

        theoretical = (
            (1 + fx_return / 100)
            * (1 + ounce_return / 100)
            - 1
        ) * 100

        actual = change(first["price"], end["price"])

        c1, c2, c3, c4 = st.columns(4)

        c1.metric("بازده دلار", pct(fx_return))
        c2.metric("بازده اونس", pct(ounce_return))
        c3.metric("بازده نظری طلا", pct(theoretical))
        c4.metric("بازده صندوق", pct(actual))

        st.metric(
            "بازده دلاری از شروع رصد معتبر",
            pct(change(first["usd"], end["usd"])),
        )

        positive_days = sorted(
            record_day(r)
            for r in get_instruments(data)[key]["records"]
            if num(r.get("quantity")) > 0
        )

        if positive_days:
            first_held = positive_days[0]

            if first_held in valid.index:
                first_price = valid.loc[first_held, "usd"]

                st.metric(
                    "تغییر قیمت دلاری از اولین موجودی مثبت",
                    pct(change(first_price, end["usd"])),
                )

                st.caption(
                    "اولین موجودی مثبت: " + jalali(first_held)
                    + "؛ این معیار لزوماً بازده واقعی خرید نیست."
                )

        normalized = valid[
            ["price", "usd", "ounce", "fx"]
        ].copy()

        normalized = normalized.div(normalized.iloc[0]) * 100

        line_chart(normalized, {
            "price": "قیمت ریالی",
            "usd": "قیمت دلاری",
            "ounce": "اونس",
            "fx": "دلار",
        }, "مقایسه شاخص‌ها با پایه ۱۰۰")

    gold_calculator(data, key, last["price"])

    with st.expander("جزئیات تحلیل صندوق"):
        details = df.reset_index()
        details["index"] = details["index"].map(jalali)

        table(details.rename(columns={
            "index": "تاریخ",
            "price": "قیمت ریالی",
            "fx": "دلار",
            "ounce": "اونس",
            "usd": "معادل دلاری",
            "mg": "میلی‌گرم",
            "units_ounce": "واحد یک اونس",
            "premium": "حباب درصد",
        }).iloc[::-1])


# ============================================================
# 12 - ASSET PAGE
# ============================================================

def render_asset(data, key):
    obj = get_instruments(data)[key]

    st.header(obj["name"])

    current = latest(obj["records"])

    if current:
        qty = last_quantity(obj["records"])
        price = num(current["unit_price"])

        day = max(all_dates(data))
        value = price_on(data, key, day)
        fx = rate_at(data, day)

        irr = value * qty if value is not None else None

        c1, c2, c3, c4 = st.columns(4)

        c1.metric("تعداد", fmt(qty, 6))
        c2.metric("قیمت واحد", fmt(price, 6))
        c3.metric("ارزش تومان", fmt(divide(irr, 10), 0))
        c4.metric("ارزش دلار", fmt(divide(irr, fx)))

        st.caption("آخرین قیمت: " + jalali(record_day(current)))

    with st.expander(
        "➕ ثبت، ویرایش یا حذف رکورد",
        expanded=not bool(current),
    ):
        render_record_editor(data, key)

    observed = observed_prices(data, key)

    if not observed.empty:
        line_chart(
            observed.to_frame("price"),
            {"price": "قیمت واحد"},
        )

    if key.startswith("gold:"):
        render_gold(data, key)

    render_flow(data, key)

    st.subheader("📋 تاریخچه")
    render_history(data, key)


# ============================================================
# 13 - OVERVIEW
# ============================================================

def render_overview(data):
    st.header("💎 نمای کلی ثروت")

    dates = all_dates(data)

    if not dates:
        st.info("ابتدا اطلاعات دارایی‌ها را ثبت کنید.")
        return

    day = st.selectbox(
        "تاریخ ارزش‌گذاری",
        list(reversed(dates)),
        format_func=jalali,
        key="overview_day",
    )

    result = portfolio_at(data, day)

    gross = result["gross"]
    debt = result["debt"]
    net = result["net"]
    usd = result["usd"]
    rate = result["rate"]

    if day > today():
        st.warning("تاریخ انتخاب‌شده بعد از تاریخ امروز است.")

    if gross is None:
        st.warning(
            "به دلیل نبود نرخ ارز، ارزش کل قابل محاسبه نیست."
        )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "دارایی ناخالص، تومان",
        fmt(divide(gross, 10), 0),
    )

    c2.metric(
        "بدهی ثبت‌شده، تومان",
        fmt(debt / 10, 0),
    )

    c3.metric(
        "خالص ثروت، تومان",
        fmt(divide(net, 10), 0),
    )

    ounce = latest_ounce(data, day)

    grams = (
        usd * 31.1034768 / ounce
        if usd is not None and ounce
        else None
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("خالص ثروت دلاری", fmt(usd))
    c2.metric("معادل طلای خالص، گرم", fmt(grams, 3))
    c3.metric("نرخ دلار، ریال", fmt(rate, 0))

    if not data["liabilities"]:
        st.caption(
            "بدهی ثبت نشده است؛ خالص ثروت با فرض نبود بدهی محاسبه شده."
        )

    rows = []

    for r in result["rows"]:
        weight = divide(r["value_irr"], gross)

        age = (
            date.fromisoformat(day)
            - date.fromisoformat(r["date"])
        ).days

        rows.append({
            "دارایی": r["name"],
            "تعداد": r["quantity"],
            "قیمت": r["price"],
            "ارز": r["currency"],
            "ارزش تومان": divide(r["value_irr"], 10),
            "ارزش دلار": r["value_usd"],
            "وزن درصد": weight * 100 if weight is not None else None,
            "آخرین قیمت": jalali(r["date"]),
            "عمر قیمت، روز": age,
        })

        if (
            r["quantity"] > 0
            and age > int(settings.get("stale_days", 5))
        ):
            st.warning(
                f"قیمت {r['name']} مربوط به {age} روز قبل است."
            )

    if rows:
        df = pd.DataFrame(rows)

        pie = df[df["ارزش تومان"].fillna(0) > 0]

        if not pie.empty and gross is not None:
            fig = px.pie(
                pie,
                names="دارایی",
                values="ارزش تومان",
                hole=0.58,
                color_discrete_sequence=px.colors.qualitative.Set2,
            )

            show_chart(fig, 430)

        table(df)

    hist = timeline(data)

    if not hist.empty:
        hist = hist.loc[:day]

    if len(hist) >= 2:
        st.subheader("📈 روند ثروت")

        hist["toman"] = hist["net"] / 10

        line_chart(
            hist,
            {"toman": "خالص ثروت، تومان"},
        )

        line_chart(
            hist,
            {"usd": "خالص ثروت، دلار"},
        )

        period_rows = []

        for days_count in [1, 7, 30, 90, 365]:
            cutoff = (
                date.fromisoformat(day)
                - timedelta(days=days_count)
            ).isoformat()

            previous = hist[hist.index <= cutoff]

            if previous.empty:
                continue

            old = previous.iloc[-1]

            period_rows.append({
                "بازه": f"{days_count} روز",
                "تاریخ مبنا": jalali(previous.index[-1]),
                "تغییر ریالی درصد": change(old["net"], net),
                "تغییر دلاری درصد": change(old["usd"], usd),
            })

        if period_rows:
            table(period_rows)

        st.caption(
            "تغییر ثروت شامل اثر واریز و برداشت نیز هست. "
            "برای بازده سرمایه‌گذاری صفحه ارزیابی عملکرد را ببینید."
        )


# ============================================================
# 14 - ASSET MANAGEMENT
# ============================================================

def render_asset_management(data):
    st.header("💼 مدیریت دارایی‌ها")

    with st.form("new_asset_form_v2"):
        name = st.text_input("نام دارایی")
        currency = st.selectbox("ارز", ["IRR", "USD"])
        emoji = st.text_input("ایموجی", value="📁", max_chars=8)

        color = st.color_picker("رنگ", "#3b82f6")

        day_text = date_field("تاریخ اولیه", "asset_init_day")

        quantity = number("تعداد اولیه", "asset_init_qty")
        price = number("قیمت اولیه", "asset_init_price")

        submit = st.form_submit_button("ایجاد دارایی")

    if submit:
        require(name.strip(), "نام دارایی الزامی است.")
        day = check_day(day_text)

        require(
            quantity == 0 or price > 0,
            "برای موجودی اولیه، قیمت معتبر وارد کنید.",
        )

        records = []

        if price > 0:
            records.append({
                "id": uid(),
                "date_gregorian": stamp(day),
                "date_jalali": jalali(day),
                "quantity": quantity,
                "unit_price": price,
                "note": "موجودی اولیه",
            })

        data["assets"].append({
            "id": uid(),
            "name": name.strip(),
            "currency": currency,
            "overview_emoji": emoji,
            "icon": "fa-folder",
            "color": color,
            "created_at_gregorian": now().isoformat(),
            "created_at_jalali": jalali(today()),
            "records": records,
        })

        commit(data)

    st.subheader("دارایی‌ها و صندوق‌های موجود")

    for key, item in get_instruments(data).items():
        with st.expander(item["name"]):
            st.caption("تعداد رکورد: " + str(len(item["records"])))

            new_name = st.text_input(
                "نام",
                value=item["name"],
                key="rename_" + key,
            )

            new_emoji = st.text_input(
                "ایموجی",
                value=item.get("overview_emoji", ""),
                max_chars=8,
                key="emoji_" + key,
            )

            if st.button("ذخیره مشخصات", key="rename_btn_" + key):
                require(new_name.strip(), "نام خالی مجاز نیست.")

                item["name"] = new_name.strip()
                item["overview_emoji"] = new_emoji

                commit(data)

            linked = any(
                t["asset_id"] == key
                for t in data["transactions"]
            )

            if linked:
                st.warning("این دارایی معامله ثبت‌شده دارد و حذف نمی‌شود.")
                continue

            st.warning(
                "حذف دارایی، تمام رکوردها و جفت‌های وابسته آن را حذف می‌کند."
            )

            confirmation = st.text_input(
                "برای حذف، نام دقیق دارایی را بنویسید",
                key="confirm_asset_" + key,
            )

            if st.button(
                "حذف کامل",
                key="delete_asset_" + key,
                disabled=confirmation != item["name"],
            ):
                collection = (
                    "gold_funds" if key.startswith("gold:")
                    else "assets"
                )

                data[collection] = [
                    x for x in data[collection]
                    if x["id"] != item["id"]
                ]

                data["synthetic_pairs"] = [
                    p for p in data["synthetic_pairs"]
                    if key not in [p.get("left"), p.get("right")]
                ]

                commit(data)


def render_gold_page(data):
    st.header("🥇 صندوق‌های طلا")

    with st.expander("افزودن صندوق"):
        with st.form("new_gold_v2"):
            name = st.text_input("نام صندوق")
            emoji = st.text_input("ایموجی صندوق", value="🥇")

            submitted = st.form_submit_button("ایجاد صندوق")

        if submitted:
            require(name.strip(), "نام صندوق الزامی است.")

            data["gold_funds"].append({
                "id": uid(),
                "name": name.strip(),
                "icon": emoji[:8],
                "created_at": now().isoformat(),
                "records": [],
            })

            commit(data)

    options = {
        "gold:" + f["id"]: f["name"]
        for f in data["gold_funds"]
    }

    if options:
        key = st.selectbox(
            "صندوق",
            list(options),
            format_func=options.get,
        )

        render_asset(data, key)


# ============================================================
# 15 - USD MANAGEMENT
# ============================================================

def render_usd(data):
    st.header("💵 نرخ ارز مرجع")

    rates = data["usd_rates"]

    options = {"new": "➕ ثبت نرخ جدید"}

    for r in reversed(sorted_records(rates)):
        options[r["id"]] = (
            jalali(record_day(r))
            + " | " + fmt(r["rate"], 0)
            + " | " + r["id"][-6:]
        )

    selected = st.selectbox(
        "رکورد",
        list(options),
        format_func=options.get,
    )

    old = next(
        (r for r in rates if r["id"] == selected),
        {},
    )

    prefix = "usd_" + selected

    with st.form(prefix):
        day_text = date_field(
            "تاریخ شمسی",
            prefix + "_day",
            record_day(old) if old else today(),
        )

        rate = money(
            "نرخ به ریال",
            prefix + "_rate",
            num(old.get("rate")),
        )

        note = st.text_input(
            "منبع و توضیح",
            value=old.get("note", "") or "",
        )

        submit = st.form_submit_button("ثبت نرخ")

    if submit:
        day = check_day(day_text)
        require(rate > 0, "نرخ باید مثبت باشد.")

        row = copy.deepcopy(old)

        row.update({
            "id": old.get("id") or uid(),
            "created_at": (
                day + old["created_at"][10:]
                if old else stamp(day)
            ),
            "created_at_jalali": jalali(day),
            "rate": rate,
            "note": note.strip(),
        })

        if old:
            rates[rates.index(old)] = row
        else:
            rates.append(row)

        commit(data)

    if old:
        confirm = st.checkbox(
            "حذف نرخ و محاسبه مجدد نرخ‌های وابسته",
            key=prefix + "_confirm",
        )

        if st.button("حذف نرخ", disabled=not confirm):
            data["usd_rates"] = [
                r for r in rates if r["id"] != selected
            ]

            commit(data)

    series = observed_prices(data, "usd")

    if not series.empty:
        st.metric("آخرین نرخ", fmt(series.iloc[-1], 0))

        line_chart(
            series.to_frame("rate"),
            {"rate": "نرخ ارز، ریال"},
        )

        table([
            {
                "تاریخ": jalali(record_day(r)),
                "ریال": r["rate"],
                "تومان": num(r["rate"]) / 10,
                "منبع": r.get("note", ""),
            }
            for r in reversed(sorted_records(rates))
        ])


# ============================================================
# 16 - TRANSACTION ACCOUNTING
# ============================================================

TX_TYPES = {
    "OPENING": "موجودی افتتاحیه با بهای تمام‌شده",
    "BUY": "خرید",
    "SELL": "فروش",
    "BONUS": "سهام جایزه",
    "DIVIDEND": "سود نقدی",
}


def transaction_ledger(data, key):
    transactions = [
        t for t in data["transactions"]
        if t["asset_id"] == key
    ]

    transactions.sort(
        key=lambda t: (
            t["date"],
            t.get("created_at", ""),
        )
    )

    quantity = 0.0
    cost = 0.0
    realized = 0.0
    fees = 0.0
    dividends = 0.0

    rows = []

    for index, t in enumerate(transactions):
        q = num(t["quantity"])
        price = num(t["price"])
        fee = num(t["fee"])
        kind = t["type"]

        fees += fee
        profit = None

        if kind == "OPENING":
            if index != 0:
                raise ValueError("موجودی افتتاحیه باید اولین معامله باشد.")

            quantity = q
            cost = q * price + fee

        elif kind == "BUY":
            quantity += q
            cost += q * price + fee

        elif kind == "BONUS":
            quantity += q
            cost += fee

        elif kind == "SELL":
            if q > quantity + 0.00000001:
                raise ValueError("تعداد فروش از موجودی دفتر بیشتر است.")

            average = cost / quantity if quantity else 0.0

            profit = q * price - fee - average * q

            realized += profit

            cost -= q * average
            quantity -= q

            if abs(quantity) < 0.00000001:
                quantity = 0.0
                cost = 0.0

        elif kind == "DIVIDEND":
            dividends += price - fee

        rows.append({
            "تاریخ": jalali(t["date"]),
            "نوع": TX_TYPES[kind],
            "تعداد معامله": q,
            "قیمت یا مبلغ": price,
            "کارمزد": fee,
            "مانده": quantity,
            "میانگین خرید": divide(cost, quantity),
            "سود فروش": profit,
            "توضیح": t.get("note", ""),
        })

    return {
        "quantity": quantity,
        "cost": cost,
        "avg": divide(cost, quantity),
        "realized": realized,
        "dividends": dividends,
        "fees": fees,
        "rows": rows,
    }


def render_transactions(data):
    st.header("📒 دفتر معاملات")

    st.info(
        "دفتر معاملات مستقل از موجودی‌های روزانه است. "
        "برای جلوگیری از دوباره‌شماری، ثبت معامله به‌صورت خودکار "
        "موجودی دارایی، وجه نقد یا بدهی را تغییر نمی‌دهد."
    )

    key = choose_asset(
        data, "دارایی", "tx_asset"
    )

    obj = get_instruments(data)[key]

    currency = instrument_currency(key, obj)

    st.caption("ارز دفتر: " + currency)

    with st.form("tx_form_" + key):
        day_text = date_field("تاریخ معامله", "tx_day_" + key)

        kind = st.selectbox(
            "نوع عملیات",
            list(TX_TYPES),
            format_func=TX_TYPES.get,
        )

        q = number("تعداد", "tx_qty_" + key)

        price = number(
            "قیمت اجرا یا کل مبلغ سود نقدی",
            "tx_price_" + key,
        )

        fee = number(
            "کارمزد به ارز دارایی",
            "tx_fee_" + key,
        )

        financing = st.selectbox(
            "تأمین مالی",
            ["نقدی", "اعتباری"],
        )

        note = st.text_input("توضیحات معامله")

        submit = st.form_submit_button("ذخیره معامله")

    if submit:
        day = check_day(day_text)

        if kind != "DIVIDEND":
            require(q > 0, "تعداد معامله باید مثبت باشد.")

        if kind != "BONUS":
            require(price > 0, "قیمت یا مبلغ باید مثبت باشد.")

        data["transactions"].append({
            "id": uid(),
            "asset_id": key,
            "date": day,
            "type": kind,
            "quantity": 0 if kind == "DIVIDEND" else q,
            "price": 0 if kind == "BONUS" else price,
            "fee": fee,
            "currency": currency,
            "financing": financing,
            "note": note,
            "created_at": now().isoformat(),
        })

        try:
            transaction_ledger(data, key)
        except ValueError as exc:
            st.error(str(exc))
            st.stop()

        commit(data)

    try:
        ledger = transaction_ledger(data, key)
    except ValueError as exc:
        st.error(str(exc))
        return

    price_record = latest(obj["records"])

    market_price = (
        num(price_record["unit_price"])
        if price_record else None
    )

    unrealized = (
        ledger["quantity"] * market_price - ledger["cost"]
        if market_price is not None else None
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("موجودی دفتر", fmt(ledger["quantity"], 6))
    c2.metric("میانگین بهای خرید", fmt(ledger["avg"], 6))
    c3.metric("بهای تمام‌شده", fmt(ledger["cost"]))

    c1, c2, c3 = st.columns(3)

    c1.metric("سود تحقق‌یافته", fmt(ledger["realized"]))
    c2.metric("سود تحقق‌نیافته", fmt(unrealized))
    c3.metric("سود نقدی خالص", fmt(ledger["dividends"]))

    st.metric("مجموع کارمزد", fmt(ledger["fees"]))

    snapshot_qty = last_quantity(obj["records"])

    if abs(snapshot_qty - ledger["quantity"]) > 0.000001:
        st.warning(
            "موجودی دفتر با آخرین موجودی ثبت‌شده متفاوت است. "
            "موجودی روزانه: " + fmt(snapshot_qty, 6)
        )

    table(ledger["rows"])

    txs = [
        t for t in data["transactions"]
        if t["asset_id"] == key
    ]

    if txs:
        options = {
            t["id"]: (
                jalali(t["date"])
                + " | " + TX_TYPES[t["type"]]
                + " | " + fmt(t["quantity"])
                + " | " + t["id"][-6:]
            )
            for t in txs
        }

        with st.expander("حذف ثبت اشتباه"):
            selected = st.selectbox(
                "معامله",
                list(options),
                format_func=options.get,
            )

            confirm = st.checkbox(
                "تأیید حذف معامله",
                key="tx_del_confirm_" + selected,
            )

            if st.button("حذف معامله", disabled=not confirm):
                data["transactions"] = [
                    t for t in data["transactions"]
                    if t["id"] != selected
                ]

                try:
                    transaction_ledger(data, key)
                except ValueError as exc:
                    st.error(str(exc))
                    st.stop()

                commit(data)


# ============================================================
# 17 - CASH FLOWS
# ============================================================

def render_cash(data):
    st.header("💳 جریان نقدی خارجی")

    st.info(
        "فقط ورود سرمایه جدید از خارج سبد یا برداشت از سبد را ثبت کنید. "
        "فروش وبملت و خرید عیار جریان خارجی نیست. "
        "مانده وجه نقد نیز باید در صفحه دارایی مربوطه به‌روزرسانی شود."
    )

    with st.form("cash_form"):
        day_text = date_field("تاریخ", "cash_day")

        kind = st.selectbox(
            "نوع",
            ["IN", "OUT"],
            format_func=lambda x: "واریز" if x == "IN" else "برداشت",
        )

        amount = money("مبلغ ریال", "cash_amount")
        note = st.text_input("توضیحات")

        submitted = st.form_submit_button("ثبت جریان نقدی")

    if submitted:
        day = check_day(day_text)
        require(amount > 0, "مبلغ باید مثبت باشد.")

        data["cash_flows"].append({
            "id": uid(),
            "type": kind,
            "date": day,
            "amount": amount,
            "note": note,
        })

        commit(data)

    total_in = sum(
        num(r["amount"])
        for r in data["cash_flows"]
        if r["type"] == "IN"
    )

    total_out = sum(
        num(r["amount"])
        for r in data["cash_flows"]
        if r["type"] == "OUT"
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("واریز ریال", fmt(total_in, 0))
    c2.metric("برداشت ریال", fmt(total_out, 0))
    c3.metric("خالص واریز", fmt(total_in - total_out, 0))

    table([
        {
            "تاریخ": jalali(r["date"]),
            "نوع": "واریز" if r["type"] == "IN" else "برداشت",
            "مبلغ": r["amount"],
            "توضیح": r.get("note", ""),
        }
        for r in sorted(
            data["cash_flows"],
            key=lambda x: x["date"],
            reverse=True,
        )
    ])

    delete_simple(data, "cash_flows", "جریان نقدی")


def delete_simple(data, collection, label):
    rows = data[collection]

    if not rows:
        return

    with st.expander("حذف " + label):
        options = {
            r["id"]: (
                jalali(r.get("date", ""))
                + " | "
                + str(r.get("name", r.get("amount", r.get("title", ""))))
                + " | " + r["id"][-6:]
            )
            for r in rows
        }

        key = st.selectbox(
            "انتخاب " + label,
            list(options),
            format_func=options.get,
            key="delete_select_" + collection,
        )

        confirm = st.checkbox(
            "حذف را تأیید می‌کنم",
            key="delete_check_" + collection + key,
        )

        if st.button(
            "حذف " + label,
            key="delete_button_" + collection,
            disabled=not confirm,
        ):
            data[collection] = [
                r for r in rows if r["id"] != key
            ]

            commit(data)


# ============================================================
# 18 - LIABILITIES
# ============================================================

def render_debt(data):
    st.header("🏦 بدهی و اعتبار")

    st.caption(
        "تمام مبالغ این بخش به ریال است. "
        "مانده اصل بدهی از ارزش دارایی‌ها کسر می‌شود."
    )

    with st.form("new_debt"):
        name = st.text_input("عنوان بدهی یا کارگزاری")
        day_text = date_field("تاریخ دریافت", "debt_start")

        amount = money("اصل بدهی", "debt_amount")

        rate = number(
            "نرخ سالانه درصد، برای اطلاع",
            "debt_interest",
        )

        due_text = st.text_input("سررسید شمسی، اختیاری")

        note = st.text_input("یادداشت بدهی")

        submit = st.form_submit_button("ثبت بدهی")

    if submit:
        day = check_day(day_text)

        due = check_day(due_text) if due_text.strip() else None

        require(name.strip(), "عنوان بدهی الزامی است.")
        require(amount > 0, "مبلغ بدهی باید مثبت باشد.")
        require(not due or due >= day, "سررسید نامعتبر است.")

        data["liabilities"].append({
            "id": uid(),
            "name": name.strip(),
            "date": day,
            "amount": amount,
            "annual_rate": rate,
            "due": due,
            "note": note,
        })

        commit(data)

    dates = all_dates(data)
    day = max(dates + [today()])

    debts = data["liabilities"]

    if not debts:
        st.info("بدهی ثبت نشده است.")
        return

    total = sum(debt_balance(data, d, day) for d in debts)

    st.metric("مانده کل بدهی، تومان", fmt(total / 10, 0))

    rows = []

    for d in debts:
        balance = debt_balance(data, d, day)

        rows.append({
            "عنوان": d["name"],
            "تاریخ": jalali(d["date"]),
            "اصل بدهی": d["amount"],
            "مانده": balance,
            "نرخ سالانه": d.get("annual_rate"),
            "سررسید": jalali(d.get("due")),
            "برآورد هزینه روزانه": (
                balance * num(d.get("annual_rate")) / 36500
            ),
        })

        if d.get("due") and balance > 0:
            remaining = (
                date.fromisoformat(d["due"])
                - date.fromisoformat(today())
            ).days

            if remaining < 0:
                st.error("سررسید گذشته: " + d["name"])
            elif remaining <= 7:
                st.warning(
                    f"{d['name']}؛ {remaining} روز تا سررسید."
                )

    table(rows)

    st.caption(
        "هزینه روزانه فقط برآورد است و به مانده اضافه نمی‌شود. "
        "هزینه قطعی پرداخت‌نشده را در صورت لزوم جداگانه ثبت کنید."
    )

    names = {
        d["id"]: d["name"] + " | " + d["id"][-6:]
        for d in debts
    }

    with st.form("debt_payment"):
        selected = st.selectbox(
            "بدهی",
            list(names),
            format_func=names.get,
        )

        pay_day = date_field("تاریخ پرداخت", "pay_date")
        payment = money("بازپرداخت اصل بدهی", "pay_amount")
        fee = money("هزینه تأمین مالی پرداخت‌شده", "pay_fee")

        submit = st.form_submit_button("ثبت بازپرداخت")

    if submit:
        payment_day = check_day(pay_day)

        debt = next(d for d in debts if d["id"] == selected)

        require(payment_day >= debt["date"], "تاریخ پرداخت نامعتبر است.")
        require(payment > 0, "مبلغ پرداخت باید مثبت باشد.")

        require(
            payment <= debt_balance(data, debt, "9999-12-31"),
            "مبلغ پرداخت بیشتر از مانده بدهی است.",
        )

        data["liability_payments"].append({
            "id": uid(),
            "liability_id": selected,
            "date": payment_day,
            "amount": payment,
            "interest_paid": fee,
        })

        commit(data)

    st.warning(
        "هنگام بازپرداخت، وجه نقد را نیز در تاریخچه دارایی‌ها "
        "اصلاح کنید تا خالص ثروت اشتباه افزایش نیابد."
    )

    table([
        {
            "بدهی": names.get(p["liability_id"], ""),
            "تاریخ": jalali(p["date"]),
            "اصل پرداخت": p["amount"],
            "هزینه پرداختی": p.get("interest_paid", 0),
        }
        for p in data["liability_payments"]
    ])

    delete_simple(data, "liability_payments", "بازپرداخت")

    if not data["liability_payments"]:
        delete_simple(data, "liabilities", "بدهی")


# ============================================================
# 19 - SYNTHETIC PAIRS
# ============================================================

def pair_frame(data, left, right, common=True):
    a = observed_prices(data, left)
    b = observed_prices(data, right)

    if common:
        dates = sorted(set(a.index) & set(b.index))
    else:
        dates = sorted(set(a.index) | set(b.index))

    if not dates:
        return pd.DataFrame()

    df = pd.DataFrame(index=dates)

    df["left"] = price_series(data, left, dates)
    df["right"] = price_series(data, right, dates)
    df["fx"] = price_series(data, "usd", dates)

    df = df.dropna(subset=["left", "right"])

    df = df[(df["left"] > 0) & (df["right"] > 0)]

    if df.empty:
        return df

    df["ratio"] = df["left"] / df["right"]

    return df


def render_pairs(data):
    st.header("⚖️ جفت مصنوعی پیشرفته")

    options = instrument_options(data, True)

    if len(options) < 2:
        st.info("حداقل دو ابزار لازم است.")
        return

    with st.expander("ساخت جفت جدید"):
        left = choose_asset(data, "صورت", "new_pair_left", True)
        right = choose_asset(data, "مخرج", "new_pair_right", True, 1)

        if st.button("ذخیره جفت"):
            require(left != right, "دو دارایی باید متفاوت باشند.")

            require(
                not any(
                    p.get("left") == left and p.get("right") == right
                    for p in data["synthetic_pairs"]
                ),
                "این جفت قبلاً ثبت شده است.",
            )

            data["synthetic_pairs"].append({
                "id": uid(),
                "left": left,
                "right": right,
                "name": options[left] + " / " + options[right],
                "created_at": now().isoformat(),
            })

            commit(data)

    pairs = [
        p for p in data["synthetic_pairs"]
        if p.get("left") in options and p.get("right") in options
    ]

    if not pairs:
        st.info("یک جفت معتبر ایجاد کنید.")
        return

    names = {
        p["id"]: options[p["left"]] + " / " + options[p["right"]]
        for p in pairs
    }

    selected = st.selectbox(
        "جفت",
        list(names),
        format_func=names.get,
    )

    pair = next(p for p in pairs if p["id"] == selected)

    a = pair["left"]
    b = pair["right"]

    if st.checkbox("نمایش نسبت معکوس"):
        a, b = b, a

    common = st.radio(
        "روش تطبیق تاریخ",
        ["فقط تاریخ‌های مشترک", "آخرین قیمت در دسترس"],
        horizontal=True,
    ) == "فقط تاریخ‌های مشترک"

    df = pair_frame(data, a, b, common)

    with st.expander("حذف جفت"):
        confirm = st.checkbox(
            "تأیید حذف جفت",
            key="pair_confirm_" + selected,
        )

        if st.button("حذف جفت", disabled=not confirm):
            data["synthetic_pairs"] = [
                p for p in data["synthetic_pairs"]
                if p["id"] != selected
            ]

            commit(data)

    if df.empty:
        st.warning("داده مشترک کافی وجود ندارد.")
        return

    if len(df) > 1:
        start, end = st.select_slider(
            "بازه بررسی",
            options=list(df.index),
            value=(df.index[0], df.index[-1]),
            format_func=jalali,
            key="pair_range_" + selected + str(common),
        )

        df = df.loc[start:end].copy()

    window = st.selectbox(
        "دوره محاسبه",
        [5, 10, 20, 30, 60, 90],
        index=2,
    )

    for field in ["left", "right", "ratio", "fx"]:
        first = df[field].iloc[0]

        df[field + "_index"] = (
            df[field] * 100 / first
            if pd.notna(first) and first > 0
            else float("nan")
        )

    df["mean"] = df["ratio"].rolling(window).mean()
    df["std"] = df["ratio"].rolling(window).std(ddof=0)
    df["upper"] = df["mean"] + 2 * df["std"]
    df["lower"] = df["mean"] - 2 * df["std"]

    df["z"] = (
        (df["ratio"] - df["mean"])
        / df["std"].where(df["std"] > 0)
    )

    last = df.iloc[-1]
    ratio = last["ratio"]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("نسبت فعلی", fmt(ratio, 10))
    c2.metric("تغییر نسبت", pct(last["ratio_index"] - 100))
    c3.metric("Z-Score", fmt(last["z"], 3))

    percentile = 100 * (df["ratio"] <= ratio).mean()

    c4.metric("صدک تاریخی", fmt(percentile))

    c1, c2, c3 = st.columns(3)

    c1.metric("فاصله از سقف", pct(change(df["ratio"].max(), ratio)))
    c2.metric("فاصله از کف", pct(change(df["ratio"].min(), ratio)))

    returns = df[["left", "right"]].pct_change(
        fill_method=None
    ).dropna()

    correlation = (
        returns["left"].corr(returns["right"])
        if len(returns) >= 3 else None
    )

    c3.metric("همبستگی بازده", fmt(correlation, 3))

    last_day = df.index[-1]

    st.caption(
        options[a] + ": " + jalali(source_day(data, a, last_day))
        + " | "
        + options[b] + ": " + jalali(source_day(data, b, last_day))
    )

    if not common:
        st.warning("در این حالت ممکن است تاریخ قیمت دو ابزار متفاوت باشد.")

    st.subheader("قدرت تبدیل")

    quantity = number(
        "تعداد " + options[a],
        "pair_conversion_" + selected,
        1,
    )

    st.metric(
        "تعداد معادل " + options[b],
        fmt(quantity * ratio, 6),
    )

    st.caption(
        f"هر واحد {options[b]} معادل "
        f"{fmt(1 / ratio, 6)} واحد {options[a]} است."
    )

    line_chart(df, {
        "ratio": "نسبت",
        "mean": "میانگین",
        "upper": "باند بالا",
        "lower": "باند پایین",
    })

    line_chart(df, {
        "left_index": options[a],
        "right_index": options[b],
        "ratio_index": "شاخص نسبت",
        "fx_index": "شاخص ارز مرجع",
    }, "شاخص پایه ۱۰۰")

    if len(df) >= window:
        line_chart(df, {"z": "Z-Score"})

    st.caption(
        "Z-Score موقعیت آماری نسبت را نشان می‌دهد "
        "و تضمینی برای بازگشت به میانگین نیست."
    )

    details = df.reset_index()
    details["index"] = details["index"].map(jalali)

    table(details.iloc[::-1].head(50))


# ============================================================
# 20 - RELATIVE STRENGTH
# ============================================================

def render_strength(data):
    st.header("📊 قدرت نسبی بازارها")

    dates = all_dates(data)

    if not dates:
        return

    end = max(dates)

    options = instrument_options(data, True)

    rows = []

    for key, name in options.items():
        current = price_on(data, key, end)

        row = {
            "دارایی": name,
            "تاریخ قیمت": jalali(source_day(data, key, end)),
        }

        for period in [5, 10, 20, 30, 60, 90, 180, 365]:
            start = (
                date.fromisoformat(end) - timedelta(days=period)
            ).isoformat()

            old = price_on(data, key, start)

            row[f"{period} روز"] = change(old, current)

        rows.append(row)

    if not rows:
        return

    df = pd.DataFrame(rows)

    table(df)

    matrix = df.set_index("دارایی").drop(
        columns=["تاریخ قیمت"]
    )

    fig = go.Figure(go.Heatmap(
        z=matrix.to_numpy(dtype=float),
        x=list(matrix.columns),
        y=list(matrix.index),
        colorscale="RdYlGn",
        zmid=0,
        colorbar={"title": "%"},
    ))

    show_chart(fig, 470)

    st.caption(
        "بازده قیمت ریالی با آخرین قیمت موجود تا هر تاریخ. "
        "سود نقدی، افزایش سرمایه و هزینه معامله لحاظ نشده‌اند."
    )


# ============================================================
# 21 - CAPITAL ROTATION
# ============================================================

def render_rotation(data):
    st.header("🔄 تحلیل جابه‌جایی سرمایه")

    if len(instrument_options(data, True)) < 2:
        st.info("حداقل دو ابزار لازم است.")
        return

    a = choose_asset(data, "دارایی مبدأ", "rot_a", True)
    b = choose_asset(data, "دارایی مقصد", "rot_b", True, 1)

    require(a != b, "دو دارایی متفاوت انتخاب کنید.")

    df = pair_frame(data, a, b, True)

    require(len(df) >= 2, "دو تاریخ مشترک لازم است.")

    start, end = st.select_slider(
        "تاریخ خروج و بازگشت",
        options=list(df.index),
        value=(df.index[0], df.index[-1]),
        format_func=jalali,
        key="rotation_dates_" + a + b,
    )

    require(start < end, "تاریخ بازگشت باید بعد از خروج باشد.")

    q = number("تعداد اولیه دارایی مبدأ", "rot_qty", 1000)

    st.caption(
        "قیمت‌ها از تاریخچه استخراج شده‌اند؛ "
        "می‌توانید قیمت واقعی اجرای معاملات را جایگزین کنید."
    )

    prefix = a + b + start + end

    pa0 = number(
        "قیمت فروش مبدأ",
        "rot_pa0_" + prefix,
        df.loc[start, "left"],
    )

    pb0 = number(
        "قیمت خرید مقصد",
        "rot_pb0_" + prefix,
        df.loc[start, "right"],
    )

    pb1 = number(
        "قیمت فروش مقصد",
        "rot_pb1_" + prefix,
        df.loc[end, "right"],
    )

    pa1 = number(
        "قیمت بازخرید مبدأ",
        "rot_pa1_" + prefix,
        df.loc[end, "left"],
    )

    fees = []

    for i, title in enumerate([
        "فروش مبدأ",
        "خرید مقصد",
        "فروش مقصد",
        "خرید مجدد مبدأ",
    ]):
        fees.append(st.number_input(
            "هزینه درصد " + title,
            min_value=0.0,
            max_value=99.0,
            value=0.0,
            step=0.05,
            key="rot_fee_" + str(i),
        ) / 100)

    whole_b = st.checkbox("فقط واحد صحیح مقصد")
    whole_a = st.checkbox("فقط واحد صحیح مبدأ")

    require(
        min(q, pa0, pb0, pb1, pa1) > 0,
        "قیمت و تعداد باید مثبت باشند.",
    )

    f1, f2, f3, f4 = fees

    initial = q * pa0
    sale_cash = initial * (1 - f1)

    qb = sale_cash / (pb0 * (1 + f2))

    if whole_b:
        qb = math.floor(qb)

    residual = sale_cash - qb * pb0 * (1 + f2)

    returned = qb * pb1 * (1 - f3) + residual

    q_final = returned / (pa1 * (1 + f4))

    if whole_a:
        q_final = math.floor(q_final)

    remaining_cash = returned - q_final * pa1 * (1 + f4)

    final_wealth = q_final * pa1 + remaining_cash

    hold_wealth = q * pa1

    opportunity = final_wealth - hold_wealth

    breakeven = returned / (q * (1 + f4))

    fx0 = rate_at(data, start)
    fx1 = rate_at(data, end)

    initial_usd = divide(initial, fx0)
    final_usd = divide(final_wealth, fx1)

    dollar_profit = (
        final_usd - initial_usd
        if final_usd is not None and initial_usd is not None
        else None
    )

    st.divider()

    c1, c2, c3 = st.columns(3)

    c1.metric("تعداد اولیه", fmt(q, 6))
    c2.metric("تعداد مقصد", fmt(qb, 6))

    c3.metric(
        "تعداد نهایی مبدأ",
        fmt(q_final, 6),
        delta=fmt(q_final - q, 6),
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("تغییر تعداد", pct(change(q, q_final)))
    c2.metric("سود دلاری", fmt(dollar_profit))
    c3.metric("قیمت سربه‌سر بازخرید", fmt(breakeven, 4))

    table([
        {"معیار": "سرمایه اولیه ریال", "مقدار": initial},
        {"معیار": "فروش خالص", "مقدار": sale_cash},
        {"معیار": "نقد باقی‌مانده اولیه", "مقدار": residual},
        {"معیار": "نقد باقی‌مانده نهایی", "مقدار": remaining_cash},
        {"معیار": "ارزش نهایی", "مقدار": final_wealth},
        {"معیار": "ارزش در صورت نگهداری", "مقدار": hold_wealth},
        {"معیار": "سود ریالی", "مقدار": final_wealth - initial},
        {"معیار": "ارزش افزوده نسبت به نگهداری", "مقدار": opportunity},
    ])

    if opportunity > 0:
        st.success(
            "این سناریو نسبت به نگهداری، "
            + fmt(opportunity / 10, 0)
            + " تومان ارزش افزوده دارد."
        )
    elif opportunity < 0:
        st.warning(
            "در این سناریو نگهداری "
            + fmt(abs(opportunity) / 10, 0)
            + " تومان بهتر بوده است."
        )
    else:
        st.info("دو سناریو نتیجه یکسان دارند.")

    if st.button("ذخیره سناریو"):
        data["rotations"].append({
            "id": uid(),
            "date": end,
            "start": start,
            "end": end,
            "left": a,
            "right": b,
            "name": (
                instrument_name(data, a)
                + " ↔ "
                + instrument_name(data, b)
            ),
            "initial_quantity": q,
            "final_quantity": q_final,
            "prices": [pa0, pb0, pb1, pa1],
            "fees": fees,
            "whole_a": whole_a,
            "whole_b": whole_b,
            "opportunity": opportunity,
            "final_wealth": final_wealth,
        })

        commit(data)

    with st.expander("سناریوهای ذخیره‌شده"):
        table([
            {
                "جفت": r.get("name"),
                "شروع": jalali(r.get("start")),
                "پایان": jalali(r.get("end")),
                "تعداد اولیه": r.get("initial_quantity"),
                "تعداد نهایی": r.get("final_quantity"),
                "ارزش افزوده": r.get("opportunity"),
            }
            for r in data["rotations"]
        ])

    delete_simple(data, "rotations", "سناریو")


# ============================================================
# 22 - MONTHLY RETURNS
# ============================================================

def render_monthly(data):
    st.header("📅 بازده ماهانه شمسی")

    dates = all_dates(data)

    if not dates:
        return

    years = sorted(
        {int(jalali(d)[:4]) for d in dates},
        reverse=True,
    )

    year = st.selectbox("سال", years)

    options = instrument_options(data, True)

    rows = []

    for month in range(1, 13):
        start = jdatetime.date(
            year, month, 1
        ).togregorian().isoformat()

        next_month = (
            jdatetime.date(year + 1, 1, 1)
            if month == 12 else
            jdatetime.date(year, month + 1, 1)
        ).togregorian().isoformat()

        row = {"ماه": MONTHS[month - 1]}

        for key, name in options.items():
            observed = observed_prices(data, key)

            if key != "usd":
                obj = get_instruments(data)[key]

                if instrument_currency(key, obj) == "USD":
                    fx_days = observed_prices(data, "usd").index

                    relevant = sorted(
                        set(observed.index) | set(fx_days)
                    )
                else:
                    relevant = list(observed.index)
            else:
                relevant = list(observed.index)

            inside = [
                d for d in relevant if start <= d < next_month
            ]

            before = [d for d in relevant if d < start]

            result = None

            if inside:
                begin = before[-1] if before else inside[0]
                end = inside[-1]

                if begin != end:
                    result = change(
                        price_on(data, key, begin),
                        price_on(data, key, end),
                    )

            row[name + " [" + key[-5:] + "]"] = result

        rows.append(row)

    df = pd.DataFrame(rows)

    table(df)

    matrix = df.set_index("ماه").T

    if not matrix.empty:
        fig = go.Figure(go.Heatmap(
            z=matrix.to_numpy(dtype=float),
            x=list(matrix.columns),
            y=list(matrix.index),
            colorscale="RdYlGn",
            zmid=0,
            colorbar={"title": "%"},
        ))

        show_chart(fig, 480)

    st.caption(
        "این جدول بازده قیمت دارایی‌هاست، نه بازده شخصی معاملات. "
        "ماه فاقد داده خالی می‌ماند. ماه اول ممکن است ناقص باشد."
    )


# ============================================================
# 23 - PERFORMANCE PAGE
# ============================================================

def performance_selection(data, prefix):
    currency = st.radio(
        "واحد تحلیل",
        ["IRR", "USD"],
        horizontal=True,
        key=prefix + "_currency",
    )

    df = performance_frame(data, currency)

    if len(df) < 2:
        st.info("حداقل دو تاریخ ارزش‌گذاری لازم است.")
        st.stop()

    start, end = st.select_slider(
        "بازه ارزیابی",
        options=list(df.index),
        value=(df.index[0], df.index[-1]),
        format_func=jalali,
        key=prefix + "_range",
    )

    df = df.loc[start:end].copy()

    require(len(df) >= 2, "بازه طولانی‌تری انتخاب کنید.")

    return df, currency


def render_performance(data):
    st.header("📈 عملکرد سرمایه‌گذاری")

    df, currency = performance_selection(data, "perf")

    st.warning(
        "محاسبات بر مبنای ارزش‌گذاری پایان روز و جریان نقدی "
        "در پایان روز انجام می‌شود. ارزش روزانه باید شامل اثر "
        "واریز و برداشت همان روز باشد."
    )

    confirmed = st.checkbox(
        "تاریخچه موجودی، بدهی و تمام جریان‌های خارجی این بازه را بررسی کرده‌ام."
    )

    line_chart(df, {"wealth": "خالص ثروت " + currency})

    if not confirmed:
        st.info("پس از تأیید کامل بودن داده‌ها، معیارهای بازده نمایش داده می‌شود.")
        return

    twr = twr_series(df)
    irr = investor_xirr(df)

    start = df["wealth"].iloc[0]
    end = df["wealth"].iloc[-1]

    total_flow = df["cash"].iloc[1:].sum(min_count=1)

    profit = end - start - total_flow

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "TWR کل بازه",
        pct((twr.iloc[-1] - 1) * 100 if twr is not None else None),
    )

    c2.metric(
        "XIRR سالانه",
        pct(irr * 100 if irr is not None else None),
    )

    c3.metric("سود پس از تعدیل جریان", fmt(profit))

    if twr is not None:
        normalized = (twr * 100).to_frame("index")

        line_chart(
            normalized,
            {"index": "شاخص عملکرد سبد"},
            "عملکرد مستقل از جریان نقدی با فرض پایان روز",
        )

        monthly = {}

        for i in range(1, len(twr)):
            previous = twr.iloc[i - 1]

            if previous <= 0:
                continue

            period = jalali(twr.index[i])[:7]

            monthly.setdefault(period, 1.0)
            monthly[period] *= twr.iloc[i] / previous

        table([
            {
                "ماه": month,
                "بازده سبد درصد": (value - 1) * 100,
            }
            for month, value in monthly.items()
        ])

    if irr is None:
        st.info(
            "XIRR قابل تعیین نیست یا حل یکتایی در محدوده بررسی یافت نشد."
        )

    duration = (
        date.fromisoformat(df.index[-1])
        - date.fromisoformat(df.index[0])
    ).days

    if duration < 365:
        st.caption(
            "سالانه‌سازی بازه کوتاه می‌تواند ارقام بسیار بزرگی ایجاد کند."
        )


# ============================================================
# 24 - BUY AND HOLD
# ============================================================

def render_benchmark(data):
    st.header("🎯 مقایسه با نگهداری")

    df, currency = performance_selection(data, "bench")

    key = choose_asset(
        data,
        "دارایی مرجع",
        "benchmark_asset",
        True,
    )

    require(
        not df[["wealth", "cash"]].isna().any().any(),
        "ارزش‌گذاری یا نرخ ارز ناقص است.",
    )

    prices = price_series(data, key, list(df.index))

    if currency == "USD":
        prices = prices / df["rate"]

    require(
        not prices.isna().any() and (prices > 0).all(),
        "دارایی مرجع از شروع بازه قیمت معتبر ندارد.",
    )

    require(
        df["wealth"].iloc[0] > 0,
        "ثروت اولیه باید مثبت باشد.",
    )

    quantity = df["wealth"].iloc[0] / prices.iloc[0]
    values = [quantity * prices.iloc[0]]

    for i in range(1, len(df)):
        quantity += df["cash"].iloc[i] / prices.iloc[i]

        require(
            quantity >= -0.00000001,
            "برداشت برای سبد فرضی بیشتر از موجودی است.",
        )

        values.append(quantity * prices.iloc[i])

    df["benchmark"] = values

    line_chart(df, {
        "wealth": "عملکرد واقعی ثبت‌شده",
        "benchmark": "نگهداری " + instrument_name(data, key),
    })

    actual = df["wealth"].iloc[-1]
    benchmark = df["benchmark"].iloc[-1]

    c1, c2, c3 = st.columns(3)

    c1.metric("ثروت ثبت‌شده", fmt(actual))
    c2.metric("ثروت فرضی", fmt(benchmark))
    c3.metric("ارزش افزوده", fmt(actual - benchmark))

    st.metric(
        "اختلاف نسبت به مرجع",
        pct(change(benchmark, actual)),
    )

    st.caption(
        "واریز و برداشت یکسان در پایان هر روز، امکان خرید کسری، "
        "بدون کارمزد، سود نقدی و محدودیت نقدشوندگی فرض شده است."
    )


# ============================================================
# 25 - RISK
# ============================================================

def render_risk(data):
    st.header("🛡️ مدیریت ریسک")

    dates = all_dates(data)

    if not dates:
        return

    result = portfolio_at(data, dates[-1])

    gross = result["gross"]
    debt = result["debt"]
    net = result["net"]

    require(gross is not None and gross > 0, "ارزش‌گذاری کامل لازم است.")

    weights = [
        r["value_irr"] / gross
        for r in result["rows"]
        if r["value_irr"] is not None and r["value_irr"] > 0
    ]

    concentration = sum(w * w for w in weights)

    c1, c2, c3 = st.columns(3)

    c1.metric("بدهی به دارایی", pct(debt / gross * 100))
    c2.metric("اهرم مالی", fmt(gross / net if net > 0 else None, 3))
    c3.metric("شاخص تمرکز HHI", fmt(concentration, 4))

    if weights:
        st.metric("بیشترین وزن دارایی", pct(max(weights) * 100))

    st.subheader("تحلیل سناریوی سبد")

    total_change = 0.0
    scenarios = []

    for r in result["rows"]:
        if not r["value_irr"] or r["value_irr"] <= 0:
            continue

        shock = st.slider(
            "تغییر درصد ارزش ریالی " + r["name"],
            min_value=-100,
            max_value=200,
            value=0,
            key="shock_" + r["key"],
        )

        effect = r["value_irr"] * shock / 100
        total_change += effect

        scenarios.append({
            "دارایی": r["name"],
            "سناریو درصد": shock,
            "اثر تومان": effect / 10,
        })

    new_net = net + total_change

    c1, c2, c3 = st.columns(3)

    c1.metric("خالص فعلی تومان", fmt(net / 10, 0))
    c2.metric("خالص سناریو تومان", fmt(new_net / 10, 0))
    c3.metric("تغییر خالص", pct(change(net, new_net)))

    table(scenarios)

    st.caption(
        "شوک‌ها مستقل و بر حسب ارزش ریالی هستند. "
        "مانده بدهی در این سناریو ثابت فرض شده است."
    )

    st.subheader("افت سرمایه و نوسان‌پذیری")

    df, currency = performance_selection(data, "risk")

    confirmed = st.checkbox(
        "جریان‌های خارجی و موجودی‌های تاریخی برای تحلیل ریسک کامل هستند."
    )

    if confirmed:
        twr = twr_series(df)

        if twr is not None:
            drawdown = (twr / twr.cummax() - 1) * 100

            c1, c2 = st.columns(2)

            c1.metric("حداکثر افت", pct(drawdown.min()))
            c2.metric("افت فعلی از سقف", pct(drawdown.iloc[-1]))

            line_chart(
                drawdown.to_frame("dd"),
                {"dd": "افت سرمایه درصد"},
            )

            dates_idx = pd.to_datetime(twr.index)

            gaps = dates_idx.to_series().diff().dropna().dt.days

            daily = (
                len(gaps) >= 20
                and (gaps == 1).all()
            )

            if daily:
                returns = twr.pct_change(fill_method=None).dropna()

                annual_rf = st.number_input(
                    "نرخ بدون ریسک سالانه، درصد",
                    min_value=0.0,
                    value=0.0,
                    key="risk_free",
                ) / 100

                daily_rf = (1 + annual_rf) ** (1 / 365) - 1

                excess = returns - daily_rf

                std = returns.std(ddof=1)

                downside = math.sqrt(
                    excess.clip(upper=0).pow(2).mean()
                )

                volatility = std * math.sqrt(365) * 100

                sharpe = (
                    excess.mean() / std * math.sqrt(365)
                    if std > 0 else None
                )

                sortino = (
                    excess.mean() / downside * math.sqrt(365)
                    if downside > 0 else None
                )

                c1, c2, c3 = st.columns(3)

                c1.metric("نوسان سالانه", pct(volatility))
                c2.metric("Sharpe", fmt(sharpe, 3))
                c3.metric("Sortino", fmt(sortino, 3))

            else:
                st.info(
                    "برای جلوگیری از سالانه‌سازی گمراه‌کننده، "
                    "شارپ و سورتینو فقط برای حداقل ۲۰ بازده "
                    "روزانه تقویمی پیوسته محاسبه می‌شوند."
                )

    st.subheader("ماتریس همبستگی بازده قیمت")

    series = {}

    for key, name in instrument_options(data, True).items():
        observed = observed_prices(data, key)

        if len(observed) >= 5:
            native_dates = list(observed.index)

            series[name + " " + key[-4:]] = price_series(
                data, key, native_dates
            )

    if len(series) >= 2:
        prices = pd.DataFrame(series).dropna()

        if len(prices) >= 6:
            correlation = prices.pct_change(
                fill_method=None
            ).dropna().corr()

            fig = go.Figure(go.Heatmap(
                z=correlation.to_numpy(),
                x=list(correlation.columns),
                y=list(correlation.index),
                zmin=-1,
                zmax=1,
                colorscale="RdBu",
            ))

            show_chart(fig, 480)

            st.caption(
                f"تعداد قیمت‌های مشترک: {len(prices)}"
            )
        else:
            st.info("تاریخ مشترک کافی برای همبستگی وجود ندارد.")


# ============================================================
# 26 - DECISION JOURNAL
# ============================================================

def render_decisions(data):
    st.header("📝 ژورنال تصمیمات سرمایه‌گذاری")

    with st.form("decision_form"):
        day_text = date_field("تاریخ تصمیم", "decision_date")

        title = st.text_input("عنوان تصمیم")

        action = st.selectbox(
            "اقدام",
            ["خرید", "فروش", "نگهداری", "جابه‌جایی", "عدم معامله"],
        )

        reason = st.text_area("دلایل تصمیم")
        expectation = st.text_area("انتظار از بازار")

        target = number("قیمت هدف اختیاری", "decision_target")
        stop = number("حد ضرر اختیاری", "decision_stop")

        horizon = st.text_input("افق زمانی")

        confidence = st.slider(
            "میزان اطمینان درصد",
            0, 100, 50,
        )

        submitted = st.form_submit_button("ثبت تصمیم")

    if submitted:
        day = check_day(day_text)

        require(title.strip(), "عنوان تصمیم الزامی است.")

        data["decision_journal"].append({
            "id": uid(),
            "date": day,
            "title": title.strip(),
            "action": action,
            "reason": reason,
            "expectation": expectation,
            "target": target,
            "stop": stop,
            "horizon": horizon,
            "confidence": confidence,
            "result": "",
            "lesson": "",
        })

        commit(data)

    decisions = sorted(
        data["decision_journal"],
        key=lambda r: r["date"],
        reverse=True,
    )

    for item in decisions:
        with st.expander(
            jalali(item["date"]) + " | " + item["title"]
        ):
            st.write("اقدام:", item.get("action"))
            st.write("دلیل:", item.get("reason"))
            st.write("انتظار:", item.get("expectation"))
            st.write("قیمت هدف:", item.get("target"))
            st.write("حد ضرر:", item.get("stop"))
            st.write("اطمینان:", item.get("confidence"))

            result = st.text_area(
                "نتیجه تصمیم",
                value=item.get("result", ""),
                key="decision_result_" + item["id"],
            )

            lesson = st.text_area(
                "درس معامله",
                value=item.get("lesson", ""),
                key="decision_lesson_" + item["id"],
            )

            if st.button(
                "ثبت نتیجه",
                key="decision_save_" + item["id"],
            ):
                item["result"] = result
                item["lesson"] = lesson

                commit(data)

    delete_simple(data, "decision_journal", "تصمیم")


# ============================================================
# 27 - SETTINGS
# ============================================================

def render_settings(data):
    st.header("⚙️ تنظیمات")

    cfg = data["settings"]

    tab1, tab2, tab3, tab4 = st.tabs([
        "ظاهر",
        "تحلیل",
        "ذخیره‌سازی",
        "بازیابی",
    ])

    with tab1:
        fonts = {k: value[0] for k, value in FONTS.items()}

        for key, value in cfg["custom_fonts"].items():
            fonts[key] = value.get("display_name", key)

        current = cfg.get("font", "vazirmatn")

        if current not in fonts:
            current = list(fonts)[0]

        selected_font = st.selectbox(
            "فونت برنامه",
            list(fonts),
            index=list(fonts).index(current),
            format_func=fonts.get,
        )

        mode = st.checkbox(
            "حالت شب",
            value=bool(cfg.get("dark_mode")),
        )

        if st.button("ذخیره تنظیمات ظاهر"):
            cfg["font"] = selected_font
            cfg["dark_mode"] = mode
            commit(data)

        st.divider()

        font_file = st.file_uploader(
            "فونت سفارشی",
            type=list(FONT_TYPES),
        )

        display_name = st.text_input("نام نمایشی فونت")

        if st.button("افزودن فونت"):
            require(font_file is not None, "فایل فونت انتخاب کنید.")

            raw = font_file.getvalue()

            require(
                len(raw) <= 10 * 1024 * 1024,
                "حداکثر حجم فونت ۱۰ مگابایت است.",
            )

            extension = font_file.name.rsplit(".", 1)[-1].lower()

            require(extension in FONT_TYPES, "فرمت مجاز نیست.")

            fmt_name, mime = FONT_TYPES[extension]

            font_key = "custom_" + uid()[:16]

            cfg["custom_fonts"][font_key] = {
                "display_name": display_name.strip() or font_file.name,
                "filename": font_file.name,
                "format": fmt_name,
                "mime": mime,
                "size_bytes": len(raw),
                "uploaded_at": now().isoformat(),
                "data": base64.b64encode(raw).decode(),
            }

            commit(data)

        for font_key, info in cfg["custom_fonts"].items():
            st.write(info.get("display_name", font_key))

            confirmed = st.checkbox(
                "تأیید حذف فونت",
                key="confirm_font_" + font_key,
            )

            if st.button(
                "حذف فونت",
                key="delete_font_" + font_key,
                disabled=not confirmed,
            ):
                del cfg["custom_fonts"][font_key]

                if cfg["font"] == font_key:
                    cfg["font"] = "vazirmatn"

                commit(data)

        st.subheader("آیکون دارایی‌ها")

        instruments = get_instruments(data)

        if instruments:
            key = choose_asset(
                data,
                "انتخاب دارایی",
                "settings_asset",
            )

            item = instruments[key]

            icon = st.text_input(
                "کلاس Font Awesome",
                value=item.get("icon", "fa-folder"),
                key="settings_icon_" + key,
            )

            color = item.get("color", "#3b82f6")

            if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(color)):
                color = "#3b82f6"

            new_color = st.color_picker(
                "رنگ آیکون",
                color,
                key="settings_color_" + key,
            )

            if st.button("ذخیره آیکون"):
                require(
                    re.fullmatch(r"fa-[a-z0-9-]+", icon),
                    "کلاس آیکون معتبر نیست.",
                )

                item["icon"] = icon
                item["color"] = new_color

                commit(data)

    with tab2:
        usd_label = st.selectbox(
            "نوع نرخ مرجع",
            ["دلار", "تتر", "دلار آزاد"],
            index=(
                ["دلار", "تتر", "دلار آزاد"].index(cfg["usd_label"])
                if cfg["usd_label"] in ["دلار", "تتر", "دلار آزاد"]
                else 0
            ),
        )

        span = st.slider(
            "دوره EMA جریان پول",
            1, 30,
            min(30, max(1, int(cfg.get("smo_span", 3)))),
        )

        threshold = st.slider(
            "آستانه جریان پول",
            1, 100,
            min(100, max(1, int(cfg.get("smo_threshold", 30)))),
        )

        stale = st.slider(
            "هشدار قدیمی بودن قیمت، روز",
            1, 90,
            min(90, max(1, int(cfg.get("stale_days", 5)))),
        )

        if st.button("ذخیره تنظیمات تحلیل"):
            cfg["usd_label"] = usd_label
            cfg["smo_span"] = span
            cfg["smo_threshold"] = threshold
            cfg["stale_days"] = stale

            commit(data)

        st.caption(
            "تغییر عنوان نرخ مرجع، ماهیت نرخ‌های تاریخی را تغییر نمی‌دهد."
        )

    with tab3:
        st.write("نسخه برنامه:", VERSION)
        st.write("نسخه ساختار داده:", SCHEMA_VERSION)
        st.write("محل ذخیره:", "محلی" if LOCAL_MODE else "GitHub")
        st.write("مسیر فایل:", FILE_PATH)
        st.write("آخرین ذخیره:", data.get("last_saved_jalali", "—"))

        raw = compact(data).encode("utf-8")

        st.write("حجم JSON:", fmt(len(raw) / 1024), "KB")
        st.write(
            "حجم فشرده:",
            fmt(len(gzip.compress(raw)) / 1024),
            "KB",
        )

        st.write("شناسه نسخه:", ss.store_sha[:12])

        if st.button("بررسی تطابق کامل فایل"):
            try:
                server_data, server_sha = read_store()

                if (
                    server_sha == ss.store_sha
                    and digest(server_data) == ss.store_digest
                ):
                    st.success("محتوای نسخه بارگذاری‌شده با سرور یکسان است.")
                else:
                    st.warning(
                        "فایل سرور تغییر کرده است. "
                        "قبل از ذخیره مجدد آن را بارگذاری کنید."
                    )
            except Exception as exc:
                st.error(str(exc))

        if st.button("بارگذاری مجدد از منبع"):
            load_session()
            st.rerun()

        if st.button("ذخیره و تأیید", disabled=not ALLOW_WRITE):
            commit(data)

    with tab4:
        st.warning(
            "بازیابی فایل، کل اطلاعات کنونی را جایگزین می‌کند. "
            "ابتدا پشتیبان بگیرید."
        )

        uploaded = st.file_uploader(
            "فایل JSON یا gzip",
            type=["json", "gz"],
            key="restore_v2",
        )

        if uploaded:
            try:
                require(
                    uploaded.size <= MAX_DATA_SIZE,
                    "فایل بیش از حد بزرگ است.",
                )

                imported = migrate(
                    decode_data(uploaded.getvalue())
                )

                st.success("ساختار اولیه فایل معتبر است.")

                table([
                    {"بخش": key, "تعداد": len(imported[key])}
                    for key in LIST_KEYS
                ])

                confirm = st.text_input(
                    "برای تأیید بازیابی بنویسید: بازیابی"
                )

                if st.button(
                    "اعمال فایل پشتیبان",
                    disabled=confirm != "بازیابی" or not ALLOW_WRITE,
                ):
                    commit(imported)

            except Exception as exc:
                st.error("فایل معتبر نیست: " + str(exc))


# ============================================================
# 28 - SIDEBAR
# ============================================================

with st.sidebar:
    st.markdown("## 💎 مدیریت ثروت")
    st.caption("Wealth Dashboard V" + VERSION)
    st.caption("📅 " + jalali(today()))

    if st.button("🚪 خروج", use_container_width=True):
        ss.clear()
        st.query_params.clear()
        st.rerun()

    if st.button(
        "☀️ حالت روز" if dark else "🌙 حالت شب",
        use_container_width=True,
        disabled=not ALLOW_WRITE,
    ):
        data["settings"]["dark_mode"] = not dark
        commit(data)

    st.divider()

    current_rate = latest(data["usd_rates"])

    if current_rate:
        st.metric(
            settings.get("usd_label", "دلار") + "، تومان",
            fmt(num(current_rate["rate"]) / 10, 0),
        )

        st.caption(
            "آخرین نرخ: " + jalali(record_day(current_rate))
        )

    dates = all_dates(data)

    if dates:
        current_portfolio = portfolio_at(data, dates[-1])

        st.metric(
            "خالص ثروت دلاری",
            fmt(current_portfolio["usd"]),
        )

        st.caption("ارزش‌گذاری: " + jalali(dates[-1]))

    st.divider()

    if ALLOW_WRITE:
        st.success("ذخیره‌سازی فعال")
    else:
        st.warning("حالت فقط‌خواندنی")

    st.caption(
        "منبع: " + (
            "فایل محلی" if LOCAL_MODE else "GitHub"
        )
    )

    st.caption(
        "آخرین ذخیره: "
        + str(data.get("last_saved_jalali", "—"))
    )

    st.download_button(
        "📥 پشتیبان JSON نسخه بارگذاری‌شده",
        data=json.dumps(
            ss.original_data,
            ensure_ascii=False,
            indent=2,
        ).encode("utf-8"),
        file_name="wealth_backup_" + today() + ".json",
        mime="application/json",
        use_container_width=True,
    )

    st.download_button(
        "📥 خروجی ساختار نسخه دوم",
        data=json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
        ).encode("utf-8"),
        file_name="wealth_v2_" + today() + ".json",
        mime="application/json",
        use_container_width=True,
    )

    if st.button("🔄 بارگذاری مجدد", use_container_width=True):
        if ss.get("pending_data") is None:
            load_session()
            st.rerun()
        else:
            st.warning("ابتدا پیش‌نویس ذخیره‌نشده را بررسی کنید.")

    st.divider()

    navigation = PAGES.copy()

    for a in data["assets"]:
        emoji = a.get("overview_emoji") or "📦"

        navigation["asset:" + a["id"]] = (
            emoji + " " + a["name"]
        )

    selected_page = st.radio(
        "بخش‌های برنامه",
        list(navigation),
        format_func=navigation.get,
        key="navigation_v2",
        label_visibility="collapsed",
    )


# ============================================================
# 29 - SAVE STATUS AND RECOVERY
# ============================================================

if ss.pop("save_success", False):
    st.success("✅ اطلاعات ذخیره و محتوای آن تأیید شد.")

if ss.get("save_error"):
    st.error("خطای ذخیره: " + ss.save_error)

    pending = ss.get("pending_data")

    if pending is not None:
        st.warning(
            "تغییرات هنوز تأیید نشده‌اند. "
            "از پیش‌نویس دانلود بگیرید. "
            "تا رفع مشکل، ویرایش بیشتر متوقف است."
        )

        st.download_button(
            "📥 دانلود پیش‌نویس ذخیره‌نشده",
            data=json.dumps(
                pending,
                ensure_ascii=False,
                indent=2,
            ).encode("utf-8"),
            file_name="unsaved_wealth_" + today() + ".json",
            mime="application/json",
        )

        if st.button("بررسی وضعیت ذخیره قبلی"):
            try:
                remote, remote_sha = read_store()

                if digest(remote) == digest(pending):
                    ss.data_v2 = migrate(remote)
                    ss.original_data = copy.deepcopy(remote)
                    ss.store_sha = remote_sha
                    ss.store_digest = digest(remote)
                    ss.pop("pending_data", None)
                    ss.pop("save_error", None)
                    ss.save_success = True
                    st.rerun()

                elif remote_sha == ss.store_sha:
                    st.info(
                        "نسخه سرور هنوز تغییر نکرده است. "
                        "می‌توانید ذخیره را دوباره امتحان کنید."
                    )
                else:
                    st.error(
                        "نسخه دیگری روی سرور وجود دارد. "
                        "ادغام خودکار انجام نمی‌شود."
                    )

            except Exception as exc:
                st.error(str(exc))

        if st.button("تلاش مجدد با همان نسخه مبنا"):
            try:
                remote, remote_sha = read_store()

                if digest(remote) == digest(pending):
                    load_session()
                    st.rerun()

                if remote_sha != ss.store_sha:
                    st.error("نسخه سرور تغییر کرده است.")
                else:
                    candidate = copy.deepcopy(pending)
                    ss.pop("pending_data", None)
                    ss.pop("save_error", None)
                    commit(candidate)

            except Exception as exc:
                st.error(str(exc))

        discard = st.checkbox(
            "پیش‌نویس را ذخیره کرده‌ام یا از حذف آن مطمئن هستم."
        )

        if st.button(
            "کنار گذاشتن پیش‌نویس و دریافت آخرین نسخه",
            disabled=not discard,
        ):
            load_session()
            st.rerun()

        st.stop()

    else:
        if st.button("بستن پیام خطا"):
            ss.pop("save_error", None)
            st.rerun()


# ============================================================
# 30 - ROUTER
# ============================================================

if selected_page == "overview":
    render_overview(data)

elif selected_page == "journal":
    render_asset_management(data)

elif selected_page == "usd":
    render_usd(data)

elif selected_page == "gold":
    render_gold_page(data)

elif selected_page == "transactions":
    render_transactions(data)

elif selected_page == "cash":
    render_cash(data)

elif selected_page == "debt":
    render_debt(data)

elif selected_page == "synthetic":
    render_pairs(data)

elif selected_page == "strength":
    render_strength(data)

elif selected_page == "rotation":
    render_rotation(data)

elif selected_page == "flow":
    st.header("🧠 پایش جریان پول بازار")

    key = choose_asset(
        data,
        "انتخاب دارایی",
        "flow_asset",
    )

    render_flow(data, key)

    st.subheader("مقایسه آخرین جریان پول")

    rows = []

    for asset_key, obj in get_instruments(data).items():
        frame = flow_frame(data, asset_key)

        if frame.empty:
            continue

        row = frame.iloc[-1]

        rows.append({
            "دارایی": obj["name"],
            "تاریخ": jalali(frame.index[-1]),
            "خالص میلیارد": row["net"],
            "جریان درصد": row["flow_pct"],
            "SMO": row["smo"],
            "Z-Score": row["z"],
            "تعداد مشاهدات": len(frame),
        })

    table(rows)

elif selected_page == "monthly":
    render_monthly(data)

elif selected_page == "performance":
    render_performance(data)

elif selected_page == "benchmark":
    render_benchmark(data)

elif selected_page == "risk":
    render_risk(data)

elif selected_page == "decisions":
    render_decisions(data)

elif selected_page == "settings":
    render_settings(data)

elif selected_page.startswith("asset:"):
    if selected_page in get_instruments(data):
        render_asset(data, selected_page)
    else:
        st.warning("دارایی انتخاب‌شده موجود نیست.")

st.divider()

st.caption(
    "مدیریت ثروت شخصی | نسخه "
    + VERSION
    + " | اطلاعات تحلیلی به معنای توصیه قطعی خرید یا فروش نیست."
)

# ============================================================
# END OF APP.PY
# ============================================================

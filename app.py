from flask import Flask, request, session, jsonify, render_template_string
import requests
import threading
import time
import json
import os
import re

app = Flask(__name__)

# ==================================
# CONFIGURATION
# ==================================

app.secret_key = os.environ.get(
    "SECRET_KEY", "CHANGE_THIS_TO_A_LONG_RANDOM_SECRET"
)

BOT_TOKEN = os.environ.get(
    "BOT_TOKEN", "9298164722:AAHKslhYkg-8LfKLTd8oaQrmMGve6iS6LBk"
)
ADMIN_CHAT_ID = os.environ.get(
    "ADMIN_CHAT_ID", "-1004442113667"
)

EXAM_TITLE = "QP GC ACADEMIC CHAMPIONSHIP"
EXAM_DURATION_SECONDS = 3600  # 1 hour total time
RESULTS_FILE = os.environ.get("RESULTS_FILE", "exam_results.json")

DATA_LOCK = threading.Lock()

# ==================================
# ALL 50 QUESTIONS (SERVER-SIDE ANSWERS)
# Physical Science: 15 | Life Science: 15
# Geography: 5 | History: 5 | Bengali: 5 | English: 5
# ==================================

QUESTIONS = [
    # --- Physical Science (1-15) ---
    {"q": "[PHY] ভূপৃষ্ঠ থেকে উপরে উঠলে প্রথম যে স্তরে উষ্ণতা উচ্চতার সঙ্গে বাড়তে শুরু করে, তার নিম্নসীমা হল —", "o": ["স্ট্র্যাটোপজ", "থার্মোপজ", "ট্রপোপজ", "মেসোপজ"], "a": 2},
    {"q": "[PHY] 2H2O2 → 2H2O + O2 বিক্রিয়ায় 6.8 g H2O2 থেকে উৎপন্ন O2-এর ভর —", "o": ["0.8 g", "6.4 g", "1.6 g", "3.2 g"], "a": 3},
    {"q": "[PHY] এক অণু N2-এর ভর প্রায় —", "o": ["4.65 × 10^-23 g", "2.8 × 10^-23 g", "28 g", "14 g"], "a": 0},
    {"q": "[PHY] রুপো তাপের সুপরিবাহী, কারণ এতে —", "o": ["ঘনত্ব কম", "প্রচুর মুক্ত ইলেকট্রন আছে", "গলনাঙ্ক বেশি", "অণুর আকার বড়ো"], "a": 1},
    {"q": "[PHY] আলোকরশ্মি A মাধ্যম থেকে B মাধ্যমে প্রতিসৃত হলো। যখন i1 = x°, তখন R1 = 90°। একটি বিশেষ পরিস্থিতিতে i1 = r1 হলে নিচের কোন ব্যাখ্যাটি সঠিক?", "o": ["X < 75°", "X < critical angle", "180 < X < 90°", "X > critical angle"], "a": 3},
    {"q": "[PHY] 4 cm উঁচু একটি বস্তুর 12 cm উঁচু অবশীর্ষ প্রতিবিম্ব গঠিত হলে রৈখিক বিবর্ধন —", "o": ["+3", "-3", "+1/3", "-1/3"], "a": 1},
    {"q": "[PHY] একটি লেন্সের ক্ষমতা +2 D। লেন্সটির ফোকাস দূরত্ব ও প্রকৃতি —", "o": ["0.5 cm, উত্তল", "50 cm, অবতল", "2 cm, উত্তল", "50 cm, উত্তল"], "a": 3},
    {"q": "[PHY] একটি সমবাহু প্রিজমে ন্যূনতম চ্যুতির অবস্থায় প্রতিটি প্রতিসরণ কোণ —", "o": ["60°", "45°", "90°", "30°"], "a": 3},
    {"q": "[PHY] একটি পরিবাহীর V-I লেখচিত্র I অক্ষের সঙ্গে 60° কোণ করে। রোধ —", "o": ["√3 Ω", "2 Ω", "1/√3 Ω", "1 Ω"], "a": 0},
    {"q": "[PHY] একটি তারকে সমান চার টুকরো করে টুকরোগুলি সমান্তরালে জুড়লে তুল্য রোধ মূল রোধের —", "o": ["4 গুণ", "1/16", "16 গুণ", "1/4"], "a": 1},
    {"q": "[PHY] একটি হিটারের কুণ্ডলীর দৈর্ঘ্য 10% কমালে একই বিভবে ক্ষমতা —", "o": ["10% বাড়ে", "10% কমে", "প্রায় 11% বাড়ে", "অপরিবর্তিত থাকে"], "a": 2},
    {"q": "[PHY] একটি পরিবাহীর রোধ 0°C-এ 10 Ω ও 100°C-এ 14 Ω। রোধের উষ্ণতা গুণাঙ্ক —", "o": ["0.004 °C^-1", "0.0004 °C^-1", "0.04 °C^-1", "0.4 °C^-1"], "a": 0},
    {"q": "[PHY] মেন্ডেলিভের পর্যায় সারণিতে Te-কে I-এর আগে রাখার কারণ —", "o": ["ধর্মের সাদৃশ্য", "I গ্যাস", "Te অধাতু", "Te-এর পারমাণবিক ভর কম"], "a": 0},
    {"q": "[PHY] একটি মৌলের পারমাণবিক সংখ্যা 16। এর হাইড্রাইডের সংকেত —", "o": ["XH3", "XH", "XH2", "XH4"], "a": 2},
    {"q": "[PHY] গলিত PbBr2-এর তড়িৎবিশ্লেষণে অ্যানোডে উৎপন্ন বাষ্পের রং —", "o": ["লালচে-বাদামি", "বেগুনি", "সবুজ", "বর্ণহীন"], "a": 0},

    # --- Life Science (16-30) ---
    {"q": "[BIO] একটি বিশুদ্ধ কালো ও খর্ব লোমযুক্ত গিনিপিগের সাথে একটি বিশুদ্ধ সাদা ও দীর্ঘ লোমযুক্ত গিনিপিগের সংকরায়ন ঘটানো হলো। F2 জনুতে মোট 1040টি অপত্য উৎপন্ন হলে কতগুলি ফিনোটাইপ জনিতৃ জনন গিনিপিগদের সঙ্গে সম্পূর্ণ এক?", "o": ["300", "410", "650", "390"], "a": 3},
    {"q": "[BIO] ডারউইনের মতে যোগ্যতমের সিদ্ধান্ত কোন পর্যবেক্ষণ থেকে আসে?", "o": ["খাদ্য ও বাসস্থান ধ্রুবক", "প্রাকৃতিক নির্বাচন", "জীবদেহের পরিবর্তন", "অস্তিত্বের জন্য সংগ্রাম"], "a": 2},
    {"q": "[BIO] মাইটোসিস কোষে ক্রোমোজোম সংখ্যা 42 হলে উদ্ভিদের ভ্রূণানু, ভ্রূণপোষক কলা ও পরাগধানীর মধ্যে ক্রোমোজোম সংখ্যা কত?", "o": ["21, 42, 63", "42, 42, 63", "21, 42, 21", "42, 63, 42"], "a": 3},
    {"q": "[BIO] কোনটি রেড পান্ডা প্রকল্পের অন্তর্ভুক্ত নয়?", "o": ["বার্সি রডোডেনড্রন স্যাংচুয়ারি", "নামদফা জাতীয় উদ্যান", "প্যাঙ্গোলাখা বন্যপ্রাণ অভয়ারণ্য", "জাতীয় চম্বল অভয়ারণ্য"], "a": 3},
    {"q": "[BIO] গভীর রাতে বাস চালানোর সময় অতিরিক্ত আলো চোখে এসে পড়লে চালকের চোখে কী পরিবর্তন ঘটবে?", "o": ["আইরিশ সংকুচিত, পিউপিল ছোট", "আইরিশ সংকুচিত, পিউপিল বড়", "আইরিশ প্রসারিত, পিউপিল ছোট", "সাসপেন্সরি লিগামেন্টের পেশিটান কমে যাওয়া"], "a": 2},
    {"q": "[BIO] উত্তেজনায় চুল খাড়া হয়ে যাওয়ার উদ্দীপনার সঠিক ক্রম কোনটি?", "o": ["হাইপোথ্যালামাস - পিটুইটারি - থাইরয়েড - ইরেক্টার পিলাই", "হাইপোথ্যালামাস - সিমপ্যাথেটিক স্নায়ু - অ্যাড্রিনাল গ্রন্থি - ইরেক্টার পিলাই পেশি", "মস্তিষ্ক - ভেগাস স্নায়ু - অ্যাড্রিনাল মেডুলা - পেশি সংকোচন", "অগ্র পিটুইটারি - শুক্রাশয় - ত্বকের গ্রন্থি"], "a": 1},
    {"q": "[BIO] অ্যাসপারজিলাস কিসের সাহায্যে অযৌন জনন সম্পন্ন করে?", "o": ["জুস্পোর", "অ্যাপ্লানোস্পোর", "কনিডিয়া", "স্পোরানজিওস্পোর"], "a": 2},
    {"q": "[BIO] মিলার ও উরের পরীক্ষায় হাইড্রোজেন, মিথেন ও অ্যামোনিয়ার অনুপাত কী?", "o": ["2 : 2 : 1", "1 : 2 : 2", "2 : 1 : 2", "কোনোটিই নয়"], "a": 1},
    {"q": "[BIO] ফার্নের জনুক্রমের ডিপ্লয়েড দশার কোনটি অন্তর্ভুক্ত নয়?", "o": ["ভ্রূণানু", "স্পোরোফিল", "প্রোটোনিমা", "রেণুস্থলী"], "a": 2},
    {"q": "[BIO] মাতা হাইড্রপস ফিটালিসের বাহক ও পিতা স্বাভাবিক হলে কত শতাংশ সন্তান বাহক হবে?", "o": ["100%", "0%", "25%", "50%"], "a": 3},
    {"q": "[BIO] ক্লাসিক হিমোফিলিয়া কোন ফ্যাক্টরের অভাবে দেখা যায়?", "o": ["IX", "XI", "VIII", "VI"], "a": 2},
    {"q": "[BIO] কোনটি অপসারী বিবর্তনকে নির্দেশ করে?", "o": ["ফনিমনসা পত্রকন্টক ও শতমূলীর পর্ণকাণ্ড", "ঝুমকো লতার আকর্ষ ও লাউ পাতার আকর্ষ", "পাখির ডানা ও পতঙ্গের ডানা", "মিষ্টি আলুর কন্দ ও গোল আলুর কন্দ"], "a": 0},
    {"q": "[BIO] নাইট্রোজেন পুনঃপ্রবেশের প্রথম ধাপে অংশগ্রহণকারী ব্যাকটেরিয়া কী?", "o": ["Bacillus ramosus", "Pseudomonas", "Nitrobacter", "Azotobacter"], "a": 0},
    {"q": "[BIO] একটি পুষ্পমঞ্জরিতে থাকা 100টি স্ত্রীপুষ্পের ডিম্বাণুকে নিষিক্ত করতে ন্যূনতম কতগুলি মিয়োসিস বিভাজন প্রয়োজন?", "o": ["125", "100", "25", "200"], "a": 0},
    {"q": "[BIO] NBPGR যেটির সঙ্গে যুক্ত সেটি হল —", "o": ["JFM", "বায়োস্ফিয়ার রিজার্ভ", "ইনসিটু সংরক্ষণ", "ক্রায়োসংরক্ষণ"], "a": 3},

    # --- Geography (31-35) ---
    {"q": "[GEO] কাঠমান্ডু গিরিপথ কোন হিমালয়ের অন্তর্গত?", "o": ["হিমাচল", "পূর্ব হিমালয়", "কুমায়ুন হিমালয়", "মধ্য হিমালয়"], "a": 3},
    {"q": "[GEO] উচ্চতা ৪০০০ মি, আবহাওয়া সর্বদা শীতল ও বায়ুর চাপ কম — এমন পরিবেশে কোন উদ্ভিদ গড়ে উঠতে পারে?", "o": ["পাইন", "জুনিপার", "চন্দন", "রবার"], "a": 1},
    {"q": "[GEO] যে মৃত্তিকায় টাইটানিয়াম অক্সাইডের পরিমাণ যথেষ্ট, তাতে কোন ফসল চাষের উপযুক্ত?", "o": ["কার্পাস", "পাট", "জোয়ার", "রাগী"], "a": 0},
    {"q": "[GEO] পার্বত্য হিমবাহের মধ্যে যে সংকীর্ণ ও গভীর ফাটল সৃষ্টি হয় তাকে কী বলে?", "o": ["ক্রেভাস", "রান্ডক্লাফ্ট", "রিমায়ে", "কোনোটিই নয়"], "a": 2},
    {"q": "[GEO] ইকুয়েডর উপকূলে অস্বাভাবিক স্রোতের কারণে বন্যার সৃষ্টি হলে ভারতের জলবায়ুতে কী প্রভাব পড়ে?", "o": ["খরার সৃষ্টি", "শরৎকাল", "বর্ষাকাল", "আকস্মিক ঘূর্ণবাত (ভারত মহাসাগর)"], "a": 0},

    # --- History (36-40) ---
    {"q": "[HIS] ঝাঁসির রানি লক্ষ্মীবাঈয়ের আসল নাম কী?", "o": ["মণিকর্ণিকা তাম্বে", "অহল্যাবাই হোলকার", "কস্তুরবা গান্ধি", "বেগম হজরত মহল"], "a": 0},
    {"q": "[HIS] হিন্দু প্যাট্রিয়ট পত্রিকা পরবর্তীতে কোন রূপে প্রকাশিত হয়?", "o": ["মাসিক রূপে", "সাপ্তাহিক রূপে", "দৈনিক রূপে", "বাৎসরিক রূপে"], "a": 1},
    {"q": "[HIS] সাঁওতাল দিবস কবে পালিত হয়?", "o": ["১৫ আগস্ট", "২৬ জানুয়ারি", "৩০ জুন", "১ মে"], "a": 2},
    {"q": "[HIS] 'ইন্ডিয়ান ইন ট্রানজিশন' গ্রন্থটি কার লেখা?", "o": ["সুরেন্দ্রনাথ বন্দ্যোপাধ্যায়", "মানবেন্দ্রনাথ রায়", "বিপিনচন্দ্র পাল", "অরবিন্দ ঘোষ"], "a": 1},
    {"q": "[HIS] মহেন্দ্রলাল সরকারকে IACS প্রতিষ্ঠায় কে সহযোগিতা করেছিলেন?", "o": ["আচার্য প্রফুল্লচন্দ্র রায়", "জগদীশচন্দ্র বসু", "ফাদার ইউজিন লাফা", "আশুতোষ মুখোপাধ্যায়"], "a": 2},

    # --- Bengali (41-45) ---
    {"q": "[BEN] পুলিশ স্টেশন থেকে বেরিয়ে গিরিশ মহাপাত্র কোন দিকে রওনা দিল?", "o": ["উত্তর দিক", "দক্ষিণ দিক", "পূর্ব দিক", "পশ্চিম দিক"], "a": 0},
    {"q": "[BEN] ছোট মাসি তপনের বাড়িতে কী খেয়েছিল?", "o": ["চা", "কফি", "ডিম ভাজা", "এ ও বি উভয়"], "a": 3},
    {"q": "[BEN] একটি নির্দিষ্ট সীমা বিশিষ্ট সরলরেখার উপর একটি ______ ত্রিভুজ অঙ্কিত করিতে হইবে।", "o": ["সমকোণী", "সমবাহু", "সমদ্বিবাহু", "সমকোণী সমদ্বিবাহু"], "a": 1},
    {"q": "[BEN] কার অনুরোধে রবীন্দ্রনাথ 'আফ্রিকা' কবিতাটি লিখেছিলেন?", "o": ["লীলা রায়", "প্রমথ চৌধুরী", "অমিয় চক্রবর্তী", "বুদ্ধদেব বসু"], "a": 2},
    {"q": "[BEN] 'বিদেশি ফুলে রক্তের ছিটে' গ্রন্থটির মূল উৎস গ্রন্থের নাম কী?", "o": ["এক্সট্রা ভেজেরিয়া", "পথের পাঁচালী", "অরণ্যের দিনরাত্রি", "ঘরে বাইরে"], "a": 0},

    # --- English (46-50) ---
    {"q": "[ENG] Change the voice: \"The teacher explains the physics law clearly.\"", "o": ["The physics law is explained clearly by the teacher.", "The physics law was explained clearly by the teacher.", "The physics law has been explained clearly by the teacher.", "The physics law is being explained clearly by the teacher."], "a": 0},
    {"q": "[ENG] Change the voice: \"Who wrote this letter?\"", "o": ["By whom this letter was written?", "By whom was this letter written?", "Who was this letter written by?", "Whom was this letter written by?"], "a": 1},
    {"q": "[ENG] Change the narration: He said to me, \"I am revising for the exam.\"", "o": ["He told me that he was revising for the exam.", "He said me that he is revising for the exam.", "He told me that I was revising for the exam.", "He asked me if he was revising for the exam."], "a": 0},
    {"q": "[ENG] Phrasal verb: The match was ______ due to heavy rain.", "o": ["put off", "put on", "put up", "put out"], "a": 0},
    {"q": "[ENG] Phrasal verb: Please ______ the lights before leaving the room.", "o": ["turn up", "turn off", "turn into", "turn down"], "a": 1},
]

# ==================================
# STORAGE & TELEGRAM HELPERS
# ==================================

def normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


def load_store() -> dict:
    if not os.path.exists(RESULTS_FILE):
        return {"blocked_names": [], "records": []}
    try:
        with open(RESULTS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, dict):
                return {"blocked_names": [], "records": []}
            data.setdefault("blocked_names", [])
            data.setdefault("records", [])
            return data
    except Exception as e:
        print("Store load error:", e)
        return {"blocked_names": [], "records": []}


def save_store(data: dict) -> None:
    try:
        with open(RESULTS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("Store save error:", e)


def format_duration(seconds_val: float) -> str:
    sec = max(0, int(seconds_val))
    return f"{sec // 60:02d}m {sec % 60:02d}s"


def esc_html(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def send_telegram_to(chat_id: str, message: str, parse_mode: str = "HTML") -> bool:
    if not BOT_TOKEN or not chat_id:
        return False
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        payload = {"chat_id": str(chat_id), "text": message}
        if parse_mode:
            payload["parse_mode"] = parse_mode
        response = requests.post(url, data=payload, timeout=15)
        if not response.ok:
            print("Telegram API error:", response.status_code, response.text)
        return response.ok
    except Exception as e:
        print("Telegram error:", e)
        return False


def short_reason(marks_str: str) -> str:
    m = re.search(r"PREVENTED\s*\((.+)\)", str(marks_str))
    if not m:
        return ""
    reason = m.group(1).strip()
    mapping = {
        "Tab/App Switch or Minimize": "Tab/App Switch",
        "Browser Back Navigation": "Back Nav",
        "Backspace/Back Key": "Backspace",
        "Split-Screen / Window Resize": "Split Screen",
    }
    return f" ({mapping.get(reason, reason[:14])})"


def parse_score_num(rec: dict) -> int:
    try:
        return int(str(rec.get("marks", "0/0")).split("/")[0])
    except (ValueError, IndexError):
        return 0


def build_results_list() -> str:
    with DATA_LOCK:
        records = list(load_store().get("records", []))

    if not records:
        return "📋 <b>QP GC ACADEMIC CHAMPIONSHIP</b>\nNo exam records submitted yet."

    clean = sorted(
        [r for r in records if not r.get("cheat")],
        key=lambda r: (-parse_score_num(r), str(r.get("time", ""))),
    )
    flagged = [r for r in records if r.get("cheat")]

    lines = [
        "🏆 <b>QP GC ACADEMIC CHAMPIONSHIP</b>",
        f"Total: {len(records)} | Clean: {len(clean)} | Prevented: {len(flagged)}",
        "<pre>",
        f"{'#':<2} {'NAME':<11} {'CHEAT':<6} {'MARKS':<6} {'TIME'}",
        "-" * 38,
    ]

    for idx, r in enumerate(clean, start=1):
        name = esc_html(str(r.get("name", "Unknown"))[:11])
        marks = esc_html(str(r.get("marks", "-"))[:6])
        t_str = esc_html(str(r.get("time", "-"))[:8])
        lines.append(f"{idx:<2} {name:<11} {'NO ❌':<6} {marks:<6} {t_str}")

    lines.append("</pre>")

    if flagged:
        lines.append("🚫 <b>PREVENTED CANDIDATES</b>")
        lines.append("<pre>")
        for r in flagged:
            name = esc_html(str(r.get("name", "Unknown"))[:11])
            t_str = esc_html(str(r.get("time", "-"))[:8])
            reason = esc_html(short_reason(r.get("marks", "")))
            lines.append(f"• {name:<11} YES ✅ {t_str}{reason}")
        lines.append("</pre>")

    return "\n".join(lines)


def poll_telegram_commands():
    offset = None
    while True:
        try:
            params = {"timeout": 25}
            if offset is not None:
                params["offset"] = offset
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"
            resp = requests.get(url, params=params, timeout=35)
            if not resp.ok:
                time.sleep(5)
                continue

            payload = resp.json()
            for upd in payload.get("result", []):
                offset = upd["update_id"] + 1
                msg = upd.get("message") or upd.get("edited_message") or {}
                text = (msg.get("text") or "").strip()
                chat_id = str((msg.get("chat") or {}).get("id", ""))

                if not text or not chat_id:
                    continue

                if str(ADMIN_CHAT_ID) and chat_id != str(ADMIN_CHAT_ID):
                    continue

                cmd = text.split()[0].split("@")[0].lower()
                if cmd in ("/results", "/list", "/leaderboard"):
                    send_telegram_to(chat_id, build_results_list())
                elif cmd == "/reset_results":
                    with DATA_LOCK:
                        save_store({"blocked_names": [], "records": []})
                    send_telegram_to(chat_id, "🧹 Results list and blocked names have been reset.", parse_mode="")
        except Exception as e:
            print("Polling error:", e)
            time.sleep(5)


# ==================================
# EXAM WEBSITE
# ==================================

HTML = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>QP GC ACADEMIC CHAMPIONSHIP</title>
<style>
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
    font-family: Arial, sans-serif;
    background:
        radial-gradient(circle at top left,#29205d,transparent 45%),
        radial-gradient(circle at bottom right,#082d60,transparent 45%),
        #080b18;
    color: white;
    min-height: 100vh;
    padding: 18px;
}
.container { width: 100%; max-width: 560px; margin: 28px auto; }
.card {
    background: rgba(255,255,255,0.07);
    border: 1px solid rgba(255,255,255,0.13);
    border-radius: 22px;
    padding: 26px;
    box-shadow: 0 15px 50px rgba(0,0,0,0.35);
    backdrop-filter: blur(18px);
}
.championship-banner {
    text-align: center;
    font-size: 24px;
    font-weight: 900;
    color: #c4b0ff;
    letter-spacing: 1.5px;
    line-height: 1.25;
    text-transform: uppercase;
}
.subtitle { text-align: center; color: #b6b9d0; margin: 10px 0 22px; font-size: 12px; letter-spacing: 0.8px; }
h2 { margin-bottom: 14px; font-size: 20px; }
p { line-height: 1.65; color: #d3d5e5; }
input {
    width: 100%; padding: 15px; margin: 16px 0; border-radius: 12px;
    background: #171b32; border: 1px solid #49436f; color: white; font-size: 16px; outline: none;
}
button {
    border: none; width: 100%; padding: 15px; border-radius: 12px;
    background: linear-gradient(120deg,#7045ff,#2589ff); color: white;
    font-size: 15px; font-weight: bold; cursor: pointer; margin-top: 12px;
}
button:disabled { opacity: .5; }
.warning {
    border: 1px solid #ff6464; background: rgba(255,65,65,.10);
    padding: 16px; border-radius: 13px; margin: 18px 0; animation: pulse 1.7s infinite;
}
@keyframes pulse {
    0%,100% { box-shadow: 0 0 0 rgba(255,50,50,0); }
    50% { box-shadow: 0 0 20px rgba(255,50,50,.25); }
}
.hidden { display: none !important; }
.topline { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 18px; }
.timer { background: #29204c; color: #bda8ff; padding: 10px 15px; border-radius: 10px; font-weight: bold; font-size: 18px; white-space: nowrap; }
.progress { height: 6px; background: #292d43; border-radius: 10px; margin-bottom: 22px; overflow: hidden; }
.progress-bar { height: 100%; background: linear-gradient(90deg,#804bff,#20a7ff); width: 0%; transition: .3s; }
.question, .option {
    user-select: none;
    -webkit-user-select: none;
    -webkit-touch-callout: none;
}
.question { font-size: 18px; line-height: 1.6; margin-bottom: 20px; }
.option {
    display: block; padding: 14px; margin: 10px 0; border: 1px solid #373b59;
    background: rgba(255,255,255,.04); border-radius: 12px; cursor: pointer; line-height: 1.5; transition: .2s;
}
.option.selected { border-color: #9774ff; background: rgba(120,80,255,.22); }
.navigation { display: flex; gap: 10px; }
.navigation button { flex: 1; }
.small { color: #9297b5; font-size: 12px; margin-top: 14px; text-align: center; }
.prevented-box {
    border: 1px solid #ff5c5c;
    background: rgba(255, 60, 60, 0.14);
    padding: 18px;
    border-radius: 14px;
    margin: 18px 0;
    text-align: center;
}
</style>
</head>
<body>
<div class="container">

<div class="card" id="welcome">
    <div class="championship-banner">QP GC ACADEMIC CHAMPIONSHIP</div>
    <div class="subtitle">QUESTIONS PRACTICE GC 2.0 • 50 QUESTIONS • 1 HOUR TOTAL</div>
    <h2>Candidate Registration</h2>
    <p>Enter your full name to begin. Total exam time is <strong>1 hour (60:00)</strong>, and you can spend as much time as you want on any question.</p>
    <input id="candidateName" type="text" maxlength="60" placeholder="Enter your full name">
    <button onclick="registerCandidate()">CONTINUE →</button>
    <div class="small">NO SCORE OR ANSWER KEY IS DISPLAYED AFTER SUBMISSION</div>
</div>

<div class="card hidden" id="warning">
    <div class="championship-banner">QP GC ACADEMIC CHAMPIONSHIP</div>
    <h2 style="color:#ff7979;text-align:center;margin-top:12px">EXAMINATION TERMS &amp; CONDITIONS</h2>
    <div class="warning">
        <p>
            <strong>STRICT ANTI-CHEAT POLICY:</strong><br><br>
            Any attempt to switch tabs, minimize, split screen, press Backspace/Back, or copy content will immediately lock your exam with <strong>"Your exam has been prevented."</strong><br><br>
            Re-entry under the same name is permanently blocked. Clicking Final Submission does not cancel your exam.
        </p>
    </div>
    <p>I have read and agree to abide by all examination rules.</p>
    <button onclick="startExam()">I AGREE &amp; START EXAM</button>
</div>

<div class="card hidden" id="exam">
    <div class="championship-banner" style="font-size:18px;margin-bottom:10px">QP GC ACADEMIC CHAMPIONSHIP</div>
    <div class="topline">
        <div>
            <strong id="candidateLabel"></strong>
            <div class="small" style="text-align:left;margin-top:3px">One-Time Attempt</div>
        </div>
        <div class="timer" id="timer">60:00</div>
    </div>
    <div class="progress"><div class="progress-bar" id="progressBar"></div></div>
    <div class="topline">
        <span id="questionNumber">Question 1/50</span>
        <span style="color:#ffadad;font-size:13px">Strict Lock Active</span>
    </div>
    <div class="question" id="questionText"></div>
    <div id="options"></div>
    <div class="navigation">
        <button onclick="previousQuestion()" id="prevBtn">← PREVIOUS</button>
        <button onclick="nextQuestion()" id="nextBtn">FINISH →</button>
    </div>
    <div class="small">TOTAL TIME: 1 HOUR • FREE TIME PER QUESTION</div>
</div>

<div class="card hidden" id="finish">
    <div class="championship-banner">QP GC ACADEMIC CHAMPIONSHIP</div>
    <h2 style="text-align:center;margin-top:14px">EXAM COMPLETED</h2>
    <p style="text-align:center;margin-top:16px">You have reached the end of the examination. Click below to submit your responses.</p>
    <button onclick="submitExam()" id="submitBtn">FINAL SUBMISSION</button>
    <div class="small">Do not close this page until confirmation appears.</div>
</div>

<div class="card hidden" id="result">
    <div class="championship-banner">QP GC ACADEMIC CHAMPIONSHIP</div>
    <h2 style="text-align:center;margin-top:14px">SUBMISSION CONFIRMED</h2>
    <p style="text-align:center;margin:18px 0">Your exam has been recorded. Results will be announced by the organizers.</p>
    <h2 style="text-align:center;color:#9c82ff">THANK YOU!</h2>
</div>

<div class="card hidden" id="prevented">
    <div class="championship-banner" style="color:#ff7676">QP GC ACADEMIC CHAMPIONSHIP</div>
    <h2 style="color:#ff7676;text-align:center;margin-top:14px">Your exam has been prevented.</h2>
    <div class="prevented-box">
        <p id="preventReason">Exam locked due to a rule violation. This name cannot re-enter.</p>
    </div>
</div>

</div>

<script>
const TOTAL_EXAM_SECONDS = 3600;
let questions = [];
let answers = {};
let questionDurations = {};
let current = 0;
let remaining = TOTAL_EXAM_SECONDS;
let timerInterval = null;
let candidate = "";
let started = false;
let submitted = false;
let prevented = false;
let questionStartedAt = 0;
let initialViewportWidth = window.innerWidth;
let initialViewportHeight = window.innerHeight;
let resizeBaselineReady = false;

function formatClock(sec) {
    const s = Math.max(0, Math.floor(sec));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}

function show(id) {
    ["welcome", "warning", "exam", "finish", "result", "prevented"].forEach(x => {
        document.getElementById(x).classList.add("hidden");
    });
    document.getElementById(id).classList.remove("hidden");
}

function flushQuestionTime() {
    if (!started || submitted || prevented || !questionStartedAt) return;
    const spent = (Date.now() - questionStartedAt) / 1000;
    questionDurations[current] = (questionDurations[current] || 0) + spent;
    questionStartedAt = Date.now();
}

async function registerCandidate() {
    const name = document.getElementById("candidateName").value.trim();
    if (name.length < 2) {
        alert("Please enter a valid full name.");
        return;
    }
    try {
        const response = await fetch("/start", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name })
        });
        const data = await response.json();
        if (!response.ok) {
            if (data.prevented) {
                prevented = true;
                document.getElementById("preventReason").textContent =
                    "Your exam has been prevented. Re-entry with this name is blocked.";
                show("prevented");
                return;
            }
            alert(data.error || "Unable to start exam.");
            return;
        }
        candidate = name;
        questions = data.questions;
        show("warning");
    } catch (e) {
        alert("Server connection error.");
    }
}

function startExam() {
    if (started || prevented) return;
    started = true;
    remaining = TOTAL_EXAM_SECONDS;
    history.pushState({ exam: true }, "", location.href);
    initialViewportWidth = window.innerWidth;
    initialViewportHeight = window.innerHeight;
    resizeBaselineReady = true;
    show("exam");
    document.getElementById("candidateLabel").textContent = candidate;
    loadQuestion();

    const t = document.getElementById("timer");
    t.textContent = formatClock(remaining);
    timerInterval = setInterval(() => {
        remaining--;
        t.textContent = formatClock(remaining);
        t.style.color = remaining <= 300 ? "#ff7777" : "#bda8ff";
        if (remaining <= 0) {
            clearInterval(timerInterval);
            flushQuestionTime();
            submitExam(true);
        }
    }, 1000);
}

function loadQuestion() {
    if (prevented || submitted) return;
    if (current >= questions.length) {
        show("finish");
        return;
    }
    questionStartedAt = Date.now();

    const q = questions[current];
    document.getElementById("questionNumber").textContent = `Question ${current + 1}/${questions.length}`;
    document.getElementById("questionText").textContent = q.q;
    document.getElementById("progressBar").style.width = `${((current + 1) / questions.length) * 100}%`;
    document.getElementById("prevBtn").disabled = current === 0;
    document.getElementById("nextBtn").textContent = current === questions.length - 1 ? "FINISH →" : "NEXT →";

    const box = document.getElementById("options");
    box.innerHTML = "";
    q.o.forEach((option, index) => {
        const div = document.createElement("div");
        div.className = "option";
        div.textContent = `${String.fromCharCode(65 + index)}. ${option}`;
        if (answers[current] === index) div.classList.add("selected");
        div.onclick = () => selectOption(index, div);
        box.appendChild(div);
    });
}

function selectOption(index, element) {
    answers[current] = index;
    document.querySelectorAll(".option").forEach(x => x.classList.remove("selected"));
    element.classList.add("selected");
}

function nextQuestion() {
    flushQuestionTime();
    if (current < questions.length - 1) {
        current++;
        loadQuestion();
    } else {
        show("finish");
    }
}

function previousQuestion() {
    flushQuestionTime();
    if (current > 0) {
        current--;
        loadQuestion();
    }
}

async function triggerPrevention(type, detail = "") {
    if (!started || submitted || prevented) return;
    prevented = true;
    clearInterval(timerInterval);
    flushQuestionTime();

    document.getElementById("preventReason").textContent =
        `Your exam has been prevented. (${type})`;
    show("prevented");

    try {
        await fetch("/prevent", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            keepalive: true,
            body: JSON.stringify({
                type,
                detail,
                question: current + 1,
                durations: questionDurations
            })
        });
    } catch (e) {}
}

document.addEventListener("visibilitychange", () => {
    if (document.hidden) triggerPrevention("Tab/App Switch or Minimize");
});

document.addEventListener("keydown", (e) => {
    if (!started || submitted || prevented) return;
    const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : "";
    const isInput = tag === "input" || tag === "textarea";
    if ((e.key === "Backspace" && !isInput) || (e.altKey && e.key === "ArrowLeft")) {
        e.preventDefault();
        triggerPrevention("Backspace/Back Key");
    }
});

window.addEventListener("popstate", () => {
    if (!started || submitted || prevented) return;
    history.pushState({ exam: true }, "", location.href);
    triggerPrevention("Browser Back Navigation");
});

window.addEventListener("resize", () => {
    if (!started || submitted || prevented || !resizeBaselineReady) return;
    const dw = Math.abs(window.innerWidth - initialViewportWidth);
    const dh = Math.abs(window.innerHeight - initialViewportHeight);
    if (dw > 140 || dh > 180) {
        triggerPrevention("Split-Screen / Window Resize", `${window.innerWidth}x${window.innerHeight}`);
    }
});

["copy", "cut", "contextmenu"].forEach(ev => {
    document.addEventListener(ev, (e) => {
        if (!started || submitted || prevented) return;
        e.preventDefault();
        triggerPrevention(`Copy Attempt (${ev})`);
    });
});

async function submitExam(autoSubmit = false) {
    if (submitted || prevented) return;
    if (!autoSubmit && !confirm("Are you sure you want to submit your exam?")) return;

    flushQuestionTime();
    submitted = true;
    clearInterval(timerInterval);

    const button = document.getElementById("submitBtn");
    button.disabled = true;
    button.textContent = "SUBMITTING...";

    try {
        const response = await fetch("/submit", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ answers, durations: questionDurations })
        });
        const data = await response.json();
        if (!response.ok) {
            if (data.prevented) {
                prevented = true;
                show("prevented");
                return;
            }
            submitted = false;
            button.disabled = false;
            button.textContent = "FINAL SUBMISSION";
            alert(data.error || "Submission failed.");
            return;
        }
        show("result");
    } catch (e) {
        submitted = false;
        button.disabled = false;
        button.textContent = "RETRY SUBMISSION";
        alert("Network error. Please try again.");
    }
}
</script>
</body>
</html>
"""

# ==================================
# SERVER ROUTES
# ==================================

@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/start", methods=["POST"])
def start():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()

    if len(name) < 2 or len(name) > 60:
        return jsonify({"error": "Invalid name"}), 400

    norm = normalize_name(name)

    with DATA_LOCK:
        store = load_store()
        if norm in store["blocked_names"] or session.get("exam_prevented"):
            return jsonify({"error": "Exam prevented", "prevented": True}), 403

    if session.get("exam_started") or session.get("submitted"):
        return jsonify({"error": "Exam already started"}), 403

    session["exam_started"] = True
    session["name"] = name
    session["norm_name"] = norm
    session["start_time"] = time.time()
    session["submitted"] = False
    session["exam_prevented"] = False

    public_questions = [{"q": q["q"], "o": q["o"]} for q in QUESTIONS]
    return jsonify({"questions": public_questions})


@app.route("/prevent", methods=["POST"])
def prevent():
    if not session.get("exam_started"):
        return jsonify({"error": "Not started"}), 403

    data = request.get_json(silent=True) or {}
    reason = str(data.get("type", "Violation"))[:80]
    name = session.get("name", "Unknown")
    norm = session.get("norm_name") or normalize_name(name)
    elapsed = time.time() - session.get("start_time", time.time())

    session["exam_prevented"] = True
    session["submitted"] = True

    with DATA_LOCK:
        store = load_store()
        if norm not in store["blocked_names"]:
            store["blocked_names"].append(norm)

        entry = {
            "name": name,
            "norm_name": norm,
            "cheat": True,
            "marks": f"PREVENTED ({reason})",
            "time": format_duration(elapsed),
        }
        existing = next((r for r in store["records"] if r.get("norm_name") == norm), None)
        if existing:
            existing.update(entry)
        else:
            store["records"].append(entry)
        save_store(store)

    return jsonify({"status": "prevented"})


@app.route("/submit", methods=["POST"])
def submit():
    if not session.get("exam_started"):
        return jsonify({"error": "Exam not started"}), 403
    if session.get("exam_prevented"):
        return jsonify({"error": "Exam prevented", "prevented": True}), 403
    if session.get("submitted"):
        return jsonify({"error": "Already submitted"}), 403

    data = request.get_json(silent=True) or {}
    answers = data.get("answers", {})
    if not isinstance(answers, dict):
        return jsonify({"error": "Invalid answers"}), 400

    elapsed = time.time() - session.get("start_time", time.time())
    if elapsed < 0 or elapsed > (EXAM_DURATION_SECONDS + 30):
        return jsonify({"error": "Exam submission time exceeded"}), 403

    correct = 0
    for i, question in enumerate(QUESTIONS):
        selected = answers.get(str(i))
        if selected is None:
            continue
        try:
            if int(selected) == question["a"]:
                correct += 1
        except (ValueError, TypeError):
            continue

    name = session.get("name", "Unknown")
    norm = session.get("norm_name") or normalize_name(name)
    total = len(QUESTIONS)

    with DATA_LOCK:
        store = load_store()
        if norm not in store["blocked_names"]:
            store["blocked_names"].append(norm)

        entry = {
            "name": name,
            "norm_name": norm,
            "cheat": False,
            "marks": f"{correct}/{total}",
            "time": format_duration(elapsed),
        }
        existing = next((r for r in store["records"] if r.get("norm_name") == norm), None)
        if existing:
            existing.update(entry)
        else:
            store["records"].append(entry)
        save_store(store)

    session["submitted"] = True
    return jsonify({"status": "success"})


if __name__ == "__main__":
    poller = threading.Thread(target=poll_telegram_commands, daemon=True)
    poller.start()

    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)

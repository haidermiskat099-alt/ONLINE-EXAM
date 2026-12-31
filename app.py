from flask import Flask, request, jsonify, render_template_string, make_response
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
# IN-MEMORY ATTEMPT TRACKER (FIRST-ATTEMPT LOCK)
# ==================================

ACTIVE_SESSIONS = {}  # token -> {"name", "norm_name", "start_time", "finalized"}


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
        "Copy Shortcut": "Copy Shortcut",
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
    reattempts = sum(1 for r in records if int(r.get("attempts", 1)) > 1)

    lines = [
        "🏆 <b>QP GC ACADEMIC CHAMPIONSHIP</b>",
        f"Total: {len(records)} | Clean: {len(clean)} | Prevented: {len(flagged)} | Re-attempts: {reattempts}",
        "<pre>",
        f"{'#':<2} {'NAME':<10} {'ATT':<3} {'CHEAT':<5} {'MARKS':<5} {'TIME'}",
        "-" * 41,
    ]

    for idx, r in enumerate(clean, start=1):
        name = esc_html(str(r.get("name", "Unknown"))[:10])
        att = int(r.get("attempts", 1))
        marks = esc_html(str(r.get("marks", "-"))[:5])
        t_str = esc_html(str(r.get("time", "-"))[:8])
        lines.append(f"{idx:<2} {name:<10} {att:<3} {'NO':<5} {marks:<5} {t_str}")

    lines.append("</pre>")

    if flagged:
        lines.append("🚫 <b>PREVENTED CANDIDATES (FIRST ATTEMPT LOCKED)</b>")
        lines.append("<pre>")
        for r in flagged:
            name = esc_html(str(r.get("name", "Unknown"))[:10])
            att = int(r.get("attempts", 1))
            t_str = esc_html(str(r.get("time", "-"))[:8])
            reason = esc_html(short_reason(r.get("marks", "")))
            lines.append(f"• {name:<10} A{att} YES {t_str}{reason}")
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
                        ACTIVE_SESSIONS.clear()
                    send_telegram_to(chat_id, "🧹 Results list and attempt locks have been reset.", parse_mode="")
        except Exception as e:
            print("Polling error:", e)
            time.sleep(5)


# ==================================
# EXAM WEBSITE (CBT WHITE + SMART ANTI-CHEAT + INSTANT ANIMATED SUBMIT)
# ==================================

HTML = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>QP GC ACADEMIC CHAMPIONSHIP • CBT</title>
<style>
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
    font-family: "Inter", "Segoe UI", Arial, sans-serif;
    color: #0f172a;
    min-height: 100vh;
    background-color: #f6f7fa;
    background-image:
        url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='420' height='260' viewBox='0 0 420 260'%3E%3Cg fill='none' stroke='%230f172a' stroke-opacity='0.045' stroke-width='1'%3E%3Cpath d='M0 210 Q 55 95, 110 155 T 220 120 T 330 175 T 420 90'/%3E%3Cpath d='M25 40 L25 235 M25 235 L395 235'/%3E%3Ccircle cx='355' cy='62' r='28'/%3E%3C/g%3E%3Cg fill='%230f172a' fill-opacity='0.05' font-family='Georgia, serif' font-size='14'%3E%3Ctext x='42' y='72'%3E%E2%88%87%C3%97E = -%E2%88%82B/%E2%88%82t%3C/text%3E%3Ctext x='235' y='52'%3Ey = sin(kx-%CF%89t)%3C/text%3E%3Ctext x='255' y='215'%3E%E2%88%AB f(x) dx%3C/text%3E%3C/g%3E%3C/svg%3E"),
        linear-gradient(to right, rgba(15,23,42,0.035) 1px, transparent 1px),
        linear-gradient(to bottom, rgba(15,23,42,0.035) 1px, transparent 1px);
    background-size: 420px 260px, 28px 28px, 28px 28px;
    padding: 20px 14px;
}
.shell { width: 100%; max-width: 820px; margin: 18px auto; }
.topbar {
    background: #ffffff;
    border: 1px solid #d8dee9;
    border-radius: 14px;
    padding: 16px 22px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    margin-bottom: 14px;
    box-shadow: 0 2px 10px rgba(15,23,42,0.04);
}
.brand-title { font-size: 22px; font-weight: 900; letter-spacing: 0.6px; color: #0f172a; text-transform: uppercase; }
.brand-sub { font-size: 11px; font-weight: 700; letter-spacing: 1.2px; color: #475569; text-transform: uppercase; margin-top: 3px; }
.badge { font-size: 11px; font-weight: 700; padding: 6px 10px; border-radius: 8px; border: 1px solid #cbd5e1; background: #f8fafc; color: #1e293b; letter-spacing: 0.5px; }
.card {
    background: rgba(255,255,255,0.97);
    border: 1px solid #d8dee9;
    border-radius: 14px;
    padding: 26px;
    box-shadow: 0 8px 28px rgba(15,23,42,0.05);
    animation: cardIn 0.28s ease;
}
@keyframes cardIn {
    from { opacity: 0; transform: translateY(8px); }
    to { opacity: 1; transform: translateY(0); }
}
.hidden { display: none !important; }
h2 { font-size: 20px; font-weight: 800; color: #0f172a; margin-bottom: 10px; }
p { font-size: 14px; line-height: 1.65; color: #334155; }
input {
    width: 100%; padding: 14px 16px; margin: 16px 0 8px; border-radius: 10px;
    border: 1.5px solid #cbd5e1; background: #ffffff; color: #0f172a;
    font-size: 15px; font-weight: 600; outline: none;
}
input:focus { border-color: #1d4ed8; }
button {
    border: none; border-radius: 10px; padding: 13px 18px; font-size: 14px; font-weight: 800;
    letter-spacing: 0.4px; cursor: pointer; background: #0f172a; color: #ffffff;
    transition: background 0.15s ease, transform 0.12s ease;
}
button:hover:not(:disabled) { background: #1d4ed8; }
button:active:not(:disabled) { transform: scale(0.98); }
button:disabled { opacity: 0.55; cursor: not-allowed; }
.btn-primary { width: 100%; margin-top: 12px; }
.btn-ghost { background: #ffffff; color: #0f172a; border: 1px solid #cbd5e1; }
.btn-ghost:hover:not(:disabled) { background: #f1f5f9; }
.terms-box {
    border-left: 4px solid #b91c1c; background: #fef2f2;
    border-top: 1px solid #fecaca; border-right: 1px solid #fecaca; border-bottom: 1px solid #fecaca;
    border-radius: 10px; padding: 16px 18px; margin: 16px 0;
}
.terms-box strong { color: #991b1b; }
.exam-header {
    display: flex; justify-content: space-between; align-items: center; gap: 12px;
    padding-bottom: 14px; border-bottom: 1px solid #e2e8f0; margin-bottom: 14px;
}
.timer {
    font-variant-numeric: tabular-nums; font-size: 18px; font-weight: 900;
    padding: 8px 14px; border-radius: 9px; background: #0f172a; color: #ffffff;
}
.timer.warn { background: #b91c1c; }
.progress { height: 5px; background: #e2e8f0; border-radius: 999px; overflow: hidden; margin-bottom: 16px; }
.progress-bar { height: 100%; width: 0%; background: #1d4ed8; transition: width 0.25s ease; }
.meta-row { display: flex; justify-content: space-between; align-items: center; font-size: 12px; font-weight: 700; color: #475569; margin-bottom: 12px; }
.lock-pill { color: #991b1b; background: #fee2e2; padding: 4px 9px; border-radius: 6px; font-size: 11px; }
.question, .option {
    user-select: none; -webkit-user-select: none; -webkit-touch-callout: none;
}
.question { font-size: 19px; font-weight: 700; line-height: 1.65; color: #0f172a; margin-bottom: 18px; }
.option {
    display: block; padding: 14px 16px; margin: 10px 0; border: 1px solid #cbd5e1;
    border-radius: 10px; background: #ffffff; color: #0f172a; font-size: 15px; font-weight: 500;
    cursor: pointer; transition: border-color 0.15s ease, background 0.15s ease;
}
.option:hover { border-color: #64748b; background: #f8fafc; }
.option.selected { border-color: #1d4ed8; background: #eff6ff; font-weight: 700; }
.palette {
    display: grid; grid-template-columns: repeat(auto-fill, minmax(34px, 1fr));
    gap: 6px; margin: 18px 0 14px; padding-top: 14px; border-top: 1px solid #e2e8f0;
}
.p-btn {
    padding: 6px 0; font-size: 11px; font-weight: 800; border-radius: 6px;
    background: #f1f5f9; color: #334155; border: 1px solid #cbd5e1; margin-top: 0;
}
.p-btn.answered { background: #dbeafe; color: #1e3a8a; border-color: #93c5fd; }
.p-btn.active { background: #0f172a; color: #ffffff; border-color: #0f172a; }
.nav-row { display: flex; gap: 10px; margin-top: 12px; }
.nav-row button { flex: 1; }
.note { font-size: 12px; color: #64748b; margin-top: 12px; text-align: center; }
.prevented-box {
    border: 1.5px solid #dc2626; background: #fef2f2; color: #7f1d1d;
    padding: 20px; border-radius: 12px; margin-top: 16px; text-align: center; font-weight: 700;
}

/* Animated CBT Submission Screen */
.success-wrap { text-align: center; padding: 14px 6px 6px; }
.check-ring {
    width: 92px; height: 92px; margin: 0 auto 18px; border-radius: 999px;
    background: #ecfdf5; border: 2px solid #10b981;
    display: flex; align-items: center; justify-content: center;
    position: relative; animation: popRing 0.42s cubic-bezier(0.22, 1, 0.36, 1);
}
.check-ring::after {
    content: ""; position: absolute; inset: -8px; border-radius: 999px;
    border: 2px solid rgba(16, 185, 129, 0.32);
    animation: pulseRing 1.5s ease-out infinite;
}
@keyframes popRing {
    0% { transform: scale(0.45); opacity: 0; }
    70% { transform: scale(1.08); opacity: 1; }
    100% { transform: scale(1); opacity: 1; }
}
@keyframes pulseRing {
    0% { transform: scale(0.95); opacity: 0.7; }
    100% { transform: scale(1.22); opacity: 0; }
}
.check-svg { width: 48px; height: 48px; }
.check-path {
    stroke: #059669; stroke-width: 5; stroke-linecap: round; stroke-linejoin: round;
    fill: none; stroke-dasharray: 64; stroke-dashoffset: 64;
    animation: drawCheck 0.45s ease 0.16s forwards;
}
@keyframes drawCheck {
    to { stroke-dashoffset: 0; }
}
.blue-check-pill {
    display: inline-flex; align-items: center; gap: 6px;
    background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe;
    font-size: 12px; font-weight: 800; padding: 4px 10px; border-radius: 999px;
}
.receipt-box {
    margin: 18px auto 0; max-width: 440px;
    background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 12px;
    padding: 14px 18px; text-align: left; font-size: 13px; color: #1e293b;
}
.receipt-row { display: flex; justify-content: space-between; align-items: center; padding: 7px 0; border-bottom: 1px dashed #e2e8f0; }
.receipt-row:last-child { border-bottom: none; }
.spinner-dot {
    display: inline-block; width: 10px; height: 10px; border-radius: 999px;
    background: #ffffff; margin-right: 8px; animation: blinkDot 0.8s infinite alternate;
}
@keyframes blinkDot { from { opacity: 0.3; } to { opacity: 1; } }
</style>
</head>
<body>
<div class="shell">
    <div class="topbar">
        <div>
            <div class="brand-title">QP GC ACADEMIC CHAMPIONSHIP</div>
            <div class="brand-sub">Computer-Based Test • 50 Questions • 60:00 Total</div>
        </div>
        <div class="badge">CBT MODE • FIRST-ATTEMPT LOCK</div>
    </div>

    <div class="card" id="welcome">
        <h2>Candidate Registration</h2>
        <p>Enter your full name to begin the examination. Total duration is <strong>1 hour (60:00)</strong> with free time allocation. Re-attempts are logged, but only your <strong>first attempt</strong> counts.</p>
        <input id="candidateName" type="text" maxlength="60" placeholder="Enter your full name">
        <button class="btn-primary" onclick="registerCandidate()">CONTINUE TO INSTRUCTIONS →</button>
        <div class="note">No score or answer key is shown after submission.</div>
    </div>

    <div class="card hidden" id="warning">
        <h2>Examination Terms &amp; Conditions</h2>
        <div class="terms-box">
            <p>
                <strong>SMART ANTI-CHEAT LOCK:</strong><br>
                Tab switching, minimizing, split-screen resizing, Backspace/Back navigation, or copy shortcuts will lock that attempt with <strong>"Your exam has been prevented."</strong> Accidental touches or long-pressing questions will not trigger a lock.
            </p>
        </div>
        <p>I confirm that I am taking this examination independently.</p>
        <button class="btn-primary" onclick="startExam()">I AGREE &amp; START EXAM</button>
    </div>

    <div class="card hidden" id="exam">
        <div class="exam-header">
            <div>
                <div style="font-size:15px;font-weight:800" id="candidateLabel"></div>
                <div style="font-size:12px;color:#64748b">First Attempt Counted • Free Per-Question Time</div>
            </div>
            <div class="timer" id="timer">60:00</div>
        </div>
        <div class="progress"><div class="progress-bar" id="progressBar"></div></div>
        <div class="meta-row">
            <span id="questionNumber">Question 1 / 50</span>
            <span class="lock-pill">SMART LOCK ACTIVE</span>
        </div>
        <div class="question" id="questionText"></div>
        <div id="options"></div>
        <div class="nav-row">
            <button class="btn-ghost" onclick="previousQuestion()" id="prevBtn">← PREVIOUS</button>
            <button onclick="nextQuestion()" id="nextBtn">NEXT →</button>
        </div>
        <div class="palette" id="palette"></div>
        <div class="note">Use the question palette to jump freely before Final Submission.</div>
    </div>

    <div class="card hidden" id="finish">
        <h2>Review &amp; Final Submission</h2>
        <p style="margin-top:8px">You have reached the submission stage. Click below to submit immediately.</p>
        <button class="btn-primary" onclick="submitExam()" id="submitBtn">FINAL SUBMISSION</button>
        <div class="note">Do not close or navigate away until confirmation appears.</div>
    </div>

    <div class="card hidden" id="result">
        <div class="success-wrap">
            <div class="check-ring">
                <svg class="check-svg" viewBox="0 0 52 52">
                    <path class="check-path" d="M14 27 L23 36 L39 17" />
                </svg>
            </div>
            <h2>Submission Confirmed</h2>
            <p id="resultSummary">Your responses have been recorded securely. Official standings will be published by the organizers.</p>
            <div class="receipt-box">
                <div class="receipt-row"><span>Candidate</span><strong id="recName">-</strong></div>
                <div class="receipt-row"><span>Questions Answered</span><strong id="recAnswered">0 / 50</strong></div>
                <div class="receipt-row">
                    <span>Verification</span>
                    <span class="blue-check-pill">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3">
                            <path d="M5 13l4 4L19 7" stroke-linecap="round" stroke-linejoin="round"/>
                        </svg>
                        Recorded
                    </span>
                </div>
                <div class="receipt-row"><span>Record Policy</span><strong id="recPolicy">First Attempt Counted</strong></div>
            </div>
            <button class="btn-ghost btn-primary" onclick="replayPopSound()">REPLAY CONFIRMATION SOUND</button>
        </div>
    </div>

    <div class="card hidden" id="prevented">
        <h2 style="color:#b91c1c">Your exam has been prevented.</h2>
        <div class="prevented-box" id="preventReason">
            Attempt locked due to a proctoring violation.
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
let attemptToken = "";
let started = false;
let submitted = false;
let prevented = false;
let questionStartedAt = 0;

let baselineWidth = window.innerWidth;
let baselineHeight = window.innerHeight;
let resizeTimer = null;
let visibilityTimer = null;
let examStartedAtMs = 0;
let allowPopstateGuard = false;

function playPopPopSound() {
    try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return;
        const ctx = new AudioCtx();
        const now = ctx.currentTime;

        const tones = [
            { start: now, freqStart: 390, freqEnd: 680, dur: 0.11, gain: 0.18 },
            { start: now + 0.12, freqStart: 580, freqEnd: 980, dur: 0.16, gain: 0.22 }
        ];

        tones.forEach(t => {
            const osc = ctx.createOscillator();
            const g = ctx.createGain();
            osc.type = "sine";
            osc.frequency.setValueAtTime(t.freqStart, t.start);
            osc.frequency.exponentialRampToValueAtTime(t.freqEnd, t.start + t.dur);

            g.gain.setValueAtTime(0.001, t.start);
            g.gain.exponentialRampToValueAtTime(t.gain, t.start + 0.02);
            g.gain.exponentialRampToValueAtTime(0.001, t.start + t.dur);

            osc.connect(g);
            g.connect(ctx.destination);
            osc.start(t.start);
            osc.stop(t.start + t.dur + 0.02);
        });

        setTimeout(() => { ctx.close().catch(() => {}); }, 600);
    } catch (e) {}
}

function replayPopSound() {
    playPopPopSound();
}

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
            alert(data.error || "Unable to start exam.");
            return;
        }
        candidate = name;
        attemptToken = data.token;
        questions = data.questions;
        answers = {};
        questionDurations = {};
        current = 0;
        submitted = false;
        prevented = false;
        started = false;
        show("warning");
    } catch (e) {
        alert("Server connection error.");
    }
}

function buildPalette() {
    const pal = document.getElementById("palette");
    pal.innerHTML = "";
    questions.forEach((_, idx) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "p-btn";
        btn.textContent = idx + 1;
        if (answers[idx] !== undefined) btn.classList.add("answered");
        if (idx === current) btn.classList.add("active");
        btn.onclick = () => {
            flushQuestionTime();
            current = idx;
            loadQuestion();
        };
        pal.appendChild(btn);
    });
}

function startExam() {
    if (started || prevented) return;
    started = true;
    examStartedAtMs = Date.now();
    remaining = TOTAL_EXAM_SECONDS;
    history.pushState({ exam: true }, "", location.href);
    setTimeout(() => { allowPopstateGuard = true; }, 400);

    baselineWidth = window.innerWidth;
    baselineHeight = window.innerHeight;
    show("exam");
    document.getElementById("candidateLabel").textContent = candidate;
    loadQuestion();

    const t = document.getElementById("timer");
    t.textContent = formatClock(remaining);
    clearInterval(timerInterval);
    timerInterval = setInterval(() => {
        remaining--;
        t.textContent = formatClock(remaining);
        t.classList.toggle("warn", remaining <= 300);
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
    document.getElementById("questionNumber").textContent = `Question ${current + 1} / ${questions.length}`;
    document.getElementById("questionText").textContent = q.q;
    const answeredCount = Object.keys(answers).length;
    document.getElementById("progressBar").style.width = `${(answeredCount / questions.length) * 100}%`;
    document.getElementById("prevBtn").disabled = current === 0;
    document.getElementById("nextBtn").textContent = current === questions.length - 1 ? "REVIEW & SUBMIT →" : "NEXT →";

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
    buildPalette();
}

function selectOption(index, element) {
    answers[current] = index;
    document.querySelectorAll(".option").forEach(x => x.classList.remove("selected"));
    element.classList.add("selected");
    buildPalette();
    const answeredCount = Object.keys(answers).length;
    document.getElementById("progressBar").style.width = `${(answeredCount / questions.length) * 100}%`;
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
    if (Date.now() - examStartedAtMs < 1500) return;

    prevented = true;
    clearInterval(timerInterval);
    clearTimeout(visibilityTimer);
    clearTimeout(resizeTimer);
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
                token: attemptToken,
                type,
                detail,
                question: current + 1,
                durations: questionDurations
            })
        });
    } catch (e) {}
}

document.addEventListener("visibilitychange", () => {
    if (!started || submitted || prevented) return;
    if (document.hidden) {
        clearTimeout(visibilityTimer);
        visibilityTimer = setTimeout(() => {
            if (document.hidden && started && !submitted && !prevented) {
                triggerPrevention("Tab/App Switch or Minimize");
            }
        }, 850);
    } else {
        clearTimeout(visibilityTimer);
    }
});

document.addEventListener("contextmenu", (e) => {
    if (started && !submitted && !prevented) e.preventDefault();
});

["copy", "cut"].forEach(ev => {
    document.addEventListener(ev, (e) => {
        if (!started || submitted || prevented) return;
        e.preventDefault();
        triggerPrevention("Copy Shortcut");
    });
});

document.addEventListener("keydown", (e) => {
    if (!started || submitted || prevented) return;
    const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : "";
    const isInput = tag === "input" || tag === "textarea";

    if ((e.ctrlKey || e.metaKey) && ["c", "x", "u", "s"].includes(e.key.toLowerCase())) {
        e.preventDefault();
        triggerPrevention("Copy Shortcut");
        return;
    }

    if ((e.key === "Backspace" && !isInput) || (e.altKey && e.key === "ArrowLeft")) {
        e.preventDefault();
        triggerPrevention("Backspace/Back Key");
    }
});

window.addEventListener("popstate", () => {
    if (!started || submitted || prevented || !allowPopstateGuard) return;
    history.pushState({ exam: true }, "", location.href);
    triggerPrevention("Browser Back Navigation");
});

window.addEventListener("resize", () => {
    if (!started || submitted || prevented) return;
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
        if (!started || submitted || prevented || document.hidden) return;
        const dw = Math.abs(window.innerWidth - baselineWidth);
        const dh = Math.abs(window.innerHeight - baselineHeight);
        const vv = window.visualViewport;
        const keyboardLikely = vv && vv.height < baselineHeight * 0.78 && dw < 80;
        if (keyboardLikely) return;
        if (dw > 220 || dh > 320) {
            triggerPrevention("Split-Screen / Window Resize", `${window.innerWidth}x${window.innerHeight}`);
        }
    }, 1200);
});

async function submitExam(autoSubmit = false) {
    if (submitted || prevented) return;

    flushQuestionTime();
    submitted = true;
    clearInterval(timerInterval);

    const button = document.getElementById("submitBtn");
    button.disabled = true;
    button.innerHTML = '<span class="spinner-dot"></span>SUBMITTING RESPONSES...';

    try {
        const response = await fetch("/submit", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                token: attemptToken,
                answers,
                durations: questionDurations
            })
        });
        const data = await response.json();
        if (!response.ok) {
            submitted = false;
            button.disabled = false;
            button.textContent = "FINAL SUBMISSION";
            alert(data.error || "Submission failed.");
            return;
        }

        document.getElementById("recName").textContent = candidate || "Candidate";
        document.getElementById("recAnswered").textContent = `${Object.keys(answers).length} / ${questions.length}`;
        document.getElementById("recPolicy").textContent = data.already_recorded
            ? "First Attempt Kept (Re-attempt Logged)"
            : "First Attempt Recorded";
        document.getElementById("resultSummary").textContent = data.already_recorded
            ? "This attempt was logged, while your first recorded attempt remains locked on the leaderboard."
            : "Your responses have been recorded securely. Official standings will be published by the organizers.";

        show("result");
        playPopPopSound();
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
# SERVER ROUTES (NO SESSION COOKIE LOCK)
# ==================================

@app.route("/")
def home():
    return make_response_html()


def make_response_html():
    resp = make_response(render_template_string(HTML))
    cookie_name = app.config.get("SESSION_COOKIE_NAME", "session")
    resp.delete_cookie(cookie_name)
    return resp


@app.route("/start", methods=["POST"])
def start():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()

    if len(name) < 2 or len(name) > 60:
        return jsonify({"error": "Invalid name"}), 400

    norm = normalize_name(name)
    token = f"{int(time.time() * 1000)}-{os.urandom(6).hex()}"

    with DATA_LOCK:
        ACTIVE_SESSIONS[token] = {
            "name": name,
            "norm_name": norm,
            "start_time": time.time(),
            "finalized": False,
        }

    public_questions = [{"q": q["q"], "o": q["o"]} for q in QUESTIONS]
    return jsonify({"token": token, "questions": public_questions})


@app.route("/prevent", methods=["POST"])
def prevent():
    data = request.get_json(silent=True) or {}
    token = str(data.get("token", ""))
    reason = str(data.get("type", "Violation"))[:80]

    with DATA_LOCK:
        sess = ACTIVE_SESSIONS.get(token)
        if not sess:
            return jsonify({"error": "Invalid session"}), 403
        if sess.get("finalized"):
            return jsonify({"status": "already_recorded", "already_recorded": True})

        sess["finalized"] = True
        name = sess["name"]
        norm = sess["norm_name"]
        elapsed = time.time() - sess["start_time"]

        store = load_store()
        existing = next((r for r in store["records"] if r.get("norm_name") == norm), None)

        if existing:
            existing["attempts"] = int(existing.get("attempts", 1)) + 1
            save_store(store)
            return jsonify({"status": "already_recorded", "already_recorded": True})

        if norm not in store["blocked_names"]:
            store["blocked_names"].append(norm)

        store["records"].append({
            "name": name,
            "norm_name": norm,
            "cheat": True,
            "attempts": 1,
            "marks": f"PREVENTED ({reason})",
            "time": format_duration(elapsed),
        })
        save_store(store)

    return jsonify({"status": "prevented", "already_recorded": False})


@app.route("/submit", methods=["POST"])
def submit():
    data = request.get_json(silent=True) or {}
    token = str(data.get("token", ""))
    answers = data.get("answers", {})
    if not isinstance(answers, dict):
        return jsonify({"error": "Invalid answers"}), 400

    with DATA_LOCK:
        sess = ACTIVE_SESSIONS.get(token)
        if not sess:
            return jsonify({"error": "Exam not started"}), 403
        if sess.get("finalized"):
            return jsonify({"status": "already_recorded", "already_recorded": True})

        sess["finalized"] = True
        name = sess["name"]
        norm = sess["norm_name"]
        elapsed = time.time() - sess["start_time"]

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

        store = load_store()
        existing = next((r for r in store["records"] if r.get("norm_name") == norm), None)

        if existing:
            existing["attempts"] = int(existing.get("attempts", 1)) + 1
            save_store(store)
            return jsonify({"status": "success", "already_recorded": True})

        store["records"].append({
            "name": name,
            "norm_name": norm,
            "cheat": False,
            "attempts": 1,
            "marks": f"{correct}/{len(QUESTIONS)}",
            "time": format_duration(elapsed),
        })
        save_store(store)

    return jsonify({"status": "success", "already_recorded": False})


if __name__ == "__main__":
    poller = threading.Thread(target=poll_telegram_commands, daemon=True)
    poller.start()

    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)

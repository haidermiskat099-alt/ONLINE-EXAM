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

EXAM_TITLE = "QP 2.0 | ONE TIME EXAM"
QUESTION_TIME = 45
RESULTS_FILE = os.environ.get("RESULTS_FILE", "exam_results.json")

DATA_LOCK = threading.Lock()

# ==================================
# PHYSICS QUESTIONS
# Correct answers remain on server
# ==================================

QUESTIONS = [
    {"q": "আলোর বেগ শূন্যস্থানে কত?", "o": ["3 × 10⁶ m/s", "3 × 10⁸ m/s", "3 × 10⁵ m/s", "3 × 10⁷ m/s"], "a": 1},
    {"q": "বল-এর SI একক কী?", "o": ["জুল", "ওয়াট", "নিউটন", "পাস্কাল"], "a": 2},
    {"q": "ওহমের সূত্র কোনটি?", "o": ["V = IR", "P = VI", "F = ma", "Q = It"], "a": 0},
    {"q": "ক্ষমতার SI একক কী?", "o": ["জুল", "ওয়াট", "নিউটন", "অ্যাম্পিয়ার"], "a": 1},
    {"q": "আলোর প্রতিসরণের সময় কোন রাশি অপরিবর্তিত থাকে?", "o": ["বেগ", "তরঙ্গদৈর্ঘ্য", "কম্পাঙ্ক", "দিক"], "a": 2},
    {"q": "লেন্সের ক্ষমতার SI একক কী?", "o": ["ডায়োপ্টার", "মিটার", "সেন্টিমিটার", "নিউটন"], "a": 0},
    {"q": "তড়িৎ প্রবাহের SI একক কী?", "o": ["ভোল্ট", "ওহম", "অ্যাম্পিয়ার", "কুলম্ব"], "a": 2},
    {"q": "কোন মাধ্যমে আলোর বেগ সবচেয়ে বেশি?", "o": ["জল", "কাচ", "হীরা", "শূন্যস্থান"], "a": 3},
    {"q": "তড়িৎ বিভবের SI একক কী?", "o": ["ভোল্ট", "ওয়াট", "অ্যাম্পিয়ার", "জুল"], "a": 0},
    {"q": "কোনটি একটি স্কেলার রাশি?", "o": ["বল", "বেগ", "দ্রুতি", "সরণ"], "a": 2},
    {"q": "আলোর প্রতিফলনের ক্ষেত্রে আপতন কোণ ও প্রতিফলন কোণের সম্পর্ক কী?", "o": ["আপতন কোণ বড়", "প্রতিফলন কোণ বড়", "দুটি সমান", "কোনো সম্পর্ক নেই"], "a": 2},
    {"q": "বৈদ্যুতিক শক্তির বাণিজ্যিক একক কী?", "o": ["ওয়াট", "কিলোওয়াট-ঘণ্টা", "অ্যাম্পিয়ার", "ভোল্ট"], "a": 1},
    {"q": "নিউটনের দ্বিতীয় গতিসূত্র অনুযায়ী বলের মান কত?", "o": ["m/a", "ma", "m+a", "a/m"], "a": 1},
    {"q": "উত্তল লেন্স সাধারণত কী ধরনের লেন্স?", "o": ["অপসারী", "অভিসারী", "সমতল", "কোনোটিই নয়"], "a": 1},
    {"q": "রোধের SI একক কী?", "o": ["ওহম", "ভোল্ট", "ওয়াট", "কুলম্ব"], "a": 0},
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
    return f"{sec // 60}m {sec % 60}s"


def send_telegram_to(chat_id: str, message: str) -> bool:
    if not BOT_TOKEN or not chat_id:
        return False
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        response = requests.post(
            url,
            data={"chat_id": str(chat_id), "text": message},
            timeout=15,
        )
        if not response.ok:
            print("Telegram API error:", response.status_code, response.text)
        return response.ok
    except Exception as e:
        print("Telegram error:", e)
        return False


def build_results_list() -> str:
    with DATA_LOCK:
        store = load_store()
        records = store.get("records", [])

    if not records:
        return "📋 এখনো কোনো পরীক্ষার রেকর্ড জমা পড়েনি।"

    lines = ["NAME       CHEAT      MARKS       TIME", ""]
    for idx, rec in enumerate(records, start=1):
        name = str(rec.get("name", "Unknown"))
        cheat = "YES ✅" if rec.get("cheat") else "NO ❌"
        marks = str(rec.get("marks", "-"))
        time_str = str(rec.get("time", "-"))
        lines.append(f"{idx}. {name}   {cheat}   {marks}   {time_str}")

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

                # Only allow configured admin/group chat to fetch or reset results
                if str(ADMIN_CHAT_ID) and chat_id != str(ADMIN_CHAT_ID):
                    continue

                cmd = text.split()[0].split("@")[0].lower()
                if cmd in ("/results", "/list", "/leaderboard"):
                    send_telegram_to(chat_id, build_results_list())
                elif cmd == "/reset_results":
                    with DATA_LOCK:
                        save_store({"blocked_names": [], "records": []})
                    send_telegram_to(chat_id, "🧹 ফ্রেশ লিস্ট ও ব্লকড নাম রিসেট করা হয়েছে।")
        except Exception as e:
            print("Polling error:", e)
            time.sleep(5)


# ==================================
# EXAM WEBSITE
# ==================================

HTML = r"""
<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>QP 2.0 | Physics Examination</title>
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
.container { width: 100%; max-width: 520px; margin: 35px auto; }
.card {
    background: rgba(255,255,255,0.07);
    border: 1px solid rgba(255,255,255,0.13);
    border-radius: 22px;
    padding: 25px;
    box-shadow: 0 15px 50px rgba(0,0,0,0.35);
    backdrop-filter: blur(18px);
}
.logo { text-align: center; font-size: 38px; font-weight: 900; color: #a88cff; letter-spacing: 2px; }
.subtitle { text-align: center; color: #b6b9d0; margin: 10px 0 25px; font-size: 13px; }
h2 { margin-bottom: 15px; font-size: 21px; }
p { line-height: 1.7; color: #d3d5e5; }
input {
    width: 100%; padding: 15px; margin: 18px 0; border-radius: 12px;
    background: #171b32; border: 1px solid #49436f; color: white; font-size: 16px; outline: none;
}
button {
    border: none; width: 100%; padding: 15px; border-radius: 12px;
    background: linear-gradient(120deg,#7045ff,#2589ff); color: white;
    font-size: 16px; font-weight: bold; cursor: pointer; margin-top: 12px;
}
button:disabled { opacity: .5; }
.warning {
    border: 1px solid #ff6464; background: rgba(255,65,65,.10);
    padding: 15px; border-radius: 13px; margin: 18px 0; animation: pulse 1.7s infinite;
}
@keyframes pulse {
    0%,100% { box-shadow: 0 0 0 rgba(255,50,50,0); }
    50% { box-shadow: 0 0 20px rgba(255,50,50,.25); }
}
.hidden { display: none !important; }
.topline { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 20px; }
.timer { background: #29204c; color: #bda8ff; padding: 10px 15px; border-radius: 10px; font-weight: bold; font-size: 19px; }
.progress { height: 6px; background: #292d43; border-radius: 10px; margin-bottom: 25px; overflow: hidden; }
.progress-bar { height: 100%; background: linear-gradient(90deg,#804bff,#20a7ff); width: 0%; transition: .3s; }
.question, .option {
    user-select: none;
    -webkit-user-select: none;
    -webkit-touch-callout: none;
}
.question { font-size: 19px; line-height: 1.6; margin-bottom: 22px; }
.option {
    display: block; padding: 15px; margin: 11px 0; border: 1px solid #373b59;
    background: rgba(255,255,255,.04); border-radius: 12px; cursor: pointer; line-height: 1.5; transition: .2s;
}
.option.selected { border-color: #9774ff; background: rgba(120,80,255,.22); }
.navigation { display: flex; gap: 10px; }
.navigation button { flex: 1; }
.small { color: #9297b5; font-size: 12px; margin-top: 15px; text-align: center; }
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
    <div class="logo">QP 2.0</div>
    <div class="subtitle">QUESTION PRACTICE GROUP 2.0<br>ONE TIME PHYSICS EXAMINATION</div>
    <h2>Welcome, Candidate!</h2>
    <p>তোমার নাম লিখে পরীক্ষায় অংশগ্রহণ করো। পরীক্ষা শুরু হওয়ার পর প্রতিটি প্রশ্নের জন্য ৪৫ সেকেন্ড সময় পাবে।</p>
    <input id="candidateName" type="text" maxlength="60" placeholder="Enter your full name">
    <button onclick="registerCandidate()">CONTINUE →</button>
    <div class="small">POWERED BY QUESTION PRACTICE GROUP 2.0</div>
</div>

<div class="card hidden" id="warning">
    <div class="logo">⚠️</div>
    <h2 style="color:#ff7979;text-align:center">EXAMINATION WARNING</h2>
    <div class="warning">
        <p>
            <strong>সতর্কবার্তা!</strong><br><br>
            Backspace/Back, মিনিমাইজ, ট্যাব পরিবর্তন, স্প্লিট স্ক্রিন বা কপি করার চেষ্টা করলে সাথে সাথেই পরীক্ষা আটকে যাবে।<br><br>
            সাবমিট বাটনে ক্লিক করলে পরীক্ষা বাতিল হবে না।
        </p>
    </div>
    <p>আমি নিয়মগুলি পড়েছি এবং মেনে চলতে সম্মত।</p>
    <button onclick="startExam()">I AGREE & START EXAM</button>
</div>

<div class="card hidden" id="exam">
    <div class="topline">
        <div>
            <strong>QP 2.0</strong>
            <div class="small" id="candidateLabel"></div>
        </div>
        <div class="timer" id="timer">45s</div>
    </div>
    <div class="progress"><div class="progress-bar" id="progressBar"></div></div>
    <div class="topline">
        <span id="questionNumber">Question 1/15</span>
        <span style="color:#ffadad;font-size:13px">Strict Lock Active</span>
    </div>
    <div class="question" id="questionText"></div>
    <div id="options"></div>
    <div class="navigation">
        <button onclick="previousQuestion()" id="prevBtn">← PREVIOUS</button>
        <button onclick="nextQuestion()" id="nextBtn">NEXT →</button>
    </div>
    <div class="small">ONE QUESTION • 45 SECONDS</div>
</div>

<div class="card hidden" id="finish">
    <div class="logo">QP 2.0</div>
    <h2 style="text-align:center">EXAM COMPLETED</h2>
    <p style="text-align:center;margin-top:20px">তুমি পরীক্ষার সব প্রশ্ন শেষ করেছ। তোমার উত্তর জমা দিতে নিচের বাটনে ক্লিক করো।</p>
    <button onclick="submitExam()" id="submitBtn">FINAL SUBMISSION</button>
    <div class="small">Please do not close this page before submission.</div>
</div>

<div class="card hidden" id="result">
    <div class="logo">QP 2.0</div>
    <h2 style="text-align:center">SUBMISSION SUCCESSFUL</h2>
    <p style="text-align:center;margin:20px 0">তোমার পরীক্ষা সাবমিট হয়ে গেছে।</p>
    <h2 style="text-align:center;color:#9c82ff">THANK YOU!</h2>
</div>

<div class="card hidden" id="prevented">
    <div class="logo">🚫</div>
    <h2 style="color:#ff7676;text-align:center">Your exam has been prevented.</h2>
    <div class="prevented-box">
        <p id="preventReason">নিয়ম ভঙ্গের কারণে পরীক্ষা আটকে দেওয়া হয়েছে। এই নাম দিয়ে আর পরীক্ষা দেওয়া যাবে না।</p>
    </div>
</div>

</div>

<script>
let questions = [];
let answers = {};
let questionDurations = {};
let current = 0;
let remaining = 45;
let timerInterval = null;
let candidate = "";
let started = false;
let submitted = false;
let prevented = false;
let questionStartedAt = 0;
let initialViewportWidth = window.innerWidth;
let initialViewportHeight = window.innerHeight;
let resizeBaselineReady = false;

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
        alert("সঠিক নাম লিখো।");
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
                    "Your exam has been prevented. এই নাম দিয়ে আর পরীক্ষা দেওয়া যাবে না।";
                show("prevented");
                return;
            }
            alert(data.error || "Unable to start.");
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
    history.pushState({ exam: true }, "", location.href);
    initialViewportWidth = window.innerWidth;
    initialViewportHeight = window.innerHeight;
    resizeBaselineReady = true;
    show("exam");
    document.getElementById("candidateLabel").textContent = candidate;
    loadQuestion();
}

function loadQuestion() {
    clearInterval(timerInterval);
    if (prevented) return;
    if (current >= questions.length) {
        show("finish");
        return;
    }
    remaining = 45;
    questionStartedAt = Date.now();

    const q = questions[current];
    document.getElementById("questionNumber").textContent = `Question ${current + 1}/${questions.length}`;
    document.getElementById("questionText").textContent = q.q;
    document.getElementById("progressBar").style.width = `${((current + 1) / questions.length) * 100}%`;
    document.getElementById("timer").textContent = `${remaining}s`;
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

    timerInterval = setInterval(() => {
        remaining--;
        const t = document.getElementById("timer");
        t.textContent = `${remaining}s`;
        t.style.color = remaining <= 10 ? "#ff7777" : "#bda8ff";
        if (remaining <= 0) {
            clearInterval(timerInterval);
            flushQuestionTime();
            current++;
            loadQuestion();
        }
    }, 1000);
}

function selectOption(index, element) {
    answers[current] = index;
    document.querySelectorAll(".option").forEach(x => x.classList.remove("selected"));
    element.classList.add("selected");
}

function nextQuestion() {
    clearInterval(timerInterval);
    flushQuestionTime();
    if (current < questions.length - 1) {
        current++;
        loadQuestion();
    } else {
        show("finish");
    }
}

function previousQuestion() {
    clearInterval(timerInterval);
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

async function submitExam() {
    if (submitted || prevented) return;
    if (!confirm("তুমি কি নিশ্চিত যে পরীক্ষা জমা দিতে চাও?")) return;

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

        existing = next((r for r in store["records"] if r.get("norm_name") == norm), None)
        entry = {
            "name": name,
            "norm_name": norm,
            "cheat": True,
            "marks": f"PREVENTED ({reason})",
            "time": format_duration(elapsed),
        }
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
    if elapsed < 0 or elapsed > (len(QUESTIONS) * QUESTION_TIME + 300):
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


import os
import re
import json
import time
import sqlite3
import secrets
import threading
import requests

from flask import (
    Flask, request, session, jsonify,
    render_template_string
)

app = Flask(__name__)
app.secret_key = os.environ.get(
    "SECRET_KEY", "qp-change-this-secret-before-deployment"
)

BOT_TOKEN = os.environ.get("8560937602:AAFlnuHEiTSLBMBDajWc0lRTywYf5a4xZnk", "")
ADMIN_CHAT_ID = os.environ.get("1004442113667", "")

DB_PATH = os.environ.get("DB_PATH", "qp_exam.db")

EXAM_TIME = 45
TOTAL_QUESTIONS = 5

db_lock = threading.RLock()


# =========================================
# EDIT ONLY THESE QUESTIONS FOR FUTURE EXAMS
# a = correct option index (0, 1, 2, 3)
# =========================================

QUESTIONS = [
    {
        "q": "আলোর বেগ শূন্যস্থানে কত?",
        "o": [
            "3 × 10⁶ m/s",
            "3 × 10⁸ m/s",
            "3 × 10⁵ m/s",
            "3 × 10⁷ m/s"
        ],
        "a": 1
    },
    {
        "q": "বল-এর SI একক কী?",
        "o": ["জুল", "ওয়াট", "নিউটন", "পাস্কাল"],
        "a": 2
    },
    {
        "q": "ওহমের সূত্র কোনটি?",
        "o": ["V = IR", "P = VI", "F = ma", "Q = It"],
        "a": 0
    },
    {
        "q": "তড়িৎ প্রবাহের SI একক কী?",
        "o": ["ভোল্ট", "ওহম", "অ্যাম্পিয়ার", "কুলম্ব"],
        "a": 2
    },
    {
        "q": "ক্ষমতার SI একক কী?",
        "o": ["জুল", "ওয়াট", "নিউটন", "অ্যাম্পিয়ার"],
        "a": 1
    }
]


# =========================================
# DATABASE
# =========================================

def connect_db():
    con = sqlite3.connect(DB_PATH, timeout=20)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with db_lock:
        con = connect_db()
        con.execute("""
            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name_key TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                token TEXT UNIQUE NOT NULL,
                status TEXT NOT NULL,
                current_q INTEGER DEFAULT 0,
                answers TEXT NOT NULL,
                remaining TEXT NOT NULL,
                warnings INTEGER DEFAULT 0,
                start_time REAL,
                score INTEGER,
                created REAL NOT NULL
            )
        """)
        con.commit()
        con.close()


init_db()


# =========================================
# TELEGRAM
# =========================================

def telegram(message):
    if not BOT_TOKEN or not ADMIN_CHAT_ID:
        print("Telegram credentials not configured.")
        return False

    try:
        response = requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            data={
                "chat_id": ADMIN_CHAT_ID,
                "text": message
            },
            timeout=15
        )

        print("Telegram:", response.status_code, response.text)
        return response.ok

    except Exception as e:
        print("Telegram error:", repr(e))
        return False


def send_alert(name, reason, warning_count):
    telegram(
        "🚨 QP 2.0 EXAM ALERT\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"Candidate: {name}\n"
        f"Reason: {reason}\n"
        f"Recorded violations: {warning_count}\n"
        "Status: DISQUALIFIED\n"
        "━━━━━━━━━━━━━━━━━━"
    )


# =========================================
# HELPERS
# =========================================

def get_attempt():
    token = session.get("exam_token")

    if not token:
        return None

    with db_lock:
        con = connect_db()
        row = con.execute(
            "SELECT * FROM attempts WHERE token=?",
            (token,)
        ).fetchone()
        con.close()

    return row


def public_state(row):
    remaining = json.loads(row["remaining"])
    answers = json.loads(row["answers"])

    return {
        "name": row["name"],
        "status": row["status"],
        "current": row["current_q"],
        "remaining": remaining,
        "answers": answers,
        "questions": [
            {"q": q["q"], "o": q["o"]}
            for q in QUESTIONS
        ],
        "server_time": time.time()
    }


def get_remaining(row, index):
    values = json.loads(row["remaining"])
    return float(values[index])


def save_row(token, **fields):
    if not fields:
        return

    allowed = {
    "status",
    "current_q",
    "answers",
    "remaining",
    "warnings",
    "score",
    "start_time"
}

    for key in fields:
        if key not in allowed:
            raise ValueError("Invalid database field")

    assignments = ", ".join(
        f"{key}=?" for key in fields
    )

    values = list(fields.values())
    values.append(token)

    with db_lock:
        con = connect_db()
        con.execute(
            f"UPDATE attempts SET {assignments} WHERE token=?",
            values
        )
        con.commit()
        con.close()


def disqualify(row, reason):
    token = row["token"]

    with db_lock:
        con = connect_db()

        latest = con.execute(
            "SELECT * FROM attempts WHERE token=?",
            (token,)
        ).fetchone()

        if latest is None or latest["status"] != "active":
            con.close()
            return False

        count = latest["warnings"] + 1

        con.execute(
            "UPDATE attempts SET status=?, warnings=? WHERE token=?",
            ("disqualified", count, token)
        )

        con.commit()
        con.close()

    send_alert(row["name"], reason, count)
    return True


# =========================================
# EXAM FRONTEND
# =========================================

HTML = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport"
content="width=device-width, initial-scale=1.0">

<title>QP 2.0 | CBT Examination</title>

<style>

* {
    box-sizing: border-box;
}

body {
    margin: 0;
    font-family: Arial, sans-serif;
    background-color: #f4f6fa;
    background-image:
        radial-gradient(#dfe4ed 0.7px, transparent 0.7px);
    background-size: 17px 17px;
    color: #172033;
}

button, input {
    font: inherit;
}

.topbar {
    height: 65px;
    padding: 0 5%;
    background: #ffffff;
    border-bottom: 1px solid #e5e8ef;
    display: flex;
    align-items: center;
    justify-content: space-between;
}

.brand {
    font-size: 21px;
    font-weight: 800;
    letter-spacing: 1px;
}

.brand span {
    color: #3867c8;
}

.exam-tag {
    font-size: 11px;
    font-weight: bold;
    letter-spacing: 1px;
    color: #4264aa;
    background: #edf2ff;
    padding: 8px 12px;
    border-radius: 6px;
}

.wrapper {
    width: 100%;
    max-width: 950px;
    margin: 30px auto;
    padding: 0 16px;
}

.panel {
    background: #fff;
    border: 1px solid #e3e7ef;
    border-radius: 12px;
    padding: 25px;
    box-shadow: 0 5px 22px rgba(25,40,70,.045);
}

.hidden {
    display: none !important;
}

h1 {
    font-size: 25px;
    margin: 0 0 10px;
}

h2 {
    font-size: 19px;
}

.muted {
    color: #7c8799;
    font-size: 13px;
    line-height: 1.7;
}

input {
    width: 100%;
    padding: 14px;
    margin-top: 18px;
    border: 1px solid #d7deea;
    border-radius: 7px;
    outline: none;
    background: #fbfcfe;
}

input:focus {
    border-color: #4773ce;
}

.btn {
    border: none;
    border-radius: 7px;
    padding: 13px 19px;
    background: #3868c8;
    color: white;
    font-weight: 700;
    cursor: pointer;
}

.btn:hover {
    background: #2855ae;
}

.btn:disabled {
    opacity: .5;
    cursor: not-allowed;
}

.btn-light {
    background: #edf1f7;
    color: #34445e;
}

.btn-light:hover {
    background: #e1e7f1;
}

.full {
    width: 100%;
    margin-top: 15px;
}

.warning {
    border-left: 4px solid #dc8a36;
    background: #fff8ed;
    padding: 15px;
    margin: 20px 0;
    color: #66451e;
    font-size: 13px;
    line-height: 1.8;
}

.exam-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    border-bottom: 1px solid #edf0f5;
    padding-bottom: 18px;
}

.timer {
    font-size: 22px;
    font-weight: 800;
    color: #315db8;
    background: #eef3ff;
    padding: 10px 15px;
    border-radius: 8px;
    min-width: 88px;
    text-align: center;
}

.timer.danger {
    color: #d43b3b;
    background: #fff0f0;
}

.progress {
    width: 100%;
    height: 5px;
    background: #e8edf5;
    margin: 20px 0;
    border-radius: 5px;
    overflow: hidden;
}

.progress-fill {
    background: #4772c9;
    height: 100%;
    transition: width .2s;
}

.exam-layout {
    display: grid;
    grid-template-columns: 1fr 210px;
    gap: 25px;
}

.question-label {
    font-size: 12px;
    font-weight: bold;
    color: #7b8495;
    letter-spacing: 1px;
}

.question-text {
    font-size: 21px;
    font-weight: 600;
    line-height: 1.7;
    margin: 17px 0 22px;
}

.option {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 14px;
    margin-bottom: 10px;
    border: 1px solid #e1e5ed;
    border-radius: 8px;
    cursor: pointer;
    line-height: 1.5;
}

.option:hover {
    border-color: #8da7df;
    background: #f8faff;
}

.option.selected {
    border-color: #4772c9;
    background: #eff4ff;
}

.option-key {
    width: 27px;
    height: 27px;
    border-radius: 5px;
    background: #edf0f5;
    display: grid;
    place-items: center;
    font-size: 12px;
    font-weight: bold;
    flex-shrink: 0;
}

.option.selected .option-key {
    color: white;
    background: #4772c9;
}

.palette {
    border-left: 1px solid #edf0f5;
    padding-left: 18px;
}

.palette-title {
    font-size: 12px;
    font-weight: bold;
    letter-spacing: .6px;
    margin-bottom: 15px;
}

.palette-grid {
    display: grid;
    grid-template-columns: repeat(3,1fr);
    gap: 8px;
}

.palette-btn {
    padding: 10px 4px;
    border-radius: 6px;
    border: 1px solid #dce2ec;
    background: #f7f9fc;
    color: #47546a;
    cursor: pointer;
}

.palette-btn.current {
    border: 2px solid #3868c8;
}

.palette-btn.answered {
    color: white;
    background: #4b9a78;
    border-color: #4b9a78;
}

.palette-btn.expired {
    color: white;
    background: #d18a43;
    border-color: #d18a43;
}

.legend {
    font-size: 11px;
    color: #7b8595;
    line-height: 2;
    margin-top: 18px;
}

.navigation {
    display: flex;
    gap: 9px;
    margin-top: 25px;
    flex-wrap: wrap;
}

.navigation button {
    flex: 1;
    min-width: 100px;
}

.footer {
    text-align: center;
    font-size: 11px;
    color: #939bab;
    margin-top: 25px;
}

@media(max-width:650px) {
    .exam-layout {
        grid-template-columns: 1fr;
    }

    .palette {
        border-left: none;
        border-top: 1px solid #edf0f5;
        padding: 18px 0 0;
    }

    .palette-grid {
        grid-template-columns: repeat(5,1fr);
    }

    .panel {
        padding: 19px;
    }

    .question-text {
        font-size: 19px;
    }
}

</style>
</head>

<body>

<header class="topbar">
    <div class="brand">QP <span>2.0</span></div>
    <div class="exam-tag">ONLINE EXAMINATION</div>
</header>

<div class="wrapper">

<!-- WELCOME -->

<section class="panel" id="welcome">

    <h1>Candidate Registration</h1>

    <p class="muted">
        Welcome to Question Practice Group 2.0.
        Enter your full name to continue.
    </p>

    <input id="name" maxlength="60"
        placeholder="Enter your full name">

    <button class="btn full" onclick="register()">
        CONTINUE
    </button>

    <div class="footer">
        PHYSICAL SCIENCE • 5 QUESTIONS • 45 SECONDS EACH
    </div>

</section>


<!-- RULES -->

<section class="panel hidden" id="rules">

    <h1>Examination Instructions</h1>

    <div class="warning">
        <strong>IMPORTANT EXAMINATION RULES</strong>
        <br><br>
        • Do not switch tabs or minimize the browser.
        <br>
        • Do not leave the examination page.
        <br>
        • External assistance is prohibited.
        <br>
        • Browser visibility violations may result in disqualification.
        <br>
        • Each question has a separate 45-second timer.
        <br>
        • Your first attempt is final.
        <br>
        • Screenshot detection cannot be guaranteed by a browser.
    </div>

    <label>
        <input type="checkbox" id="agree"
        style="width:auto;margin:0 7px 0 0">
        I have read and agree to the examination rules.
    </label>

    <button class="btn full" onclick="begin()">
        START EXAMINATION
    </button>

</section>


<!-- EXAM -->

<section class="panel hidden" id="exam">

    <div class="exam-head">
        <div>
            <div class="brand" style="font-size:17px">
                QP <span>2.0</span>
            </div>
            <div class="muted" id="candidate"></div>
        </div>

        <div class="timer" id="timer">00:45</div>
    </div>

    <div class="progress">
        <div class="progress-fill" id="progress"
        style="width:20%"></div>
    </div>

    <div class="exam-layout">

        <div>

            <div class="question-label" id="qnumber">
                QUESTION 01 OF 05
            </div>

            <div class="question-text" id="qtext"></div>

            <div id="options"></div>

            <div class="navigation">

                <button class="btn btn-light"
                id="prev" onclick="navigate(-1)">
                    PREVIOUS
                </button>

                <button class="btn btn-light"
                onclick="saveAnswer()">
                    SAVE ANSWER
                </button>

                <button class="btn"
                id="next" onclick="navigate(1)">
                    NEXT
                </button>

            </div>

            <button class="btn full"
            onclick="confirmSubmit()">
                SUBMIT EXAMINATION
            </button>

        </div>

        <aside class="palette">

            <div class="palette-title">
                QUESTION PALETTE
            </div>

            <div class="palette-grid" id="palette"></div>

            <div class="legend">
                <div>🟩 Answered</div>
                <div>⬜ Not answered</div>
                <div>🟦 Current question</div>
                <div>🟧 Time expired</div>
            </div>

        </aside>

    </div>

</section>


<!-- RESULT -->

<section class="panel hidden" id="result">

    <h1>Submission Successful</h1>

    <p class="muted">
        Your examination has been submitted successfully.
        Your result will be announced by the examination administrator.
    </p>

    <div class="footer">
        QUESTION PRACTICE GROUP 2.0
    </div>

</section>


<!-- DISQUALIFIED -->

<section class="panel hidden" id="disqualified">

    <h1 style="color:#c33c3c">
        Examination Terminated
    </h1>

    <p class="muted">
        Your examination attempt has been disqualified.
        A notification has been sent to the examination administrator.
        This attempt cannot be restarted.
    </p>

</section>

</div>


<script>

let state = null;
let current = 0;
let answers = {};
let remaining = [];
let questions = [];
let timerInterval = null;
let locked = false;
let submitted = false;
let localDeadline = 0;
let navigating = false;

const $ = id => document.getElementById(id);

function show(id) {
    ["welcome","rules","exam","result","disqualified"]
    .forEach(x => $(x).classList.add("hidden"));

    $(id).classList.remove("hidden");
}

async function api(url, data={}) {
    const r = await fetch(url,{
        method:"POST",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify(data)
    });

    const j = await r.json();

    if (!r.ok) throw new Error(j.error || "Request failed");

    return j;
}

async function register() {
    const name = $("name").value.trim();

    if (name.length < 2) {
        alert("Please enter your full name.");
        return;
    }

    try {
        const data = await api("/api/register",{name});

        if (data.status === "existing") {
            alert("This name has already used an examination attempt.");
            return;
        }

        state = data;
        show("rules");

    } catch(e) {
        alert(e.message);
    }
}

async function begin() {
    if (!$("agree").checked) {
        alert("Please accept the examination rules.");
        return;
    }

    try {
        state = await api("/api/begin");
        loadState();
    } catch(e) {
        alert(e.message);
    }
}

function loadState() {
    if (state.status === "disqualified") {
        show("disqualified");
        return;
    }

    if (state.status === "submitted") {
        show("result");
        return;
    }

    questions = state.questions;
    answers = state.answers;
    remaining = state.remaining;
    current = state.current;

    $("candidate").textContent = state.name;

    show("exam");
    render();
}

function render() {
    if (locked || submitted) return;

    const q = questions[current];

    $("qnumber").textContent =
        `QUESTION ${String(current+1).padStart(2,"0")} OF 05`;

    $("qtext").textContent = q.q;

    $("progress").style.width =
        ((current+1)/5*100)+"%";

    $("prev").disabled = current === 0;

    $("next").textContent =
        current === 4 ? "FINISH" : "NEXT";

    const box = $("options");
    box.innerHTML = "";

    q.o.forEach((option,index) => {

        const div = document.createElement("div");
        div.className = "option";

        if (answers[current] === index) {
            div.classList.add("selected");
        }

        const key = document.createElement("span");
        key.className = "option-key";
        key.textContent = String.fromCharCode(65+index);

        const label = document.createElement("span");
        label.textContent = option;

        div.append(key,label);

        div.onclick = () => select(index);

        box.appendChild(div);
    });

    renderPalette();
    startTimer();
}

function renderPalette() {
    const box = $("palette");
    box.innerHTML = "";

    for(let i=0;i<5;i++) {
        const b = document.createElement("button");

        b.className = "palette-btn";

        if (answers[i] !== undefined) {
            b.classList.add("answered");
        }

        if (remaining[i] <= 0) {
            b.classList.add("expired");
        }

        if (i === current) {
            b.classList.add("current");
        }

        b.textContent = i+1;

        b.onclick = () => goTo(i);

        box.appendChild(b);
    }
}

function select(index) {
    if (locked) return;

    answers[current] = index;

    document.querySelectorAll(".option")
    .forEach((el,i) => {
        el.classList.toggle("selected",i===index);
    });

    renderPalette();
}

async function saveAnswer() {
    if (locked) return;

    try {
        const data = await api("/api/answer",{
            question:current,
            answer:answers[current] ?? null
        });

        remaining = data.remaining;
        answers = data.answers;

        renderPalette();
        alert("Answer saved successfully.");

    } catch(e) {
        handleError(e);
    }
}

async function goTo(index) {
    if (locked || index === current) return;

    try {
        const data = await api("/api/navigate",{
            target:index,
            answer:answers[current] ?? null
        });

        remaining = data.remaining;
        answers = data.answers;
        current = data.current;

        render();

    } catch(e) {
        handleError(e);
    }
}

async function navigate(direction) {
    const target = current+direction;

    if (target < 0) return;

    if (target >= 5) {
        confirmSubmit();
        return;
    }

    await goTo(target);
}

function startTimer() {
    clearInterval(timerInterval);

    localDeadline = Date.now() + remaining[current]*1000;

    updateTimer();

    timerInterval = setInterval(async () => {
        const seconds = Math.max(
            0,Math.ceil((localDeadline-Date.now())/1000)
        );

        $("timer").textContent =
            "00:"+String(seconds).padStart(2,"0");

        $("timer").classList.toggle("danger",seconds<=10);

        if (seconds <= 0) {
            clearInterval(timerInterval);
            await timeExpired();
        }
    },200);
}

function updateTimer() {
    const seconds = Math.max(
        0,Math.ceil((localDeadline-Date.now())/1000)
    );

    $("timer").textContent =
        "00:"+String(seconds).padStart(2,"0");

    $("timer").classList.toggle("danger",seconds<=10);
}

async function timeExpired() {
    if (locked || submitted) return;

    try {
        const data = await api("/api/expire",{
            question:current,
            answer:answers[current] ?? null
        });

        answers = data.answers;
        remaining = data.remaining;

        if (current < 4) {
            current++;
            render();
        } else {
            confirmSubmit(true);
        }

    } catch(e) {
        handleError(e);
    }
}

function confirmSubmit(auto=false) {
    if (locked || submitted) return;

    if (!auto) {
        if (!confirm("Are you sure you want to submit your examination?")) {
            return;
        }
    }

    submitExam();
}

async function submitExam() {
    if (locked || submitted) return;

    locked = true;
    clearInterval(timerInterval);

    try {
        await api("/api/submit",{
            answers:answers
        });

        submitted = true;
        show("result");

    } catch(e) {
        locked = false;
        handleError(e);
    }
}


// =====================================
// BROWSER VIOLATION MONITORING
// =====================================

let violationSent = false;

async function reportViolation(reason) {
    if (!state || locked || submitted || violationSent) return;

    violationSent = true;
    locked = true;

    clearInterval(timerInterval);

    try {
        await api("/api/violation",{reason});
    } catch(e) {}

    show("disqualified");
}

document.addEventListener("visibilitychange",()=>{
    if (document.hidden) {
        reportViolation("Browser tab hidden or application minimized");
    }
});

window.addEventListener("blur",()=>{
    reportViolation("Browser window lost focus");
});

window.addEventListener("pagehide",()=>{
    if (state && !submitted && !locked) {
        // Browser page left: server-side attempt remains active.
        // Pagehide is not used as proof of cheating.
    }
});

// Block common context menu / selection actions
document.addEventListener("contextmenu",e=>{
    if (state && !submitted) e.preventDefault();
});

// Back-navigation guard
history.pushState({exam:true},"","#exam");

window.addEventListener("popstate",()=>{
    if (state && !submitted && !locked) {
        reportViolation("Back navigation attempted");
        history.pushState({exam:true},"","#exam");
    }
});

function handleError(e) {
    if (e.message.toLowerCase().includes("disqualified")) {
        locked = true;
        show("disqualified");
    } else {
        alert(e.message);
    }
}

</script>
</body>
</html>
"""


# =========================================
# ROUTES
# =========================================

@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    name = str(data.get("name","")).strip()
    name = re.sub(r"\s+"," ",name)

    if len(name) < 2 or len(name) > 60:
        return jsonify(error="Invalid candidate name."),400

    name_key = name.casefold()

    with db_lock:
        con = connect_db()

        old = con.execute(
            "SELECT status FROM attempts WHERE name_key=?",
            (name_key,)
        ).fetchone()

        if old:
            con.close()
            return jsonify(
                error="This name already has an attempt.",
                status="existing"
            ),409

        token = secrets.token_urlsafe(32)

        con.execute("""
            INSERT INTO attempts
            (name_key,name,token,status,current_q,answers,
             remaining,warnings,created)
            VALUES(?,?,?,?,?,?,?,?,?)
        """,(
            name_key,
            name,
            token,
            "registered",
            0,
            json.dumps({}),
            json.dumps([EXAM_TIME]*TOTAL_QUESTIONS),
            0,
            time.time()
        ))

        con.commit()
        con.close()

    session.clear()
    session["exam_token"] = token

    return jsonify({
        "status":"registered",
        "name":name
    })


@app.route("/api/begin",methods=["POST"])
def begin():
    row = get_attempt()

    if not row:
        return jsonify(error="Attempt not found."),403

    if row["status"] == "disqualified":
        return jsonify(error="Disqualified."),403

    if row["status"] == "submitted":
        return jsonify(error="Already submitted."),403

    if row["status"] == "registered":
        save_row(
            row["token"],
            status="active",
            start_time=time.time()
        )

    row = get_attempt()

    if row["status"] != "active":
        return jsonify(error="Exam unavailable."),403

    return jsonify(public_state(row))


@app.route("/api/state",methods=["POST"])
def get_state():
    row = get_attempt()

    if not row:
        return jsonify(error="Attempt not found."),403

    return jsonify(public_state(row))


@app.route("/api/answer",methods=["POST"])
def answer():
    row = get_attempt()

    if not row or row["status"] != "active":
        return jsonify(error="Exam unavailable."),403

    data = request.get_json(silent=True) or {}

    q = data.get("question")
    selected = data.get("answer")

    if q != row["current_q"]:
        return jsonify(error="Invalid question."),400

    if selected is not None:
        if not isinstance(selected,int) or selected not in range(4):
            return jsonify(error="Invalid option."),400

    values = json.loads(row["answers"])

    if selected is not None:
        values[str(q)] = selected

    save_row(row["token"],answers=json.dumps(values))

    updated = get_attempt()

    return jsonify({
        "answers":values,
        "remaining":json.loads(updated["remaining"])
    })


@app.route("/api/navigate",methods=["POST"])
def navigate():
    row = get_attempt()

    if not row or row["status"] != "active":
        return jsonify(error="Exam unavailable."),403

    data = request.get_json(silent=True) or {}

    target = data.get("target")
    selected = data.get("answer")

    if not isinstance(target,int) or target not in range(5):
        return jsonify(error="Invalid question."),400

    old_q = row["current_q"]
    remaining = json.loads(row["remaining"])
    answers = json.loads(row["answers"])

    if selected is not None:
        if not isinstance(selected,int) or selected not in range(4):
            return jsonify(error="Invalid option."),400
        answers[str(old_q)] = selected

    save_row(
        row["token"],
        current_q=target,
        answers=json.dumps(answers)
    )

    updated = get_attempt()

    return jsonify({
        "current":target,
        "answers":answers,
        "remaining":json.loads(updated["remaining"])
    })


@app.route("/api/expire",methods=["POST"])
def expire():
    row = get_attempt()

    if not row or row["status"] != "active":
        return jsonify(error="Exam unavailable."),403

    data = request.get_json(silent=True) or {}
    q = data.get("question")

    if q != row["current_q"]:
        return jsonify(error="Invalid question."),400

    remaining = json.loads(row["remaining"])
    answers = json.loads(row["answers"])

    remaining[q] = 0

    selected = data.get("answer")

    if selected is not None:
        if isinstance(selected,int) and selected in range(4):
            answers[str(q)] = selected

    save_row(
        row["token"],
        remaining=json.dumps(remaining),
        answers=json.dumps(answers)
    )

    return jsonify({
        "remaining":remaining,
        "answers":answers
    })


@app.route("/api/violation",methods=["POST"])
def violation():
    row = get_attempt()

    if not row or row["status"] != "active":
        return jsonify(error="Exam unavailable."),403

    data = request.get_json(silent=True) or {}

    reason = str(data.get("reason","Browser violation"))[:150]

    disqualify(row,reason)

    return jsonify({"status":"disqualified"})


@app.route("/api/submit",methods=["POST"])
def submit():
    row = get_attempt()

    if not row:
        return jsonify(error="Attempt not found."),403

    if row["status"] == "disqualified":
        return jsonify(error="Disqualified."),403

    if row["status"] == "submitted":
        return jsonify(error="Already submitted."),403

    if row["status"] != "active":
        return jsonify(error="Exam not started."),403

    data = request.get_json(silent=True) or {}

    answers = json.loads(row["answers"])
    remaining = json.loads(row["remaining"])

    # Use server-stored saved answers, not client score.
    correct = 0
    wrong = 0
    unanswered = 0

    for i,q in enumerate(QUESTIONS):
        selected = answers.get(str(i))

        if selected is None:
            unanswered += 1
        elif selected == q["a"]:
            correct += 1
        else:
            wrong += 1

    score = correct
    elapsed = int(time.time()-row["start_time"])

    with db_lock:
        con = connect_db()

        latest = con.execute(
            "SELECT status FROM attempts WHERE token=?",
            (row["token"],)
        ).fetchone()

        if not latest or latest["status"] != "active":
            con.close()
            return jsonify(error="Attempt unavailable."),403

        con.execute(
            "UPDATE attempts SET status=?, score=? WHERE token=?",
            ("submitted",score,row["token"])
        )

        con.commit()
        con.close()

    report = (
        "🏆 QP 2.0 | EXAM RESULT\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"Candidate: {row['name']}\n"
        f"Subject: Physical Science\n"
        f"Score: {score}/5\n"
        f"Correct: {correct}\n"
        f"Wrong: {wrong}\n"
        f"Unanswered: {unanswered}\n"
        f"Duration: {elapsed//60}m {elapsed%60}s\n"
        f"Warnings: {row['warnings']}\n"
        "━━━━━━━━━━━━━━━━━━"
    )

    telegram(report)

    return jsonify({
        "status":"success",
        "score":score
    })


@app.route("/health")
def health():
    return jsonify(status="ok",service="QP 2.0 Exam")


# =========================================
# SERVER
# =========================================

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT",5000)),
        debug=False
    )

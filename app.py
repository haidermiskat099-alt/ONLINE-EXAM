
from flask import Flask, request, session, jsonify, render_template_string
import requests
import time
import secrets
import os

app = Flask(__name__)

# ==================================
# CONFIGURATION
# ==================================

app.secret_key = os.environ.get(
    "SECRET_KEY", "CHANGE_THIS_TO_A_LONG_RANDOM_SECRET"
)

BOT_TOKEN = "PASTE_YOUR_BOT_TOKEN_HERE"
ADMIN_CHAT_ID = "PASTE_YOUR_TELEGRAM_CHAT_ID_HERE"

EXAM_TITLE = "QP 2.0 | ONE TIME EXAM"
QUESTION_TIME = 45

# ==================================
# PHYSICS QUESTIONS
# Correct answers remain on server
# ==================================

QUESTIONS = [
    {
        "q": "আলোর বেগ শূন্যস্থানে কত?",
        "o": ["3 × 10⁶ m/s", "3 × 10⁸ m/s",
              "3 × 10⁵ m/s", "3 × 10⁷ m/s"],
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
        "q": "ক্ষমতার SI একক কী?",
        "o": ["জুল", "ওয়াট", "নিউটন", "অ্যাম্পিয়ার"],
        "a": 1
    },
    {
        "q": "আলোর প্রতিসরণের সময় কোন রাশি অপরিবর্তিত থাকে?",
        "o": ["বেগ", "তরঙ্গদৈর্ঘ্য", "কম্পাঙ্ক", "দিক"],
        "a": 2
    },
    {
        "q": "লেন্সের ক্ষমতার SI একক কী?",
        "o": ["ডায়োপ্টার", "মিটার", "সেন্টিমিটার", "নিউটন"],
        "a": 0
    },
    {
        "q": "তড়িৎ প্রবাহের SI একক কী?",
        "o": ["ভোল্ট", "ওহম", "অ্যাম্পিয়ার", "কুলম্ব"],
        "a": 2
    },
    {
        "q": "কোন মাধ্যমে আলোর বেগ সবচেয়ে বেশি?",
        "o": ["জল", "কাচ", "হীরা", "শূন্যস্থান"],
        "a": 3
    },
    {
        "q": "তড়িৎ বিভবের SI একক কী?",
        "o": ["ভোল্ট", "ওয়াট", "অ্যাম্পিয়ার", "জুল"],
        "a": 0
    },
    {
        "q": "কোনটি একটি স্কেলার রাশি?",
        "o": ["বল", "বেগ", "দ্রুতি", "সরণ"],
        "a": 2
    },
    {
        "q": "আলোর প্রতিফলনের ক্ষেত্রে আপতন কোণ ও প্রতিফলন কোণের সম্পর্ক কী?",
        "o": ["আপতন কোণ বড়", "প্রতিফলন কোণ বড়",
              "দুটি সমান", "কোনো সম্পর্ক নেই"],
        "a": 2
    },
    {
        "q": "বৈদ্যুতিক শক্তির বাণিজ্যিক একক কী?",
        "o": ["ওয়াট", "কিলোওয়াট-ঘণ্টা",
              "অ্যাম্পিয়ার", "ভোল্ট"],
        "a": 1
    },
    {
        "q": "নিউটনের দ্বিতীয় গতিসূত্র অনুযায়ী বলের মান কত?",
        "o": ["m/a", "ma", "m+a", "a/m"],
        "a": 1
    },
    {
        "q": "উত্তল লেন্স সাধারণত কী ধরনের লেন্স?",
        "o": ["অপসারী", "অভিসারী",
              "সমতল", "কোনোটিই নয়"],
        "a": 1
    },
    {
        "q": "রোধের SI একক কী?",
        "o": ["ওহম", "ভোল্ট", "ওয়াট", "কুলম্ব"],
        "a": 0
    }
]

# ==================================
# TELEGRAM REPORT
# ==================================

def send_telegram(message):

    if (
        BOT_TOKEN == "8560937602:AAFlnuHEiTSLBMBDajWc0lRTywYf5a4xZnk"
        or ADMIN_CHAT_ID == "1004442113667"
    ):
        print("Telegram credentials not configured.")
        return False

    try:
        url = (
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        )

        response = requests.post(
            url,
            data={
                "chat_id": ADMIN_CHAT_ID,
                "text": message
            },
            timeout=15
        )

        return response.ok

    except Exception as e:
        print("Telegram error:", e)
        return False


# ==================================
# EXAM WEBSITE
# ==================================

HTML = r"""
<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8">
<meta name="viewport"
content="width=device-width, initial-scale=1.0">

<title>QP 2.0 | Physics Examination</title>

<style>

* {
    box-sizing: border-box;
    margin: 0;
    padding: 0;
}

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

.container {
    width: 100%;
    max-width: 520px;
    margin: 35px auto;
}

.card {
    background: rgba(255,255,255,0.07);
    border: 1px solid rgba(255,255,255,0.13);
    border-radius: 22px;
    padding: 25px;
    box-shadow: 0 15px 50px rgba(0,0,0,0.35);
    backdrop-filter: blur(18px);
}

.logo {
    text-align: center;
    font-size: 38px;
    font-weight: 900;
    color: #a88cff;
    letter-spacing: 2px;
}

.subtitle {
    text-align: center;
    color: #b6b9d0;
    margin: 10px 0 25px;
    font-size: 13px;
}

h2 {
    margin-bottom: 15px;
    font-size: 21px;
}

p {
    line-height: 1.7;
    color: #d3d5e5;
}

input {
    width: 100%;
    padding: 15px;
    margin: 18px 0;
    border-radius: 12px;
    background: #171b32;
    border: 1px solid #49436f;
    color: white;
    font-size: 16px;
    outline: none;
}

button {
    border: none;
    width: 100%;
    padding: 15px;
    border-radius: 12px;
    background: linear-gradient(120deg,#7045ff,#2589ff);
    color: white;
    font-size: 16px;
    font-weight: bold;
    cursor: pointer;
    margin-top: 12px;
}

button:disabled {
    opacity: .5;
}

.warning {
    border: 1px solid #ff6464;
    background: rgba(255,65,65,.10);
    padding: 15px;
    border-radius: 13px;
    margin: 18px 0;
    animation: pulse 1.7s infinite;
}

@keyframes pulse {
    0%,100% { box-shadow: 0 0 0 rgba(255,50,50,0); }
    50% { box-shadow: 0 0 20px rgba(255,50,50,.25); }
}

.hidden {
    display: none !important;
}

.topline {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-bottom: 20px;
}

.timer {
    background: #29204c;
    color: #bda8ff;
    padding: 10px 15px;
    border-radius: 10px;
    font-weight: bold;
    font-size: 19px;
}

.progress {
    height: 6px;
    background: #292d43;
    border-radius: 10px;
    margin-bottom: 25px;
    overflow: hidden;
}

.progress-bar {
    height: 100%;
    background: linear-gradient(90deg,#804bff,#20a7ff);
    width: 0%;
    transition: .3s;
}

.question {
    font-size: 19px;
    line-height: 1.6;
    margin-bottom: 22px;
}

.option {
    display: block;
    padding: 15px;
    margin: 11px 0;
    border: 1px solid #373b59;
    background: rgba(255,255,255,.04);
    border-radius: 12px;
    cursor: pointer;
    line-height: 1.5;
    transition: .2s;
}

.option.selected {
    border-color: #9774ff;
    background: rgba(120,80,255,.22);
}

.navigation {
    display: flex;
    gap: 10px;
}

.navigation button {
    flex: 1;
}

.small {
    color: #9297b5;
    font-size: 12px;
    margin-top: 15px;
    text-align: center;
}

#warningCount {
    color: #ffadad;
    font-size: 13px;
}

</style>
</head>

<body>

<div class="container">

<!-- WELCOME -->

<div class="card" id="welcome">

<div class="logo">QP 2.0</div>

<div class="subtitle">
QUESTION PRACTICE GROUP 2.0
<br>ONE TIME PHYSICS EXAMINATION
</div>

<h2>Welcome, Candidate!</h2>

<p>
তোমার নাম লিখে পরীক্ষায় অংশগ্রহণ করো।
পরীক্ষা শুরু হওয়ার পর প্রতিটি প্রশ্নের জন্য
৪৫ সেকেন্ড সময় পাবে।
</p>

<input id="candidateName"
type="text"
maxlength="60"
placeholder="Enter your full name">

<button onclick="registerCandidate()">
CONTINUE →
</button>

<div class="small">
POWERED BY QUESTION PRACTICE GROUP 2.0
</div>

</div>


<!-- WARNING -->

<div class="card hidden" id="warning">

<div class="logo">⚠️</div>

<h2 style="color:#ff7979;text-align:center">
EXAMINATION WARNING
</h2>

<div class="warning">

<p>
<strong>সতর্কবার্তা!</strong>
<br><br>
পরীক্ষা চলাকালীন Google Lens,
Google Search, অন্য কোনো সাহায্যকারী
অ্যাপ বা বাইরের উৎস ব্যবহার করা নিষেধ।
<br><br>
পরীক্ষার সময় অন্য অ্যাপে যাওয়া,
ট্যাব পরিবর্তন অথবা ব্রাউজার মিনিমাইজ
করার ঘটনা সতর্কতা হিসেবে রেকর্ড হতে পারে।
<br><br>
নিয়ম ভঙ্গের ঘটনা পাওয়া গেলে আয়োজকরা
পরীক্ষার ফল যাচাই করে বাতিল করার
সিদ্ধান্ত নিতে পারেন।
</p>

</div>

<p>
আমি নিয়মগুলি পড়েছি এবং মেনে চলতে সম্মত।
</p>

<button onclick="startExam()">
I AGREE & START EXAM
</button>

</div>


<!-- EXAM -->

<div class="card hidden" id="exam">

<div class="topline">

<div>
<strong>QP 2.0</strong>
<div class="small" id="candidateLabel"></div>
</div>

<div class="timer" id="timer">45s</div>

</div>

<div class="progress">
<div class="progress-bar" id="progressBar"></div>
</div>

<div class="topline">
<span id="questionNumber">Question 1/15</span>
<span id="warningCount">Warnings: 0</span>
</div>

<div class="question" id="questionText"></div>

<div id="options"></div>

<div class="navigation">

<button onclick="previousQuestion()" id="prevBtn">
← PREVIOUS
</button>

<button onclick="nextQuestion()" id="nextBtn">
NEXT →
</button>

</div>

<div class="small">
ONE QUESTION • 45 SECONDS
</div>

</div>


<!-- FINISH -->

<div class="card hidden" id="finish">

<div class="logo">QP 2.0</div>

<h2 style="text-align:center">
EXAM COMPLETED
</h2>

<p style="text-align:center;margin-top:20px">
তুমি পরীক্ষার সব প্রশ্ন শেষ করেছ।
তোমার উত্তর জমা দিতে নিচের বাটনে ক্লিক করো।
</p>

<button onclick="submitExam()" id="submitBtn">
FINAL SUBMISSION
</button>

<div class="small">
Please do not close this page before submission.
</div>

</div>


<!-- RESULT -->

<div class="card hidden" id="result">

<div class="logo">QP 2.0</div>

<h2 style="text-align:center">
SUBMISSION SUCCESSFUL
</h2>

<p style="text-align:center;margin:20px 0">
তোমার উত্তর সফলভাবে জমা হয়েছে।
পরীক্ষার ফলাফল আয়োজকদের কাছে পাঠানো হয়েছে।
</p>

<h2 style="text-align:center;color:#9c82ff">
THANK YOU!
</h2>

</div>

</div>


<script>

let questions = [];
let answers = {};
let current = 0;
let remaining = 45;
let timerInterval = null;
let candidate = "";
let warnings = 0;
let started = false;
let submitted = false;
let questionStartedAt = 0;
let lastViolationAt = 0;


// REGISTER

async function registerCandidate() {

    const name = document.getElementById("candidateName")
        .value.trim();

    if (!name) {
        alert("দয়া করে নিজের নাম লেখো।");
        return;
    }

    if (name.length < 2) {
        alert("সঠিক নাম লিখো।");
        return;
    }

    try {

        const response = await fetch("/start", {
            method: "POST",
            headers: {"Content-Type":"application/json"},
            body: JSON.stringify({name:name})
        });

        const data = await response.json();

        if (!response.ok) {
            alert(data.error || "Unable to start.");
            return;
        }

        candidate = name;
        questions = data.questions;

        show("warning");

    } catch(e) {
        alert("Server connection error.");
    }
}


// SHOW SCREEN

function show(id) {

    ["welcome","warning","exam","finish","result"]
    .forEach(x => {
        document.getElementById(x).classList.add("hidden");
    });

    document.getElementById(id).classList.remove("hidden");
}


// START

function startExam() {

    if (started) return;

    started = true;

    show("exam");

    document.getElementById("candidateLabel").textContent =
        candidate;

    loadQuestion();
}


// LOAD QUESTION

function loadQuestion() {

    clearInterval(timerInterval);

    if (current >= questions.length) {
        show("finish");
        return;
    }

    remaining = 45;
    questionStartedAt = Date.now();

    const q = questions[current];

    document.getElementById("questionNumber").textContent =
        "Question " + (current+1) + "/" + questions.length;

    document.getElementById("questionText").textContent =
        q.q;

    document.getElementById("progressBar").style.width =
        ((current+1)/questions.length*100) + "%";

    document.getElementById("timer").textContent =
        remaining + "s";

    document.getElementById("prevBtn").disabled =
        current === 0;

    document.getElementById("nextBtn").textContent =
        current === questions.length-1
        ? "FINISH →" : "NEXT →";

    const box = document.getElementById("options");

    box.innerHTML = "";

    q.o.forEach((option,index) => {

        const div = document.createElement("div");

        div.className = "option";

        div.textContent =
            String.fromCharCode(65+index) + ". " + option;

        if (answers[current] === index) {
            div.classList.add("selected");
        }

        div.onclick = () => selectOption(index,div);

        box.appendChild(div);

    });

    timerInterval = setInterval(() => {

        remaining--;

        document.getElementById("timer").textContent =
            remaining + "s";

        if (remaining <= 10) {
            document.getElementById("timer").style.color =
                "#ff7777";
        } else {
            document.getElementById("timer").style.color =
                "#bda8ff";
        }

        if (remaining <= 0) {
            clearInterval(timerInterval);
            current++;
            loadQuestion();
        }

    },1000);

}


// SELECT OPTION

function selectOption(index,element) {

    answers[current] = index;

    document.querySelectorAll(".option")
        .forEach(x => x.classList.remove("selected"));

    element.classList.add("selected");
}


// NAVIGATION

function nextQuestion() {

    if (current < questions.length-1) {
        current++;
        loadQuestion();
    } else {
        clearInterval(timerInterval);
        show("finish");
    }

}


function previousQuestion() {

    if (current > 0) {
        current--;
        loadQuestion();
    }

}


// WARNING RECORD

async function recordViolation() {

    if (!started || submitted) return;

    const now = Date.now();

    // Avoid counting rapid duplicate browser events
    if (now - lastViolationAt < 2500) return;

    lastViolationAt = now;

    warnings++;

    document.getElementById("warningCount").textContent =
        "Warnings: " + warnings;

    try {

        await fetch("/violation", {
            method: "POST",
            headers: {"Content-Type":"application/json"},
            body: JSON.stringify({type:"Page visibility changed"})
        });

    } catch(e) {}

}


// Detect hidden tab / minimized browser

document.addEventListener("visibilitychange", () => {

    if (document.hidden) {
        recordViolation();
    }

});


// SUBMISSION

async function submitExam() {

    if (submitted) return;

    const confirmSubmit = confirm(
        "তুমি কি নিশ্চিত যে পরীক্ষা জমা দিতে চাও?"
    );

    if (!confirmSubmit) return;

    submitted = true;

    clearInterval(timerInterval);

    const button = document.getElementById("submitBtn");

    button.disabled = true;
    button.textContent = "SUBMITTING...";

    try {

        const response = await fetch("/submit", {

            method: "POST",

            headers: {"Content-Type":"application/json"},

            body: JSON.stringify({
                answers: answers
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

        show("result");

    } catch(e) {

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

    if not name or len(name) < 2 or len(name) > 60:
        return jsonify({"error": "Invalid name"}), 400

    # Prevent a second exam in the same session
    if session.get("exam_started"):
        return jsonify({"error": "Exam already started"}), 403

    session["exam_started"] = True
    session["name"] = name
    session["start_time"] = time.time()
    session["warnings"] = 0
    session["submitted"] = False

    # Send questions WITHOUT correct answers
    public_questions = [
        {"q": q["q"], "o": q["o"]}
        for q in QUESTIONS
    ]

    return jsonify({"questions": public_questions})


@app.route("/violation", methods=["POST"])
def violation():

    if not session.get("exam_started"):
        return jsonify({"error": "Not started"}), 403

    if session.get("submitted"):
        return jsonify({"error": "Already submitted"}), 403

    session["warnings"] = session.get("warnings", 0) + 1

    return jsonify({"status": "recorded"})


@app.route("/submit", methods=["POST"])
def submit():

    if not session.get("exam_started"):
        return jsonify({"error": "Exam not started"}), 403

    if session.get("submitted"):
        return jsonify({"error": "Already submitted"}), 403

    data = request.get_json(silent=True) or {}

    answers = data.get("answers", {})

    if not isinstance(answers, dict):
        return jsonify({"error": "Invalid answers"}), 400

    # Basic server-side overall duration validation
    elapsed = time.time() - session.get("start_time", time.time())

    if elapsed < 0:
        return jsonify({"error": "Invalid exam time"}), 400

    if elapsed > (len(QUESTIONS) * QUESTION_TIME + 300):
        return jsonify({"error": "Exam submission time exceeded"}), 403

    correct = 0
    wrong = 0
    unanswered = 0

    for i, question in enumerate(QUESTIONS):

        selected = answers.get(str(i))

        if selected is None:
            unanswered += 1
            continue

        try:
            selected = int(selected)
        except (ValueError, TypeError):
            wrong += 1
            continue

        if selected == question["a"]:
            correct += 1
        else:
            wrong += 1

    total = len(QUESTIONS)
    score = correct

    name = session.get("name", "Unknown")
    warning_total = session.get("warnings", 0)

    minutes = int(elapsed // 60)
    seconds = int(elapsed % 60)

    report = (
        "🏆 QP 2.0 | EXAM REPORT\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"👤 Candidate: {name}\n"
        f"📚 Subject: Physical Science\n"
        f"📝 Score: {score}/{total}\n"
        f"✅ Correct: {correct}\n"
        f"❌ Wrong: {wrong}\n"
        f"⚪ Unanswered: {unanswered}\n"
        f"⏱ Time: {minutes}m {seconds}s\n"
        f"⚠️ Recorded warnings: {warning_total}\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "QUESTION PRACTICE GROUP 2.0"
    )

    # Mark submitted before sending to Telegram
    session["submitted"] = True

    telegram_ok = send_telegram(report)

    print("\n" + report + "\n")
    print("Telegram sent:", telegram_ok)

    return jsonify({
        "status": "success",
        "score": score,
        "total": total
    })


# ==================================
# RUN SERVER
# ==================================

if __name__ == "__main__":

    print("=" * 40)
    print("QP 2.0 PHYSICS EXAM SERVER")
    print("Open: http://127.0.0.1:5000")
    print("=" * 40)

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
 

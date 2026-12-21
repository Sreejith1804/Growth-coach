import json
import re
from app.services import llm

TRACK_ORDER = ["business", "personal_finance", "tech_trends", "new_skill"]

# 31 topics per track so even a single enabled track never repeats within 30 days.
TOPIC_BANK: dict[str, list[tuple[str, str]]] = {
    "business": [
        ("unit-economics", "Unit Economics: Profit Per Customer"),
        ("customer-discovery", "Talking to Users Before Building"),
        ("pricing-power", "How Small Businesses Set Prices"),
        ("cash-flow-vs-profit", "Cash Flow vs Accounting Profit"),
        ("distribution-channels", "How Products Reach Their First 100 Buyers"),
        ("mvp-scoping", "Building the Minimum Useful Product"),
        ("retention-basics", "Why Keeping Customers Beats Chasing New Ones"),
        ("b2b-vs-b2c", "Selling to Businesses vs Consumers in India"),
        ("moats", "What Makes a Business Hard to Copy"),
        ("negotiation", "Win-Win Pricing and Contract Negotiation"),
        ("supply-chain", "How Inventory Moves from Maker to Buyer"),
        ("customer-support", "Using Support Tickets to Find Product Bugs"),
        ("referral-loops", "How Word-of-Mouth Growth Actually Works"),
        ("break-even", "Calculating Your Break-Even Point"),
        ("fixed-vs-variable", "Fixed Costs vs Variable Costs"),
        ("brand-trust", "Why Trust Lowers Marketing Cost"),
        ("partnerships", "Growing Through Local Partnerships"),
        ("freemium-traps", "When Free Tiers Help vs Hurt"),
        ("churn-analysis", "Finding Why Users Stop Coming Back"),
        ("founder-time", "Separating Maker Work from Sales Work"),
        ("gst-basics", "GST Basics for Freelancers and Small Teams"),
        ("invoices-receivables", "Getting Paid on Time with Clear Invoices"),
        ("niche-focus", "Why Starting Narrow Wins Markets"),
        ("competitor-mapping", "Reading Competitors Without Copying Blindly"),
        ("pitching-clarity", "Explaining What You Build in Two Sentences"),
        ("landing-pages", "What Makes a Product Page Convert"),
        ("user-onboarding", "Helping New Users Succeed in Five Minutes"),
        ("operations-checklists", "Turning Repeatable Work into Checklists"),
        ("margins-scale", "Gross Margin vs Net Margin"),
        ("bootstrapping", "Growing from Revenue Instead of Funding"),
        ("post-mortems", "Learning from Failed Experiments Without Blame"),
    ],
    "personal_finance": [
        ("emergency-fund", "Building an Emergency Fund First"),
        ("budget-50-30-20", "Adapting the 50-30-20 Rule for Indian Salaries"),
        ("inflation-purchasing", "How Inflation Quietly Shrinks Idle Cash"),
        ("compounding-basics", "Why Starting Early Beats Timing the Market"),
        ("term-vs-endowment", "Pure Term Insurance vs Bundled Plans"),
        ("health-insurance", "Why Medical Cover Protects Savings"),
        ("credit-card-traps", "Minimum Due Traps and Interest Compounding"),
        ("upi-micro-leaks", "Tracking Small UPI Spends That Add Up"),
        ("epf-ppf-nps", "Understanding EPF, PPF, and NPS Basics"),
        ("tax-regimes", "Old vs New Income Tax Regime Basics in India"),
        ("debt-snowball", "Paying Off High-Interest Debt First"),
        ("lifestyle-creep", "Controlling Spending When Salary Rises"),
        ("sinking-funds", "Saving Monthly for Irregular Annual Expenses"),
        ("fd-vs-liquid", "Fixed Deposits vs Liquid Savings Access"),
        ("goal-buckets", "Separating Short, Medium, and Long Goals"),
        ("net-worth", "Calculating Personal Net Worth Simply"),
        ("salary-slip", "Reading CTC, Gross Pay, and In-Hand Salary"),
        ("nominee-records", "Keeping Nominees and Documents Organized"),
        ("impulse-cooling", "The 48-Hour Rule for Non-Essential Purchases"),
        ("rent-vs-buy", "Comparing Renting vs Buying with Real Math"),
        ("emi-ratio", "Keeping Total EMIs Under a Safe Share"),
        ("scam-hygiene", "Spotting Financial Phishing and Loan Scams"),
        ("shared-expenses", "Splitting Household Costs Clearly"),
        ("skill-roi", "Investing Time in Higher Earning Skills"),
        ("cashback-illusion", "Why Discounts Still Cost Money"),
        ("credit-score", "What Actually Affects Your CIBIL Score"),
        ("auto-saving", "Paying Yourself First on Salary Day"),
        ("annual-subscriptions", "Auditing Silent Recurring Subscriptions"),
        ("family-support", "Planning Family Support Without Straining Savings"),
        ("zero-based-budget", "Giving Every Rupee a Job Before Spending"),
        ("financial-calm", "Why Boring Habits Beat Clever Tricks"),
    ],
    "tech_trends": [
        ("llms-how-they-work", "How Large Language Models Predict the Next Token"),
        ("rag-explained", "Retrieval-Augmented Generation in Plain Words"),
        ("small-local-models", "Why Smaller Models Run Faster and Cheaper"),
        ("structured-outputs", "Getting Reliable JSON from Language Models"),
        ("speech-to-text", "How Modern Whisper Models Handle Accents"),
        ("tts-on-cpu", "Running Neural Voices Locally on CPU"),
        ("embeddings-search", "Semantic Search with Vector Embeddings"),
        ("api-rate-limits", "Designing Apps Around Rate Limits and Fallbacks"),
        ("edge-vs-cloud", "What Runs on the Phone vs the Server"),
        ("postgres-indexes", "How Database Indexes Speed Up Lookups"),
        ("migrations-safety", "Changing Live Databases Safely with Migrations"),
        ("https-tls", "What HTTPS Actually Protects on Public Wi-Fi"),
        ("jwt-refresh", "Short Access Tokens and Refresh Rotation"),
        ("caching-basics", "Using Caching to Save Compute and Money"),
        ("observability", "Structured Logs Without Leaking Secrets"),
        ("open-weights", "Open-Weight Models vs Closed APIs"),
        ("evals-for-ai", "Testing AI Features Deterministically"),
        ("prompt-injection", "Keeping Untrusted Text Out of System Rules"),
        ("serverless-vs-vps", "When a Small VM Beats Serverless"),
        ("containers-basics", "Why Containers Make Deployments Repeatable"),
        ("pwa-vs-native", "Native Android APKs vs Web Apps"),
        ("ci-cd-basics", "Automated Tests Before Every Release"),
        ("streaming-responses", "Why Streaming Feels Faster Than Waiting"),
        ("quantization", "Shrinking AI Models from FP16 to INT8/INT4"),
        ("upi-architecture", "Why India's UPI Handles Billions of Transfers"),
        ("ondc-overview", "How Open Digital Commerce Networks Work"),
        ("multimodal-ai", "Models That Read Text, Audio, and Images"),
        ("agent-loops", "Tool-Using AI Agents and Guardrails"),
        ("webhooks-queues", "Background Jobs vs Request-Response APIs"),
        ("backups-dr", "Why Untested Backups Are Not Backups"),
        ("privacy-by-design", "Minimizing Data Stored on Servers"),
    ],
    "new_skill": [
        ("active-listening", "Listening to Understand Instead of Replying"),
        ("clear-emails", "Writing Five-Sentence Work Emails"),
        ("story-structure", "Using Situation-Action-Result in Interviews"),
        ("touch-typing", "Building Typing Accuracy Before Speed"),
        ("spread-sheets", "Basic Spreadsheet Formulas That Save Hours"),
        ("note-taking", "Taking Short Actionable Notes While Reading"),
        ("public-speaking", "Pausing Instead of Using Filler Words"),
        ("video-pacing", "Cutting Dead Air in Video Editing"),
        ("colour-contrast", "Choosing Readable Colours and Visual Hierarchy"),
        ("cold-outreach", "Writing Respectful Short Cold Messages"),
        ("bug-repro", "Writing Clear Bug Reports with Steps"),
        ("git-bisect", "Finding When a Bug Entered History"),
        ("time-blocking", "Protecting One Deep Work Block Daily"),
        ("rubber-ducking", "Explaining Problems Aloud to Unstick Yourself"),
        ("asking-questions", "Asking Specific Questions When Blocked"),
        ("feedback-receiving", "Separating Feedback from Personal Ego"),
        ("estimation", "Why Tasks Take Twice as Long as First Guessed"),
        ("decision-logs", "Writing Down Why You Made a Choice"),
        ("reading-docs", "Skimming Official Docs Before Searching Forums"),
        ("habit-stacking", "Attaching a New Habit to an Existing Routine"),
        ("breath-control", "Speaking Slower for Clearer Pronunciation"),
        ("visual-layout", "Alignment, Whitespace, and One Clear Action"),
        ("summary-writing", "Turning a 20-Minute Video into 5 Bullet Points"),
        ("portfolio-readme", "Writing a README Recruiters Actually Read"),
        ("conflict-calm", "Disagreeing Without Escalating"),
        ("focus-hygiene", "Setting Up a Distraction-Free Desk in 2 Minutes"),
        ("mental-math", "Quick Percentage Checks in Daily Life"),
        ("mock-interviews", "Practicing Answers Out Loud Under a Timer"),
        ("keyboard-shortcuts", "Saving Minutes Daily with Editor Shortcuts"),
        ("weekly-reset", "Doing a 15-Minute Sunday Reset"),
        ("teaching-to-learn", "Testing Your Understanding by Explaining Simply"),
    ],
}

SYSTEM = """Write a clear, beginner-friendly 10-minute micro-lesson and a 3 to 5 question multiple-choice quiz.
Use plain everyday English and include real Indian examples where relevant.
Every quiz question MUST be directly answerable from the lesson body.
If track is personal_finance, include a short reminder that this is general education, not personal investment advice.
Return JSON only:
{"body": "Multi-paragraph lesson (~250-400 words)",
"questions": [{"question": "...", "options": ["A", "B", "C", "D"], "correct_index": 0}]}"""


def pick_next_topic(enabled_tracks: list[str], next_idx: int, recent_slugs: set[str]) -> tuple[str, int, str, str]:
    ordered = [t for t in TRACK_ORDER if t in enabled_tracks] or list(TRACK_ORDER)
    idx = next_idx % len(ordered)
    track = ordered[idx]
    for slug, title in TOPIC_BANK[track]:
        if slug not in recent_slugs:
            return track, (idx + 1) % len(ordered), slug, title
    slug, title = TOPIC_BANK[track][0]
    return track, (idx + 1) % len(ordered), slug, title


def _fallback_lesson(track: str, title: str) -> tuple[str, list[dict]]:
    disclaimer = (
        "\n\nNote: This lesson is for general financial education only, not personal investment advice."
        if track == "personal_finance"
        else ""
    )
    body = (
        f"{title} is a practical concept you can apply right away in everyday life and work in India. "
        f"Start by noticing where this shows up in a normal week, such as managing study projects, freelance tasks, or monthly UPI spending in rupees. "
        f"First, break the idea into one small observable habit rather than trying to master everything at once. "
        f"Second, measure one simple number for seven days so you rely on facts instead of guesswork. "
        f"Third, review what worked on Sunday evening and adjust one detail for the next week.{disclaimer}"
    )
    questions = [
        {
            "question": f"What is the first step recommended for applying {title}?",
            "options": [
                "Break it into one small observable habit",
                "Try to master everything in one day",
                "Ignore weekly review",
                "Avoid measuring anything",
            ],
            "correct_index": 0,
        },
        {
            "question": "How long should you measure one simple number to avoid guesswork?",
            "options": ["One hour", "Seven days", "Six months", "Never"],
            "correct_index": 1,
        },
        {
            "question": "When should you review what worked and adjust one detail?",
            "options": ["Never", "Only yearly", "On Sunday evening", "At random"],
            "correct_index": 2,
        },
    ]
    return body, questions


def generate_lesson_content(provider: llm.LLMProvider, track: str, title: str) -> tuple[str, list[dict]]:
    fb_body, fb_qs = _fallback_lesson(track, title)
    try:
        raw = provider.complete(SYSTEM, json.dumps({"track": track, "title": title}))
        match = re.search(r"\{.*\}", raw, re.S)
        data = json.loads(match.group() if match else raw)
        body = str(data.get("body") or "").strip()
        qs = data.get("questions") or []
        valid_qs = []
        for q in qs[:5]:
            opts = [str(o) for o in q.get("options", [])]
            ci = int(q.get("correct_index", 0))
            if q.get("question") and len(opts) >= 2 and 0 <= ci < len(opts):
                valid_qs.append({"question": str(q["question"]), "options": opts, "correct_index": ci})
        if not body or "stub" in body.lower() or len(valid_qs) < 3:
            return fb_body, fb_qs
        if track == "personal_finance" and "not personal investment advice" not in body.lower():
            body += "\n\nNote: General education only, not personal investment advice."
        return body, valid_qs
    except (llm.ProviderError, ValueError, TypeError):
        return fb_body, fb_qs

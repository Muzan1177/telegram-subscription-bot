from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)
import json, os
from datetime import datetime, timedelta

# ================= CONFIG =================
BOT_TOKEN = "8452734099:AAF_rD4nH4zpy2yEo8bTRsKKonGImHF3SJM"
ADMIN_ID = 7209843194
PRIVATE_CHANNEL_ID = -1003072215864

USDT_TRC20 = "THFHkV2aK36Aw414TpcctCnKdurogRRY8j"
BTC_ADDRESS = "13wYsWXkqJ7tnnr1S5gLKRZssQeseAZbyN"
LTC_ADDRESS = "LdFFUdzBWdrzhaZ2ZZhNdziHxvD7VynDdX"

DB_FILE = "users.json"

# ================= PLANS =================
PLANS = {
    "3d": ("3 Days", 25, 3),
    "1w": ("1 Week", 80, 7),
    "1m": ("1 Month", 200, 30),
    "6m": ("6 Months", 400, 180),
    "life": ("Lifetime", 800, None),
}

# ================= COUPONS =================
COUPONS = {
    "MEMBERS20": 40,
    "VIP20": 20,
    "MEGA50": 50
}

# ================= PAYMENT TEXT =================
PAYMENT_TEXT = """
💳 *Crypto Payment Instructions*

🔹 *USDT (TRC20)*
`{usdt}`

🔹 *BTC*
`{btc}`

🔹 *LTC*
`{ltc}`

💰 *Final Amount:* {price} USD

After payment:
1️⃣ Send *TXID* OR
2️⃣ Send *Screenshot*
"""

# ================= DB =================
def load_db():
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, "w") as f:
            json.dump({}, f)
    with open(DB_FILE, "r") as f:
        return json.load(f)

def save_db(d):
    with open(DB_FILE, "w") as f:
        json.dump(d, f)

def add_paid(uid, days):
    d = load_db()
    if days is None:
        d[str(uid)] = "lifetime"
    else:
        d[str(uid)] = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
    save_db(d)

# ================= START =================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = [[InlineKeyboardButton(f"{v[0]} – {v[1]}$", callback_data=f"plan_{k}")]
          for k, v in PLANS.items()]
    await update.message.reply_text(
        "🔐 *Private VIP Channel*\n\nChoose a plan:",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )

# ================= PLAN SELECT =================
async def plan_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    context.user_data.clear()
    context.user_data["plan"] = q.data.replace("plan_", "")
    context.user_data["stage"] = "coupon"

    await q.message.reply_text(
        "🎟 *Send coupon code or type* `SKIP`",
        parse_mode="Markdown"
    )

# ================= COUPON INPUT =================
async def coupon_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("stage") != "coupon":
        return

    code = update.message.text.strip().upper()
    name, price, days = PLANS[context.user_data["plan"]]

    discount = 0
    if code != "SKIP":
        if code not in COUPONS:
            await update.message.reply_text("❌ Invalid coupon. Try again or type SKIP.")
            return
        discount = COUPONS[code]

    final_price = round(price * (100 - discount) / 100, 2)

    context.user_data["amount"] = final_price
    context.user_data["days"] = days
    context.user_data["stage"] = "payment"

    await update.message.reply_text(
        PAYMENT_TEXT.format(
            usdt=USDT_TRC20,
            btc=BTC_ADDRESS,
            ltc=LTC_ADDRESS,
            price=final_price
        ),
        parse_mode="Markdown"
    )

    await update.message.reply_text(
        "📤 *Send TXID or Screenshot here*",
        parse_mode="Markdown"
    )

# ================= PAYMENT PROOF =================
async def payment_proof(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("stage") != "payment":
        return

    user = update.effective_user
    amount = context.user_data["amount"]
    days = context.user_data["days"]

    await context.bot.send_message(
        ADMIN_ID,
        f"""
🧾 *New Payment Request*

👤 User: {user.full_name}
🆔 ID: `{user.id}`
💰 Amount: {amount} USD

Approve:
`/approve {user.id} {days if days else 'life'}`

Reject:
`/reject {user.id}`
""",
        parse_mode="Markdown"
    )

    await update.message.reply_text(
        "✅ Proof received.\n⏳ Waiting for admin approval."
    )

    context.user_data.clear()

# ================= ADMIN APPROVE =================
async def approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    try:
        uid = int(context.args[0])
        arg = context.args[1]
        days = None if arg == "life" else int(arg)

        add_paid(uid, days)

        if days is None:
            expiry_text = "♾ Lifetime"
            expiry_date = "Never"
        else:
            exp = datetime.now() + timedelta(days=days)
            expiry_text = f"{days} days"
            expiry_date = exp.strftime("%d %b %Y")

        invite = await context.bot.create_chat_invite_link(
            PRIVATE_CHANNEL_ID,
            member_limit=1,
            expire_date=int((datetime.now() + timedelta(minutes=5)).timestamp())
        )

        btn = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔐 Join Private Channel", url=invite.invite_link)]
        ])

        await context.bot.send_message(
            uid,
            f"""
✅ *Payment Approved!*

⏳ *Expires in:* {expiry_text}
📅 *Expiry Date:* {expiry_date}

Tap below to join:
""",
            reply_markup=btn,
            parse_mode="Markdown"
        )

        await update.message.reply_text("✅ User approved.")
    except:
        await update.message.reply_text("❌ Usage: /approve user_id days|life")

# ================= ADMIN REJECT =================
async def reject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    try:
        uid = int(context.args[0])
        await context.bot.send_message(uid, "❌ Payment rejected. Contact admin.")
        await update.message.reply_text("User rejected.")
    except:
        await update.message.reply_text("❌ Usage: /reject user_id")

# ================= AUTO EXPIRY =================
async def expiry_job(context):
    users = load_db()
    today = datetime.now().strftime("%Y-%m-%d")

    for uid, exp in list(users.items()):
        if exp == "lifetime":
            continue
        if exp < today:
            try:
                await context.bot.ban_chat_member(PRIVATE_CHANNEL_ID, int(uid))
                await context.bot.unban_chat_member(PRIVATE_CHANNEL_ID, int(uid))
            except:
                pass
            del users[uid]

    save_db(users)

# ================= STATS =================
async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    users = load_db()
    await update.message.reply_text(
        f"📊 *Stats*\n\n💰 Paid Users: {len(users)}",
        parse_mode="Markdown"
    )

# ================= MAIN =================
app = ApplicationBuilder().token(BOT_TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("approve", approve))
app.add_handler(CommandHandler("reject", reject))
app.add_handler(CommandHandler("stats", stats))

app.add_handler(CallbackQueryHandler(plan_select, pattern="^plan_"))
app.add_handler(MessageHandler(filters.TEXT, coupon_input))
app.add_handler(MessageHandler(filters.PHOTO | filters.TEXT, payment_proof))

app.job_queue.run_repeating(expiry_job, interval=86400, first=10)

print("Bot running...")
app.run_polling()

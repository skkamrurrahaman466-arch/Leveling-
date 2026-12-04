# =====================================================================
# LEVELING, GOLD MINI-GAMES & REWARDS SHOP BOT (24/7 ALL-IN-ONE)
# Features:
#   • Chat Leveling Engine: Earn XP from chatting (anti-spam cooldown),
#     progress bars, level-up alerts, /rank & /leaderboard
#   • Gold Economy (Earned From Playing Games): 8 interactive Discord
#     mini-games (Free-to-Play + High-Stakes Wager Games!)
#       1. /trivia     — 4-Button Trivia Challenge (Free -> Win Gold)
#       2. /math_rush  — Speed Math Sprint (Free -> Win Gold)
#       3. /rps        — Rock Paper Scissors (Free or 2x Gold Bet)
#       4. /highlow    — Higher / Lower / Exact (Free or 2x/5x Bet)
#       5. /mines      — 3x3 Interactive Treasure & Bomb Grid (Cash Out!)
#       6. /blackjack  — Interactive Hit / Stand Card Game (2x–2.5x)
#       7. /slots      — 3-Reel Gold Casino Machine (Up to 15x Jackpot)
#       8. /coinflip   — Instant Heads / Tails 2x Flip
#   • Interactive Rewards Shop (/shop + 1-Tap Buy Buttons):
#       - 🖼️ Image Perms             (50,000 Gold — customizable)
#       - 🎞️ GIF Perms               (75,000 Gold — customizable)
#       - 👑 Gold Role               (100,000 Gold)
#       - 🏷️ RoWifi Nickname Bypass  (500,000 Gold — bypasses RoWifi
#                                     auto-nicknames + unlocks /set_nick!)
#   • Admin Tools: /shop_autocreate (auto-creates all 4 roles!),
#     /shop_setup, /shop_price, /admin_gold, /games & /pay
# Requirements: discord.py, aiohttp
# Env Var: BOT_TOKEN
# =====================================================================
import asyncio
import json
import os
import random
import time
import aiohttp
from aiohttp import web
import discord
from discord import app_commands
from discord.ext import commands

TOKEN = os.getenv("BOT_TOKEN", "").strip().strip('"').strip("'")
DB_FILE = "level_gold_shop_db.json"
START_TIME, BOT_STATUS = time.time(), "Starting..."

# Cooldowns to prevent spam farming (in seconds)
XP_COOLDOWN_SEC = 25
FREE_GAME_COOLDOWN_SEC = 15
LAST_XP_TS: dict[tuple[int, int], float] = {}
LAST_FREE_GAME_TS: dict[tuple[int, int], float] = {}

# Default Rewards Shop Catalog (Admins can also adjust prices via /shop_price)
SHOP_ITEMS = {
    "image_perms": {
        "name": "Image Perms",
        "emoji": "🖼️",
        "default_price": 50000,
        "role_key": "image_role",
        "desc": "Unlock the ability to attach & upload images in chat channels.",
    },
    "gif_perms": {
        "name": "GIF Perms",
        "emoji": "🎞️",
        "default_price": 75000,
        "role_key": "gif_role",
        "desc": "Unlock Embed Links & GIF / External Sticker permissions in chat.",
    },
    "gold_role": {
        "name": "Gold Role",
        "emoji": "👑",
        "default_price": 100000,
        "role_key": "gold_role",
        "desc": "Exclusive hoisted Gold VIP Role that makes your name shine above regular members!",
    },
    "nick_bypass": {
        "name": "RoWifi Nickname Bypass",
        "emoji": "🏷️",
        "default_price": 500000,
        "role_key": "nick_role",
        "desc": "Grants the RoWifi Nickname Bypass role (stops RoWifi from overwriting your nickname on /update!) & unlocks /set_nick.",
    },
}

# Built-in Trivia Question Bank: (Question, [4 Options], CorrectIndex 0-3, GoldReward)
TRIVIA_BANK = [
    ("Which planet is known as the Red Planet?", ["Venus", "Mars", "Jupiter", "Saturn"], 1, 2000),
    ("What is the chemical symbol for Gold?", ["Gd", "Go", "Au", "Ag"], 2, 2500),
    ("How many players are on a standard soccer (football) team on the field?", ["9", "10", "11", "12"], 2, 2000),
    ("Which company created the Roblox platform?", ["Epic Games", "Roblox Corporation", "Mojang", "Valve"], 1, 1800),
    ("What is the largest ocean on Earth?", ["Atlantic", "Indian", "Arctic", "Pacific"], 3, 2000),
    ("In Minecraft, which material is required to mine Obsidian?", ["Iron", "Gold", "Diamond", "Stone"], 2, 2200),
    ("Which country has the motto 'Semper Fidelis' for its Marine Corps?", ["United Kingdom", "United States", "Canada", "France"], 1, 2500),
    ("How many bits are in 1 Byte?", ["4", "8", "16", "32"], 1, 2200),
    ("Which programming language is used to script Roblox games?", ["Python", "Java", "Luau", "C#"], 2, 2200),
    ("What is the hardest naturally occurring mineral on Earth?", ["Titanium", "Quartz", "Diamond", "Obsidian"], 2, 2000),
    ("Which gas do plants absorb from the atmosphere for photosynthesis?", ["Oxygen", "Nitrogen", "Carbon Dioxide", "Helium"], 2, 2000),
    ("What year was Discord officially launched?", ["2013", "2015", "2017", "2019"], 1, 2500),
    ("Which animal is the fastest land mammal?", ["Lion", "Cheetah", "Greyhound", "Horse"], 1, 1800),
    ("How many continents are there on Earth?", ["5", "6", "7", "8"], 2, 1800),
    ("What is the square root of 144?", ["11", "12", "13", "14"], 1, 2000),
    ("Which element has the atomic number 1?", ["Helium", "Oxygen", "Hydrogen", "Carbon"], 2, 2200),
    ("In chess, which piece can only move diagonally?", ["Rook", "Knight", "Bishop", "Queen"], 2, 2000),
    ("What does 'HTTP' stand for?", ["HyperText Transfer Protocol", "High Tech Text Path", "Host Transfer Tool Protocol", "Hyperlink Terminal Transport"], 0, 2800),
]

# Slot Machine Symbols & Multipliers
SLOT_SYMBOLS = ["🍒", "🍋", "🔔", "💎", "👑", "7️⃣"]
SLOT_WEIGHTS = [30, 26, 18, 13, 8, 5]
SLOT_TRIPLE_MULT = {"🍒": 3, "🍋": 4, "🔔": 6, "💎": 8, "👑": 12, "7️⃣": 15}


# =====================================================================
# 1. PERSISTENT DATABASE & LEVEL / GOLD HELPERS
# =====================================================================
def load_db() -> dict:
    """Loads persisted guild settings, user XP/levels, gold, and owned perks."""
    try:
        return json.load(open(DB_FILE, encoding="utf-8")) if os.path.exists(DB_FILE) else {}
    except Exception:
        return {}


def save_db() -> None:
    """Safely writes database state to disk."""
    try:
        json.dump(DB, open(DB_FILE, "w", encoding="utf-8"), indent=2)
    except Exception:
        pass


DB = load_db()


def gcfg(gid: int) -> dict:
    """Returns or initializes the guild configuration dictionary."""
    return DB.setdefault(
        str(gid),
        {
            "levelup_ch": 0,
            "games_ch": 0,
            "gold_role": 0,
            "nick_role": 0,
            "image_role": 0,
            "gif_role": 0,
            "prices": {k: v["default_price"] for k, v in SHOP_ITEMS.items()},
            "users": {},
        },
    )


def get_user(gid: int, uid: int) -> dict:
    """Returns or initializes a player's Level, XP, Gold, and Owned Perks profile."""
    return gcfg(gid)["users"].setdefault(
        str(uid),
        {
            "xp": 0,
            "level": 0,
            "msgs": 0,
            "gold": 0,
            "games_played": 0,
            "games_won": 0,
            "perks": [],
        },
    )


def xp_for_next_level(level: int) -> int:
    """Calculates total XP needed to advance from `level` to `level + 1`."""
    return 100 + (level * 75) + (level * level * 15)


def make_progress_bar(current: int, maximum: int, length: int = 10) -> str:
    """Renders a sleek visual XP progress bar."""
    ratio = min(1.0, max(0.0, current / max(1, maximum)))
    filled = int(round(ratio * length))
    pct = int(ratio * 100)
    return ("🟨" * filled) + ("⬛" * (length - filled)) + f" `{pct}%`"


def get_item_price(gid: int, item_key: str) -> int:
    """Returns the configured Gold price for a rewards shop item."""
    prices = gcfg(gid).setdefault("prices", {})
    return int(prices.get(item_key, SHOP_ITEMS[item_key]["default_price"]))


def add_gold(gid: int, uid: int, amount: int, won: bool = False, count_game: bool = True) -> int:
    """Updates a player's Gold balance and game statistics, then persists to disk."""
    u = get_user(gid, uid)
    u["gold"] = max(0, int(u.get("gold", 0)) + int(amount))
    if count_game:
        u["games_played"] = int(u.get("games_played", 0)) + 1
    if won:
        u["games_won"] = int(u.get("games_won", 0)) + 1
    save_db()
    return u["gold"]


def check_free_game_cd(gid: int, uid: int) -> int:
    """Returns remaining cooldown seconds for free-to-play gold games (0 if ready)."""
    now = time.time()
    last = LAST_FREE_GAME_TS.get((gid, uid), 0.0)
    rem = int(FREE_GAME_COOLDOWN_SEC - (now - last))
    if rem > 0:
        return rem
    LAST_FREE_GAME_TS[(gid, uid)] = now
    return 0


def check_games_channel(i: discord.Interaction) -> str | None:
    """If an admin locked games to a specific channel, guides the user there."""
    gch = int(gcfg(i.guild.id).get("games_ch", 0))
    if gch and i.channel.id != gch:
        return f"🎮 Please play Gold mini-games inside <#{gch}>!"
    return None


# =====================================================================
# 2. 24/7 RENDER KEEP-ALIVE WEB SERVER & SELF-PINGER
# =====================================================================
async def run_web():
    """Binds to PORT and serves /health for 24/7 Render & UptimeRobot monitoring."""
    app = web.Application()
    fn = lambda r: web.Response(text=f"Level & Gold Games Bot | Up:{int((time.time()-START_TIME)//60)}m | {BOT_STATUS}")
    app.router.add_get("/", fn)
    app.router.add_get("/health", fn)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.environ.get("PORT", 10000))).start()


async def self_ping():
    """Backup self-pinger so free cloud containers stay warm."""
    await asyncio.sleep(25)
    url = os.environ.get("RENDER_EXTERNAL_URL") or f"http://127.0.0.1:{os.environ.get('PORT', 10000)}/"
    async with aiohttp.ClientSession() as s:
        while True:
            try:
                async with s.get(url, timeout=10):
                    pass
            except Exception:
                pass
            await asyncio.sleep(240)


# =====================================================================
# 3. REWARDS SHOP ENGINE (PERSISTENT INTERACTIVE BUTTONS)
# =====================================================================
def build_shop_embed(guild: discord.Guild, member: discord.Member) -> discord.Embed:
    """Creates a clean Rewards Shop embed showing live prices, roles & user's Gold."""
    c = gcfg(guild.id)
    u = get_user(guild.id, member.id)
    owned = set(u.get("perks", []))

    lines = []
    for key in ("image_perms", "gif_perms", "gold_role", "nick_bypass"):
        meta = SHOP_ITEMS[key]
        price = get_item_price(guild.id, key)
        rid = int(c.get(meta["role_key"], 0))
        role_tag = f"<@&{rid}>" if rid else "*Role not linked yet (Admin: `/shop_autocreate`)*"
        status = "✅ **OWNED**" if key in owned else f"🪙 **`{price:,}` Gold**"
        lines.append(
            f"{meta['emoji']} **{meta['name']}** — {status}\n"
            f"╰ {meta['desc']}\n"
            f"╰ 🎭 Reward Role: {role_tag}"
        )

    emb = discord.Embed(
        title=f"🛒 {guild.name.upper()} — GOLD REWARDS SHOP",
        description=(
            f"💰 **Your Balance:** **`{u['gold']:,}` Gold**\n"
            f"🎮 *Earn Gold by playing mini-games (`/games`) and spend it on permanent perks below!*\n\n"
            + "\n\n".join(lines)
        ),
        color=discord.Color.gold(),
        timestamp=discord.utils.utcnow(),
    )
    emb.set_thumbnail(url=member.display_avatar.url)
    emb.set_footer(text="Tap any button below to buy instantly • Perks are permanent!")
    return emb


class RewardsShopView(discord.ui.View):
    """Persistent 1-tap Rewards Shop buttons (survives bot restarts!)."""

    def __init__(self):
        super().__init__(timeout=None)

    async def _buy_item(self, i: discord.Interaction, item_key: str):
        g, m = i.guild, i.user
        c = gcfg(g.id)
        u = get_user(g.id, m.id)
        meta = SHOP_ITEMS[item_key]
        price = get_item_price(g.id, item_key)

        if item_key in u["perks"]:
            return await i.response.send_message(
                f"✅ You already own **{meta['emoji']} {meta['name']}**!",
                ephemeral=True,
            )

        if int(u["gold"]) < price:
            needed = price - int(u["gold"])
            return await i.response.send_message(
                f"❌ Not enough Gold for **{meta['name']}**!\n"
                f"🪙 **Price:** `{price:,}` Gold • 💰 **You Have:** `{u['gold']:,}` Gold *(Need `{needed:,}` more — play `/games`!)*",
                ephemeral=True,
            )

        role_id = int(c.get(meta["role_key"], 0))
        role = g.get_role(role_id) if role_id else None
        if not role:
            return await i.response.send_message(
                f"⚠️ An Admin needs to link or create the **{meta['name']}** role first using **`/shop_autocreate`** or **`/shop_setup`**!",
                ephemeral=True,
            )

        if role >= g.me.top_role:
            return await i.response.send_message(
                f"⚠️ My Bot Role must be dragged **ABOVE** {role.mention} in **Server Settings ➔ Roles** before I can assign it!",
                ephemeral=True,
            )

        # Deduct Gold, save perk permanently & assign the Discord Role
        try:
            await m.add_roles(role, reason=f"Purchased {meta['name']} in Gold Rewards Shop")
        except discord.Forbidden:
            return await i.response.send_message("❌ Missing **Manage Roles** permission!", ephemeral=True)

        u["gold"] = int(u["gold"]) - price
        u["perks"].append(item_key)
        save_db()

        extra = (
            "\n🏷️ *RoWifi will no longer overwrite your nickname—change it anytime with **`/set_nick`**!*"
            if item_key == "nick_bypass"
            else ""
        )
        await i.response.send_message(
            f"🎉 **PURCHASE SUCCESSFUL!**\n"
            f"🛍️ **Unlocked:** {meta['emoji']} **{meta['name']}** ({role.mention})\n"
            f"🪙 **Spent:** `-{price:,}` Gold • 💰 **Remaining:** `{u['gold']:,}` Gold{extra}",
            ephemeral=True,
        )

    @discord.ui.button(label="Image Perms", style=discord.ButtonStyle.primary, emoji="🖼️", custom_id="lgshop:img", row=0)
    async def b_img(self, i: discord.Interaction, b: discord.ui.Button):
        await self._buy_item(i, "image_perms")

    @discord.ui.button(label="GIF Perms", style=discord.ButtonStyle.primary, emoji="🎞️", custom_id="lgshop:gif", row=0)
    async def b_gif(self, i: discord.Interaction, b: discord.ui.Button):
        await self._buy_item(i, "gif_perms")

    @discord.ui.button(label="Gold Role (100K)", style=discord.ButtonStyle.success, emoji="👑", custom_id="lgshop:gold", row=1)
    async def b_gold(self, i: discord.Interaction, b: discord.ui.Button):
        await self._buy_item(i, "gold_role")

    @discord.ui.button(label="RoWifi Nick Bypass (500K)", style=discord.ButtonStyle.danger, emoji="🏷️", custom_id="lgshop:nick", row=1)
    async def b_nick(self, i: discord.Interaction, b: discord.ui.Button):
        await self._buy_item(i, "nick_bypass")


# =====================================================================
# 4. INTERACTIVE MINI-GAMES VIEWS (EARN GOLD IN DISCORD!)
# =====================================================================

# --- GAME 1: 4-BUTTON TRIVIA (FREE TO PLAY) ---
class TriviaView(discord.ui.View):
    def __init__(self, user_id: int, guild_id: int, options: list[str], correct_idx: int, reward: int):
        super().__init__(timeout=30)
        self.user_id = user_id
        self.guild_id = guild_id
        self.correct_idx = correct_idx
        self.reward = reward
        self.done = False
        labels = ["A", "B", "C", "D"]
        for idx, opt in enumerate(options):
            btn = discord.ui.Button(label=f"{labels[idx]}. {opt}"[:75], style=discord.ButtonStyle.secondary, row=idx // 2)
            btn.callback = self._make_cb(idx)
            self.add_item(btn)

    def _make_cb(self, choice_idx: int):
        async def _cb(i: discord.Interaction):
            if i.user.id != self.user_id:
                return await i.response.send_message("❌ Start your own game with `/trivia`!", ephemeral=True)
            if self.done:
                return
            self.done = True
            for idx, item in enumerate(self.children):
                item.disabled = True
                if idx == self.correct_idx:
                    item.style = discord.ButtonStyle.success
                elif idx == choice_idx:
                    item.style = discord.ButtonStyle.danger

            if choice_idx == self.correct_idx:
                bal = add_gold(self.guild_id, self.user_id, self.reward, won=True)
                emb = discord.Embed(
                    title="🧠 TRIVIA — CORRECT!",
                    description=f"✅ Spot on, {i.user.mention}! You earned **+{self.reward:,} Gold**!\n💰 **Balance:** `{bal:,}` Gold",
                    color=discord.Color.brand_green(),
                )
            else:
                bal = add_gold(self.guild_id, self.user_id, 0, won=False)
                emb = discord.Embed(
                    title="🧠 TRIVIA — WRONG ANSWER",
                    description=f"❌ Tough luck! The correct answer is highlighted in green.\n💰 **Balance:** `{bal:,}` Gold",
                    color=discord.Color.red(),
                )
            await i.response.edit_message(embed=emb, view=self)
        return _cb


# --- GAME 2: SPEED MATH RUSH (FREE TO PLAY) ---
class MathRushView(discord.ui.View):
    def __init__(self, user_id: int, guild_id: int, options: list[int], correct_val: int, reward: int):
        super().__init__(timeout=20)
        self.user_id = user_id
        self.guild_id = guild_id
        self.correct_val = correct_val
        self.reward = reward
        self.started_at = time.time()
        self.done = False
        for val in options:
            btn = discord.ui.Button(label=str(val), style=discord.ButtonStyle.primary)
            btn.callback = self._make_cb(val)
            self.add_item(btn)

    def _make_cb(self, picked: int):
        async def _cb(i: discord.Interaction):
            if i.user.id != self.user_id:
                return await i.response.send_message("❌ Start your own game with `/math_rush`!", ephemeral=True)
            if self.done:
                return
            self.done = True
            elapsed = round(time.time() - self.started_at, 2)
            for item in self.children:
                item.disabled = True
                if item.label == str(self.correct_val):
                    item.style = discord.ButtonStyle.success
                elif item.label == str(picked):
                    item.style = discord.ButtonStyle.danger

            if picked == self.correct_val:
                speed_bonus = 1000 if elapsed <= 4.0 else (500 if elapsed <= 7.0 else 0)
                total = self.reward + speed_bonus
                bal = add_gold(self.guild_id, self.user_id, total, won=True)
                emb = discord.Embed(
                    title="⚡ MATH RUSH — NAILED IT!",
                    description=(
                        f"✅ Answered in **`{elapsed}s`**!\n"
                        f"🪙 **Reward:** `+{self.reward:,}` Gold" + (f" + `+{speed_bonus:,}` Speed Bonus!" if speed_bonus else "")
                        + f"\n💰 **Balance:** `{bal:,}` Gold"
                    ),
                    color=discord.Color.brand_green(),
                )
            else:
                bal = add_gold(self.guild_id, self.user_id, 0, won=False)
                emb = discord.Embed(
                    title="⚡ MATH RUSH — MISSED!",
                    description=f"❌ Correct answer was **`{self.correct_val}`**.\n💰 **Balance:** `{bal:,}` Gold",
                    color=discord.Color.red(),
                )
            await i.response.edit_message(embed=emb, view=self)
        return _cb


# --- GAME 3: ROCK PAPER SCISSORS (FREE OR 2X WAGER) ---
class RPSView(discord.ui.View):
    def __init__(self, user_id: int, guild_id: int, bet: int):
        super().__init__(timeout=30)
        self.user_id = user_id
        self.guild_id = guild_id
        self.bet = bet
        self.done = False

    async def _play(self, i: discord.Interaction, choice: str):
        if i.user.id != self.user_id:
            return await i.response.send_message("❌ Start your own game with `/rps`!", ephemeral=True)
        if self.done:
            return
        self.done = True
        for item in self.children:
            item.disabled = True

        bot_choice = random.choice(["Rock", "Paper", "Scissors"])
        icons = {"Rock": "🪨", "Paper": "📄", "Scissors": "✂️"}
        wins = {("Rock", "Scissors"), ("Paper", "Rock"), ("Scissors", "Paper")}

        if choice == bot_choice:
            bal = add_gold(self.guild_id, self.user_id, self.bet, won=False)
            title, col = "🤝 DRAW!", discord.Color.light_grey()
            res_txt = "Your bet was refunded!" if self.bet > 0 else "No Gold won—try again!"
        elif (choice, bot_choice) in wins:
            payout = (self.bet * 2) if self.bet > 0 else 1500
            bal = add_gold(self.guild_id, self.user_id, payout, won=True)
            title, col = "🏆 YOU WIN!", discord.Color.brand_green()
            res_txt = f"You won **+{payout:,} Gold**!"
        else:
            bal = add_gold(self.guild_id, self.user_id, 0, won=False)
            title, col = "💀 BOT WINS!", discord.Color.red()
            res_txt = f"Lost `{self.bet:,}` Gold." if self.bet > 0 else "Better luck next round!"

        emb = discord.Embed(
            title=f"✂️ ROCK PAPER SCISSORS — {title}",
            description=(
                f"👤 **You:** {icons[choice]} `{choice}`  vs  🤖 **Bot:** {icons[bot_choice]} `{bot_choice}`\n\n"
                f"🪙 {res_txt}\n💰 **Balance:** `{bal:,}` Gold"
            ),
            color=col,
        )
        await i.response.edit_message(embed=emb, view=self)

    @discord.ui.button(label="Rock", style=discord.ButtonStyle.secondary, emoji="🪨")
    async def b_rock(self, i: discord.Interaction, b: discord.ui.Button):
        await self._play(i, "Rock")

    @discord.ui.button(label="Paper", style=discord.ButtonStyle.primary, emoji="📄")
    async def b_paper(self, i: discord.Interaction, b: discord.ui.Button):
        await self._play(i, "Paper")

    @discord.ui.button(label="Scissors", style=discord.ButtonStyle.danger, emoji="✂️")
    async def b_scis(self, i: discord.Interaction, b: discord.ui.Button):
        await self._play(i, "Scissors")


# --- GAME 4: HIGHER / LOWER / EXACT (FREE OR WAGER) ---
class HighLowView(discord.ui.View):
    def __init__(self, user_id: int, guild_id: int, bet: int, hint: int, secret: int):
        super().__init__(timeout=30)
        self.user_id = user_id
        self.guild_id = guild_id
        self.bet = bet
        self.hint = hint
        self.secret = secret
        self.done = False

    async def _guess(self, i: discord.Interaction, pick: str):
        if i.user.id != self.user_id:
            return await i.response.send_message("❌ Start your own game with `/highlow`!", ephemeral=True)
        if self.done:
            return
        self.done = True
        for item in self.children:
            item.disabled = True

        won, jackpot = False, False
        if pick == "high" and self.secret > self.hint:
            won = True
        elif pick == "low" and self.secret < self.hint:
            won = True
        elif pick == "exact" and self.secret == self.hint:
            won, jackpot = True, True

        if won:
            if self.bet > 0:
                payout = self.bet * (5 if jackpot else 2)
            else:
                payout = 6000 if jackpot else 1800
            bal = add_gold(self.guild_id, self.user_id, payout, won=True)
            emb = discord.Embed(
                title="📈 HIGH-LOW — JACKPOT!" if jackpot else "📈 HIGH-LOW — YOU WIN!",
                description=(
                    f"🔮 **Hint:** `{self.hint}` • 🎯 **Secret Number:** **`{self.secret}`**\n"
                    f"🪙 **Payout:** **+{payout:,} Gold**\n💰 **Balance:** `{bal:,}` Gold"
                ),
                color=discord.Color.brand_green(),
            )
        else:
            bal = add_gold(self.guild_id, self.user_id, 0, won=False)
            emb = discord.Embed(
                title="📉 HIGH-LOW — YOU LOST",
                description=(
                    f"🔮 **Hint:** `{self.hint}` • 🎯 **Secret Number:** **`{self.secret}`**\n"
                    f"💰 **Balance:** `{bal:,}` Gold"
                ),
                color=discord.Color.red(),
            )
        await i.response.edit_message(embed=emb, view=self)

    @discord.ui.button(label="Lower", style=discord.ButtonStyle.danger, emoji="⬇️")
    async def b_low(self, i: discord.Interaction, b: discord.ui.Button):
        await self._guess(i, "low")

    @discord.ui.button(label="Exact (5x)", style=discord.ButtonStyle.primary, emoji="🎯")
    async def b_exact(self, i: discord.Interaction, b: discord.ui.Button):
        await self._guess(i, "exact")

    @discord.ui.button(label="Higher", style=discord.ButtonStyle.success, emoji="⬆️")
    async def b_high(self, i: discord.Interaction, b: discord.ui.Button):
        await self._guess(i, "high")


# --- GAME 5: INTERACTIVE 3x3 TREASURE MINES ---
class MinesView(discord.ui.View):
    """3x3 interactive Treasure Grid: open safe chests to scale multiplier, then Cash Out!"""

    def __init__(self, user_id: int, guild_id: int, bet: int, bomb_count: int):
        super().__init__(timeout=90)
        self.user_id = user_id
        self.guild_id = guild_id
        self.bet = bet
        self.bomb_count = bomb_count
        self.bombs = set(random.sample(range(9), bomb_count))
        self.opened: set[int] = set()
        self.ended = False

        for idx in range(9):
            btn = discord.ui.Button(label="?", style=discord.ButtonStyle.secondary, row=idx // 3)
            btn.callback = self._make_tile_cb(idx, btn)
            self.add_item(btn)

        self.cashout_btn = discord.ui.Button(label="Cash Out (0 Gold)", style=discord.ButtonStyle.success, emoji="💰", disabled=True, row=3)
        self.cashout_btn.callback = self._cashout_cb
        self.add_item(self.cashout_btn)

    def current_payout(self) -> int:
        if not self.opened:
            return 0
        mult = 1.0
        safe_total = 9 - self.bomb_count
        for step in range(len(self.opened)):
            mult *= (9 - step) / max(1, (safe_total - step))
        return int(self.bet * round(mult * 0.96, 2))

    def _reveal_all(self):
        for idx in range(9):
            btn = self.children[idx]
            btn.disabled = True
            if idx in self.bombs:
                btn.label = "💣"
                btn.style = discord.ButtonStyle.danger
            elif idx in self.opened:
                btn.label = "💰"
                btn.style = discord.ButtonStyle.success
            else:
                btn.label = "💎"
                btn.style = discord.ButtonStyle.secondary
        self.cashout_btn.disabled = True

    def _make_tile_cb(self, idx: int, btn: discord.ui.Button):
        async def _cb(i: discord.Interaction):
            if i.user.id != self.user_id:
                return await i.response.send_message("❌ Start your own Mines game with `/mines`!", ephemeral=True)
            if self.ended or idx in self.opened:
                return

            if idx in self.bombs:
                self.ended = True
                self._reveal_all()
                bal = add_gold(self.guild_id, self.user_id, 0, won=False)
                emb = discord.Embed(
                    title="💣 BOOM! YOU HIT A MINE!",
                    description=f"💥 Lost your **`{self.bet:,}` Gold** wager!\n💰 **Balance:** `{bal:,}` Gold",
                    color=discord.Color.red(),
                )
                return await i.response.edit_message(embed=emb, view=self)

            self.opened.add(idx)
            btn.label = "💰"
            btn.style = discord.ButtonStyle.success
            btn.disabled = True
            payout = self.current_payout()

            if len(self.opened) >= (9 - self.bomb_count):
                self.ended = True
                self._reveal_all()
                bal = add_gold(self.guild_id, self.user_id, payout, won=True)
                emb = discord.Embed(
                    title="🏆 BOARD CLEARED — MAX JACKPOT!",
                    description=f"💎 You uncovered every safe chest and won **+{payout:,} Gold**!\n💰 **Balance:** `{bal:,}` Gold",
                    color=discord.Color.gold(),
                )
                return await i.response.edit_message(embed=emb, view=self)

            self.cashout_btn.disabled = False
            self.cashout_btn.label = f"Cash Out ({payout:,} Gold)"
            emb = discord.Embed(
                title=f"💣 TREASURE MINES ({self.bomb_count} Bombs)",
                description=(
                    f"💎 **Safe Chests Found:** `{len(self.opened)}/{9 - self.bomb_count}`\n"
                    f"🪙 **Current Cash Out:** **`{payout:,}` Gold**\n"
                    f"*Open another tile to multiply your payout, or tap **💰 Cash Out** now!*"
                ),
                color=discord.Color.gold(),
            )
            await i.response.edit_message(embed=emb, view=self)
        return _cb

    async def _cashout_cb(self, i: discord.Interaction):
        if i.user.id != self.user_id:
            return await i.response.send_message("❌ That's not your Mines board!", ephemeral=True)
        if self.ended or not self.opened:
            return
        self.ended = True
        payout = self.current_payout()
        self._reveal_all()
        bal = add_gold(self.guild_id, self.user_id, payout, won=True)
        emb = discord.Embed(
            title="💰 CASHED OUT SAFELY!",
            description=f"✅ You walked away with **+{payout:,} Gold** from `{len(self.opened)}` chest(s)!\n💰 **Balance:** `{bal:,}` Gold",
            color=discord.Color.brand_green(),
        )
        await i.response.edit_message(embed=emb, view=self)


# --- GAME 6: INTERACTIVE BLACKJACK (HIT / STAND) ---
def _draw_card() -> tuple[str, int]:
    faces = [("A", 11), ("2", 2), ("3", 3), ("4", 4), ("5", 5), ("6", 6), ("7", 7), ("8", 8), ("9", 9), ("10", 10), ("J", 10), ("Q", 10), ("K", 10)]
    suit = random.choice(["♠️", "♥️", "♦️", "♣️"])
    rank, val = random.choice(faces)
    return f"{rank}{suit}", val


def _hand_total(cards: list[tuple[str, int]]) -> int:
    total = sum(v for _, v in cards)
    aces = sum(1 for lbl, _ in cards if lbl.startswith("A"))
    while total > 21 and aces > 0:
        total -= 10
        aces -= 1
    return total


def _fmt_hand(cards: list[tuple[str, int]]) -> str:
    return " ".join(f"`{lbl}`" for lbl, _ in cards)


class BlackjackView(discord.ui.View):
    def __init__(self, user_id: int, guild_id: int, bet: int, p_cards: list, d_cards: list):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.guild_id = guild_id
        self.bet = bet
        self.p_cards = p_cards
        self.d_cards = d_cards
        self.done = False

    def build_embed(self, reveal_dealer: bool = False, footer: str = "", color: discord.Color = discord.Color.blurple()) -> discord.Embed:
        p_tot = _hand_total(self.p_cards)
        d_str = f"{_fmt_hand(self.d_cards)} (**`{_hand_total(self.d_cards)}`**)" if reveal_dealer else f"`{self.d_cards[0][0]}` `🂠` (**`?`**)"
        emb = discord.Embed(
            title=f"🃏 GOLD BLACKJACK — Bet: {self.bet:,} Gold",
            description=(
                f"👤 **Your Hand:** {_fmt_hand(self.p_cards)} (**`{p_tot}`**)\n"
                f"🤖 **Dealer Hand:** {d_str}\n\n"
                + footer
            ),
            color=color,
        )
        return emb

    @discord.ui.button(label="Hit", style=discord.ButtonStyle.primary, emoji="🃏")
    async def b_hit(self, i: discord.Interaction, b: discord.ui.Button):
        if i.user.id != self.user_id:
            return await i.response.send_message("❌ Start your own game with `/blackjack`!", ephemeral=True)
        if self.done:
            return
        self.p_cards.append(_draw_card())
        p_tot = _hand_total(self.p_cards)
        if p_tot > 21:
            self.done = True
            for item in self.children:
                item.disabled = True
            bal = add_gold(self.guild_id, self.user_id, 0, won=False)
            emb = self.build_embed(True, f"💥 **BUST (`{p_tot}`)!** Lost `{self.bet:,}` Gold.\n💰 **Balance:** `{bal:,}` Gold", discord.Color.red())
            return await i.response.edit_message(embed=emb, view=self)
        if p_tot == 21:
            return await self._finish_stand(i)
        await i.response.edit_message(embed=self.build_embed(False, "*Tap **Hit** for another card or **Stand** to hold!*"), view=self)

    @discord.ui.button(label="Stand", style=discord.ButtonStyle.success, emoji="✋")
    async def b_stand(self, i: discord.Interaction, b: discord.ui.Button):
        if i.user.id != self.user_id:
            return await i.response.send_message("❌ Start your own game with `/blackjack`!", ephemeral=True)
        if self.done:
            return
        await self._finish_stand(i)

    async def _finish_stand(self, i: discord.Interaction):
        self.done = True
        for item in self.children:
            item.disabled = True
        while _hand_total(self.d_cards) < 17:
            self.d_cards.append(_draw_card())

        p_tot, d_tot = _hand_total(self.p_cards), _hand_total(self.d_cards)
        if d_tot > 21 or p_tot > d_tot:
            payout = self.bet * 2
            bal = add_gold(self.guild_id, self.user_id, payout, won=True)
            txt, col = f"🏆 **YOU WIN!** Earned **+{payout:,} Gold**!\n💰 **Balance:** `{bal:,}` Gold", discord.Color.brand_green()
        elif p_tot == d_tot:
            bal = add_gold(self.guild_id, self.user_id, self.bet, won=False)
            txt, col = f"🤝 **PUSH (TIE)!** Your `{self.bet:,}` Gold was refunded.\n💰 **Balance:** `{bal:,}` Gold", discord.Color.light_grey()
        else:
            bal = add_gold(self.guild_id, self.user_id, 0, won=False)
            txt, col = f"💀 **DEALER WINS (`{d_tot}`).** Lost `{self.bet:,}` Gold.\n💰 **Balance:** `{bal:,}` Gold", discord.Color.red()
        await i.response.edit_message(embed=self.build_embed(True, txt, col), view=self)


# =====================================================================
# 5. BOT CORE & CHAT LEVELING LISTENER
# =====================================================================
class LevelGoldBot(commands.Bot):
    def __init__(self, mi: bool = True, mem_i: bool = True):
        intents = discord.Intents.default()
        intents.message_content = mi
        intents.members = mem_i
        super().__init__(command_prefix="!", intents=intents, help_command=None)
        self._synced = False

    async def setup_hook(self):
        self.add_view(RewardsShopView())
        if not self._synced:
            try:
                await self.tree.sync()
                self._synced = True
            except Exception as e:
                print(f"Sync notice: {e}")

    async def on_ready(self):
        global BOT_STATUS
        BOT_STATUS = f"ONLINE as {self.user}"
        print(f"✅ Level, Gold Games & Rewards Shop Bot ONLINE as {self.user}")
        try:
            await self.change_presence(activity=discord.Activity(type=discord.ActivityType.playing, name="/games & /shop 🪙"))
        except Exception:
            pass

    async def on_message(self, msg: discord.Message):
        """Awards Chat XP & Level-Ups (with 25s anti-spam cooldown)."""
        if msg.author.bot or not msg.guild:
            return
        await self.process_commands(msg)

        gid, uid = msg.guild.id, msg.author.id
        now = time.time()
        u = get_user(gid, uid)
        u["msgs"] = int(u.get("msgs", 0)) + 1

        if (now - LAST_XP_TS.get((gid, uid), 0.0)) < XP_COOLDOWN_SEC:
            if u["msgs"] % 15 == 0:
                save_db()
            return
        LAST_XP_TS[(gid, uid)] = now

        gained_xp = random.randint(15, 28)
        u["xp"] = int(u.get("xp", 0)) + gained_xp
        leveled_up = False

        while u["xp"] >= xp_for_next_level(int(u["level"])):
            u["xp"] -= xp_for_next_level(int(u["level"]))
            u["level"] = int(u["level"]) + 1
            leveled_up = True

        save_db()

        if leveled_up:
            lv_ch_id = int(gcfg(gid).get("levelup_ch", 0))
            target_ch = msg.guild.get_channel(lv_ch_id) if lv_ch_id else msg.channel
            if target_ch:
                emb = discord.Embed(
                    title="🎉 LEVEL UP!",
                    description=(
                        f"⭐ Congratulations {msg.author.mention}! You climbed to **Level `{u['level']}`** by chatting!\n"
                        f"🎮 *Want Gold for the Rewards Shop? Play mini-games with **`/games`**!*"
                    ),
                    color=discord.Color.from_rgb(245, 184, 0),
                )
                emb.set_thumbnail(url=msg.author.display_avatar.url)
                try:
                    await target_ch.send(content=msg.author.mention, embed=emb)
                except Exception:
                    pass

# =====================================================================
# 6. SLASH COMMANDS (LEVELS, 8 GAMES, REWARDS SHOP & ADMIN SETUP)
# =====================================================================
def reg_cmds(bot: LevelGoldBot):
    """Registers all Leveling, Gold Mini-Game, Rewards Shop & Admin commands."""

    # ---------------- PROFILE, LEVELS & LEADERBOARD ----------------
    @bot.tree.command(name="profile", description="View your (or a member's) Chat Level, XP Bar, Gold Balance & Owned Shop Perks")
    async def s_profile(i: discord.Interaction, member: discord.Member = None):
        target = member or i.user
        u = get_user(i.guild.id, target.id)
        lvl = int(u["level"])
        xp = int(u["xp"])
        req = xp_for_next_level(lvl)
        bar = make_progress_bar(xp, req)

        all_u = gcfg(i.guild.id)["users"]
        lvl_rank = sorted(all_u.keys(), key=lambda k: (int(all_u[k]["level"]), int(all_u[k]["xp"])), reverse=True).index(str(target.id)) + 1
        gold_rank = sorted(all_u.keys(), key=lambda k: int(all_u[k]["gold"]), reverse=True).index(str(target.id)) + 1

        perks_str = ", ".join(
            f"{SHOP_ITEMS[p]['emoji']} `{SHOP_ITEMS[p]['name']}`"
            for p in u.get("perks", [])
            if p in SHOP_ITEMS
        ) or "*None yet — visit `/shop`!*"

        emb = discord.Embed(
            title=f"🎖️ Player Profile — {target.display_name}",
            description=f"⭐ **Chat Level:** **`{lvl}`** *(Rank `#{lvl_rank}`)*\n{bar} (`{xp:,}/{req:,} XP`)",
            color=discord.Color.gold(),
            timestamp=discord.utils.utcnow(),
        )
        emb.set_thumbnail(url=target.display_avatar.url)
        emb.add_field(name="🪙 Gold Balance", value=f"**`{u['gold']:,}` Gold** *(Rank `#{gold_rank}`)*", inline=True)
        emb.add_field(name="💬 Chat Messages", value=f"`{u['msgs']:,}`", inline=True)
        emb.add_field(name="🎮 Games Record", value=f"`{u['games_won']}` Wins / `{u['games_played']}` Played", inline=True)
        emb.add_field(name="🛍️ Owned Shop Rewards", value=perks_str, inline=False)
        emb.set_footer(text="Chat for Levels ⭐ • Play /games for Gold 🪙 • Buy perks in /shop 🛒")
        await i.response.send_message(embed=emb)

    @bot.tree.command(name="level", description="Quickly check your (or another player's) Chat Level & XP progress")
    async def s_level(i: discord.Interaction, member: discord.Member = None):
        await s_profile.callback(i, member)

    @bot.tree.command(name="leaderboard", description="View the Top 10 Players by Chat Level or Gold Balance")
    @app_commands.choices(category=[
        app_commands.Choice(name="⭐ Top Chat Levels", value="level"),
        app_commands.Choice(name="🪙 Richest Gold Players", value="gold"),
    ])
    async def s_lb(i: discord.Interaction, category: app_commands.Choice[str]):
        users = gcfg(i.guild.id)["users"]
        if not users:
            return await i.response.send_message("📊 No player data recorded yet!", ephemeral=True)

        if category.value == "level":
            ranked = sorted(users.items(), key=lambda kv: (int(kv[1]["level"]), int(kv[1]["xp"])), reverse=True)[:10]
            title = f"⭐ {i.guild.name} — TOP 10 CHAT LEVELS"
            lines = [f"**#{idx}** <@{uid}> — **Level `{d['level']}`** (`{d['xp']:,}` XP • `{d['msgs']:,}` msgs)" for idx, (uid, d) in enumerate(ranked, 1)]
        else:
            ranked = sorted(users.items(), key=lambda kv: int(kv[1]["gold"]), reverse=True)[:10]
            title = f"🪙 {i.guild.name} — TOP 10 RICHEST PLAYERS (GOLD)"
            lines = [f"**#{idx}** <@{uid}> — **`{d['gold']:,}` Gold** (`{d['games_won']}` game wins)" for idx, (uid, d) in enumerate(ranked, 1)]

        await i.response.send_message(embed=discord.Embed(title=title, description="\n".join(lines), color=discord.Color.gold()))

    # ---------------- REWARDS SHOP & ROWIFI NICKNAME BYPASS ----------------
    @bot.tree.command(name="shop", description="Open the Gold Rewards Shop (Gold Role, RoWifi Nickname Bypass, Image & GIF Perms)")
    async def s_shop(i: discord.Interaction):
        emb = build_shop_embed(i.guild, i.user)
        await i.response.send_message(embed=emb, view=RewardsShopView())

    @bot.tree.command(name="set_nick", description="RoWifi Nickname Bypass Holders: Change your custom server nickname anytime!")
    async def s_setnick(i: discord.Interaction, new_nickname: str):
        u = get_user(i.guild.id, i.user.id)
        nick_rid = int(gcfg(i.guild.id).get("nick_role", 0))
        has_role = bool(nick_rid and any(r.id == nick_rid for r in i.user.roles))
        if "nick_bypass" not in u.get("perks", []) and not has_role and not i.user.guild_permissions.administrator:
            price = get_item_price(i.guild.id, "nick_bypass")
            return await i.response.send_message(
                f"🔒 You need the **🏷️ RoWifi Nickname Bypass** perk (`{price:,}` Gold in `/shop`) to use `/set_nick`!",
                ephemeral=True,
            )
        clean_nick = new_nickname.strip()[:32]
        if not clean_nick:
            return await i.response.send_message("❌ Enter a valid nickname.", ephemeral=True)
        try:
            await i.user.edit(nick=clean_nick, reason="RoWifi Nickname Bypass Shop Perk")
            await i.response.send_message(f"🏷️ Nickname updated to **`{clean_nick}`**! *(Protected by RoWifi Nickname Bypass)*", ephemeral=True)
        except discord.Forbidden:
            await i.response.send_message("⚠️ Discord prevents bots from changing the Server Owner's or higher-ranked member's nickname.", ephemeral=True)

    @bot.tree.command(name="pay", description="Send some of your Gold to another player")
    async def s_pay(i: discord.Interaction, member: discord.Member, amount: int):
        if member.bot or member.id == i.user.id:
            return await i.response.send_message("❌ Pick another human member to pay.", ephemeral=True)
        if amount <= 0:
            return await i.response.send_message("❌ Amount must be greater than `0`.", ephemeral=True)
        sender = get_user(i.guild.id, i.user.id)
        if int(sender["gold"]) < amount:
            return await i.response.send_message(f"❌ You only have `{sender['gold']:,}` Gold!", ephemeral=True)
        rec = get_user(i.guild.id, member.id)
        sender["gold"] -= amount
        rec["gold"] += amount
        save_db()
        await i.response.send_message(f"💸 {i.user.mention} sent **`{amount:,}` Gold** to {member.mention}!")

    # ---------------- GAMES DIRECTORY + 8 MINI-GAMES ----------------
    @bot.tree.command(name="games", description="View the complete list of 8 Discord Mini-Games to earn Gold!")
    async def s_games(i: discord.Interaction):
        u = get_user(i.guild.id, i.user.id)
        emb = discord.Embed(
            title="🎮 GOLD ARCADE — ALL 8 DISCORD MINI-GAMES",
            description=(
                f"💰 **Your Gold:** **`{u['gold']:,}` Gold**\n"
                "*Play free games to stack starter Gold, then multiply it in High-Stakes Arena games!*\n\n"
                "**🆓 FREE-TO-PLAY GOLD GAMES (Zero Risk — Great Starting Gold!)**\n"
                "╭・🧠 **`/trivia`** — Answer 4-button trivia questions (`+1,800` to `+2,800` Gold)\n"
                "┃・⚡ **`/math_rush`** — Solve speed-math puzzles (`+2,000` to `+3,000` Gold)\n"
                "┃・✂️ **`/rps`** — Rock Paper Scissors vs Bot (`+1,500` Gold free OR `2x` bet!)\n"
                "╰・📈 **`/highlow`** — Guess Higher/Lower/Exact (`+1,800`–`+6,000` free OR `2x/5x` bet!)\n\n"
                "**🔥 HIGH-STAKES GOLD WAGER GAMES (Fastest Path to 100K & 500K!)**\n"
                "╭・💣 **`/mines <bet> [bombs]`** — 3x3 Treasure Grid; open chests & **Cash Out** before hitting a bomb!\n"
                "┃・🃏 **`/blackjack <bet>`** — Interactive Hit/Stand cards (`2x` win, `2.5x` Blackjack!)\n"
                "┃・🎰 **`/slots <bet>`** — 3-Reel Gold Slots (Pair `1.5x`, Triple up to **`15x` Jackpot!**)\n"
                "╰・🪙 **`/coinflip <bet> <side>`** — Instant Heads/Tails double-or-nothing (`2x`!)"
            ),
            color=discord.Color.from_rgb(245, 184, 0),
        )
        emb.set_footer(text="Spend your winnings in /shop for Image Perms, GIF Perms, Gold Role & RoWifi Nickname Bypass!")
        await i.response.send_message(embed=emb)

    @bot.tree.command(name="trivia", description="Game #1: Answer a 4-button trivia question to earn free Gold!")
    async def s_trivia(i: discord.Interaction):
        err = check_games_channel(i)
        if err:
            return await i.response.send_message(err, ephemeral=True)
        cd = check_free_game_cd(i.guild.id, i.user.id)
        if cd > 0:
            return await i.response.send_message(f"⏳ Wait **`{cd}s`** before playing another free Gold game!", ephemeral=True)
        q, opts, ans_idx, reward = random.choice(TRIVIA_BANK)
        emb = discord.Embed(
            title=f"🧠 GOLD TRIVIA — Prize: {reward:,} Gold",
            description=f"**{q}**\n\n*You have `30 seconds` — tap the right answer below!*",
            color=discord.Color.blurple(),
        )
        await i.response.send_message(embed=emb, view=TriviaView(i.user.id, i.guild.id, opts, ans_idx, reward))

    @bot.tree.command(name="math_rush", description="Game #2: Fast speed-math challenge for up to 3,000 free Gold!")
    async def s_math(i: discord.Interaction):
        err = check_games_channel(i)
        if err:
            return await i.response.send_message(err, ephemeral=True)
        cd = check_free_game_cd(i.guild.id, i.user.id)
        if cd > 0:
            return await i.response.send_message(f"⏳ Wait **`{cd}s`** before playing another free Gold game!", ephemeral=True)

        op = random.choice(["+", "-", "*"])
        if op == "*":
            a, b = random.randint(4, 15), random.randint(3, 12)
            ans = a * b
        elif op == "+":
            a, b = random.randint(15, 95), random.randint(15, 95)
            ans = a + b
        else:
            a = random.randint(40, 120)
            b = random.randint(12, a - 5)
            ans = a - b

        choices = {ans}
        while len(choices) < 4:
            offset = random.choice([-12, -10, -5, -3, -2, -1, 1, 2, 3, 5, 10, 12])
            choices.add(ans + offset)
        opt_list = list(choices)
        random.shuffle(opt_list)

        emb = discord.Embed(
            title="⚡ MATH RUSH — Prize: 2,000 Gold (+1,000 Speed Bonus!)",
            description=f"Solve fast: **`{a} {op} {b} = ?`**\n*Answer in under 4 seconds for maximum bonus Gold!*",
            color=discord.Color.orange(),
        )
        await i.response.send_message(embed=emb, view=MathRushView(i.user.id, i.guild.id, opt_list, ans, 2000))

    @bot.tree.command(name="rps", description="Game #3: Rock Paper Scissors — play free (+1,500 Gold) or wager for 2x!")
    async def s_rps(i: discord.Interaction, bet: int = 0):
        err = check_games_channel(i)
        if err:
            return await i.response.send_message(err, ephemeral=True)
        if bet < 0:
            return await i.response.send_message("❌ Bet cannot be negative.", ephemeral=True)
        u = get_user(i.guild.id, i.user.id)
        if bet == 0:
            cd = check_free_game_cd(i.guild.id, i.user.id)
            if cd > 0:
                return await i.response.send_message(f"⏳ Wait **`{cd}s`** for free mode (or wager Gold anytime)!", ephemeral=True)
        else:
            if int(u["gold"]) < bet:
                return await i.response.send_message(f"❌ You only have `{u['gold']:,}` Gold!", ephemeral=True)
            u["gold"] -= bet
            save_db()

        prize_txt = f"Wager: **`{bet:,}` Gold** (`2x` payout)" if bet > 0 else "Free Play (**`+1,500` Gold** on win)"
        emb = discord.Embed(title="✂️ ROCK PAPER SCISSORS", description=f"{prize_txt}\n\nPick your move below!", color=discord.Color.blurple())
        await i.response.send_message(embed=emb, view=RPSView(i.user.id, i.guild.id, bet))

    @bot.tree.command(name="highlow", description="Game #4: Guess Higher, Lower, or Exact (Free or 2x/5x Gold Bet)!")
    async def s_hl(i: discord.Interaction, bet: int = 0):
        err = check_games_channel(i)
        if err:
            return await i.response.send_message(err, ephemeral=True)
        if bet < 0:
            return await i.response.send_message("❌ Bet cannot be negative.", ephemeral=True)
        u = get_user(i.guild.id, i.user.id)
        if bet == 0:
            cd = check_free_game_cd(i.guild.id, i.user.id)
            if cd > 0:
                return await i.response.send_message(f"⏳ Wait **`{cd}s`** for free mode (or wager Gold anytime)!", ephemeral=True)
        else:
            if int(u["gold"]) < bet:
                return await i.response.send_message(f"❌ You only have `{u['gold']:,}` Gold!", ephemeral=True)
            u["gold"] -= bet
            save_db()

        secret = random.randint(1, 100)
        hint = random.randint(15, 85)
        emb = discord.Embed(
            title="📈 HIGH-LOW CHALLENGE",
            description=(
                f"I picked a secret number between **`1`** and **`100`**.\n"
                f"🔮 **Your Hint Number:** **`{hint}`**\n\n"
                f"Is the secret number **Lower**, **Higher**, or **Exact**?"
            ),
            color=discord.Color.teal(),
        )
        await i.response.send_message(embed=emb, view=HighLowView(i.user.id, i.guild.id, bet, hint, secret))

    @bot.tree.command(name="mines", description="Game #5: 3x3 Treasure Mines — uncover Gold chests & Cash Out before hitting a bomb!")
    async def s_mines(i: discord.Interaction, bet: int, bombs: int = 2):
        err = check_games_channel(i)
        if err:
            return await i.response.send_message(err, ephemeral=True)
        if bet < 100:
            return await i.response.send_message("❌ Minimum bet for Mines is `100` Gold (play `/trivia` for free Gold first!).", ephemeral=True)
        bombs = max(1, min(bombs, 6))
        u = get_user(i.guild.id, i.user.id)
        if int(u["gold"]) < bet:
            return await i.response.send_message(f"❌ You only have `{u['gold']:,}` Gold!", ephemeral=True)
        u["gold"] -= bet
        save_db()

        emb = discord.Embed(
            title=f"💣 TREASURE MINES — Bet: {bet:,} Gold ({bombs} Bombs)",
            description="Tap tiles below to uncover 💰 Gold Chests. Tap **💰 Cash Out** anytime before you hit a 💣!",
            color=discord.Color.gold(),
        )
        await i.response.send_message(embed=emb, view=MinesView(i.user.id, i.guild.id, bet, bombs))

    @bot.tree.command(name="blackjack", description="Game #6: Play interactive Blackjack (Hit / Stand) for 2x–2.5x Gold!")
    async def s_bj(i: discord.Interaction, bet: int):
        err = check_games_channel(i)
        if err:
            return await i.response.send_message(err, ephemeral=True)
        if bet < 100:
            return await i.response.send_message("❌ Minimum bet for Blackjack is `100` Gold.", ephemeral=True)
        u = get_user(i.guild.id, i.user.id)
        if int(u["gold"]) < bet:
            return await i.response.send_message(f"❌ You only have `{u['gold']:,}` Gold!", ephemeral=True)
        u["gold"] -= bet
        save_db()

        p_cards = [_draw_card(), _draw_card()]
        d_cards = [_draw_card(), _draw_card()]
        view = BlackjackView(i.user.id, i.guild.id, bet, p_cards, d_cards)

        if _hand_total(p_cards) == 21:
            payout = int(bet * 2.5)
            bal = add_gold(i.guild.id, i.user.id, payout, won=True)
            for item in view.children:
                item.disabled = True
            emb = view.build_embed(True, f"👑 **NATURAL BLACKJACK (21)!** Won **+{payout:,} Gold**!\n💰 **Balance:** `{bal:,}` Gold", discord.Color.gold())
            return await i.response.send_message(embed=emb, view=view)

        await i.response.send_message(embed=view.build_embed(False, "*Tap **Hit** for another card or **Stand** to hold!*"), view=view)

    @bot.tree.command(name="slots", description="Game #7: Spin the 3-Reel Gold Slots (Up to 15x Jackpot!)")
    async def s_slots(i: discord.Interaction, bet: int):
        err = check_games_channel(i)
        if err:
            return await i.response.send_message(err, ephemeral=True)
        if bet < 100:
            return await i.response.send_message("❌ Minimum bet for Slots is `100` Gold.", ephemeral=True)
        u = get_user(i.guild.id, i.user.id)
        if int(u["gold"]) < bet:
            return await i.response.send_message(f"❌ You only have `{u['gold']:,}` Gold!", ephemeral=True)
        u["gold"] -= bet
        save_db()

        r1, r2, r3 = random.choices(SLOT_SYMBOLS, weights=SLOT_WEIGHTS, k=3)
        if r1 == r2 == r3:
            mult = SLOT_TRIPLE_MULT[r1]
            payout = bet * mult
            bal = add_gold(i.guild.id, i.user.id, payout, won=True)
            res_txt, col = f"🎉 **TRIPLE {r1} JACKPOT (`{mult}x`)!** Won **+{payout:,} Gold**!", discord.Color.gold()
        elif r1 == r2 or r2 == r3 or r1 == r3:
            payout = int(bet * 1.5)
            bal = add_gold(i.guild.id, i.user.id, payout, won=True)
            res_txt, col = f"✨ **DOUBLE MATCH (`1.5x`)!** Won **+{payout:,} Gold**!", discord.Color.brand_green()
        else:
            bal = add_gold(i.guild.id, i.user.id, 0, won=False)
            res_txt, col = f"💀 No match — lost `{bet:,}` Gold.", discord.Color.red()

        emb = discord.Embed(
            title="🎰 GOLD CASINO SLOTS",
            description=f"╔══════════════╗\n║   {r1}  |  {r2}  |  {r3}   ║\n╚══════════════╝\n\n{res_txt}\n💰 **Balance:** `{bal:,}` Gold",
            color=col,
        )
        await i.response.send_message(embed=emb)

    @bot.tree.command(name="coinflip", description="Game #8: Flip a Gold Coin — double your wager on a match!")
    @app_commands.choices(side=[
        app_commands.Choice(name="🪙 Heads", value="Heads"),
        app_commands.Choice(name="🦅 Tails", value="Tails"),
    ])
    async def s_cf(i: discord.Interaction, bet: int, side: app_commands.Choice[str]):
        err = check_games_channel(i)
        if err:
            return await i.response.send_message(err, ephemeral=True)
        if bet < 50:
            return await i.response.send_message("❌ Minimum bet is `50` Gold.", ephemeral=True)
        u = get_user(i.guild.id, i.user.id)
        if int(u["gold"]) < bet:
            return await i.response.send_message(f"❌ You only have `{u['gold']:,}` Gold!", ephemeral=True)
        u["gold"] -= bet
        save_db()

        landed = random.choice(["Heads", "Tails"])
        if landed == side.value:
            payout = bet * 2
            bal = add_gold(i.guild.id, i.user.id, payout, won=True)
            emb = discord.Embed(
                title=f"🪙 COINFLIP — LANDED ON {landed.upper()}!",
                description=f"✅ You called it! Won **+{payout:,} Gold**!\n💰 **Balance:** `{bal:,}` Gold",
                color=discord.Color.brand_green(),
            )
        else:
            bal = add_gold(i.guild.id, i.user.id, 0, won=False)
            emb = discord.Embed(
                title=f"🪙 COINFLIP — LANDED ON {landed.upper()}!",
                description=f"❌ You picked `{side.value}` and lost `{bet:,}` Gold.\n💰 **Balance:** `{bal:,}` Gold",
                color=discord.Color.red(),
            )
        await i.response.send_message(embed=emb)

    # ---------------- ADMIN SETUP & MANAGEMENT COMMANDS ----------------
    @bot.tree.command(name="shop_autocreate", description="Admins: Auto-create & bind all 4 Shop Roles (Gold Role, RoWifi Nickname Bypass, Image & GIF Perms)!")
    async def s_autocreate(i: discord.Interaction):
        if not i.user.guild_permissions.administrator:
            return await i.response.send_message("❌ Administrators only.", ephemeral=True)
        await i.response.defer(ephemeral=True)
        g = i.guild
        c = gcfg(g.id)
        existing = {r.name: r for r in g.roles}

        specs = [
            ("gold_role", "👑 Gold Role", discord.Color.gold(), True, discord.Permissions.none()),
            ("nick_role", "RoWifi Nickname Bypass", discord.Color.from_rgb(230, 126, 34), False, discord.Permissions(change_nickname=True)),
            ("image_role", "🖼️ Image Perms", discord.Color.from_rgb(52, 152, 219), False, discord.Permissions(attach_files=True)),
            ("gif_role", "🎞️ GIF Perms", discord.Color.from_rgb(155, 89, 182), False, discord.Permissions(embed_links=True, use_external_stickers=True, use_external_emojis=True)),
        ]
        created_lines = []
        for cfg_key, r_name, col, hoist, perms in specs:
            role = existing.get(r_name)
            if not role:
                try:
                    role = await g.create_role(name=r_name, color=col, hoist=hoist, permissions=perms, reason="Gold Rewards Shop Auto-Create")
                except discord.Forbidden:
                    return await i.followup.send("❌ Bot needs **Manage Roles** permission!", ephemeral=True)
            c[cfg_key] = role.id
            created_lines.append(f"• {role.mention}")
        save_db()

        await i.followup.send(
            "✅ **All 4 Rewards Shop Roles Created & Linked!**\n"
            + "\n".join(created_lines)
            + "\n\n**🔗 Important RoWifi Step (10 Seconds):**\n"
            "Go to **rowifi.xyz Dashboard ➔ Settings** (or run RoWifi's `/settings`) and add **`@RoWifi Nickname Bypass`** to **Nickname Bypass Roles** so RoWifi skips changing nicknames for anyone who buys it!\n"
            "*(Also drag my Bot Role ABOVE these 4 roles in Server Settings ➔ Roles.)*",
            ephemeral=True,
        )

    @bot.tree.command(name="shop_setup", description="Admins: Link existing roles (including your RoWifi Nickname Bypass role) & channels")
    async def s_setup(
        i: discord.Interaction,
        gold_role: discord.Role = None,
        rowifi_nick_bypass_role: discord.Role = None,
        image_perms_role: discord.Role = None,
        gif_perms_role: discord.Role = None,
        levelup_channel: discord.TextChannel = None,
        games_channel: discord.TextChannel = None,
    ):
        if not i.user.guild_permissions.administrator:
            return await i.response.send_message("❌ Administrators only.", ephemeral=True)
        c = gcfg(i.guild.id)
        if gold_role:
            c["gold_role"] = gold_role.id
        if rowifi_nick_bypass_role:
            c["nick_role"] = rowifi_nick_bypass_role.id
        if image_perms_role:
            c["image_role"] = image_perms_role.id
        if gif_perms_role:
            c["gif_role"] = gif_perms_role.id
        if levelup_channel:
            c["levelup_ch"] = levelup_channel.id
        if games_channel:
            c["games_ch"] = games_channel.id
        save_db()
        await i.response.send_message(
            "✅ **Level, Games & Rewards Shop Settings Saved!**\n"
            "👉 Make sure your **RoWifi Nickname Bypass** role is also selected under **Nickname Bypass** in **rowifi.xyz Dashboard ➔ Settings**!\n"
            "Run **`/shop`** to view your Rewards Shop and **`/games`** to play!",
            ephemeral=True,
        )

    @bot.tree.command(name="shop_price", description="Admins: Change the Gold price of any Rewards Shop item")
    @app_commands.choices(item=[
        app_commands.Choice(name="🖼️ Image Perms", value="image_perms"),
        app_commands.Choice(name="🎞️ GIF Perms", value="gif_perms"),
        app_commands.Choice(name="👑 Gold Role", value="gold_role"),
        app_commands.Choice(name="🏷️ RoWifi Nickname Bypass", value="nick_bypass"),
    ])
    async def s_price(i: discord.Interaction, item: app_commands.Choice[str], new_gold_price: int):
        if not i.user.guild_permissions.administrator:
            return await i.response.send_message("❌ Administrators only.", ephemeral=True)
        if new_gold_price < 0:
            return await i.response.send_message("❌ Price must be `0` or higher.", ephemeral=True)
        gcfg(i.guild.id).setdefault("prices", {})[item.value] = new_gold_price
        save_db()
        await i.response.send_message(f"✅ Updated **{item.name}** price to **`{new_gold_price:,}` Gold**!", ephemeral=True)

    @bot.tree.command(name="admin_gold", description="Admins: Add, remove, or set a player's Gold balance")
    @app_commands.choices(action=[
        app_commands.Choice(name="➕ Add Gold", value="add"),
        app_commands.Choice(name="➖ Remove Gold", value="remove"),
        app_commands.Choice(name="🎯 Set Exact Gold", value="set"),
    ])
    async def s_admingold(i: discord.Interaction, action: app_commands.Choice[str], member: discord.Member, amount: int):
        if not i.user.guild_permissions.administrator:
            return await i.response.send_message("❌ Administrators only.", ephemeral=True)
        u = get_user(i.guild.id, member.id)
        if action.value == "add":
            u["gold"] = max(0, int(u["gold"]) + amount)
        elif action.value == "remove":
            u["gold"] = max(0, int(u["gold"]) - amount)
        else:
            u["gold"] = max(0, amount)
        save_db()
        await i.response.send_message(f"✅ Updated {member.mention}'s balance to **`{u['gold']:,}` Gold**.", ephemeral=True)


# =====================================================================
# 7. MAIN ENTRYPOINT (24/7 + 429 AUTO-RETRY)
# =====================================================================
async def main():
    global BOT_STATUS
    await run_web()
    asyncio.create_task(self_ping())
    if not TOKEN:
        BOT_STATUS = "MISSING BOT_TOKEN"
        print("❌ ERROR: Add BOT_TOKEN in Environment Variables!")
        while True:
            await asyncio.sleep(3600)
    mi, mem_i, w = True, True, 90
    while True:
        bot = LevelGoldBot(mi, mem_i)
        reg_cmds(bot)
        try:
            await bot.start(TOKEN)
            break
        except discord.PrivilegedIntentsRequired:
            print("⚠️ Enable MESSAGE CONTENT & SERVER MEMBERS INTENTS in Discord Developer Portal -> Bot!")
            await bot.close()
            if mem_i:
                mem_i = False
            elif mi:
                mi = False
            else:
                await asyncio.sleep(60)
        except discord.HTTPException as e:
            await bot.close()
            if e.status == 429:
                BOT_STATUS = f"429 wait {w}s"
                await asyncio.sleep(w)
                w = min(w + 60, 300)
            else:
                await asyncio.sleep(60)
        except Exception as e:
            await bot.close()
            BOT_STATUS = f"Retry ({type(e).__name__})"
            await asyncio.sleep(60)


if __name__ == "__main__":
    asyncio.run(main())

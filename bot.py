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
class RPSVi

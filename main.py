import discord
from discord.ext import commands
import asyncio
import os

# ========= CONFIG =========
TOKEN = os.getenv("DISCORD_BOT_TOKEN")
PREFIX = "!"
# ==========================

if not TOKEN:
    raise RuntimeError("❌ DISCORD_BOT_TOKEN environment variable not set")

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.dm_messages = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents)

# user_id -> True (DM opened)
dm_open_users = set()

# {(guild_id, user_id): asyncio.Task}
scheduled_tasks = {}

def parse_duration(duration: str):
    """
    Supports: 1h, 30m
    Returns seconds or None
    """
    try:
        if duration.endswith("h"):
            return int(duration[:-1]) * 3600
        if duration.endswith("m"):
            return int(duration[:-1]) * 60
    except ValueError:
        return None
    return None

@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user}")

# =========================
# DM HANDSHAKE
# =========================
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    # Any DM message opens the DM channel
    if isinstance(message.channel, discord.DMChannel):
        dm_open_users.add(message.author.id)
        await message.channel.send("✅ DM channel registered.")

    await bot.process_commands(message)

# =========================
# START COMMAND
# =========================
@bot.command()
@commands.has_permissions(manage_guild=True)
async def start(ctx, user: discord.Member, duration: str, *, message: str):
    """
    Usage:
    !start @user 1h sorry bruv
    """

    if user.id not in dm_open_users:
        await ctx.send(
            f"❌ {user.mention} has NOT DMed the bot yet.\n"
            f"Tell them to DM anything first (e.g. `strt`)."
        )
        return

    seconds = parse_duration(duration)
    if not seconds:
        await ctx.send("❌ Invalid duration. Use `1h` or `30m`.")
        return

    key = (ctx.guild.id, user.id)

    if key in scheduled_tasks:
        await ctx.send("⚠️ This user already has an active DM schedule.")
        return

    async def loop_task():
        while True:
            try:
                await user.send(message)
                await asyncio.sleep(seconds)
            except discord.Forbidden:
                await ctx.send(
                    f"❌ DMs failed for {user.mention}. Task stopped."
                )
                break
            except asyncio.CancelledError:
                break

    task = asyncio.create_task(loop_task())
    scheduled_tasks[key] = task

    await ctx.send(
        f"✅ Hourly DM started\n"
        f"👤 User: {user.mention}\n"
        f"⏱ Interval: `{duration}`\n"
        f"💬 Message: `{message}`"
    )

# =========================
# STOP COMMAND
# =========================
@bot.command()
@commands.has_permissions(manage_guild=True)
async def stop(ctx, user: discord.Member):
    key = (ctx.guild.id, user.id)

    task = scheduled_tasks.pop(key, None)
    if task:
        task.cancel()
        await ctx.send(f"🛑 Stopped DMs for {user.mention}")
    else:
        await ctx.send("❌ No active DM schedule found.")

bot.run(TOKEN)

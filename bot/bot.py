import asyncio
import io
import logging
import os

import aiohttp
import discord
from discord import app_commands
from discord.ui import Modal, TextInput

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("webcreator-bot")

TOKEN = os.environ["DISCORD_BOT_TOKEN"]
API_BASE = os.environ.get("WEBCREATOR_API_BASE", "http://localhost:80/api").rstrip("/")
GENERATE_URL = f"{API_BASE}/generate"
UPLOAD_URL = f"{API_BASE}/upload"
IMAGINE_URL = f"{API_BASE}/imagine"
BOTCODE_URL = f"{API_BASE}/botcode"
SERVERPLAN_URL = f"{API_BASE}/serverplan"

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=60 * 60)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

async def _send_progress(interaction: discord.Interaction, title: str, description: str):
    """Reply with an embed; if not in DM, also DM and return that message."""
    is_dm = interaction.guild is None
    embed = discord.Embed(title=title, description=description, color=discord.Color.blue())
    if is_dm:
        await interaction.response.send_message(embed=embed)
        return None  # use interaction.edit_original_response
    await interaction.response.send_message("check dms", ephemeral=True)
    try:
        return await interaction.user.send(embed=embed)
    except discord.Forbidden:
        return False  # user blocks DMs


async def _edit_result(interaction: discord.Interaction, dm_msg, **edit_kwargs):
    if dm_msg is None:
        await interaction.edit_original_response(**edit_kwargs)
    else:
        await dm_msg.edit(**edit_kwargs)


def _err_embed(reason: str = "something broke. try again in a moment.") -> discord.Embed:
    return discord.Embed(title="error", description=reason, color=discord.Color.red())


# ---------------------------------------------------------------------------
# /webcreator
# ---------------------------------------------------------------------------

class WebCreatorModal(Modal, title="webcreator"):
    prompt_input: TextInput = TextInput(
        label="describe the website",
        style=discord.TextStyle.paragraph,
        placeholder="e.g. dark portfolio for a photographer named Mara",
        min_length=3,
        max_length=2000,
        required=True,
    )

    async def on_submit(self, interaction: discord.Interaction):
        dm_msg = await _send_progress(interaction, "generating", "this'll take a minute or two…")
        if dm_msg is False:
            return
        asyncio.create_task(self._process(interaction, dm_msg, self.prompt_input.value))

    async def _process(self, interaction, dm_msg, prompt: str):
        for attempt in range(2):
            try:
                async with aiohttp.ClientSession(timeout=REQUEST_TIMEOUT) as session:
                    async with session.post(
                        GENERATE_URL, data=prompt.encode("utf-8"),
                        headers={"Content-Type": "text/plain; charset=utf-8"},
                    ) as r:
                        if r.status != 200:
                            raise RuntimeError(f"generate HTTP {r.status}")
                        code = await r.text()
                    async with session.post(
                        UPLOAD_URL, data=code.encode("utf-8"),
                        headers={"Content-Type": "text/html; charset=utf-8"},
                    ) as r:
                        if r.status != 200:
                            raise RuntimeError(f"upload HTTP {r.status}")
                        data = await r.json()
                done = discord.Embed(title="website ready", description="im done!", color=discord.Color.green())
                done.add_field(name="url", value=f"[Open]({data['url']})", inline=False)
                done.add_field(name="editor", value=f"[Edit]({data['edit']})", inline=False)
                await _edit_result(interaction, dm_msg, embed=done)
                return
            except Exception as e:
                logger.exception("webcreator attempt %d failed: %s", attempt + 1, e)
                if attempt == 0:
                    await asyncio.sleep(5)
                    continue
                try:
                    await _edit_result(interaction, dm_msg, embed=_err_embed())
                except Exception:
                    pass


# ---------------------------------------------------------------------------
# /imagine
# ---------------------------------------------------------------------------

class ImagineModal(Modal, title="imagine"):
    prompt_input: TextInput = TextInput(
        label="describe the image",
        style=discord.TextStyle.paragraph,
        placeholder="e.g. a fox astronaut floating over neon city, cinematic",
        min_length=3,
        max_length=1000,
        required=True,
    )

    async def on_submit(self, interaction: discord.Interaction):
        dm_msg = await _send_progress(interaction, "generating image", "hang tight…")
        if dm_msg is False:
            return
        asyncio.create_task(self._process(interaction, dm_msg, self.prompt_input.value))

    async def _process(self, interaction, dm_msg, prompt: str):
        try:
            async with aiohttp.ClientSession(timeout=REQUEST_TIMEOUT) as session:
                async with session.post(
                    IMAGINE_URL, data=prompt.encode("utf-8"),
                    headers={"Content-Type": "text/plain; charset=utf-8"},
                ) as r:
                    if r.status != 200:
                        raise RuntimeError(f"imagine HTTP {r.status}")
                    img = await r.read()
            file = discord.File(io.BytesIO(img), filename="imagine.png")
            embed = discord.Embed(title="imagine", description=prompt[:300], color=discord.Color.green())
            embed.set_image(url="attachment://imagine.png")
            await _edit_result(interaction, dm_msg, embed=embed, attachments=[file])
        except Exception as e:
            logger.exception("imagine failed: %s", e)
            try:
                await _edit_result(interaction, dm_msg, embed=_err_embed())
            except Exception:
                pass


# ---------------------------------------------------------------------------
# /botcreator
# ---------------------------------------------------------------------------

class BotCreatorModal(Modal, title="botcreator"):
    prompt_input: TextInput = TextInput(
        label="describe the discord bot",
        style=discord.TextStyle.paragraph,
        placeholder="e.g. a moderation bot with /kick, /ban, /mute and a welcome message",
        min_length=3,
        max_length=2000,
        required=True,
    )

    async def on_submit(self, interaction: discord.Interaction):
        dm_msg = await _send_progress(interaction, "generating bot code", "this'll take a moment…")
        if dm_msg is False:
            return
        asyncio.create_task(self._process(interaction, dm_msg, self.prompt_input.value))

    async def _process(self, interaction, dm_msg, prompt: str):
        try:
            async with aiohttp.ClientSession(timeout=REQUEST_TIMEOUT) as session:
                async with session.post(
                    BOTCODE_URL, data=prompt.encode("utf-8"),
                    headers={"Content-Type": "text/plain; charset=utf-8"},
                ) as r:
                    if r.status != 200:
                        raise RuntimeError(f"botcode HTTP {r.status}")
                    code = await r.text()
            file = discord.File(io.BytesIO(code.encode("utf-8")), filename="bot.py")
            embed = discord.Embed(
                title="bot ready",
                description="here's your bot code. set `DISCORD_BOT_TOKEN` and run `python bot.py`.",
                color=discord.Color.green(),
            )
            await _edit_result(interaction, dm_msg, embed=embed, attachments=[file])
        except Exception as e:
            logger.exception("botcreator failed: %s", e)
            try:
                await _edit_result(interaction, dm_msg, embed=_err_embed())
            except Exception:
                pass


# ---------------------------------------------------------------------------
# bot
# ---------------------------------------------------------------------------

intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)


@tree.command(name="webcreator", description="Generate a website from a text description")
async def webcreator_cmd(interaction: discord.Interaction):
    await interaction.response.send_modal(WebCreatorModal())


@tree.command(name="imagine", description="Generate an image from a text description")
async def imagine_cmd(interaction: discord.Interaction):
    await interaction.response.send_modal(ImagineModal())


@tree.command(name="botcreator", description="Generate Discord bot code from a description")
async def botcreator_cmd(interaction: discord.Interaction):
    await interaction.response.send_modal(BotCreatorModal())


class ServerAiModal(Modal, title="serverai"):
    prompt_input: TextInput = TextInput(
        label="describe the server",
        style=discord.TextStyle.paragraph,
        placeholder="e.g. a cozy gaming community for indie devs with feedback, showcase, dev-chat",
        min_length=3,
        max_length=1000,
        required=True,
    )

    async def on_submit(self, interaction: discord.Interaction):
        if interaction.guild is None:
            await interaction.response.send_message("run this command inside a server.", ephemeral=True)
            return
        me = interaction.guild.me
        if not me.guild_permissions.manage_channels or not me.guild_permissions.manage_roles:
            await interaction.response.send_message(
                "i need **Manage Channels** and **Manage Roles** permissions in this server.",
                ephemeral=True,
            )
            return
        await interaction.response.send_message(
            embed=discord.Embed(title="building server", description="planning structure…", color=discord.Color.blue()),
            ephemeral=True,
        )
        asyncio.create_task(self._process(interaction, self.prompt_input.value))

    async def _process(self, interaction: discord.Interaction, prompt: str):
        guild = interaction.guild
        try:
            async with aiohttp.ClientSession(timeout=REQUEST_TIMEOUT) as session:
                async with session.post(
                    SERVERPLAN_URL, data=prompt.encode("utf-8"),
                    headers={"Content-Type": "text/plain; charset=utf-8"},
                ) as r:
                    if r.status != 200:
                        raise RuntimeError(f"serverplan HTTP {r.status}")
                    plan = await r.json()

            roles_created = 0
            for role in plan.get("roles", []):
                try:
                    color_hex = role.get("color", "#99AAB5").lstrip("#")
                    color = discord.Color(int(color_hex, 16))
                    await guild.create_role(name=role["name"], color=color, hoist=bool(role.get("hoist", False)))
                    roles_created += 1
                except Exception:
                    logger.exception("failed to create role %s", role)

            categories_created = 0
            channels_created = 0
            for cat in plan.get("categories", []):
                try:
                    category = await guild.create_category(name=cat["name"])
                    categories_created += 1
                except Exception:
                    logger.exception("failed to create category %s", cat)
                    continue
                for ch in cat.get("channels", []):
                    try:
                        ch_type = (ch.get("type") or "text").lower()
                        if ch_type == "voice":
                            await guild.create_voice_channel(name=ch["name"], category=category)
                        else:
                            await guild.create_text_channel(
                                name=ch["name"], category=category, topic=ch.get("topic") or None,
                            )
                        channels_created += 1
                    except Exception:
                        logger.exception("failed to create channel %s", ch)

            done = discord.Embed(
                title="server built",
                description=(
                    f"**{plan.get('name', 'server')}**\n"
                    f"created {categories_created} categories, {channels_created} channels, {roles_created} roles."
                ),
                color=discord.Color.green(),
            )
            await interaction.edit_original_response(embed=done)
        except Exception as e:
            logger.exception("serverai failed: %s", e)
            try:
                await interaction.edit_original_response(embed=_err_embed())
            except Exception:
                pass


@tree.command(name="serverai", description="Build a Discord server structure from a description")
async def serverai_cmd(interaction: discord.Interaction):
    await interaction.response.send_modal(ServerAiModal())


@tree.command(name="cleardm", description="Clear my messages in our DM")
async def cleardm_cmd(interaction: discord.Interaction):
    await interaction.response.send_message("clearing…", ephemeral=True)
    try:
        dm = interaction.user.dm_channel or await interaction.user.create_dm()
        deleted = 0
        async for msg in dm.history(limit=200):
            if msg.author.id == client.user.id:
                try:
                    await msg.delete()
                    deleted += 1
                except Exception:
                    pass
        await interaction.edit_original_response(content=f"deleted {deleted} of my messages in your dms.")
    except Exception as e:
        logger.exception("cleardm failed: %s", e)
        await interaction.edit_original_response(content="couldn't clear dms.")


@tree.command(name="help", description="Show all bot commands")
async def help_cmd(interaction: discord.Interaction):
    embed = discord.Embed(title="commands", color=discord.Color.blurple())
    embed.add_field(name="/webcreator", value="generate a website from a text description", inline=False)
    embed.add_field(name="/imagine", value="generate an image from a text description", inline=False)
    embed.add_field(name="/botcreator", value="generate discord bot code from a description", inline=False)
    embed.add_field(name="/serverai", value="build a discord server structure from a description (server only)", inline=False)
    embed.add_field(name="/cleardm", value="clear my messages in our dm", inline=False)
    embed.add_field(name="/help", value="show this list", inline=False)
    embed.set_footer(text="results are sent to your dms — make sure dms are open.")
    await interaction.response.send_message(embed=embed, ephemeral=True)


@client.event
async def on_ready():
    try:
        synced = await tree.sync()
        logger.info("Synced %d global slash command(s)", len(synced))
    except Exception:
        logger.exception("Slash command sync failed")
    logger.info("Logged in as %s (id=%s). API base: %s", client.user, getattr(client.user, "id", "?"), API_BASE)


def main():
    client.run(TOKEN, log_handler=None)


if __name__ == "__main__":
    main()

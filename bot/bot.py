import asyncio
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
        is_dm = interaction.guild is None
        embed = discord.Embed(
            title="generating",
            description="this'll take a minute or two…",
            color=discord.Color.blue(),
        )

        if is_dm:
            await interaction.response.send_message(embed=embed)
            asyncio.create_task(self.process_request(interaction=interaction, prompt=self.prompt_input.value))
            return

        await interaction.response.send_message("check dms", ephemeral=True)
        try:
            dm_msg = await interaction.user.send(embed=embed)
        except discord.Forbidden:
            return
        asyncio.create_task(self.process_request(dm_msg=dm_msg, prompt=self.prompt_input.value))

    async def process_request(self, prompt: str, dm_msg=None, interaction: discord.Interaction | None = None):
        max_retries = 2
        attempt = 0
        timeout = aiohttp.ClientTimeout(total=60 * 60)

        while attempt < max_retries:
            try:
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    async with session.post(
                        GENERATE_URL,
                        data=prompt.encode("utf-8"),
                        headers={"Content-Type": "text/plain; charset=utf-8"},
                    ) as code_resp:
                        if code_resp.status != 200:
                            raise RuntimeError(f"generate HTTP {code_resp.status}")
                        code_data = await code_resp.text()

                    async with session.post(
                        UPLOAD_URL,
                        data=code_data.encode("utf-8"),
                        headers={"Content-Type": "text/html; charset=utf-8"},
                    ) as up_resp:
                        if up_resp.status != 200:
                            raise RuntimeError(f"upload HTTP {up_resp.status}")
                        data = await up_resp.json()

                done_embed = discord.Embed(
                    title="website ready",
                    description="im done!",
                    color=discord.Color.green(),
                )
                done_embed.add_field(name="url", value=f"[Open]({data['url']})", inline=False)
                done_embed.add_field(name="editor", value=f"[Edit]({data['edit']})", inline=False)

                if interaction is not None:
                    await interaction.edit_original_response(embed=done_embed)
                else:
                    await dm_msg.edit(embed=done_embed)
                return

            except Exception as e:
                attempt += 1
                logger.exception("WebCreator attempt %d failed: %s", attempt, e)
                if attempt < max_retries:
                    await asyncio.sleep(5)
                    continue
                err_embed = discord.Embed(
                    title="error",
                    description="something broke. try again in a moment.",
                    color=discord.Color.red(),
                )
                try:
                    if interaction is not None:
                        await interaction.edit_original_response(embed=err_embed)
                    else:
                        await dm_msg.edit(embed=err_embed)
                except Exception:
                    pass
                return


intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)


@tree.command(name="webcreator", description="Generate a website from a text description")
async def webcreator_cmd(interaction: discord.Interaction):
    await interaction.response.send_modal(WebCreatorModal())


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

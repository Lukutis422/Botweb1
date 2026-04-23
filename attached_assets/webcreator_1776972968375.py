class WebCreatorModal(Modal):
    def __init__(self):
        super().__init__(title="webcreator")
    
    prompt_input = TextInput(
        label="describe the website",
        style=discord.TextStyle.paragraph,
        placeholder="describe the website",
        min_length=0,
        max_length=1
    )

    async def on_submit(self, interaction: discord.Interaction):
        is_dm = interaction.guild is None
        if is_dm:
            embed = discord.Embed(
                title="generating",
                description="this'll take a few minutes",
                color=discord.Color.blue()
            )
            await interaction.response.send_message(embed=embed)
            asyncio.create_task(self.process_request(interaction=interaction, prompt=self.prompt_input.value))
        else:
            await interaction.response.send_message("check dms", ephemeral=True)
            embed = discord.Embed(
                title="generating",
                description="this'll take a few minutes",
                color=discord.Color.blue()
            )
            
            try:
                dm_msg = await interaction.user.send(embed=embed)
            except discord.Forbidden:
                return

            asyncio.create_task(self.process_request(dm_msg=dm_msg, prompt=self.prompt_input.value))

    async def process_request(self, prompt, dm_msg=None, interaction=None):
        upload_url = "YOUR_UPLOADING_API_BACKEND_ENDPOINT"
        url = "YOUR_AI_BACKEND_ENDPOINT"
        payload = prompt
        max_retries = 2
        attempt = 0

        while attempt < max_retries:
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.post(url, data=payload, timeout=60*60) as code_resp:
                        if code_resp.status == 200:
                            code_data = await code_resp.text()
                            async with session.post(upload_url, data=code_data) as resp:
                                if resp.status == 200:
                                    data = await resp.json()
                                    done_embed = discord.Embed(
                                        title="website ready",
                                        description="im done!",
                                        color=discord.Color.green()
                                    )
                                    done_embed.add_field(name="url", value=f"[Open]({data['url']})", inline=False)
                                    done_embed.add_field(name="editor", value=f"[Edit]({data['edit']})", inline=False)
                                    
                                    if interaction:
                                        await interaction.edit_original_response(embed=done_embed)
                                    else:
                                        await dm_msg.edit(embed=done_embed)
                                    return
                                else:
                                    raise Exception(f"HTTP {resp.status}")
                        else:
                            raise Exception(f"HTTP-Error {code_resp.status}")
            except Exception as e:
                attempt += 1
                if attempt < max_retries:
                    await asyncio.sleep(5)
                else:
                    if interaction:
                        await interaction.edit_original_response(content=f"Error.", embed=None)
                    else:
                        await dm_msg.edit(content=f"Error.", embed=None)
                    logger.error(f"WebCreator Error: {e}")
                    return
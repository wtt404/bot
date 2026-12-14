import discord
from discord import app_commands
from discord.ext import commands

from config import settings
from services import runtime_settings as runtime
from services.gate import BotTree


def _activity(kind, text):
    if not kind or not text:
        return None

    if kind == "custom":
        return discord.CustomActivity(name=text)

    if kind == "playing":
        return discord.Game(name=text)

    types = {
        "watching": discord.ActivityType.watching,
        "listening": discord.ActivityType.listening,
        "competing": discord.ActivityType.competing,
    }

    return discord.Activity(type=types[kind], name=text)


async def apply_presence(bot):
    presence = runtime.get_presence()

    await bot.change_presence(
        activity=_activity(presence["activity"], presence["text"]),
        status=discord.Status[presence["status"]]
    )


BLACKLIST_CHANNEL_TYPES = [
    discord.ChannelType.text,
    discord.ChannelType.news,
    discord.ChannelType.voice,
    discord.ChannelType.forum,
    discord.ChannelType.category,
]


def _blacklist_text(guild):
    ids = runtime.get_blacklist(guild.id)

    if not ids:
        return "No channels are blacklisted."

    return "Blacklisted channels: " + " ".join(f"<#{i}>" for i in ids)


class BlacklistSelect(discord.ui.ChannelSelect):
    def __init__(self, guild):
        self.guild = guild

        existing = [i for i in runtime.get_blacklist(guild.id) if guild.get_channel(i)]

        options = dict(
            placeholder="Choose the channels the bot should ignore",
            min_values=0,
            max_values=25,
            channel_types=BLACKLIST_CHANNEL_TYPES,
        )

        try:
            super().__init__(
                **options,
                default_values=[
                    discord.SelectDefaultValue(id=i, type=discord.SelectDefaultValueType.channel)
                    for i in existing[:25]
                ]
            )
        except TypeError:
            super().__init__(**options)

    async def callback(self, interaction: discord.Interaction):
        runtime.set_blacklist(self.guild.id, [channel.id for channel in self.values])

        await interaction.response.edit_message(
            content=_blacklist_text(self.guild),
            view=BlacklistView(self.view.control, self.guild)
        )


class BlacklistView(discord.ui.View):
    def __init__(self, control, guild):
        super().__init__(timeout=300)
        self.control = control
        self.guild = guild
        self.add_item(BlacklistSelect(guild))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return await self.control._guard(interaction)

    @discord.ui.button(label="Clear all", style=discord.ButtonStyle.red, row=1)
    async def clear(self, interaction: discord.Interaction, button: discord.ui.Button):
        runtime.set_blacklist(self.guild.id, [])

        await interaction.response.edit_message(
            content=_blacklist_text(self.guild),
            view=BlacklistView(self.control, self.guild)
        )


class Control(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    settings_group = app_commands.Group(
        name="settings",
        description="Bot settings",
        guild_only=True
    )

    async def _can_manage(self, user):
        if await self.bot.is_owner(user):
            return True

        allowed = set(getattr(settings, "SETTINGS_ROLE_IDS", []))
        roles = getattr(user, "roles", None) or []

        return any(role.id in allowed for role in roles)

    async def _guard(self, interaction):
        if await self._can_manage(interaction.user):
            return True

        await interaction.response.send_message(
            "You don't have permission to use this.",
            ephemeral=True
        )
        return False

    @commands.Cog.listener()
    async def on_ready(self):
        try:
            await apply_presence(self.bot)
        except Exception as e:
            print(f"Couldn't apply saved presence: {e}", flush=True)

    @settings_group.command(name="list", description="Show all bot settings and their current values")
    async def list_settings(self, interaction: discord.Interaction):
        if not await self._guard(interaction):
            return

        embed = discord.Embed(
            title="Bot settings",
            color=discord.Color.dark_theme()
        )

        embed.add_field(
            name="Translation and media",
            value="🟢 On" if runtime.is_enabled() else "🔴 Off",
            inline=False
        )

        embed.add_field(
            name="Translation and media settings",
            value="\n".join(
                f"{'✅' if runtime.get_value(key) else '❌'} {name}"
                for key, name in runtime.EDITABLE.items()
            ),
            inline=False
        )

        embed.add_field(
            name="Other systems",
            value="\n".join(
                f"{'✅' if runtime.get_value(key) else '❌'} {name}"
                for key, name in runtime.MODULES.items()
            ),
            inline=False
        )

        presence = runtime.get_presence()

        if presence["activity"] and presence["text"]:
            shown = f"{presence['activity'].title()}: {presence['text']}"
        else:
            shown = "None"

        embed.add_field(
            name="Bot status",
            value=f"{shown} ({presence['status']})",
            inline=False
        )

        embed.add_field(
            name="Blacklisted channels",
            value=(
                " ".join(f"<#{i}>" for i in runtime.get_blacklist(interaction.guild.id))
                or "None"
            )[:1024],
            inline=False
        )

        problems = []

        if not isinstance(self.bot.tree, BotTree):
            problems.append("main.py is outdated, so the power switch can't block commands")

        if not runtime.is_loaded():
            problems.append("main.py is outdated, so settings are not saved across restarts")

        if not runtime.registered("router"):
            problems.append("cogs/router.py is outdated, so the power switch can't block links")

        if problems:
            embed.add_field(
                name="⚠️ Setup problem",
                value="\n".join(f"• {problem}" for problem in problems),
                inline=False
            )

        embed.set_footer(text="/settings set  •  /settings power  •  /settings channels")

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @settings_group.command(name="set", description="Turn one setting on or off")
    @app_commands.describe(setting="The setting to change", enabled="True to turn it on, False to turn it off")
    @app_commands.choices(
        setting=[app_commands.Choice(name=name, value=key) for key, name in {**runtime.EDITABLE, **runtime.MODULES}.items()]
    )
    async def set_setting(self, interaction: discord.Interaction, setting: str, enabled: bool):
        if not await self._guard(interaction):
            return

        name = {**runtime.EDITABLE, **runtime.MODULES}[setting]

        if runtime.get_value(setting) == enabled:
            await interaction.response.send_message(
                f"{name} is already {'on' if enabled else 'off'}.",
                ephemeral=True
            )
            return

        runtime.set_value(setting, enabled)

        await interaction.response.send_message(
            f"{name} is now {'on' if enabled else 'off'}.",
            ephemeral=True
        )

    @settings_group.command(name="channels", description="Choose the channels where the bot ignores links")
    async def channels(self, interaction: discord.Interaction):
        if not await self._guard(interaction):
            return

        await interaction.response.send_message(
            _blacklist_text(interaction.guild),
            view=BlacklistView(self, interaction.guild),
            ephemeral=True
        )

    @settings_group.command(name="power", description="Switch all translation and media functions on or off")
    @app_commands.describe(state="on to enable translation and media, off to disable them")
    @app_commands.choices(
        state=[
            app_commands.Choice(name="on", value="on"),
            app_commands.Choice(name="off", value="off"),
        ]
    )
    async def power(self, interaction: discord.Interaction, state: str):
        if not await self._guard(interaction):
            return

        wanted = state == "on"

        if runtime.is_enabled() == wanted:
            await interaction.response.send_message(
                f"Translation and media are already {'on' if wanted else 'off'}.",
                ephemeral=True
            )
            return

        runtime.set_enabled(wanted)

        await interaction.response.send_message(
            "Translation and media are now on." if state == "on"
            else "Translation and media are now off. /say, suggestions and tickets are unaffected. Use `/settings power on` to bring them back.",
            ephemeral=True
        )

    @app_commands.command(name="botstatus", description="Change the bot's status on its profile (owner only)")
    @app_commands.describe(
        activity="What the bot is doing, or none to clear it",
        text="The status text",
        status="Online, idle, do not disturb or invisible"
    )
    @app_commands.choices(
        activity=[app_commands.Choice(name=name, value=name) for name in (*runtime.ACTIVITY_TYPES, "none")],
        status=[app_commands.Choice(name=name, value=name) for name in runtime.STATUS_TYPES]
    )
    async def botstatus(
        self,
        interaction: discord.Interaction,
        activity: str = None,
        text: str = None,
        status: str = None
    ):
        if not await self.bot.is_owner(interaction.user):
            await interaction.response.send_message(
                "Only the bot owner can use this.",
                ephemeral=True
            )
            return

        current = runtime.get_presence()

        if activity == "none":
            new_activity = None
            new_text = None
        else:
            new_activity = activity or current["activity"] or "custom"
            new_text = text if text is not None else current["text"]

            if not new_text:
                await interaction.response.send_message(
                    "Give me the status text.",
                    ephemeral=True
                )
                return

            new_text = new_text[:128]

        new_status = status or current["status"]

        if (new_activity, new_text, new_status) == (current["activity"], current["text"], current["status"]):
            await interaction.response.send_message(
                "The bot status is already set to that.",
                ephemeral=True
            )
            return

        runtime.set_presence(new_activity, new_text, new_status)

        try:
            await apply_presence(self.bot)
        except Exception as e:
            await interaction.response.send_message(
                f"Saved, but Discord rejected the update: {e}",
                ephemeral=True
            )
            return

        await interaction.response.send_message(
            "Bot status updated.",
            ephemeral=True
        )


async def setup(bot):
    await bot.add_cog(Control(bot))

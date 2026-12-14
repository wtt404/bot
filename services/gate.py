import discord
from discord import app_commands

from services import runtime_settings as runtime

OFF_MESSAGE = "Translation and media are currently switched off."
DISABLED_MESSAGE = "This feature is currently disabled."


class BotTree(app_commands.CommandTree):
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        command = interaction.command

        if command is None:
            return True

        root = command.qualified_name.split()[0]
        module = runtime.MODULE_COMMANDS.get(root)

        if module and not runtime.module_enabled(module):
            await interaction.response.send_message(DISABLED_MESSAGE, ephemeral=True)
            return False

        if not runtime.is_enabled() and root not in runtime.ALWAYS_ON:
            await interaction.response.send_message(OFF_MESSAGE, ephemeral=True)
            return False

        return True


class ModuleView(discord.ui.View):
    module = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if self.module is None or runtime.module_enabled(self.module):
            return True

        await interaction.response.send_message(DISABLED_MESSAGE, ephemeral=True)
        return False

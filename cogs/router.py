from discord.ext import commands

from services import runtime_settings
from services.processor import process_message


runtime_settings.register("router")


class Router(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot:
            return

        if not runtime_settings.is_enabled():
            return

        if runtime_settings.is_blacklisted(message.channel):
            return

        ctx = await self.bot.get_context(message)

        if ctx.valid:
            return

        await process_message(message)


async def setup(bot):
    await bot.add_cog(Router(bot))
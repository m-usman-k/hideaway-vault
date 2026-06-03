import discord
from discord.ext import commands

class General(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        print('General Cog is ready!')

    @commands.command(name='ping', help='Returns the latency of the bot')
    async def ping(self, ctx):
        # Using a nice embed to wow the user, as the instructions say.
        embed = discord.Embed(
            title="🏓 Pong!", 
            description=f"Latency: **{round(self.bot.latency * 1000)}ms**",
            color=discord.Color.blue()
        )
        await ctx.send(embed=embed)

async def setup(bot):
    await bot.add_cog(General(bot))

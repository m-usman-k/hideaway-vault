import discord
import os
import asyncio
import logging
import sys
from discord.ext import commands
from discord import app_commands
from config import (
    TOKEN, PREFIX, LOG_COLOR_INFO, LOG_COLOR_SUCCESS, 
    LOG_COLOR_WARN, LOG_COLOR_ERROR, LOG_COLOR_RESET, LOG_COLOR_BOLD
)

# --- Beautiful Logging Setup ---
class CustomFormatter(logging.Formatter):
    """Custom logging formatter to add colors from config"""
    
    blue = LOG_COLOR_INFO
    yellow = LOG_COLOR_WARN
    red = LOG_COLOR_ERROR
    green = LOG_COLOR_SUCCESS
    reset = LOG_COLOR_RESET
    bold = LOG_COLOR_BOLD

    FORMATS = {
        logging.DEBUG: f"{bold}[DEBUG]{reset} %(message)s",
        logging.INFO: f"{bold}{blue}[INFO]{reset} %(message)s",
        logging.WARNING: f"{bold}{yellow}[WARN]{reset} %(message)s",
        logging.ERROR: f"{bold}{red}[ERROR]{reset} %(message)s",
        logging.CRITICAL: f"{bold}{red}[CRIT]{reset} %(message)s"
    }

    def format(self, record):
        log_fmt = self.FORMATS.get(record.levelno)
        formatter = logging.Formatter(log_fmt)
        return formatter.format(record)

logger = logging.getLogger('BankerBot')
logger.setLevel(logging.INFO)
ch = logging.StreamHandler(sys.stdout)
ch.setLevel(logging.INFO)
ch.setFormatter(CustomFormatter())
logger.addHandler(ch)

from database import Database

# Set up intents
intents = discord.Intents.all()

class MyBot(commands.Bot):
    def __init__(self):
        super().__init__(
            command_prefix=PREFIX,
            intents=intents,
            help_command=None
        )
        self.db = Database() # Initialize centralized database

    async def setup_hook(self):
        # Dynamically load all cogs
        logger.info(f"Loading cogs...")
        for filename in os.listdir('./cogs'):
            if filename.endswith('.py'):
                try:
                    await self.load_extension(f'cogs.{filename[:-3]}')
                    logger.info(f"Loaded extension: {filename}")
                except Exception as e:
                    logger.error(f"Failed to load extension {filename}: {e}")
        
        # Sync slash commands
        logger.info("Syncing slash commands...")
        try:
            synced = await self.tree.sync()
            logger.info(f"Successfully synced {len(synced)} application commands.")
        except Exception as e:
            logger.error(f"Failed to sync slash commands: {e}")

    async def on_ready(self):
        logger.info(f"--- Login Successful ---")
        logger.info(f"Bot User: {self.user} (ID: {self.user.id})")
        logger.info(f"Discord.py Version: {discord.__version__}")
        logger.info(f"Total Guilds: {len(self.guilds)}")
        logger.info(f"------------------------")

async def main():
    bot = MyBot()
    async with bot:
        await bot.start(TOKEN)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot is shutting down...")

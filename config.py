import os
from dotenv import load_dotenv

load_dotenv()

# Discord Bot Token
TOKEN = os.getenv('BOT_TOKEN', 'YOUR_TOKEN_HERE')

# Bot Prefix
PREFIX = '!'

# --- Color Configuration (Hex Codes) ---
# Discord Blurple: 0x5865F2, Red: 0xED4245, Green: 0x57F287, Yellow: 0xFEE75C
COLOR_PRIMARY = 0x5865F2 # Blurple
COLOR_SUCCESS = 0x57F287 # Green
COLOR_ERROR   = 0xED4245 # Red
COLOR_WARNING = 0xFEE75C # Yellow

# --- Logging Colors (ANSI) ---
LOG_COLOR_INFO    = "\x1b[38;5;39m"  # Blue/Blurple-ish
LOG_COLOR_SUCCESS = "\x1b[38;5;82m"  # Green
LOG_COLOR_WARN    = "\x1b[38;5;226m" # Yellow
LOG_COLOR_ERROR   = "\x1b[38;5;196m" # Red
LOG_COLOR_RESET   = "\x1b[0m"
LOG_COLOR_BOLD    = "\x1b[1m"

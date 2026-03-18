import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
ADMIN_ID: int = int(os.getenv("ADMIN_ID", "0"))
DB_PATH: str = "bot_database.db"
PAYMENT_LINK: str = os.getenv("PAYMENT_LINK", "https://kaspi.kz/")

# Cooldown in seconds for calling a photographer
CALL_COOLDOWN: int = 60

# Level thresholds (total_spent in KZT)
LEVELS = [
    (0,     1, 0),      # 0-4999 → level 1, 0% discount
    (5000,  2, 5),      # 5000-9999 → level 2, 5%
    (10000, 3, 10),     # 10000-19999 → level 3, 10%
    (20000, 4, 15),     # 20000-49999 → level 4, 15%
    (50000, 5, 20),     # 50000+ → level 5, 20%
]

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is not set in .env file")

if ADMIN_ID == 0:
    raise ValueError("ADMIN_ID is not set in .env file")

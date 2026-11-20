import os
from typing import Final

from dotenv import load_dotenv
load_dotenv()

TOKEN: Final = os.getenv("TELEGRAM_TOKEN", "")
OLD_TOKEN: Final = os.getenv("TELEGRAM_OLD_TOKEN", "")
DATABASE: Final = os.getenv("DATABASE_LOCAL_PATH", "finance.db")
DATABASE_URL: Final = os.getenv("DATABASE_URL", "")
local_mode: Final = os.getenv("LOCAL_MODE", "true").lower() == "true"
MAX_DATE_INTERVAL: Final = int(os.getenv("MAX_DATE_INTERVAL", "6"))

DEFAULT_CATEGORIES: Final[list[str]] = [
    "Alimentação", "Transporte", "Moradia", "Saúde", "Educação",
    "Lazer", "Vestuário", "Assinaturas", "Salário", "Outros",
]

"""BudKontrol telegram_bot."""
import sys
from pathlib import Path

# Бот використовує сервіси бекенду, доки не стане окремим застосунком.
_BACKEND = str(Path(__file__).resolve().parents[1] / "backend")
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)

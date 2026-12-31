"""Generate local Compose credentials without overwriting existing values."""
from pathlib import Path
from secrets import token_hex

path = Path(__file__).resolve().parents[1]/".env"
if not path.exists():
    with path.open("x", encoding="ascii") as file:
        file.write(f"JWT_SECRET={token_hex(32)}\nPOSTGRES_PASSWORD={token_hex(20)}\nDEMO_PASSWORD=VoltDemo!42\n")
    print("Generated .env for the local simulation")
else:
    print("Kept existing .env")


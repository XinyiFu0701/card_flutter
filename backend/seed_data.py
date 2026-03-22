"""Seed the MySQL database with Pokemon TCG cards.

Fetches card data from the Pokemon TCG API, downloads images,
generates CLIP embeddings, and inserts into the erent database.

Usage: python3 seed_data.py [--dsn 'root:password@localhost:3306/erent']
"""

import os
import sys
import json
import argparse
import urllib.request
import urllib.error
import mysql.connector
from pathlib import Path

CARD_IMAGES_DIR = Path(__file__).parent / "card_images"
CARD_IMAGES_DIR.mkdir(exist_ok=True)

POKEMON_TCG_API = "https://api.pokemontcg.io/v2/cards"

CLASSIC_CARDS = [
    "base1-4",    # Charizard
    "base1-15",   # Venusaur
    "base1-2",    # Blastoise
    "base1-58",   # Pikachu
    "base1-46",   # Charmander
    "xy12-12",    # Eevee
    "sm1-34",     # Arcanine
    "base1-1",    # Alakazam
    "base1-3",    # Chansey
    "base1-5",    # Clefairy
    "base1-6",    # Gyarados
    "base1-7",    # Hitmonchan
    "base1-8",    # Machamp
    "base1-9",    # Magneton
    "base1-10",   # Mewtwo
    "base1-11",   # Nidoking
    "base1-12",   # Ninetales
    "base1-13",   # Poliwrath
    "base1-14",   # Raichu
    "base1-16",   # Zapdos
    "base1-44",   # Bulbasaur
    "base1-63",   # Squirtle
    "base1-47",   # Diglett
    "base1-55",   # Nidorino
    "swsh1-25",   # Cinderace
    "swsh1-36",   # Inteleon
    "swsh1-6",    # Rillaboom
    "sm12-67",    # Mewtwo & Mew GX
    "xy1-44",     # Greninja
    "swsh45-SV107", # Charizard VMAX (Shiny)
]


def fetch_card(card_id: str) -> dict | None:
    url = f"{POKEMON_TCG_API}/{card_id}"
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
            return data.get("data")
    except Exception as e:
        print(f"  Failed to fetch {card_id}: {e}")
        return None


def download_image(url: str, filename: str) -> str:
    filepath = CARD_IMAGES_DIR / filename
    if filepath.exists():
        print(f"  Image already exists: {filename}")
        return str(filepath)
    try:
        urllib.request.urlretrieve(url, str(filepath))
        print(f"  Downloaded: {filename}")
        return str(filepath)
    except Exception as e:
        print(f"  Failed to download {url}: {e}")
        return ""


def get_price(card_data: dict) -> float:
    tcg = card_data.get("tcgplayer", {})
    prices = tcg.get("prices", {})
    for price_type in ["holofoil", "reverseHolofoil", "normal", "1stEditionHolofoil"]:
        if price_type in prices:
            market = prices[price_type].get("market")
            if market:
                return float(market)
            mid = prices[price_type].get("mid")
            if mid:
                return float(mid)
    return 0.0


def generate_embedding(image_path: str) -> list[float]:
    from extract_embedding import extract
    return extract(image_path)


def seed(dsn: str):
    parts = dsn.split("@")
    user_pass = parts[0]
    host_db = parts[1] if len(parts) > 1 else "localhost:3306/erent"

    user = user_pass.split(":")[0] if ":" in user_pass else user_pass
    password = user_pass.split(":", 1)[1] if ":" in user_pass else ""

    if "/" in host_db:
        host_port, database = host_db.rsplit("/", 1)
    else:
        host_port = host_db
        database = "erent"

    if ":" in host_port:
        host, port = host_port.rsplit(":", 1)
        port = int(port)
    else:
        host = host_port
        port = 3306

    print(f"Connecting to MySQL: {user}@{host}:{port}/{database}")
    conn = mysql.connector.connect(
        host=host, port=port, user=user, password=password, database=database
    )
    cursor = conn.cursor()

    cursor.execute("""CREATE TABLE IF NOT EXISTS cards (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(255) NOT NULL,
        set_name VARCHAR(255) DEFAULT '',
        number VARCHAR(50) DEFAULT '',
        rarity VARCHAR(100) DEFAULT '',
        image_url VARCHAR(500) DEFAULT '',
        price DOUBLE DEFAULT 0,
        embedding JSON DEFAULT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
    conn.commit()

    cursor.execute("SELECT COUNT(*) FROM cards")
    count = cursor.fetchone()[0]
    if count > 0:
        print(f"Database already has {count} cards. Skipping seed.")
        cursor.close()
        conn.close()
        return

    print(f"\nFetching {len(CLASSIC_CARDS)} classic Pokemon cards...\n")
    inserted = 0

    for card_id in CLASSIC_CARDS:
        print(f"Processing {card_id}...")
        card_data = fetch_card(card_id)
        if not card_data:
            continue

        name = card_data.get("name", "Unknown")
        set_name = card_data.get("set", {}).get("name", "")
        number = card_data.get("number", "")
        rarity = card_data.get("rarity", "")
        image_url = card_data.get("images", {}).get("large", "")
        price = get_price(card_data)

        if not image_url:
            print(f"  No image for {name}, skipping")
            continue

        safe_name = card_id.replace("/", "_").replace(" ", "_")
        local_path = download_image(image_url, f"{safe_name}.png")
        if not local_path:
            continue

        print(f"  Generating embedding for {name}...")
        try:
            embedding = generate_embedding(local_path)
        except Exception as e:
            print(f"  Embedding failed for {name}: {e}")
            embedding = []

        serving_url = f"/card_images/{safe_name}.png"

        cursor.execute(
            """INSERT INTO cards (name, set_name, number, rarity, image_url, price, embedding)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (name, set_name, number, rarity, serving_url, price, json.dumps(embedding))
        )
        conn.commit()
        inserted += 1
        print(f"  Inserted: {name} (${price:.2f})")

    cursor.close()
    conn.close()
    print(f"\nDone! Inserted {inserted} cards.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dsn", default="root:@localhost:3306/erent",
                        help="MySQL DSN: user:password@host:port/database")
    args = parser.parse_args()
    seed(args.dsn)

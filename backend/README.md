# Erent Backend

Pokemon card recognition API powered by Go + CLIP + MySQL.

## Prerequisites

- Go 1.21+
- Python 3.11+ with `torch`, `transformers`, `Pillow`, `numpy`, `mysql-connector-python`
- MySQL 8.0+

## Setup

### 1. Initialize the database

```bash
mysql -u root -p < init.sql
```

### 2. Install Python dependencies

```bash
python3.11 -m pip install torch transformers Pillow numpy mysql-connector-python
```

### 3. Seed card data (downloads images + generates embeddings)

```bash
python3.11 seed_data.py --dsn 'root:YOUR_PASSWORD@localhost:3306/erent'
```

### 4. Build and run the Go server

```bash
export MYSQL_DSN='root:YOUR_PASSWORD@tcp(127.0.0.1:3306)/erent?charset=utf8mb4&parseTime=True'
go build -o erent-server .
./erent-server
```

The server starts on port 8000 by default.

## API

### POST /api/recognize

Upload an image to identify the Pokemon card.

```bash
curl -X POST http://localhost:8000/api/recognize \
  -F "image=@photo.jpg"
```

Response:
```json
{
  "matches": [
    {
      "card": {
        "id": 1,
        "name": "Charizard",
        "set_name": "Base",
        "number": "4",
        "rarity": "Rare Holo",
        "image_url": "/card_images/base1-4.png",
        "price": 420.0
      },
      "similarity": 0.92
    }
  ],
  "count": 1
}
```

### GET /api/cards

List all cards in the database.

import sqlite3
import time
from typing import Optional, Dict

DB_NAME = "farm.db"

MAX_COLLECT_HOURS = 72
COLLECT_INTERVAL = 3600  # 1 час
DAILY_REWARD = 25  # монеты для покупок

ANIMAL_INFO = {
    "chicken": {"price": 500, "product": "eggs", "per_hour": 50},
    "cow": {"price": 1250, "product": "milk", "per_hour": 150},
    "goat": {"price": 2500, "product": "goat_milk", "per_hour": 450},
    "sheep": {"price": 10000, "product": "wool", "per_hour": 1800},
    "dragon": {"price": 25000, "product": "scale", "per_hour": 4500},
    "mystery": {"price": 100000, "product": "unknown", "per_hour": 18000},
}

PRODUCT_TO_COIN = {
    "eggs": 0.01,
    "milk": 0.01,
    "goat_milk": 0.01,
    "wool": 0.01,
    "scale": 0.01,
    "unknown": 0.01
}

class Database:
    def __init__(self):
        self.conn = sqlite3.connect(DB_NAME, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.cur = self.conn.cursor()
        self._create_tables()

    def _create_tables(self):
        self.cur.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            buy_balance INTEGER DEFAULT 0,
            withdraw_balance INTEGER DEFAULT 0,
            last_collect INTEGER DEFAULT 0,
            last_daily INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS fields (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            capacity INTEGER DEFAULT 3
        );

        CREATE TABLE IF NOT EXISTS animals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            field_id INTEGER,
            type TEXT,
            last_collect INTEGER
        );

        CREATE TABLE IF NOT EXISTS products (
            user_id INTEGER PRIMARY KEY,
            eggs INTEGER DEFAULT 0,
            milk INTEGER DEFAULT 0,
            goat_milk INTEGER DEFAULT 0,
            wool INTEGER DEFAULT 0,
            scale INTEGER DEFAULT 0,
            unknown INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            type TEXT,
            amount INTEGER,
            ton_address TEXT,
            status TEXT,
            created_at INTEGER
        );
        """)
        self.conn.commit()

    # ---------- USERS ----------
    def add_user(self, user_id: int):
        now = int(time.time())
        self.cur.execute(
            "INSERT OR IGNORE INTO users (user_id, last_collect) VALUES (?, ?)",
            (user_id, now)
        )
        self.cur.execute(
            "INSERT OR IGNORE INTO products (user_id) VALUES (?)",
            (user_id,)
        )
        self.conn.commit()

        # 1 бесплатное поле + 1 курица
        self.cur.execute("SELECT COUNT(*) AS cnt FROM fields WHERE user_id=?", (user_id,))
        if self.cur.fetchone()["cnt"] == 0:
            self.cur.execute(
                "INSERT INTO fields (user_id, capacity) VALUES (?, 3)",
                (user_id,)
            )
            field_id = self.cur.lastrowid
            self.cur.execute(
                "INSERT INTO animals (user_id, field_id, type, last_collect) VALUES (?, ?, ?, ?)",
                (user_id, field_id, "chicken", now)
            )
            self.conn.commit()

    def add_balance(self, user_id: int, buy: int = 0, withdraw: int = 0):
        self.cur.execute(
            "UPDATE users SET buy_balance = buy_balance + ?, withdraw_balance = withdraw_balance + ? WHERE user_id=?",
            (buy, withdraw, user_id)
        )
        self.conn.commit()

    # ---------- FARM ----------
    def get_farm(self, user_id: int) -> Dict:
        # Возвращает флаг успешного сбора + продукты
        collected, collected_products = self.collect_products(user_id)
        self.cur.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        user = self.cur.fetchone()

        self.cur.execute("SELECT * FROM animals WHERE user_id=?", (user_id,))
        animals = self.cur.fetchall()

        self.cur.execute("SELECT * FROM products WHERE user_id=?", (user_id,))
        products = self.cur.fetchone()

        farm = {
            "fields": self.cur.execute("SELECT COUNT(*) FROM fields WHERE user_id=?", (user_id,)).fetchone()[0],
            "buy_balance": user["buy_balance"],
            "withdraw_balance": user["withdraw_balance"],
            "chicken": 0,
            "cow": 0,
            "goat": 0,
            "sheep": 0,
            "dragon": 0,
            "mystery": 0,
            "products": {p: products[p] for p in PRODUCT_TO_COIN.keys()},
            "collected": collected,
            "collected_products": collected_products
        }

        for a in animals:
            farm[a["type"]] += 1

        return farm

    def collect_products(self, user_id: int):
        now = int(time.time())
        self.cur.execute("SELECT last_collect FROM users WHERE user_id=?", (user_id,))
        last = self.cur.fetchone()["last_collect"]

        delta_hours = min((now - last) // COLLECT_INTERVAL, MAX_COLLECT_HOURS)
        if delta_hours <= 0:
            return False, {}  # еще рано

        self.cur.execute("SELECT * FROM animals WHERE user_id=?", (user_id,))
        animals = self.cur.fetchall()

        collected_products = {}
        for a in animals:
            info = ANIMAL_INFO[a["type"]]
            amount = info["per_hour"] * delta_hours
            self.cur.execute(
                f"UPDATE products SET {info['product']} = {info['product']} + ? WHERE user_id=?",
                (amount, user_id)
            )
            collected_products[info["product"]] = collected_products.get(info["product"], 0) + amount

        self.cur.execute("UPDATE users SET last_collect=? WHERE user_id=?", (now, user_id))
        self.conn.commit()
        return True, collected_products

    # ---------- BUY ANIMAL ----------
    def buy_animal(self, user_id: int, animal_type: str):
        self.collect_products(user_id)

        self.cur.execute("SELECT buy_balance FROM users WHERE user_id=?", (user_id,))
        balance = self.cur.fetchone()["buy_balance"]
        price = ANIMAL_INFO[animal_type]["price"]

        if balance < price:
            return False, "❌ Недостаточно монет для покупки"

        self.cur.execute("SELECT id, capacity FROM fields WHERE user_id=?", (user_id,))
        fields = self.cur.fetchall()

        for f in fields:
            self.cur.execute("SELECT COUNT(*) FROM animals WHERE field_id=?", (f["id"],))
            if self.cur.fetchone()[0] < f["capacity"]:
                now = int(time.time())
                self.cur.execute(
                    "INSERT INTO animals (user_id, field_id, type, last_collect) VALUES (?, ?, ?, ?)",
                    (user_id, f["id"], animal_type, now)
                )
                self.cur.execute(
                    "UPDATE users SET buy_balance = buy_balance - ? WHERE user_id=?",
                    (price, user_id)
                )
                self.conn.commit()
                return True, f"✅ Вы купили {animal_type}"

        return False, "❌ Все поля заполнены"

    # ---------- BUY FIELD ----------
    def buy_field(self, user_id: int):
        self.cur.execute("SELECT COUNT(*) AS cnt FROM fields WHERE user_id=?", (user_id,))
        current = self.cur.fetchone()["cnt"]

        price = int(250 * (1.5 ** current))

        self.cur.execute("SELECT buy_balance FROM users WHERE user_id=?", (user_id,))
        if self.cur.fetchone()["buy_balance"] < price:
            return -1

        self.cur.execute(
            "UPDATE users SET buy_balance = buy_balance - ? WHERE user_id=?",
            (price, user_id)
        )
        self.cur.execute(
            "INSERT INTO fields (user_id, capacity) VALUES (?, 3)",
            (user_id,)
        )
        self.conn.commit()
        return price

    # ---------- EXCHANGE ----------
    def exchange_products(self, user_id: int):
        collected, _ = self.collect_products(user_id)

        self.cur.execute("SELECT * FROM products WHERE user_id=?", (user_id,))
        p = self.cur.fetchone()
        total_buy = 0
        total_withdraw = 0

        for prod, rate in PRODUCT_TO_COIN.items():
            val = p[prod]
            if val >= 100:
                coins = val // 100
                total_buy += coins
                total_withdraw += coins
                self.cur.execute(
                    f"UPDATE products SET {prod} = {prod} - ? WHERE user_id=?",
                    (coins * 100, user_id)
                )

        if total_buy == 0:
            return False, "❌ Недостаточно продуктов для обмена"

        self.add_balance(user_id, total_buy, total_withdraw)
        return True, f"✅ Обмен успешен\n+{total_buy} покупок\n+{total_withdraw} вывода"

    # ---------- DAILY ----------
    def claim_daily(self, user_id: int):
        now = int(time.time())
        self.cur.execute("SELECT last_daily FROM users WHERE user_id=?", (user_id,))
        if now - self.cur.fetchone()["last_daily"] < 86400:
            return False, "❌ Уже получено"

        self.cur.execute(
            "UPDATE users SET buy_balance = buy_balance + ?, last_daily=? WHERE user_id=?",
            (DAILY_REWARD, now, user_id)
        )
        self.conn.commit()
        return True, f"✅ Получено {DAILY_REWARD} монет"

    # ---------- WITHDRAW ----------
    def has_withdraw_balance(self, user_id: int, amount: int):
        self.cur.execute("SELECT withdraw_balance FROM users WHERE user_id=?", (user_id,))
        return self.cur.fetchone()["withdraw_balance"] >= amount

    # ---------- REQUESTS ----------
    def create_request(self, user_id: int, req_type: str, amount: int, ton_address: Optional[str] = None):
        self.cur.execute(
            "INSERT INTO requests (user_id, type, amount, ton_address, status, created_at) VALUES (?, ?, ?, ?, 'pending', ?)",
            (user_id, req_type, amount, ton_address, int(time.time()))
        )
        self.conn.commit()
        return self.cur.lastrowid

    def approve_request(self, req_id: int):
        self.cur.execute("SELECT * FROM requests WHERE id=?", (req_id,))
        req = self.cur.fetchone()

        if not req or req["status"] != "pending":
            return False, "❌ Уже обработано"

        if req["type"] == "deposit":
            self.cur.execute(
                "UPDATE users SET buy_balance = buy_balance + ? WHERE user_id=?",
                (req["amount"] * 1000, req["user_id"])
            )
        else:
            self.cur.execute(
                "UPDATE users SET withdraw_balance = withdraw_balance - ? WHERE user_id=?",
                (req["amount"], req["user_id"])
            )

        self.cur.execute("UPDATE requests SET status='approved' WHERE id=?", (req_id,))
        self.conn.commit()
        return True, "✅ Одобрено"

    def reject_request(self, req_id: int):
        self.cur.execute("UPDATE requests SET status='rejected' WHERE id=?", (req_id,))
        self.conn.commit()
        return True, "❌ Отклонено"

    # ---------- TOP ----------
    def get_top(self, limit=5):
        self.cur.execute(
            "SELECT user_id, buy_balance + withdraw_balance AS total FROM users ORDER BY total DESC LIMIT ?",
            (limit,)
        )
        return self.cur.fetchall()
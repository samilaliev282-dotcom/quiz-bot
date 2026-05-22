import aiosqlite

DB_PATH = "quiz.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                total_score INTEGER DEFAULT 0,
                games_played INTEGER DEFAULT 0
            )
        """)
        await db.commit()


async def update_score(user_id: int, username: str, score: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO users (user_id, username, total_score, games_played)
            VALUES (?, ?, ?, 1)
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                total_score = total_score + excluded.total_score,
                games_played = games_played + 1
        """, (user_id, username, score))
        await db.commit()


async def get_leaderboard(limit: int = 10):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT username, total_score, games_played
            FROM users
            ORDER BY total_score DESC
            LIMIT ?
        """, (limit,)) as cursor:
            return await cursor.fetchall()


async def get_user_stats(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT username, total_score, games_played
            FROM users WHERE user_id = ?
        """, (user_id,)) as cursor:
            return await cursor.fetchone()

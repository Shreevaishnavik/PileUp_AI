import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://pileupai:pileupai@localhost:5432/pileupai")

async def migrate():
    engine = create_async_engine(DATABASE_URL)
    async with engine.begin() as conn:
        from sqlalchemy import text
        # Add columns (nullable first so it succeeds with existing rows)
        await conn.execute(text("ALTER TABLE shops ADD COLUMN IF NOT EXISTS username TEXT UNIQUE"))
        await conn.execute(text("ALTER TABLE shops ADD COLUMN IF NOT EXISTS password_hash TEXT"))
        
        # Populate existing rows with a placeholder username so we can set it to NOT NULL later if needed
        await conn.execute(text("UPDATE shops SET username = id::text, password_hash = 'PLACEHOLDER' WHERE username IS NULL"))
        
        # Alter columns
        await conn.execute(text("ALTER TABLE shops DROP COLUMN IF EXISTS clerk_user_id"))
        await permit_failure(conn, "ALTER TABLE shops DROP COLUMN IF EXISTS pos_api_key")
        
        # Remove owner_phone unique constraint and not null
        await permit_failure(conn, "ALTER TABLE shops ALTER COLUMN owner_phone DROP NOT NULL")
        await permit_failure(conn, "ALTER TABLE shops DROP CONSTRAINT IF EXISTS shops_owner_phone_key")
        await permit_failure(conn, "ALTER TABLE shops DROP CONSTRAINT IF EXISTS uq_shops_owner_phone")

async def permit_failure(conn, query):
    from sqlalchemy import text
    try:
        await conn.execute(text(query))
    except Exception as e:
        print(f"Failed query: {query}. Error: {e}")

if __name__ == "__main__":
    asyncio.run(migrate())
    print("Migration complete")

#!/bin/bash
set -e

# Wait for PostgreSQL to be ready (belt-and-suspenders on top of depends_on health check)
echo "Waiting for PostgreSQL..."
until pg_isready -h "${POSTGRES_HOST:-postgres}" -p "${POSTGRES_PORT:-5432}" -U "${POSTGRES_USER:-rag_user}" 2>/dev/null; do
  echo "PostgreSQL not ready — sleeping 2s"
  sleep 2
done
echo "PostgreSQL is ready."

# Run Alembic migrations (idempotent — safe to run on every startup)
echo "Running database migrations..."
alembic upgrade head
echo "Migrations complete."

# Seed a default admin user if the users table is empty
echo "Checking for seed user..."
python3 - <<'PYEOF'
import os, sys, asyncio
sys.path.insert(0, "/app/src")
os.environ.setdefault("DATABASE_URL", os.environ.get("DATABASE_URL", ""))

async def seed():
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy import text
    from app.config.settings import settings
    from app.auth.password import hash_password

    engine = create_async_engine(settings.database.url)
    async with engine.begin() as conn:
        result = await conn.execute(text("SELECT COUNT(*) FROM users"))
        count = result.scalar()
        if count == 0:
            email = os.environ.get("SEED_ADMIN_EMAIL", "admin@example.com")
            password = os.environ.get("SEED_ADMIN_PASSWORD", "Admin1234!")
            hashed = hash_password(password)
            await conn.execute(
                text(
                    "INSERT INTO users (email, hashed_password, full_name, role, is_active) "
                    "VALUES (:email, :pw, 'Admin', 'moderator', true)"
                ),
                {"email": email, "pw": hashed},
            )
            print(f"Seed user created: {email}")
        else:
            print("Users already exist, skipping seed.")
    await engine.dispose()

asyncio.run(seed())
PYEOF

# Execute the CMD passed to this container
exec "$@"

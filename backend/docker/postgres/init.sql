-- Bootstrap PostgreSQL extensions before Alembic runs migrations.
-- This file is executed once when the container is first created.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

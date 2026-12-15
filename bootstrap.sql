-- Applied once on a new Compose volume by the official PostgreSQL entrypoint.
\getenv web_password PORTAL_DB_PASSWORD
\getenv migration_password PORTAL_MIGRATION_PASSWORD
CREATE ROLE portal LOGIN PASSWORD :'web_password';
CREATE ROLE migrator LOGIN PASSWORD :'migration_password';
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO migrator;
GRANT USAGE ON SCHEMA public TO portal;
ALTER DEFAULT PRIVILEGES FOR ROLE migrator IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO portal;
ALTER DEFAULT PRIVILEGES FOR ROLE migrator IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO portal;

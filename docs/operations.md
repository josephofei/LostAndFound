# Private deployment and security

## Docker Compose

Use Docker with Compose v2 and the checked-in Dockerfile and compose.yaml. The Node stage builds React. The Python stage copies only runtime code and the bundle, runs Gunicorn as a non-root user and checks /healthz. Base images are pinned by digest. Update them deliberately when security fixes arrive.

For a new installation, store four independent, randomly generated 64-character hexadecimal secrets in a private file outside the build context or a managed secret store. Export them as PORTAL_SIGNING_KEY, PORTAL_DB_PASSWORD, PORTAL_BOOTSTRAP_PASSWORD and PORTAL_MIGRATION_PASSWORD. Use separate production credentials. Retain the database password across restarts. For a disposable local check only, generate these in your current shell.

```bash
export PORTAL_BOOTSTRAP_PASSWORD="$(openssl rand -hex 32)"
export PORTAL_MIGRATION_PASSWORD="$(openssl rand -hex 32)"
export PORTAL_SIGNING_KEY="$(openssl rand -hex 32)"
export PORTAL_DB_PASSWORD="$(openssl rand -hex 32)"
docker compose --env-file /dev/null config --quiet
docker compose --env-file /dev/null up --build -d --wait
docker compose --env-file /dev/null ps
curl -fsS http://127.0.0.1:8080/healthz
docker compose --env-file /dev/null exec -T web flask --app app cleanup
docker compose --env-file /dev/null down
```

Use the same project name and secret environment for each command. Plain down preserves named database and photos volumes. Losing credentials will require a database password recovery procedure. Do not print expanded Compose configuration. PORTAL_PORT overrides the loopback port. PORTAL_COMMUNITY, PORTAL_SHORT_NAME and PORTAL_DOMAIN supply branding.

PostgreSQL has no published port. Compose waits for database health, runs a single migration job and starts the web service after success. The web health check queries the schema revision. Stop writers before a schema upgrade. Snapshot PostgreSQL and /app/instance/uploads together, retain encrypted off-host backups and test restoration. Restore both backups and the matching application image for rollback. Use a host scheduler or systemd timer to execute the cleanup command daily with the same working directory and environment. Cleanup retires listings claimed at least 30 days ago, retains conversations and removes expired security state.

The HTTP endpoint is for local health and build verification. Real sessions require HTTPS. Terminate TLS with Caddy or another trusted reverse proxy, forward the original Host and scheme, restrict access to the private review group and verify secure cookies and CSRF before allowing traffic. Keep Gunicorn and PostgreSQL off public interfaces. Production requires PostgreSQL and an explicit signing secret. On a fresh database, bootstrap.sql creates separate non-superuser roles for migrations and web traffic. The web role can modify application rows but cannot create schema objects or change Alembic state. The bootstrap administrator credential stays in the database container. For existing volumes, have an administrator provision the roles and grants before migrating. Changing environment variables alone does not rotate stored PostgreSQL credentials. The existing render.yaml is historical reference only and does not build this client or provision upload storage.

## Security boundaries

- Student and administrator self-registration are closed in production across both HTML and API routes. No default login or bootstrap account ships in the image. A new production database has no users. Keep private until an audited provisioning process, email verification and account lifecycle policies are ready.
- Campus domain matching does not prove mailbox ownership. Local administrator setup requires a separate key. Email is off by default. Local recovery messages are suppressed.
- New passwords use Werkzeug hashes. Password changes verify the current password, enforce confirmation and length, throttle requests, and revoke account sessions and reset grants. Authentication and authorization are enforced on the server.
- JPEG and PNG uploads are decoded and re-encoded as JPEG using randomized names. Only authenticated users may retrieve listing photos. The limits are one still image, 5 MiB and 12 megapixels. Review content rights separately.
- Dependency and secret scans cover known patterns and published advisories. They do not establish complete security. Review proxy trust, SMTP delivery, deletion policy, recovery flows, log retention, browser accessibility and load before public use.

## Hosting estimate

For a small private demo, a [DigitalOcean Basic Droplet](https://www.digitalocean.com/pricing/droplets) with 2 GiB RAM, one CPU and 50 GiB disk is listed at $12/month. Run Compose, a TLS proxy and a host cleanup timer on one machine. Build off-host if memory is constrained. Budget separately for backups, domains, email, taxes and excess usage. This single-host design requires patching and has no failover.

[Render Free](https://render.com/docs/free) can serve a temporary preview for $0, with idle spin-down after 15 minutes, ephemeral file storage and a 30-day free PostgreSQL lifetime. It is unsuitable for durable uploads and accounts. No infrastructure has been provisioned.

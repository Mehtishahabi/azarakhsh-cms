# Backup & restore

What must be backed up: the **PostgreSQL database**, `MEDIA_ROOT` (public uploads) and
`PRIVATE_MEDIA_ROOT` (resumes). Static files are rebuilt with `collectstatic`.

## Backup

```bash
scripts/backup.sh /var/backups/horsheed
```

Creates `<dir>/<timestamp>/` with `db.dump` (pg_dump custom format), `media.tar.gz`, `private_media.tar.gz`
and `SHA256SUMS`; keeps the last 14 backups. Schedule daily, e.g.:

```cron
30 2 * * * cd /srv/horsheed/app && ./scripts/backup.sh /var/backups/horsheed >> /var/log/horsheed-backup.log 2>&1
15 3 * * * cd /srv/horsheed/app && ../venv/bin/python manage.py purge_personal_data >> /var/log/horsheed-purge.log 2>&1
```

Copy backups off-server (encrypted). `private_media.tar.gz` contains personal data — restrict access.
With Docker: `docker compose exec db pg_dump -U $DB_USER -Fc $DB_NAME > db.dump` and archive the `media` /
`private` volumes.

## Restore

```bash
scripts/restore.sh /var/backups/horsheed/20261027-023000
sudo systemctl restart horsheed
```

The script verifies checksums, asks for confirmation, restores the database (`pg_restore --clean`), extracts
media, and runs migrations. Test a restore on a staging server at least quarterly.

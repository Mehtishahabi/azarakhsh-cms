#!/usr/bin/env sh
# Backs up PostgreSQL + media + private media. Usage: scripts/backup.sh [backup_dir]
set -eu
. ./.env
DEST="${1:-./backups}/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$DEST"
PGPASSWORD="$DB_PASSWORD" pg_dump -h "${DB_HOST:-localhost}" -p "${DB_PORT:-5432}" -U "$DB_USER" -Fc "$DB_NAME" > "$DEST/db.dump"
tar -czf "$DEST/media.tar.gz" -C "${MEDIA_ROOT:-./media}" .
tar -czf "$DEST/private_media.tar.gz" -C "${PRIVATE_MEDIA_ROOT:-./private_media}" .
sha256sum "$DEST"/* > "$DEST/SHA256SUMS"
echo "Backup written to $DEST"
# Retention: keep the last 14 backups
ls -1dt "$(dirname "$DEST")"/*/ 2>/dev/null | tail -n +15 | xargs -r rm -rf

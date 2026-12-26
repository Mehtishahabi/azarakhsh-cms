#!/usr/bin/env sh
# Restores a backup created by backup.sh. Usage: scripts/restore.sh backups/20260101-020000
set -eu
SRC="$1"
. ./.env
(cd "$SRC" && sha256sum -c SHA256SUMS)
echo "This will OVERWRITE database $DB_NAME and media files. Type 'yes' to continue:"; read -r ok; [ "$ok" = "yes" ] || exit 1
PGPASSWORD="$DB_PASSWORD" pg_restore -h "${DB_HOST:-localhost}" -p "${DB_PORT:-5432}" -U "$DB_USER" -d "$DB_NAME" --clean --if-exists "$SRC/db.dump"
mkdir -p "${MEDIA_ROOT:-./media}" "${PRIVATE_MEDIA_ROOT:-./private_media}"
tar -xzf "$SRC/media.tar.gz" -C "${MEDIA_ROOT:-./media}"
tar -xzf "$SRC/private_media.tar.gz" -C "${PRIVATE_MEDIA_ROOT:-./private_media}"
python manage.py migrate --noinput
echo "Restore complete."

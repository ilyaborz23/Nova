#!/bin/bash
# One backup run (Railway starts it on the cron schedule in railway.json, then it exits).
# Needs: MYSQLHOST MYSQLPORT MYSQLUSER MYSQLPASSWORD MYSQLDATABASE (from the MySQL service),
#        R2_ENDPOINT R2_ACCESS_KEY_ID R2_SECRET_ACCESS_KEY R2_BUCKET, BACKUP_PASSWORD (encrypts the file),
#        KEEP_DAYS (default 30).
set -euo pipefail

name="novadb-$(date -u +%Y-%m-%d_%H%M).sql.gz.enc"
file="/tmp/$name"

echo "Dumping ${MYSQLDATABASE} from ${MYSQLHOST}..."
# --single-transaction: a consistent copy without locking the live tables
MYSQL_PWD="$MYSQLPASSWORD" mysqldump -h "$MYSQLHOST" -P "${MYSQLPORT:-3306}" -u "$MYSQLUSER" \
  --single-transaction --routines --triggers --no-tablespaces --set-gtid-purged=OFF "$MYSQLDATABASE" \
  | gzip -9 \
  | openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass env:BACKUP_PASSWORD -out "$file"

size=$(stat -c %s "$file")
if [ "$size" -lt 1000 ]; then
  echo "The backup is only $size bytes: something went wrong, not uploading." >&2
  exit 1
fi

export RCLONE_CONFIG_R2_TYPE=s3 RCLONE_CONFIG_R2_PROVIDER=Cloudflare \
       RCLONE_CONFIG_R2_ACCESS_KEY_ID="$R2_ACCESS_KEY_ID" RCLONE_CONFIG_R2_SECRET_ACCESS_KEY="$R2_SECRET_ACCESS_KEY" \
       RCLONE_CONFIG_R2_ENDPOINT="$R2_ENDPOINT" RCLONE_CONFIG_R2_NO_CHECK_BUCKET=true
target="${R2_REMOTE:-r2:$R2_BUCKET}"

echo "Uploading $name ($size bytes)..."
rclone copyto "$file" "$target/$name"
rm -f "$file"

echo "Deleting backups older than ${KEEP_DAYS:-30} days..."
rclone delete "$target" --min-age "${KEEP_DAYS:-30}d" --include "novadb-*.sql.gz.enc"

echo "Done. Backups now:"
rclone lsl "$target" --include "novadb-*.sql.gz.enc"

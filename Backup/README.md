# Nightly database backup

A Railway cron service (root directory `/Backup`). Every night at 01:00 UTC it dumps NovaDB,
compresses and encrypts the file (AES-256, `BACKUP_PASSWORD`) and uploads it to the Cloudflare R2
bucket. Backups older than `KEEP_DAYS` (30) are deleted.

## Restore

1. Download a file `novadb-YYYY-MM-DD_HHMM.sql.gz.enc` from the R2 bucket (Cloudflare dashboard → R2 → nova-backups).
2. Decrypt and unpack (asks for BACKUP_PASSWORD):

       openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in novadb-....sql.gz.enc | gunzip > novadb.sql

3. Load it into a database (a new empty one first, to check it):

       mysql -u root -p NovaDB < novadb.sql

Keep BACKUP_PASSWORD somewhere safe outside Railway too: without it the backups cannot be opened.

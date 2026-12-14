# Nightly database backup: mysqldump -> gzip -> encrypt -> Cloudflare R2 (S3 API) via rclone.
FROM rclone/rclone:1 AS rclone
FROM mysql:9
COPY --from=rclone /usr/local/bin/rclone /usr/local/bin/rclone
COPY backup.sh /backup.sh
RUN chmod +x /backup.sh
# The mysql image starts a database server by default: this container only runs the backup and exits
ENTRYPOINT []
CMD ["/backup.sh"]

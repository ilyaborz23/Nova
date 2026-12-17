USE `NovaDB`;

CREATE TABLE IF NOT EXISTS rate_limits (
    bucket BINARY(32) PRIMARY KEY,
    hits JSON NOT NULL,
    expires_at DOUBLE NOT NULL,
    INDEX (expires_at)
) ENGINE=InnoDB;

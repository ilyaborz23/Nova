-- Two-factor login: run once on an existing NovaDB (a fresh import of NovaDb.sql already has these)
--   mysql -u root -p < Database/migrations/003_two_factor.sql
USE `NovaDB`;

ALTER TABLE `owners`
  ADD COLUMN `totp_secret` varchar(255) DEFAULT NULL AFTER `is_admin`,
  ADD COLUMN `totp_enabled` tinyint(1) NOT NULL DEFAULT 0 AFTER `totp_secret`,
  ADD COLUMN `totp_last_step` bigint DEFAULT NULL AFTER `totp_enabled`;

CREATE TABLE `recovery_codes` (
  `id` int NOT NULL AUTO_INCREMENT,
  `owner_id` int NOT NULL,
  `code_hash` char(64) NOT NULL,
  `used_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_recovery_owner` (`owner_id`),
  CONSTRAINT `fk_recovery_owner` FOREIGN KEY (`owner_id`) REFERENCES `owners` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

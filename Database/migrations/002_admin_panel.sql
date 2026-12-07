-- Admin panel: run once on an existing NovaDB (a fresh import of NovaDb.sql already has these columns)
--   mysql -u root -p < Database/migrations/002_admin_panel.sql
USE `NovaDB`;

ALTER TABLE `owners`
  ADD COLUMN `is_admin` tinyint(1) NOT NULL DEFAULT 0 AFTER `password_hash`;

ALTER TABLE `businesses`
  ADD COLUMN `is_active` tinyint(1) NOT NULL DEFAULT 1 AFTER `avatar_version`;

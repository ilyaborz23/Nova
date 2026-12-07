-- Human handoff: run once on an existing NovaDB (a fresh import of NovaDb.sql already has these columns)
--   mysql -u root -p < Database/migrations/001_human_handoff.sql
USE `NovaDB`;

ALTER TABLE `conversations`
  ADD COLUMN `mode` enum('bot','human') NOT NULL DEFAULT 'bot' AFTER `title`,
  ADD COLUMN `needs_human` tinyint(1) NOT NULL DEFAULT 0 AFTER `mode`,
  ADD COLUMN `human_since` datetime DEFAULT NULL AFTER `needs_human`;

ALTER TABLE `messages`
  MODIFY COLUMN `role` enum('user','assistant','owner') NOT NULL;

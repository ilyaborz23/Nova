-- The chat's welcome screen: a tagline under the name and up to 3 quick-reply buttons.
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has these columns)
--   mysql -u root -p < Database/migrations/007_widget_welcome.sql
USE `NovaDB`;

ALTER TABLE `businesses`
  ADD COLUMN `tagline` varchar(100) DEFAULT NULL AFTER `bot_name`,
  ADD COLUMN `quick_replies` text AFTER `tagline`;

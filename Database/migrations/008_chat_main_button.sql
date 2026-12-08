-- The chat's main button: always shown above the message box (e.g. "Book online" -> https://...)
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has these columns)
--   mysql -u root -p < Database/migrations/008_chat_main_button.sql
USE `NovaDB`;

ALTER TABLE `businesses`
  ADD COLUMN `cta_label` varchar(60) DEFAULT NULL AFTER `quick_replies`,
  ADD COLUMN `cta_url` varchar(500) DEFAULT NULL AFTER `cta_label`;

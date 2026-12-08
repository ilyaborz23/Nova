-- New businesses start in Israel time (most Nova customers are in Israel); the owner can change it in the settings.
-- Businesses still on the old default (UTC) move to Israel time as well.
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has this default)
--   mysql -u root -p < Database/migrations/010_israel_timezone.sql
USE `NovaDB`;

ALTER TABLE `businesses`
  ALTER COLUMN `timezone` SET DEFAULT 'Asia/Jerusalem';

UPDATE `businesses` SET `timezone` = 'Asia/Jerusalem' WHERE `timezone` = 'UTC';

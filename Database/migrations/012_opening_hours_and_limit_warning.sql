-- 1) Booking hours by weekday, as JSON: {"enabled": true, "days": {"sun": ["09:00", "18:00"], ..., "sat": null}}
--    (null = closed that day). When enabled, the bot books only inside them; the free-text `working_hours` stays.
-- 2) The month ('2026-12') the owner was last emailed that 80% of the monthly chats are used.
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has these columns)
--   mysql -u root -p < Database/migrations/012_opening_hours_and_limit_warning.sql
USE `NovaDB`;

ALTER TABLE `businesses`
  ADD COLUMN `opening_hours` varchar(600) DEFAULT NULL AFTER `working_hours`,
  ADD COLUMN `limit_warned_month` char(7) DEFAULT NULL AFTER `limit_notified_month`;

-- 1) A booking keeps its end time, so two bookings can never overlap (not only start at the same minute).
--    Bookings made before this have no length: they count as 60 minutes, the bot's default.
-- 2) Chat limits: new customer chats per calendar month for each business (NULL = the server's
--    MONTHLY_CHAT_LIMIT, 300 by default), and the month the owner was last emailed about reaching it.
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has these columns)
--   mysql -u root -p < Database/migrations/011_booking_end_and_limits.sql
USE `NovaDB`;

ALTER TABLE `bookings`
  ADD COLUMN `ends_at` datetime DEFAULT NULL AFTER `starts_at`;

UPDATE `bookings` SET `ends_at` = `starts_at` + INTERVAL 60 MINUTE WHERE `ends_at` IS NULL;

ALTER TABLE `bookings`
  MODIFY COLUMN `ends_at` datetime NOT NULL;

ALTER TABLE `businesses`
  ADD COLUMN `monthly_chat_limit` int DEFAULT NULL AFTER `is_active`,
  ADD COLUMN `limit_notified_month` char(7) DEFAULT NULL AFTER `monthly_chat_limit`;

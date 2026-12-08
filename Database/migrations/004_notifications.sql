-- Owner notifications (email / WhatsApp): run once on an existing NovaDB
-- (a fresh import of NovaDb.sql already has these columns)
--   mysql -u root -p < Database/migrations/004_notifications.sql
USE `NovaDB`;

ALTER TABLE `businesses`
  ADD COLUMN `notify_email` varchar(255) DEFAULT NULL AFTER `is_active`,
  ADD COLUMN `notify_whatsapp` varchar(20) DEFAULT NULL AFTER `notify_email`,
  ADD COLUMN `notify_language` enum('en','he','ru') NOT NULL DEFAULT 'en' AFTER `notify_whatsapp`,
  ADD COLUMN `notify_leads` tinyint(1) NOT NULL DEFAULT 1 AFTER `notify_language`,
  ADD COLUMN `notify_bookings` tinyint(1) NOT NULL DEFAULT 1 AFTER `notify_leads`,
  ADD COLUMN `notify_handoff` tinyint(1) NOT NULL DEFAULT 1 AFTER `notify_bookings`;

-- Existing businesses get notifications at the owner's login email, in the chat's language
UPDATE `businesses` b JOIN `owners` o ON o.id = b.owner_id
SET b.notify_email = o.email, b.notify_language = b.widget_language;

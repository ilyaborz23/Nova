-- Integrations (Google Calendar, webhook to a CRM): run once on an existing NovaDB
-- (a fresh import of NovaDb.sql already has these)
--   mysql -u root -p < Database/migrations/005_integrations.sql
USE `NovaDB`;

CREATE TABLE `integrations` (
  `id` int NOT NULL AUTO_INCREMENT,
  `business_id` int NOT NULL,
  `provider` enum('google_calendar','webhook') NOT NULL,
  `account` varchar(500) DEFAULT NULL,
  `secret` text,
  `last_error` varchar(500) DEFAULT NULL,
  `last_error_at` datetime DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_integrations_business_provider` (`business_id`, `provider`),
  CONSTRAINT `fk_integrations_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE `bookings`
  ADD COLUMN `calendar_event_id` varchar(255) DEFAULT NULL AFTER `status`;

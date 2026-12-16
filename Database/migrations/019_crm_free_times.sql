-- "Free times from your CRM": the address Nova asks for the busy times before it books.
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has it)
--   mysql -u root -p < Database/migrations/019_crm_free_times.sql
USE `NovaDB`;

ALTER TABLE `integrations` MODIFY COLUMN `provider` enum('google_calendar','webhook','availability') NOT NULL;

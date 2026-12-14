-- The inbox: every conversation gets a status the owner sets (new / interested / customer / not relevant)
-- and the team's own notes about the customer. A lead or a booking from the bot moves a new chat to "interested".
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has it)
--   mysql -u root -p < Database/migrations/016_inbox.sql
USE `NovaDB`;

ALTER TABLE `conversations`
  ADD COLUMN `status` enum('new','interested','customer','irrelevant') NOT NULL DEFAULT 'new' AFTER `human_since`,
  ADD COLUMN `notes` text DEFAULT NULL AFTER `status`;

UPDATE `conversations` c SET c.`status` = 'interested'
WHERE EXISTS (SELECT 1 FROM `leads` l WHERE l.`conversation_id` = c.`id`)
   OR EXISTS (SELECT 1 FROM `bookings` b WHERE b.`conversation_id` = c.`id`);

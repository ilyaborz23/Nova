-- Plans: social (199 ₪, no chat on a website), start (249 ₪), business (449 ₪, 1000 chats), shop (749 ₪, products).
-- `trial_ends_at` (UTC): a new business tries everything for 14 days. `monthly_chat_limit` stays the admin's own
-- limit for one business; NULL = the plan's.
-- Businesses that exist already get the shop plan, so nothing they use now is switched off.
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has it)
--   mysql -u root -p < Database/migrations/015_plans.sql
USE `NovaDB`;

ALTER TABLE `businesses`
  ADD COLUMN `plan` enum('social','start','business','shop') NOT NULL DEFAULT 'start' AFTER `is_active`,
  ADD COLUMN `trial_ends_at` datetime DEFAULT NULL AFTER `plan`;

UPDATE `businesses` SET `plan` = 'shop';

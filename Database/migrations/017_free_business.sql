-- A business that does not pay (Nova's own chat, a friend, a partner): it keeps its plan and everything in it,
-- but the admin panel leaves it out of what the plans bring in a month.
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has it)
--   mysql -u root -p < Database/migrations/017_free_business.sql
USE `NovaDB`;

ALTER TABLE `businesses`
  ADD COLUMN `is_free` tinyint(1) NOT NULL DEFAULT 0 AFTER `trial_ends_at`;

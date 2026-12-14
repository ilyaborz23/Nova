-- Currency conversion in the chat: the products' prices can be shown in another currency, converted at the
-- day's exchange rate (about), with the store's own price next to it. '' = as in the store (no conversion).
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has it)
--   mysql -u root -p < Database/migrations/014_display_currency.sql
USE `NovaDB`;

ALTER TABLE `businesses`
  ADD COLUMN `display_currency` char(3) NOT NULL DEFAULT '' AFTER `currency`;

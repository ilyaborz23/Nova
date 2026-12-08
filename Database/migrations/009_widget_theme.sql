-- The chat's colors and shape: {"chat_bg": "#f6f6fb", "bubble": "#ffffff", "radius": "round", "position": "right"}
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has this column)
--   mysql -u root -p < Database/migrations/009_widget_theme.sql
USE `NovaDB`;

ALTER TABLE `businesses`
  ADD COLUMN `widget_theme` varchar(500) DEFAULT NULL AFTER `brand_color`;

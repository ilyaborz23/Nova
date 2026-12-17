-- Products from any online store, read from its product pages in the background.
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has it)
--   mysql -u root -p < Database/migrations/020_store_import.sql
USE `NovaDB`;

ALTER TABLE `businesses`
  MODIFY COLUMN `shop_url` varchar(1000) DEFAULT NULL,
  MODIFY COLUMN `shop_platform` enum('shopify','woocommerce','site') DEFAULT NULL;

ALTER TABLE `products` MODIFY COLUMN `source` enum('csv','shopify','woocommerce','site') NOT NULL DEFAULT 'csv';

CREATE TABLE `store_imports` (
  `id` int NOT NULL AUTO_INCREMENT,
  `business_id` int NOT NULL,
  -- The store's address, or its category pages separated by spaces
  `url` varchar(1000) NOT NULL,
  `status` enum('running','done','failed','cancelled') NOT NULL DEFAULT 'running',
  `pages_done` int NOT NULL DEFAULT 0,
  `pages_total` int NOT NULL DEFAULT 0,
  `found` int NOT NULL DEFAULT 0,
  `result` text,
  `error` varchar(500) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  -- A running import reports here every few seconds: an old time = it was cut by a server restart
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `finished_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_store_imports_business` (`business_id`, `id`),
  CONSTRAINT `fk_store_imports_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

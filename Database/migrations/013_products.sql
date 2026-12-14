-- Products: the bot finds them, shows them as cards in the chat and (on a Shopify store) adds them to the cart.
-- 1) businesses: whether the bot takes bookings at all (a shop may not), the online store (address and platform),
--    the currency.
-- 2) products: the business's catalog, from a CSV file or imported from its store (Shopify / WooCommerce).
-- 3) messages.cards: what an assistant message shows besides its text (product cards, answer buttons), as JSON.
-- Run once on an existing NovaDB (a fresh import of NovaDb.sql already has all of this)
--   mysql -u root -p < Database/migrations/013_products.sql
USE `NovaDB`;

ALTER TABLE `businesses`
  ADD COLUMN `bookings_enabled` tinyint(1) NOT NULL DEFAULT 1 AFTER `opening_hours`,
  ADD COLUMN `shop_url` varchar(500) DEFAULT NULL AFTER `bookings_enabled`,
  ADD COLUMN `shop_platform` enum('shopify','woocommerce') DEFAULT NULL AFTER `shop_url`,
  ADD COLUMN `currency` char(3) NOT NULL DEFAULT 'ILS' AFTER `shop_platform`;

CREATE TABLE `products` (
  `id` int NOT NULL AUTO_INCREMENT,
  `business_id` int NOT NULL,
  `source` enum('csv','shopify','woocommerce') NOT NULL DEFAULT 'csv',
  -- The product's id in the shop (Shopify / WooCommerce product id, or the "id" column of the CSV)
  `external_id` varchar(64) DEFAULT NULL,
  `title` varchar(255) NOT NULL,
  `description` text,
  `category` varchar(150) DEFAULT NULL,
  `price` decimal(10,2) DEFAULT NULL,
  -- The old price, shown crossed out
  `compare_price` decimal(10,2) DEFAULT NULL,
  `url` varchar(1000) DEFAULT NULL,
  -- Any other store: a link on the store's site that adds this product to its cart (from the CSV)
  `cart_url` varchar(1000) DEFAULT NULL,
  -- JSON list of https image addresses (the shop's own, not copied to Nova)
  `images` text,
  -- JSON list of what goes into the cart: sizes/colors [{"id": "4410...", "title": "S", "price": 959.94,
  -- "available": true}], or one item without a title
  `variants` text,
  `in_stock` tinyint(1) NOT NULL DEFAULT 1,
  `rating` decimal(2,1) DEFAULT NULL,
  `rating_count` int DEFAULT NULL,
  -- Gemini embedding of the product's text (float32 array), for finding products by meaning
  `embedding` blob,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_products_external` (`business_id`, `external_id`),
  CONSTRAINT `fk_products_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE `messages`
  ADD COLUMN `cards` text DEFAULT NULL AFTER `content`;

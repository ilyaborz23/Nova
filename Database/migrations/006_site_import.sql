-- "Learn from your website": run once on an existing NovaDB (a fresh import of NovaDb.sql already has it)
--   mysql -u root -p < Database/migrations/006_site_import.sql
USE `NovaDB`;

CREATE TABLE `site_imports` (
  `id` int NOT NULL AUTO_INCREMENT,
  `business_id` int NOT NULL,
  `url` varchar(500) NOT NULL,
  -- From the sign-up wizard: "What are you looking for?" (optional)
  `goal` varchar(500) DEFAULT NULL,
  `status` enum('running','done','failed') NOT NULL DEFAULT 'running',
  `step` enum('reading','learning','saving','done') NOT NULL DEFAULT 'reading',
  `progress` tinyint NOT NULL DEFAULT 0,
  `pages` int NOT NULL DEFAULT 0,
  `result` text,
  `error` varchar(500) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `finished_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_site_imports_business` (`business_id`, `created_at`),
  CONSTRAINT `fk_site_imports_business` FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

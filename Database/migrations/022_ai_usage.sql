USE `NovaDB`;

CREATE TABLE IF NOT EXISTS ai_usage (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  business_id INT NULL,
  answer_id CHAR(32) NULL,
  operation VARCHAR(32) NOT NULL,
  model VARCHAR(128) NOT NULL,
  input_tokens INT UNSIGNED NULL,
  cached_tokens INT UNSIGNED NOT NULL,
  output_tokens INT UNSIGNED NOT NULL,
  thinking_tokens INT UNSIGNED NOT NULL,
  cost_usd DECIMAL(18,9) NULL,
  recorded_at DATETIME(6) NOT NULL,
  INDEX (recorded_at, business_id),
  INDEX (answer_id),
  FOREIGN KEY (business_id) REFERENCES businesses(id) ON DELETE CASCADE
) ENGINE=InnoDB;

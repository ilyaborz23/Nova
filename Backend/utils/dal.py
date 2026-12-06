import mysql.connector
from utils.app_config import AppConfig


class DAL:
    """Data Access Layer - the only place that talks to MySQL."""

    def __init__(self):
        self.connection = mysql.connector.connect(
            host=AppConfig.mysql_host,
            port=AppConfig.mysql_port,
            user=AppConfig.mysql_user,
            password=AppConfig.mysql_password,
            database=AppConfig.mysql_database,
            autocommit=True,
        )

    def get_table(self, sql, params=None):
        with self.connection.cursor(dictionary=True) as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()

    def get_scalar(self, sql, params=None):
        with self.connection.cursor(dictionary=True) as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()

    def execute(self, sql, params=None):
        with self.connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.lastrowid

    def close(self):
        self.connection.close()

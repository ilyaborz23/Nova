import threading
from contextlib import contextmanager
import mysql.connector
from mysql.connector import pooling
from fastapi import HTTPException
from utils.app_config import AppConfig


def _settings():
    return dict(
        host=AppConfig.mysql_host,
        port=AppConfig.mysql_port,
        user=AppConfig.mysql_user,
        password=AppConfig.mysql_password,
        database=AppConfig.mysql_database,
        autocommit=True,
    )


class _Pool:
    """Open MySQL connections shared by all requests of this process.

    Opening a connection costs a network round trip and a login, and the chat widget asks for
    updates every few seconds, so connections are reused instead. mysql-connector's own pool
    fails at once when every connection is busy: the semaphore makes a request wait for a free
    one instead, up to `mysql_pool_wait` seconds (then 503).
    """

    def __init__(self):
        self.lock = threading.Lock()
        self.pool = None
        self.free = threading.BoundedSemaphore(AppConfig.mysql_pool_size)

    def get(self):
        if not self.free.acquire(timeout=AppConfig.mysql_pool_wait):
            raise HTTPException(status_code=503, detail="The server is busy. Please try again in a moment.")
        try:
            with self.lock:
                if self.pool is None:  # created on first use, so scripts that never query need no database
                    self.pool = pooling.MySQLConnectionPool(
                        pool_name="nova", pool_size=AppConfig.mysql_pool_size, **_settings()
                    )
            # The pool checks the connection is still alive and reconnects if the server closed it
            return self.pool.get_connection()
        except Exception:
            self.free.release()
            raise

    def put(self, connection):
        try:
            connection.close()  # back to the pool; its session is reset (an open transaction is rolled back)
        finally:
            self.free.release()


_pool = _Pool()


class DAL:
    """Data Access Layer - the only place that talks to MySQL.

    `pooled=False` opens a connection of its own: for long background jobs (learning a site),
    so they do not keep one of the pool's connections for minutes.
    """

    def __init__(self, pooled=True):
        self.pooled = pooled
        self.connection = _pool.get() if pooled else mysql.connector.connect(**_settings())

    def get_table(self, sql, params=None):
        with self.connection.cursor(dictionary=True) as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()

    def get_scalar(self, sql, params=None):
        with self.connection.cursor(dictionary=True) as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()

    def execute(self, sql, params=None):
        """Runs INSERT/UPDATE/DELETE. Returns the new row id (INSERT) or the affected row count."""
        with self.connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.lastrowid or cursor.rowcount

    def execute_many(self, sql, rows):
        with self.connection.cursor() as cursor:
            cursor.executemany(sql, rows)

    @contextmanager
    def transaction(self):
        """Everything inside is saved together on success, or not at all if it raises.
        Row locks taken inside (SELECT ... FOR UPDATE) are held until the end."""
        self.connection.start_transaction()
        try:
            yield
        except BaseException:
            self.connection.rollback()
            raise
        self.connection.commit()

    def close(self):
        if self.connection is None:
            return
        connection, self.connection = self.connection, None
        if self.pooled:
            _pool.put(connection)
        else:
            connection.close()


def get_dal():
    """FastAPI dependency: a connection from the pool for one request, given back at the end."""
    dal = DAL()
    try:
        yield dal
    finally:
        dal.close()

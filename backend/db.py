import psycopg2
from psycopg2 import pool
import psycopg2.extras

DB_CONFIG = {
    "host": "localhost",
    "port": 5433,
    "dbname": "bcp_proyecto_final_bdd1",
    "user": "postgres",
    "password": "postgres",
}

class Database:
    _pool = None

    def __init__(self):
        if Database._pool is None:
            Database._pool = pool.SimpleConnectionPool(
                1, 10,
                **DB_CONFIG
            )

    def conn(self):
        return Database._pool.getconn()

    def release(self, conn):
        Database._pool.putconn(conn)

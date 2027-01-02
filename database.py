import sqlite3


class Database:
    def __init__(self):
        self.db_name = "progress.db"
        self.progress_table_name = "progress"
        self.misc_table_name = "misc"
        self.connection = sqlite3.connect(self.db_name)
        self.cursor = self.connection.cursor()

        self._ensure_table_exist(self.progress_table_name)
        self._ensure_table_exist(self.misc_table_name)

    def _ensure_table_exist(self, table_name: str) -> None:
        try:
            self.cursor.execute(f"SELECT * FROM {table_name}")
        except sqlite3.OperationalError as e:
            if str(e) == f"no such table: {table_name}":
                try:
                    query = (
                        f"CREATE TABLE {self.progress_table_name}(book, timestamp, chapter)"
                        if table_name == self.progress_table_name
                        else f"CREATE TABLE {self.misc_table_name}(property, value)"
                    )
                    self.cursor.execute(query)
                    self.connection.commit()
                except Exception as e:
                    raise RuntimeError("Failed to create database!") from e
            else:
                raise e

    def execute_query(self, query: str, commit: bool = False) -> list:
        try:
            response = self.cursor.execute(query)
            if commit:
                self.connection.commit()
            return response.fetchall()
        except Exception as e:
            raise RuntimeError("Failed to check book record!") from e

    def close_connection(self) -> None:
        self.connection.close()


DATABASE = Database()

import sqlite3


class ProgressSaver:
    def __init__(self):
        self._db_name = "progress.db"
        self._table_name = "progress"
        self._connection = sqlite3.connect(self._db_name)
        self._cursor = self._connection.cursor()

        self._ensure_table_exist()

    def _ensure_table_exist(self):
        try:
            response = self._cursor.execute(f"SELECT * FROM {self._table_name}")
            response.fetchone()
        except sqlite3.OperationalError as e:
            if str(e) == f"no such table: {self._table_name}":
                try:
                    response = self._cursor.execute(f"CREATE TABLE {self._table_name}(book, timestamp, chapter)")
                    self._connection.commit()
                except Exception as e:
                    raise RuntimeError("Failed to create database!") from e
            else:
                raise e

    def check_book_record(self, book):
        try:
            response = self._cursor.execute(
                f"SELECT * FROM {self._table_name} WHERE book = '{book}'"
            )
            return response.fetchone()
        except Exception as e:
            raise RuntimeError("Failed to check book record!") from e

    def save_book_progress(self, book, timestamp, chapter):
        book_record_exist = self.check_book_record(book)
        if book_record_exist:
            try:
                self._cursor.execute(f"UPDATE progress SET chapter = '{chapter}' WHERE book = '{book}'")
                self._cursor.execute(f"UPDATE progress SET timestamp = '{timestamp}' WHERE book = '{book}'")
                self._connection.commit()
            except Exception as e:
                raise Exception("Failed to update book record!") from e

            return

        try:
            self._cursor.execute(f"INSERT INTO {self._table_name} VALUES ('{book}', '{timestamp}', '{chapter}')")
            self._connection.commit()
        except Exception as e:
            raise RuntimeError("Failed to save progress!") from e

    def delete_book_progress(self, book):
        try:
            self._cursor.execute(f"DELETE FROM {self._table_name} WHERE book = '{book}'")
            self._connection.commit()
        except Exception as e:
            raise RuntimeError("Failed to delete progress!") from e

    def close_connection(self):
        self._connection.close()

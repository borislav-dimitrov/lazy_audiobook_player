from database import DATABASE


class ProgressSaver:
    def check_book_record(self, book: str) -> list:
        try:
            result = DATABASE.execute_query(f"SELECT * FROM {DATABASE.progress_table_name} WHERE book = '{book}'")
            return result[0] if result else []
        except Exception as e:
            raise RuntimeError("Failed to check book record!") from e

    def save_book_progress(self, book, timestamp, chapter):
        if self.check_book_record(book):
            try:
                DATABASE.execute_query(
                    f"UPDATE {DATABASE.progress_table_name} SET chapter = '{chapter}' WHERE book = '{book}'",
                    commit=True
                )
                DATABASE.execute_query(
                    f"UPDATE {DATABASE.progress_table_name} SET timestamp = '{timestamp}' WHERE book = '{book}'",
                    commit=True
                )
            except Exception as e:
                raise Exception("Failed to update book record!") from e
            return

        try:
            DATABASE.execute_query(
                f"INSERT INTO {DATABASE.progress_table_name} VALUES ('{book}', '{timestamp}', '{chapter}')",
                commit=True
            )
        except Exception as e:
            raise RuntimeError("Failed to save progress!") from e

    def delete_book_progress(self, book):
        try:
            DATABASE.execute_query(f"DELETE FROM {DATABASE.progress_table_name} WHERE book = '{book}'", commit=True)
        except Exception as e:
            raise RuntimeError("Failed to delete progress!") from e

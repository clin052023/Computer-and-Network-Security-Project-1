'''
 -----------------------------------
|       test_file_sharing.py        |
|               ---                 |
|         Unit Test Cases           |
 -----------------------------------

Unit test cases for file sharing to run separately from the main application.
'''

import sqlite3
import tempfile
import unittest
from pathlib import Path

from database_files import db_operations


class FileSharingPermissionsTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.previous_upload_dir = db_operations.UPLOAD_DIR
        self.previous_download_dir = db_operations.DOWNLOAD_DIR
        db_operations.UPLOAD_DIR = root / "uploads"
        db_operations.DOWNLOAD_DIR = root / "downloads"

        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        db_operations.create_db(self.conn)

        for username in ("owner", "recipient", "other"):
            db_operations.create_user_account(self.conn, username, "test-hash")

        source_path = root / "sample.pdf"
        source_path.write_bytes(b"test file contents")
        self.file_uuid = db_operations.upload_file(
            self.conn, "owner", source_path, source_path.name
        )
        self.stored_path = db_operations.UPLOAD_DIR / self.file_uuid

    def tearDown(self):
        self.conn.close()
        db_operations.UPLOAD_DIR = self.previous_upload_dir
        db_operations.DOWNLOAD_DIR = self.previous_download_dir
        self.temp_dir.cleanup()

    def test_only_owner_can_share_and_revoke_access(self):
        self.assertFalse(
            db_operations.share_file(
                self.conn, "other", self.file_uuid, "recipient"
            )
        )
        self.assertTrue(
            db_operations.share_file(
                self.conn, "owner", self.file_uuid, "recipient"
            )
        )
        self.assertFalse(
            db_operations.share_file(
                self.conn, "owner", self.file_uuid, "recipient"
            )
        )
        self.assertTrue(
            db_operations.check_file_download_access(
                self.conn, self.file_uuid, "recipient"
            )
        )
        self.assertFalse(
            db_operations.check_file_download_access(
                self.conn, self.file_uuid, "other"
            )
        )

        self.assertFalse(
            db_operations.unshare_file_user(
                self.conn, "other", self.file_uuid, "recipient"
            )
        )
        self.assertTrue(
            db_operations.check_file_download_access(
                self.conn, self.file_uuid, "recipient"
            )
        )
        self.assertTrue(
            db_operations.unshare_file_user(
                self.conn, "owner", self.file_uuid, "recipient"
            )
        )
        self.assertFalse(
            db_operations.check_file_download_access(
                self.conn, self.file_uuid, "recipient"
            )
        )

    def test_only_owner_can_delete_file(self):
        self.assertTrue(
            db_operations.share_file(
                self.conn, "owner", self.file_uuid, "recipient"
            )
        )

        self.assertFalse(
            db_operations.delete_file(self.conn, self.file_uuid, "recipient")
        )
        self.assertTrue(self.stored_path.is_file())
        self.assertTrue(db_operations.check_file_exists(self.conn, self.file_uuid))

        self.assertTrue(
            db_operations.delete_file(self.conn, self.file_uuid, "owner")
        )
        self.assertFalse(self.stored_path.exists())
        self.assertFalse(db_operations.check_file_exists(self.conn, self.file_uuid))
        self.assertFalse(
            db_operations.check_file_download_access(
                self.conn, self.file_uuid, "recipient"
            )
        )


if __name__ == "__main__":
    unittest.main()

"""
Unit tests for the Library Management System.

Imports LibraryError and LibraryService from src.services to test core library operations,
and JSONStorage and StorageError from src.storage for persistence and error handling.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.services import LibraryError, LibraryService
from src.storage import JSONStorage, StorageError


class TestLibrarySystem(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_library.json"
        self.storage = JSONStorage(str(self.db_path))
        self.service = LibraryService(self.storage)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_full_workflow_and_polymorphic_fines(self) -> None:
        self.service.add_member("MEM-01", "Riya", "riya@edu.in")
        self.service.add_resource("BK-01", "Clean Code", "Robert Martin", "PhysicalBook")
        self.service.add_resource("DIG-01", "Python Cookbook", "David Beazley", "DigitalResource")
        self.service.add_resource("JRN-01", "IEEE Software", "IEEE", "ReferenceJournal")

        # PhysicalBook: 14-day loan, Rs. 5/day fine -> 3 days late = Rs. 15.0
        loan_bk = self.service.issue_resource("MEM-01", "BK-01", "2026-11-01")
        self.assertEqual(loan_bk.due_date, "2026-11-15")
        closed_bk = self.service.return_resource("BK-01", "2026-11-18", mark_fine_paid=False)
        self.assertEqual(closed_bk.fine_amount, 15.0)

        # DigitalResource: 7-day loan, flat Rs. 10 fine -> 3 days late = Rs. 10.0
        loan_dig = self.service.issue_resource("MEM-01", "DIG-01", "2026-11-01")
        self.assertEqual(loan_dig.due_date, "2026-11-08")
        closed_dig = self.service.return_resource("DIG-01", "2026-11-11", mark_fine_paid=True)
        self.assertEqual(closed_dig.fine_amount, 10.0)

        # ReferenceJournal: 3-day loan, Rs. 15/day fine -> 2 days late = Rs. 30.0
        loan_jrn = self.service.issue_resource("MEM-01", "JRN-01", "2026-11-01")
        self.assertEqual(loan_jrn.due_date, "2026-11-04")
        closed_jrn = self.service.return_resource("JRN-01", "2026-11-06", mark_fine_paid=True)
        self.assertEqual(closed_jrn.fine_amount, 30.0)

    def test_boundary_on_time_return_has_zero_fine(self) -> None:
        self.service.add_member("MEM-02", "Kabir", "kabir@edu.in")
        self.service.add_resource("JRN-01", "ACM Queue", "ACM", "ReferenceJournal")
        self.service.issue_resource("MEM-02", "JRN-01", "2026-11-10")  # Due 2026-11-13
        returned = self.service.return_resource("JRN-01", "2026-11-13")
        self.assertEqual(returned.fine_amount, 0.0)

    def test_early_return_and_reissue(self) -> None:
        self.service.add_member("MEM-02", "Kabir", "kabir@edu.in")
        self.service.add_resource("BK-04", "Fluent Python", "Luciano Ramalho", "PhysicalBook")

        self.service.issue_resource("MEM-02", "BK-04", "2026-11-01")  # Due 2026-11-15
        returned_early = self.service.return_resource("BK-04", "2026-11-05")
        self.assertEqual(returned_early.fine_amount, 0.0)

        reissued = self.service.issue_resource("MEM-02", "BK-04", "2026-11-06")
        self.assertEqual(reissued.due_date, "2026-11-20")

    def test_invalid_issue_and_return_cases(self) -> None:
        self.service.add_member("MEM-03", "Neha", "neha@edu.in")
        self.service.add_resource("BK-02", "Refactoring", "Martin Fowler", "PhysicalBook")

        # Returning an unissued book raises LibraryError
        with self.assertRaises(LibraryError):
            self.service.return_resource("BK-02", "2026-11-12")

        # Issuing already issued book raises LibraryError
        self.service.issue_resource("MEM-03", "BK-02", "2026-11-10")
        with self.assertRaises(LibraryError):
            self.service.issue_resource("MEM-03", "BK-02", "2026-11-11")

        # Unknown member ID raises LibraryError
        with self.assertRaises(LibraryError):
            self.service.issue_resource("UNKNOWN", "BK-02", "2026-11-11")

        # Unknown resource ID raises LibraryError
        with self.assertRaises(LibraryError):
            self.service.issue_resource("MEM-03", "UNKNOWN-RES", "2026-11-11")

    def test_reconciliation_report(self) -> None:
        self.service.add_member("MEM-04", "Dev", "dev@edu.in")
        self.service.add_resource("BK-03", "Algorithms", "Sedgewick", "PhysicalBook")
        self.service.add_resource("BK-05", "OS Concepts", "Silberschatz", "PhysicalBook")
        self.service.add_resource("DIG-02", "System Design", "Alex Xu", "DigitalResource")

        # Active overdue loan: issued 2026-11-01 -> due 2026-11-15 -> 4 days late on 2026-11-19 = Rs. 20.0
        self.service.issue_resource("MEM-04", "BK-03", "2026-11-01")

        # Closed unpaid fine: issued 2026-11-01 -> due 2026-11-15 -> returned 2026-11-17 (2 days late = Rs. 10.0)
        self.service.issue_resource("MEM-04", "BK-05", "2026-11-01")
        self.service.return_resource("BK-05", "2026-11-17", mark_fine_paid=False)

        # Closed paid fine: issued 2026-11-01 -> due 2026-11-08 -> returned 2026-11-10 (flat Rs. 10.0)
        self.service.issue_resource("MEM-04", "DIG-02", "2026-11-01")
        self.service.return_resource("DIG-02", "2026-11-10", mark_fine_paid=True)

        report = self.service.generate_reconciliation_report("2026-11-19")
        self.assertEqual(report["total_issued_active"], 1)
        self.assertEqual(report["total_returned"], 2)
        self.assertEqual(report["total_overdue_active"], 1)
        self.assertEqual(report["accrued_active_fines"], 20.0)
        self.assertEqual(report["unpaid_closed_fines"], 10.0)
        self.assertEqual(report["collected_fines"], 10.0)
        self.assertEqual(report["total_outstanding_fines"], 30.0)

    def test_persistence_across_reload(self) -> None:
        self.service.add_member("MEM-05", "Aarav", "aarav@edu.in")
        self.service.add_resource("BK-06", "Domain-Driven Design", "Eric Evans", "PhysicalBook")
        self.service.issue_resource("MEM-05", "BK-06", "2026-11-05")

        reloaded_storage = JSONStorage(str(self.db_path))
        reloaded_service = LibraryService(reloaded_storage)
        members = reloaded_service.list_members()
        self.assertEqual(len(members), 1)
        self.assertEqual(members[0].member_id, "MEM-05")

    def test_malformed_and_invalid_schema_json_handled(self) -> None:
        self.db_path.write_text("{invalid json", encoding="utf-8")
        with self.assertRaises(StorageError):
            self.service.list_members()

        self.db_path.write_text(
            json.dumps({"members": "not-a-list", "resources": [], "loans": []}),
            encoding="utf-8",
        )
        with self.assertRaises(StorageError):
            self.service.list_members()

    def test_empty_json_file_initializes_cleanly(self) -> None:
        self.db_path.write_text("", encoding="utf-8")
        self.assertEqual(self.service.list_members(), [])


if __name__ == "__main__":
    unittest.main()
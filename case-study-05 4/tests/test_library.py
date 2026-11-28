import json
from pathlib import Path
import tempfile
import unittest

from src.service import LibraryError, LibraryService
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

        loan_bk = self.service.issue_resource("MEM-01", "BK-01", "2026-11-01")
        self.assertEqual(loan_bk.due_date, "2026-11-15")
        closed_bk = self.service.return_resource("BK-01", "2026-11-18", mark_fine_paid=False)
        assert closed_bk is not None
        self.assertEqual(closed_bk.fine_amount, 15.0)
        self.assertFalse(closed_bk.fine_paid)

        loan_dig = self.service.issue_resource("MEM-01", "DIG-01", "2026-11-01")
        self.assertEqual(loan_dig.due_date, "2026-11-08")
        closed_dig = self.service.return_resource("DIG-01", "2026-11-11", mark_fine_paid=True)
        assert closed_dig is not None
        self.assertEqual(closed_dig.fine_amount, 10.0)
        self.assertTrue(closed_dig.fine_paid)

        loan_jrn = self.service.issue_resource("MEM-01", "JRN-01", "2026-11-01")
        self.assertEqual(loan_jrn.due_date, "2026-11-04")
        closed_jrn = self.service.return_resource("JRN-01", "2026-11-06", mark_fine_paid=True)
        self.assertIsNotNone(closed_jrn)
        assert closed_jrn is not None
        self.assertEqual(closed_jrn.fine_amount, 30.0)
        self.assertTrue(closed_jrn.fine_paid)

    def test_boundary_on_time_return_has_zero_fine(self) -> None:
        self.service.add_member("MEM-02", "Kabir", "kabir@edu.in")
        self.service.add_resource("JRN-01", "ACM Queue", "ACM", "ReferenceJournal")
        self.service.issue_resource("MEM-02", "JRN-01", "2026-11-10")
        returned = self.service.return_resource("JRN-01", "2026-11-13")
        self.assertIsNotNone(returned)
        assert returned is not None
        self.assertEqual(returned.fine_amount, 0.0)
        self.assertTrue(returned.fine_paid)

    def test_early_return_and_reissue(self) -> None:
        self.service.add_member("MEM-02", "Kabir", "kabir@edu.in")
        self.service.add_resource("BK-04", "Fluent Python", "Luciano Ramalho", "PhysicalBook")

        self.service.issue_resource("MEM-02", "BK-04", "2026-11-01")
        returned_early = self.service.return_resource("BK-04", "2026-11-05")
        self.assertIsNotNone(returned_early)
        assert returned_early is not None
        self.assertEqual(returned_early.fine_amount, 0.0)

        reissued = self.service.issue_resource("MEM-02", "BK-04", "2026-11-06")
        self.assertEqual(reissued.due_date, "2026-11-20")

    def test_invalid_issue_and_return_cases(self) -> None:
        self.service.add_member("MEM-03", "Neha", "neha@edu.in")
        self.service.add_resource("BK-02", "Refactoring", "Martin Fowler", "PhysicalBook")

        with self.assertRaises(LibraryError):
            self.service.return_resource("BK-02", "2026-11-12")

        self.service.issue_resource("MEM-03", "BK-02", "2026-11-10")
        with self.assertRaises(LibraryError):
            self.service.issue_resource("MEM-03", "BK-02", "2026-11-11")

        with self.assertRaises(LibraryError):
            self.service.issue_resource("UNKNOWN", "BK-02", "2026-11-11")

        with self.assertRaises(LibraryError):
            self.service.issue_resource("MEM-03", "UNKNOWN-RES", "2026-11-11")

        with self.assertRaises(LibraryError):
            self.service.return_resource("BK-02", "2026-11-09")

    def test_reconciliation_report(self) -> None:
        self.service.add_member("MEM-04", "Dev", "dev@edu.in")
        self.service.add_resource("BK-03", "Algorithms", "Sedgewick", "PhysicalBook")
        self.service.add_resource("BK-05", "OS Concepts", "Silberschatz", "PhysicalBook")
        self.service.add_resource("DIG-02", "System Design", "Alex Xu", "DigitalResource")

        self.service.issue_resource("MEM-04", "BK-03", "2026-11-01")

        self.service.issue_resource("MEM-04", "BK-05", "2026-11-01")
        self.service.return_resource("BK-05", "2026-11-17", mark_fine_paid=False)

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

    def test_pay_fine_workflow_and_validation(self) -> None:
        self.service.add_member("MEM-06", "Tara", "tara@edu.in")
        self.service.add_resource("BK-07", "Designing Data-Intensive Apps", "Martin Kleppmann", "PhysicalBook")

        loan = self.service.issue_resource("MEM-06", "BK-07", "2026-11-01")

        with self.assertRaises(LibraryError):
            self.service.pay_fine(loan.loan_id)

        closed = self.service.return_resource("BK-07", "2026-11-17", mark_fine_paid=False)
        self.assertIsNotNone(closed)
        assert closed is not None
        self.assertEqual(closed.fine_amount, 10.0)
        self.assertFalse(closed.fine_paid)

        paid_loan = self.service.pay_fine(closed.loan_id)
        self.assertTrue(paid_loan.fine_paid)

        report = self.service.generate_reconciliation_report("2026-11-18")
        self.assertEqual(report["unpaid_closed_fines"], 0.0)
        self.assertEqual(report["collected_fines"], 10.0)

        with self.assertRaises(LibraryError):
            self.service.pay_fine("LN-9999")

    def test_monotonic_loan_ids_after_gap_in_storage(self) -> None:
        self.service.add_member("MEM-07", "Rohan", "rohan@edu.in")
        self.service.add_resource("BK-08", "Structure and Interpretation", "Abelson", "PhysicalBook")
        self.service.add_resource("BK-09", "Compilers", "Aho", "PhysicalBook")

        first = self.service.issue_resource("MEM-07", "BK-08", "2026-11-01")
        self.assertEqual(first.loan_id, "LN-0001")
        self.service.return_resource("BK-08", "2026-11-02")

        raw = json.loads(self.db_path.read_text(encoding="utf-8"))
        raw["loans"][0]["loan_id"] = "LN-0005"
        self.db_path.write_text(json.dumps(raw), encoding="utf-8")

        second = self.service.issue_resource("MEM-07", "BK-09", "2026-11-03")
        self.assertEqual(second.loan_id, "LN-0006")

    def test_email_and_case_insensitive_resource_type(self) -> None:
        with self.assertRaises(LibraryError):
            self.service.add_member("MEM-08", "Invalid Mail", "not-an-email")

        res = self.service.add_resource("BK-10", "The Pragmatic Programmer", "Hunt", "physicalbook")
        self.assertEqual(res.resource_type, "PhysicalBook")

        matches = self.service.search_resources("pragmatic")
        self.assertEqual([r.resource_id for r in matches], ["BK-10"])

    def test_orphan_unavailable_resource_repair(self) -> None:
        self.service.add_member("MEM-09", "Meera", "meera@edu.in")
        self.service.add_resource("BK-11", "Grokking Algorithms", "Aditya Bhargava", "PhysicalBook")

        raw = json.loads(self.db_path.read_text(encoding="utf-8"))
        raw["resources"][0]["is_available"] = False
        self.db_path.write_text(json.dumps(raw), encoding="utf-8")

        with self.assertRaises(LibraryError):
            self.service.return_resource("BK-11", "2026-11-10")

        repaired = self.service.return_resource("BK-11", "2026-11-10", repair_orphan_state=True)
        self.assertIsNone(repaired)
        self.assertTrue(self.service.list_resources()[0].is_available)

    def test_max_active_loans_duplicate_ids_and_bad_dates(self) -> None:
        self.service.add_member("MEM-10", "Ananya", "ananya@edu.in", max_loans=2)
        with self.assertRaises(LibraryError):
            self.service.add_member("mem-10", "Ananya Dup", "ananya2@edu.in")

        self.service.add_resource("BK-20", "Book A", "Author A", "PhysicalBook")
        self.service.add_resource("BK-21", "Book B", "Author B", "PhysicalBook")
        self.service.add_resource("BK-22", "Book C", "Author C", "PhysicalBook")
        with self.assertRaises(LibraryError):
            self.service.add_resource("bk-20", "Book A Dup", "Author A", "PhysicalBook")

        with self.assertRaises(LibraryError):
            self.service.issue_resource("MEM-10", "BK-20", "2026/11/01")

        self.service.issue_resource("MEM-10", "BK-20", "2026-11-01")
        self.service.issue_resource("MEM-10", "BK-21", "2026-11-01")
        with self.assertRaises(LibraryError):
            self.service.issue_resource("MEM-10", "BK-22", "2026-11-01")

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

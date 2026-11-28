import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.storage import JSONStorage, StorageError
from src.services import LibraryService, LibraryError


def handle_add_member(service: LibraryService) -> None:
    member_id = input("Member ID (e.g., MEM-001): ")
    name = input("Full Name: ")
    email = input("Email: ")
    max_loans_raw = input("Max Active Loans [default 3]: ").strip()
    max_loans = int(max_loans_raw) if max_loans_raw else 3
    member = service.add_member(member_id, name, email, max_loans)
    print(f"Added: {member}")


def handle_add_resource(service: LibraryService) -> None:
    resource_id = input("Resource ID (e.g., BK-001): ")
    title = input("Title: ")
    author = input("Author: ")
    print("Types: PhysicalBook | DigitalResource | ReferenceJournal")
    rtype = input("Resource Type: ")
    resource = service.add_resource(resource_id, title, author, rtype)
    print(f"Added: {resource}")


def handle_list_all(service: LibraryService) -> None:
    print("\n--- Members ---")
    for m in service.list_members():
        print(m)
    print("\n--- Resources ---")
    for r in service.list_resources():
        print(r)


def handle_search_resources(service: LibraryService) -> None:
    query = input("Search by ID, title, author, or type: ")
    results = service.search_resources(query)
    if not results:
        print("No matching resources found.")
        return
    for r in results:
        print(r)


def handle_issue_resource(service: LibraryService) -> None:
    member_id = input("Member ID: ")
    resource_id = input("Resource ID: ")
    issue_date = input("Issue Date (YYYY-MM-DD): ")
    loan = service.issue_resource(member_id, resource_id, issue_date)
    print(f"Issued -> {loan}")


def handle_return_resource(service: LibraryService) -> None:
    resource_id = input("Resource ID to return: ")
    return_date = input("Return Date (YYYY-MM-DD): ")
    paid_ans = input("Fine paid now if applicable? (y/n): ").strip().lower()
    loan = service.return_resource(resource_id, return_date, mark_fine_paid=(paid_ans == "y"))
    print(f"Returned -> {loan}")


def handle_reconciliation_report(service: LibraryService) -> None:
    as_of = input("Report As-Of Date (YYYY-MM-DD): ")
    report = service.generate_reconciliation_report(as_of)
    print(f"\n=== Daily Reconciliation Report ({report['as_of_date']}) ===")
    print(f"Currently Issued Items   : {report['total_issued_active']}")
    print(f"Returned (Closed) Loans  : {report['total_returned_closed']}")
    print(f"Overdue Active Items     : {len(report['overdue_items'])}")
    for item in report["overdue_items"]:
        print(
            f"  - {item['loan_id']}: {item['resource']} | {item['member']} | "
            f"Due {item['due_date']} ({item['overdue_days']}d overdue, Rs.{item['accrued_fine']:.2f})"
        )
    print(f"Unpaid Returned Fines    : Rs.{report['unpaid_closed_fines']:.2f}")
    print(f"Accrued Overdue Fines    : Rs.{report['accrued_overdue_fines']:.2f}")
    print(f"Total Outstanding Fines  : Rs.{report['total_outstanding_fines']:.2f}")
    print(f"Total Collected Fines    : Rs.{report['collected_fines']:.2f}")


def main() -> None:
    storage_path = PROJECT_ROOT / "data" / "library_data.json"
    storage = JSONStorage(str(storage_path))
    service = LibraryService(storage)

    actions = {
        "1": ("Add Member", handle_add_member),
        "2": ("Add Resource", handle_add_resource),
        "3": ("List Members & Resources", handle_list_all),
        "4": ("Search Resources", handle_search_resources),
        "5": ("Issue Resource", handle_issue_resource),
        "6": ("Return Resource", handle_return_resource),
        "7": ("Daily Reconciliation Report", handle_reconciliation_report),
    }

    while True:
        print("\n=== Campus Library Borrowing & Fine Reconciliation ===")
        for key, (label, _) in actions.items():
            print(f"{key}. {label}")
        print("0. Exit")

        choice = input("Select an option: ").strip()
        if choice == "0":
            print("Exiting library system.")
            break
        if choice not in actions:
            print("Invalid menu option.")
            continue

        try:
            actions[choice][1](service)
        except (LibraryError, StorageError, ValueError) as e:
            print(f"[Error] {e}")


if __name__ == "__main__":
    main()

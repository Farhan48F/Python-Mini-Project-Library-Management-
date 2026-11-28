from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re
from typing import Any, Dict, List, Optional, Tuple
from src.models import (
    Loan,
    Member,
    RESOURCE_REGISTRY,
    Resource,
    resource_from_dict,
)
from src.storage import JSONStorage, StorageError

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_LOAN_ID_RE = re.compile(r"^LN-(\d+)$", re.IGNORECASE)


class LibraryError(Exception):
    """Raised when business validations or domain operations fail."""


class LibraryService:
    def __init__(self, storage: JSONStorage):
        self.storage = storage

    @staticmethod
    def _parse_date(date_str: str, field_name: str) -> datetime:
        try:
            return datetime.strptime(date_str.strip(), "%Y-%m-%d")
        except ValueError:
            raise LibraryError(f"Invalid {field_name} '{date_str}'. Expected YYYY-MM-DD.")

    @staticmethod
    def _require_non_empty(value: str, field_name: str) -> str:
        if not value or not value.strip():
            raise LibraryError(f"{field_name} cannot be empty.")
        return value.strip()

    @staticmethod
    def _validate_email(email: str) -> str:
        cleaned = LibraryService._require_non_empty(email, "Email")
        if not _EMAIL_RE.match(cleaned):
            raise LibraryError(f"Invalid email '{email}'.")
        return cleaned

    @staticmethod
    def _to_money(value: Any, field_name: str = "amount") -> Decimal:
        try:
            amount = Decimal(str(value))
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise StorageError(f"Invalid monetary {field_name}: {value!r}") from exc
        if not amount.is_finite():
            raise StorageError(f"Non-finite monetary {field_name}: {value!r}")
        return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @staticmethod
    def _resolve_resource_type(resource_type: str):
        cleaned = LibraryService._require_non_empty(resource_type, "Resource Type")
        if cleaned in RESOURCE_REGISTRY:
            return RESOURCE_REGISTRY[cleaned]
        lowered = cleaned.lower()
        for key, cls in RESOURCE_REGISTRY.items():
            if key.lower() == lowered:
                return cls
        raise LibraryError(
            f"Invalid resource type '{resource_type}'. Choose from: {', '.join(RESOURCE_REGISTRY)}"
        )

    @staticmethod
    def _next_loan_id(loans: List[Loan]) -> str:
        max_num = 0
        for loan in loans:
            match = _LOAN_ID_RE.match(loan.loan_id.strip())
            if match:
                max_num = max(max_num, int(match.group(1)))
        return f"LN-{max_num + 1:04d}"

    def _hydrate(self, raw: Dict[str, Any]) -> Tuple[Dict[str, Member], Dict[str, Resource], List[Loan]]:
        try:
            members: Dict[str, Member] = {}
            for m in raw["members"]:
                member = Member.from_dict(m)
                if member.member_id in members:
                    raise StorageError(f"Duplicate member_id '{member.member_id}' in storage.")
                members[member.member_id] = member

            resources: Dict[str, Resource] = {}
            for r in raw["resources"]:
                resource = resource_from_dict(r)
                if resource.resource_id in resources:
                    raise StorageError(f"Duplicate resource_id '{resource.resource_id}' in storage.")
                resources[resource.resource_id] = resource

            loans: List[Loan] = []
            seen_loan_ids = set()
            for entry in raw.get("loans", []):
                if not isinstance(entry, dict):
                    raise StorageError("Loan record must be a dict.")
                loan_id = str(entry["loan_id"]).strip().upper()
                if loan_id in seen_loan_ids:
                    raise StorageError(f"Duplicate loan_id '{loan_id}' in storage.")
                seen_loan_ids.add(loan_id)

                member = members.get(entry["member_id"])
                resource = resources.get(entry["resource_id"])
                if not member or not resource:
                    raise StorageError(f"Corrupted loan reference in {loan_id}.")

                fine_dec = self._to_money(entry.get("fine_amount", 0.0), "fine_amount")
                loans.append(
                    Loan(
                        loan_id=loan_id,
                        member=member,
                        resource=resource,
                        issue_date=entry["issue_date"],
                        due_date=entry["due_date"],
                        return_date=entry.get("return_date"),
                        fine_amount=float(fine_dec),
                        fine_paid=bool(entry.get("fine_paid", False)),
                    )
                )
            return members, resources, loans
        except (KeyError, ValueError, TypeError) as e:
            raise StorageError(f"Malformed record data in storage: {e}") from e

    def _get_state(self) -> Tuple[Dict[str, Member], Dict[str, Resource], List[Loan]]:
        return self._hydrate(self.storage.load())

    def _persist(self, members: Dict[str, Member], resources: Dict[str, Resource], loans: List[Loan]) -> None:
        self.storage.save(
            {
                "members": [m.to_dict() for m in members.values()],
                "resources": [r.to_dict() for r in resources.values()],
                "loans": [l.to_dict() for l in loans],
            }
        )

    def add_member(self, member_id: str, name: str, email: str, max_loans: int = 3) -> Member:
        member_id = self._require_non_empty(member_id, "Member ID").upper()
        name = self._require_non_empty(name, "Member Name")
        email = self._validate_email(email)
        if max_loans <= 0:
            raise LibraryError("max_loans must be positive.")

        members, resources, loans = self._get_state()
        if member_id in members:
            raise LibraryError(f"Duplicate Member ID '{member_id}'.")

        member = Member(member_id, name, email, max_loans)
        members[member_id] = member
        self._persist(members, resources, loans)
        return member

    def add_resource(self, resource_id: str, title: str, author: str, resource_type: str) -> Resource:
        resource_id = self._require_non_empty(resource_id, "Resource ID").upper()
        title = self._require_non_empty(title, "Title")
        author = self._require_non_empty(author, "Author")
        cls = self._resolve_resource_type(resource_type)

        members, resources, loans = self._get_state()
        if resource_id in resources:
            raise LibraryError(f"Duplicate Resource ID '{resource_id}'.")

        resource = cls(resource_id=resource_id, title=title, author=author, is_available=True)
        resources[resource_id] = resource
        self._persist(members, resources, loans)
        return resource

    def list_members(self) -> List[Member]:
        members, _, _ = self._get_state()
        return list(members.values())

    def list_resources(self) -> List[Resource]:
        _, resources, _ = self._get_state()
        return list(resources.values())

    def search_resources(self, query: str) -> List[Resource]:
        q = self._require_non_empty(query, "Search Query").lower()
        return [
            r for r in self.list_resources()
            if q in r.resource_id.lower()
            or q in r.title.lower()
            or q in r.author.lower()
            or q in r.resource_type.lower()
        ]

    def issue_resource(self, member_id: str, resource_id: str, issue_date: str) -> Loan:
        member_id = self._require_non_empty(member_id, "Member ID").upper()
        resource_id = self._require_non_empty(resource_id, "Resource ID").upper()
        dt_issue = self._parse_date(issue_date, "Issue Date")

        members, resources, loans = self._get_state()
        member = members.get(member_id)
        if not member:
            raise LibraryError(f"Unknown Member ID '{member_id}'.")

        resource = resources.get(resource_id)
        if not resource:
            raise LibraryError(f"Unknown Resource ID '{resource_id}'.")
        if not resource.is_available:
            raise LibraryError(f"Resource '{resource_id}' is already issued.")

        active_member_loans = [l for l in loans if not l.is_closed and l.member.member_id == member_id]
        if len(active_member_loans) >= member.max_loans:
            raise LibraryError(f"Member '{member_id}' reached maximum active loan limit ({member.max_loans}).")

        due_dt = dt_issue + timedelta(days=resource.loan_period_days())
        loan_id = self._next_loan_id(loans)

        resource.is_available = False
        loan = Loan(
            loan_id=loan_id,
            member=member,
            resource=resource,
            issue_date=dt_issue.strftime("%Y-%m-%d"),
            due_date=due_dt.strftime("%Y-%m-%d"),
        )
        loans.append(loan)
        self._persist(members, resources, loans)
        return loan

    def return_resource(
        self,
        resource_id: str,
        return_date: str,
        mark_fine_paid: bool = False,
        repair_orphan_state: bool = False,
    ) -> Optional[Loan]:
        resource_id = self._require_non_empty(resource_id, "Resource ID").upper()
        dt_return = self._parse_date(return_date, "Return Date")

        members, resources, loans = self._get_state()
        resource = resources.get(resource_id)
        if not resource:
            raise LibraryError(f"Unknown Resource ID '{resource_id}'.")
        if resource.is_available:
            raise LibraryError(f"Invalid return: Resource '{resource_id}' is not currently issued.")

        active_loan = next(
            (l for l in reversed(loans) if l.resource.resource_id == resource_id and not l.is_closed),
            None,
        )
        if not active_loan:
            if repair_orphan_state:
                resource.is_available = True
                self._persist(members, resources, loans)
                return None
            raise LibraryError(
                f"No active loan found for unavailable Resource '{resource_id}'."
            )

        dt_issue = self._parse_date(active_loan.issue_date, "Issue Date")
        if dt_return < dt_issue:
            raise LibraryError("Return date cannot be earlier than issue date.")

        dt_due = self._parse_date(active_loan.due_date, "Due Date")
        overdue_days = max(0, (dt_return - dt_due).days)

        fine_dec = self._to_money(resource.calculate_fine(overdue_days), "calculated fine")
        active_loan.return_date = dt_return.strftime("%Y-%m-%d")
        active_loan.fine_amount = float(fine_dec)
        active_loan.fine_paid = True if fine_dec == Decimal("0.00") else mark_fine_paid
        resource.is_available = True

        self._persist(members, resources, loans)
        return active_loan

    def pay_fine(self, loan_id: str) -> Loan:
        cleaned_id = self._require_non_empty(loan_id, "Loan ID").upper()
        members, resources, loans = self._get_state()

        target = next((l for l in loans if l.loan_id.upper() == cleaned_id), None)
        if not target:
            raise LibraryError(f"Unknown Loan ID '{cleaned_id}'.")
        if not target.is_closed:
            raise LibraryError(f"Cannot settle fine before loan '{target.loan_id}' is returned.")

        fine_dec = self._to_money(target.fine_amount, "fine_amount")
        if fine_dec <= Decimal("0.00") or target.fine_paid:
            target.fine_paid = True
            self._persist(members, resources, loans)
            return target

        target.fine_paid = True
        self._persist(members, resources, loans)
        return target

    def generate_reconciliation_report(self, as_of_date: str) -> Dict[str, Any]:
        dt_ref = self._parse_date(as_of_date, "As-Of Date")
        _, _, loans = self._get_state()

        active_loans = [l for l in loans if not l.is_closed]
        returned_loans = [l for l in loans if l.is_closed]

        overdue_active: List[Dict[str, Any]] = []
        accrued_active_fines = Decimal("0.00")

        for loan in active_loans:
            dt_due = self._parse_date(loan.due_date, "Due Date")
            overdue_days = (dt_ref - dt_due).days
            if overdue_days > 0:
                est_fine = self._to_money(loan.resource.calculate_fine(overdue_days), "accrued fine")
                accrued_active_fines += est_fine
                overdue_active.append(
                    {
                        "loan_id": loan.loan_id,
                        "resource": f"{loan.resource.title} ({loan.resource.resource_id})",
                        "member": f"{loan.member.name} ({loan.member.member_id})",
                        "due_date": loan.due_date,
                        "overdue_days": overdue_days,
                        "accrued_fine": float(est_fine),
                    }
                )

        unpaid_closed_fines = sum(
            (self._to_money(l.fine_amount, "fine_amount") for l in returned_loans if not l.fine_paid),
            Decimal("0.00"),
        )
        collected_fines = sum(
            (self._to_money(l.fine_amount, "fine_amount") for l in returned_loans if l.fine_paid),
            Decimal("0.00"),
        )

        return {
            "as_of_date": dt_ref.strftime("%Y-%m-%d"),
            "total_issued_active": len(active_loans),
            "total_returned_closed": len(returned_loans),
            "total_returned": len(returned_loans),
            "overdue_items": overdue_active,
            "total_overdue_active": len(overdue_active),
            "unpaid_closed_fines": float(unpaid_closed_fines),
            "accrued_overdue_fines": float(accrued_active_fines),
            "accrued_active_fines": float(accrued_active_fines),
            "total_outstanding_fines": float(unpaid_closed_fines + accrued_active_fines),
            "collected_fines": float(collected_fines),
        }

from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class Member:
    member_id: str
    name: str
    email: str
    max_loans: int = 3

    def __str__(self) -> str:
        return f"[{self.member_id}] {self.name} ({self.email}) | Max Loans: {self.max_loans}"

    def __repr__(self) -> str:
        return f"Member(member_id={self.member_id!r}, name={self.name!r})"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Member":
        if not isinstance(data, dict):
            raise ValueError("Member record must be a dict.")
        payload = {
            "member_id": data["member_id"],
            "name": data["name"],
            "email": data["email"],
            "max_loans": data.get("max_loans", 3),
        }
        return cls(**payload)


class Resource(ABC):
    """Abstract base class for all borrowable library items."""

    def __init__(self, resource_id: str, title: str, author: str, is_available: bool = True):
        self.resource_id = resource_id
        self.title = title
        self.author = author
        self.is_available = is_available

    @property
    @abstractmethod
    def resource_type(self) -> str:
        """Identifier used for serialization and display."""

    @abstractmethod
    def loan_period_days(self) -> int:
        """Polymorphic loan duration in days."""

    @abstractmethod
    def calculate_fine(self, overdue_days: int) -> float:
        """Polymorphic overdue fine calculation."""

    def __str__(self) -> str:
        status = "Available" if self.is_available else "Issued"
        return (
            f"[{self.resource_id}] {self.title} by {self.author} "
            f"({self.resource_type} | {self.loan_period_days()}d loan) - {status}"
        )

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(resource_id={self.resource_id!r}, "
            f"title={self.title!r}, is_available={self.is_available!r})"
        )

    def to_dict(self) -> dict:
        return {
            "resource_id": self.resource_id,
            "title": self.title,
            "author": self.author,
            "resource_type": self.resource_type,
            "is_available": self.is_available,
        }


class PhysicalBook(Resource):
    """Standard printed book: 14-day loan, Rs. 5.00/day fine after due date."""

    @property
    def resource_type(self) -> str:
        return "PhysicalBook"

    def loan_period_days(self) -> int:
        return 14

    def calculate_fine(self, overdue_days: int) -> float:
        if overdue_days <= 0:
            return 0.0
        return round(overdue_days * 5.0, 2)


class DigitalResource(Resource):
    """E-book / digital media license: 7-day loan, flat Rs. 10.00 late fee if overdue."""

    @property
    def resource_type(self) -> str:
        return "DigitalResource"

    def loan_period_days(self) -> int:
        return 7

    def calculate_fine(self, overdue_days: int) -> float:
        if overdue_days <= 0:
            return 0.0
        return 10.0


class ReferenceJournal(Resource):
    """Short-loan academic journal: 3-day loan, Rs. 15.00/day fine."""

    @property
    def resource_type(self) -> str:
        return "ReferenceJournal"

    def loan_period_days(self) -> int:
        return 3

    def calculate_fine(self, overdue_days: int) -> float:
        if overdue_days <= 0:
            return 0.0
        return round(overdue_days * 15.0, 2)


RESOURCE_REGISTRY = {
    "PhysicalBook": PhysicalBook,
    "DigitalResource": DigitalResource,
    "ReferenceJournal": ReferenceJournal,
}


def resource_from_dict(data: dict) -> Resource:
    if not isinstance(data, dict):
        raise ValueError("Resource record must be a dict.")
    rtype = data.get("resource_type")
    if not isinstance(rtype, str):
        raise ValueError(f"Unknown resource_type: {rtype!r}")
    cls = RESOURCE_REGISTRY.get(rtype)
    if not cls:
        raise ValueError(f"Unknown resource_type: {rtype!r}")
    return cls(
        resource_id=data["resource_id"],
        title=data["title"],
        author=data["author"],
        is_available=data.get("is_available", True),
    )


class Loan:
    """Uses composition to link a Member object and a Resource object."""

    def __init__(
        self,
        loan_id: str,
        member: Member,
        resource: Resource,
        issue_date: str,
        due_date: str,
        return_date: Optional[str] = None,
        fine_amount: float = 0.0,
        fine_paid: bool = False,
    ):
        self.loan_id = loan_id
        self.member = member
        self.resource = resource
        self.issue_date = issue_date
        self.due_date = due_date
        self.return_date = return_date
        self.fine_amount = fine_amount
        self.fine_paid = fine_paid

    @property
    def is_closed(self) -> bool:
        return self.return_date is not None

    def __str__(self) -> str:
        state = f"Returned {self.return_date}" if self.is_closed else f"Due {self.due_date}"
        fine_str = (
            f" | Fine: Rs.{self.fine_amount:.2f} ({'Paid' if self.fine_paid else 'Unpaid'})"
            if self.fine_amount > 0
            else ""
        )
        return (
            f"Loan {self.loan_id}: {self.resource.title} [{self.resource.resource_id}] -> "
            f"{self.member.name} [{self.member.member_id}] ({state}{fine_str})"
        )

    def __repr__(self) -> str:
        return (
            f"Loan(loan_id={self.loan_id!r}, member_id={self.member.member_id!r}, "
            f"resource_id={self.resource.resource_id!r}, closed={self.is_closed!r})"
        )

    def to_dict(self) -> dict:
        return {
            "loan_id": self.loan_id,
            "member_id": self.member.member_id,
            "resource_id": self.resource.resource_id,
            "issue_date": self.issue_date,
            "due_date": self.due_date,
            "return_date": self.return_date,
            "fine_amount": self.fine_amount,
            "fine_paid": self.fine_paid,
        }

# Python-Mini-Project-Library-Management-



# Case Study 05: Library Borrowing, Membership and Fine Reconciliation

## Problem Statement
A college library manages books, digital resources, and physical borrowing across student members. This application provides an object-oriented CLI system to manage memberships, register resources, issue and return items with polymorphic loan durations and fine rules, persist state safely in JSON, and generate daily reconciliation reports.

## Features
- **OOP Architecture**:
  - **Inheritance & Polymorphism**: `Resource` (`abc.ABC`) defines abstract methods `loan_period_days()` and `calculate_fine(overdue_days)`, implemented distinctly by `PhysicalBook` (14d, Rs. 5/day), `DigitalResource` (7d, Rs. 10 flat), and `ReferenceJournal` (3d, Rs. 15/day).
  - **Composition**: `Loan` composes `Member` and `Resource` instances to model borrowing transactions.
- **Safe JSON Persistence**: Atomic writes using same-directory temporary files, `os.fsync()`, and `os.replace()` with graceful error handling for missing, empty, or malformed JSON files.
- **Daily Reconciliation Report**: Summarizes active issued loans, returned loans, overdue items, unpaid closed fines, accrued active fines, and collected fines.
- **Automated Test Suite**: Unit tests covering normal workflows, boundary due dates, invalid operations, reporting, and malformed JSON recovery.

## Setup & Run Commands
- **Requirements**: Python 3.10+ (uses standard library only; no external packages required).
- **Run Application**:
  ```bash
  python3 -m src.application
  ```
- **Run Automated Tests**:
  ```bash
  python3 -m unittest discover -s tests
  ```

## Class Relationship Sketch
```text
Member (1) ──────< Loan >────── (1) Resource [ABC]
                                       ▲
                    ┌──────────────────┼──────────────────┐
              PhysicalBook      DigitalResource    ReferenceJournal
```

## Viva & Architecture Notes
- **Inheritance vs. Composition**: Inheritance models an *is-a* relationship for resource variants sharing core metadata while overriding loan periods and fine rules. Composition models a *has-a* relationship in `Loan` because a loan links two independent entities (`Member` and `Resource`).
- **Adding a New Resource Type**: Subclass `Resource` in `src/models.py`, implement `resource_type`, `loan_period_days()`, and `calculate_fine()`, and register the class in `RESOURCE_REGISTRY`. No workflow logic in `src/services.py` needs modification.

## Known Limitations
- Single-user local JSON storage is not suited for high-concurrency multi-terminal deployments without file locking or a transactional database.












<img width="2940" height="1912" alt="image" src="https://github.com/user-attachments/assets/81ad6528-c1c4-48ec-839e-cf08cadb1454" />



















<img width="2940" height="1912" alt="image" src="https://github.com/user-attachments/assets/e8161c54-5c8b-462e-97d2-bce8dfec4441" />



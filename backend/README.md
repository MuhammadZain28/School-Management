## Local demo data

After applying migrations, seed a realistic 2026-2027 academic year:

```powershell
uv run python scripts/seed_demo.py
```

The demo includes 13 classes, 39 students, 8 teachers, books and packages for every class,
attendance history, twelve months of monthly invoices, mixed paid/outstanding invoices, and a
cancelled invoice. Re-running the script for an already seeded year is safe and skips the
existing data.
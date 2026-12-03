import argparse
import getpass
import sys

from sqlalchemy import text

from app.core.constants import PASSWORD_MIN_LENGTH
from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models.person import Person
from app.models.user import User
from app.schemas.person import PersonCreate
from app.seeds.load import load_all_seeds
from app.services.persons import create_person


def create_owner(username: str, password: str | None = None) -> None:
    """Create the single owner account (§3.4).

    Enforces that users table never has more than 1 row.
    """
    db = SessionLocal()
    try:
        existing_count = db.query(User).count()
        if existing_count > 0:
            print(
                "Error: An owner account already exists. Personal Graph only allows a single owner."
            )
            sys.exit(1)

        if not password:
            while True:
                pwd = getpass.getpass("Enter owner password (min 12 characters): ")
                if len(pwd) < PASSWORD_MIN_LENGTH:
                    print(
                        f"Error: Password must be at least {PASSWORD_MIN_LENGTH} characters long."
                    )
                    continue
                pwd_confirm = getpass.getpass("Confirm password: ")
                if pwd != pwd_confirm:
                    print("Error: Passwords do not match.")
                    continue
                password = pwd
                break

        if len(password) < PASSWORD_MIN_LENGTH:
            print(f"Error: Password must be at least {PASSWORD_MIN_LENGTH} characters long.")
            sys.exit(1)

        hashed = hash_password(password)
        user = User(
            username=username,
            password_hash=hashed,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        # First run: create Ego person (is_self=True, name = username by default) (§8.1, T3.3)
        ego = db.query(Person).filter(Person.is_self.is_(True), Person.deleted_at.is_(None)).first()
        if not ego:
            ego = create_person(PersonCreate(full_name=username, is_self=True), db)
            print(f"Created Ego node (person) for owner: {ego.id}")

        print(f"Owner account '{username}' successfully created with ID: {user.id}")

    finally:
        db.close()


def reset_lockout(username: str | None = None) -> None:
    """Reset failed login count and lockout timer for the owner."""
    db = SessionLocal()
    try:
        query = db.query(User)
        if username:
            user = query.filter(User.username == username).first()
        else:
            user = query.first()

        if not user:
            print("Error: No user found.")
            sys.exit(1)

        user.failed_logins = 0
        user.locked_until = None
        db.commit()
        print(f"Lockout successfully cleared for owner '{user.username}'.")
    finally:
        db.close()


def seed_data() -> None:
    """Seed reference locations and relation catalog idempotently (§6.2)."""
    counts = load_all_seeds()
    print(
        f"Seeding completed successfully: {counts['locations']} locations, {counts['relation_types']} relation types."
    )


def reset_data(confirm: bool = False) -> None:
    """Wipe all user-entered graph/CRM data while preserving owner login & reference seeds."""
    if not confirm:
        ans = input(
            "WARNING: This will delete all persons, relationships, institutions, groups, and notes.\n"
            "Owner login and location/relation reference data will be preserved.\n"
            "Type 'YES' to proceed: "
        )
        if ans.strip() != "YES":
            print("Aborted.")
            sys.exit(0)

    db = SessionLocal()
    try:
        tables = [
            "suggestion_dismissals",
            "note_mentions",
            "notes",
            "group_links",
            "group_members",
            "person_institutions",
            "relationship_history",
            "relationships",
            "family_groups",
            "institutions",
            "dossier_cache",
            "persons",
            "refresh_tokens",
        ]
        deleted_counts: dict[str, int] = {}
        for tbl in tables:
            res = db.execute(text(f"DELETE FROM {tbl};"))
            deleted_counts[tbl] = res.rowcount or 0

        db.execute(text("SELECT setval('sync_seq_global', 1, false);"))
        db.commit()

        try:
            from app.services.activity import record_activity

            total_deleted = sum(deleted_counts.values())
            record_activity(
                db=db,
                action="reset_data",
                entity_type="system",
                summary=f"Cleared {total_deleted} previous entity rows while preserving owner & seeds",
                meta={"deleted_counts": deleted_counts},
            )
        except Exception:
            db.rollback()

        print("Database entity data cleared successfully:")
        for tbl, cnt in deleted_counts.items():
            print(f"  - {tbl}: {cnt} rows deleted")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Personal Graph CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # create-owner
    owner_parser = subparsers.add_parser("create-owner", help="Create the single owner account")
    owner_parser.add_argument("--username", required=True, help="Username for owner")
    owner_parser.add_argument("--password", required=False, help="Password (prompted if omitted)")

    # reset-lockout
    lockout_parser = subparsers.add_parser("reset-lockout", help="Reset login lockout for owner")
    lockout_parser.add_argument("--username", required=False, help="Username to unlock")

    # seed
    subparsers.add_parser("seed", help="Seed reference datasets")

    # reset-data
    reset_parser = subparsers.add_parser(
        "reset-data", help="Delete all entity/demo data while keeping owner & reference seeds"
    )
    reset_parser.add_argument("--yes", action="store_true", help="Skip interactive confirmation")

    args = parser.parse_args()

    if args.command == "create-owner":
        create_owner(args.username, args.password)
    elif args.command == "reset-lockout":
        reset_lockout(args.username)
    elif args.command == "seed":
        seed_data()
    elif args.command == "reset-data":
        reset_data(confirm=args.yes)


if __name__ == "__main__":
    main()

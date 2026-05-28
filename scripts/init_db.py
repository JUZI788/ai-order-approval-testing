from app.db import get_database_path, initialize_database


def main() -> None:
    initialize_database()
    print(f"database initialized: {get_database_path()}")


if __name__ == "__main__":
    main()

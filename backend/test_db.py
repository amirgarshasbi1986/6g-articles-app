from backend.db import ensure_schema

if __name__ == "__main__":
    ensure_schema()
    print("Tables ready")

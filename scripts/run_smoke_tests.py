import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.test_security import main as test_security
from scripts.test_sql_tools import main as test_sql_tools
from scripts.test_ticket import main as test_ticket


def main() -> None:
    test_security()
    test_sql_tools()
    test_ticket()
    print("smoke tests passed")


if __name__ == "__main__":
    main()

"""Makes a registered owner a Nova platform admin (or takes it away).

    python make_admin.py owner@example.com          # make admin
    python make_admin.py owner@example.com --remove # no longer admin

The owner logs out and in again to see "Admin" in the menu.
"""
import sys
from utils.dal import DAL


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        sys.exit(1)
    email, is_admin = args[0].lower(), 0 if "--remove" in sys.argv else 1
    dal = DAL()
    try:
        if not dal.get_scalar("SELECT id FROM owners WHERE email = %s", (email,)):
            print(f"No owner with the email {email}. Register first.")
            sys.exit(1)
        dal.execute("UPDATE owners SET is_admin = %s WHERE email = %s", (is_admin, email))
        print(f"{email} is {'now' if is_admin else 'no longer'} a Nova admin.")
    finally:
        dal.close()


if __name__ == "__main__":
    main()

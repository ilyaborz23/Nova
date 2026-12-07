"""Turns off two-factor login of a Nova admin who lost their phone and recovery codes.

    python reset_2fa.py owner@example.com

At the next login the owner scans a new QR code.
"""
import sys
from logic.two_factor_logic import TwoFactorLogic
from utils.dal import DAL


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    email = sys.argv[1].lower()
    dal = DAL()
    try:
        owner = dal.get_scalar("SELECT id FROM owners WHERE email = %s", (email,))
        if not owner:
            print(f"No owner with the email {email}.")
            sys.exit(1)
        TwoFactorLogic(dal).reset(owner["id"])
        print(f"Two-factor login of {email} is off. They set it up again at the next login.")
    finally:
        dal.close()


if __name__ == "__main__":
    main()

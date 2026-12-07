from utils import two_factor


class TwoFactorLogic:
    """The owners' second login step: a code from an authenticator app, or a one-time recovery code."""

    def __init__(self, dal):
        self.dal = dal

    def get_owner(self, owner_id):
        return self.dal.get_scalar(
            "SELECT id, email, totp_secret, totp_enabled, totp_last_step FROM owners WHERE id = %s", (owner_id,)
        )

    def is_enabled(self, owner_id):
        owner = self.get_owner(owner_id)
        return bool(owner and owner["totp_enabled"])

    def start_setup(self, owner):
        """The secret to scan, for an owner without 2FA yet. Asking again gives the SAME secret,
        so a QR code already on the screen (or a page reload) keeps working until 2FA is on.
        A reset (lost phone) clears it, and the next setup makes a new one."""
        if owner["totp_secret"]:
            secret = two_factor.decrypt_secret(owner["totp_secret"])
        else:
            secret = two_factor.new_secret()
            self.dal.execute(
                "UPDATE owners SET totp_secret = %s, totp_last_step = NULL "
                "WHERE id = %s AND totp_enabled = 0 AND totp_secret IS NULL",
                (two_factor.encrypt_secret(secret), owner["id"]),
            )
            # Two requests at the same moment: keep whichever secret was saved first
            saved = self.get_owner(owner["id"])["totp_secret"]
            secret = two_factor.decrypt_secret(saved)
        return two_factor.setup_info(secret, owner["email"])

    def check_app_code(self, owner, code):
        """True and the code is used up, if it is the current code of the owner's app."""
        if not owner["totp_secret"]:
            return False
        step = two_factor.check_code(two_factor.decrypt_secret(owner["totp_secret"]), code, owner["totp_last_step"])
        if step is None:
            return False
        # The WHERE makes two requests with the same code race safely: only one of them updates
        used = self.dal.execute(
            "UPDATE owners SET totp_last_step = %s WHERE id = %s AND (totp_last_step IS NULL OR totp_last_step < %s)",
            (step, owner["id"], step),
        )
        return used == 1

    def enable(self, owner_id):
        """2FA is on: returns the new recovery codes (shown to the owner once)."""
        self.dal.execute("UPDATE owners SET totp_enabled = 1 WHERE id = %s", (owner_id,))
        return self.new_recovery_codes(owner_id)

    def new_recovery_codes(self, owner_id):
        codes = two_factor.new_recovery_codes()
        self.dal.execute("DELETE FROM recovery_codes WHERE owner_id = %s", (owner_id,))
        self.dal.execute_many(
            "INSERT INTO recovery_codes (owner_id, code_hash) VALUES (%s, %s)",
            [(owner_id, two_factor.hash_recovery_code(c)) for c in codes],
        )
        return codes

    def use_recovery_code(self, owner_id, code):
        """True if the code is one of the owner's unused recovery codes; it is then used up."""
        used = self.dal.execute(
            "UPDATE recovery_codes SET used_at = NOW() WHERE owner_id = %s AND code_hash = %s AND used_at IS NULL",
            (owner_id, two_factor.hash_recovery_code(code)),
        )
        return used == 1

    def recovery_codes_left(self, owner_id):
        return self.dal.get_scalar(
            "SELECT COUNT(*) AS n FROM recovery_codes WHERE owner_id = %s AND used_at IS NULL", (owner_id,)
        )["n"]

    def reset(self, owner_id):
        """Turns 2FA off (lost phone and codes): the owner sets it up again at the next login."""
        self.dal.execute(
            "UPDATE owners SET totp_enabled = 0, totp_secret = NULL, totp_last_step = NULL WHERE id = %s",
            (owner_id,),
        )
        self.dal.execute("DELETE FROM recovery_codes WHERE owner_id = %s", (owner_id,))

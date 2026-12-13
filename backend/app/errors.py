class BookingError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def normalize_phone(value: str) -> str:
    """Indian mobile numbers, stored as 10 digits.

    A leading 0 or country code 91 is accepted and stripped. Anything else is refused.
    """
    digits = "".join(ch for ch in value if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10:
        raise BookingError("Enter a 10-digit mobile number.")
    return digits

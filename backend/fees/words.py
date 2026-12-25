"""Amounts in words, as on a cheque."""

SMALL = (
    "Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen "
    "Fifteen Sixteen Seventeen Eighteen Nineteen"
).split()
TENS = "Twenty Thirty Forty Fifty Sixty Seventy Eighty Ninety".split()


def number_in_words(n):
    if n < 20:
        return SMALL[n]
    if n < 100:
        return TENS[n // 10 - 2] + (f"-{SMALL[n % 10]}" if n % 10 else "")
    if n < 1000:
        rest = f" and {number_in_words(n % 100)}" if n % 100 else ""
        return f"{SMALL[n // 100]} Hundred{rest}"
    for size, name in ((1_000_000, "Million"), (1000, "Thousand")):
        if n >= size:
            rest = n % size
            # "One Thousand and Five", but "One Thousand, Two Hundred"
            joined = "" if not rest else (" and " if rest < 100 else ", ") + number_in_words(rest)
            return f"{number_in_words(n // size)} {name}{joined}"


def amount_in_words(amount):
    """1250.50 becomes Kenya Shillings One Thousand, Two Hundred and Fifty and Cents Fifty Only."""
    cents = int(round(amount * 100))
    words = f"Kenya Shillings {number_in_words(cents // 100)}"
    if cents % 100:
        words += f" and Cents {number_in_words(cents % 100)}"
    return f"{words} Only"

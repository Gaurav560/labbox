def mask_card(number: str) -> str:
    digits = number.replace(" ", "").replace("-", "")
    if len(digits) <= 4:
        return digits
    return "*" * (len(digits) - 4) + digits[-4:]

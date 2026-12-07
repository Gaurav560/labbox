def valid_pin(text: str) -> bool:
    pin = text.strip()
    return len(pin) == 6 and pin.isdigit() and pin[0] != "0"

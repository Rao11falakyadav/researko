def sanitize_csv_cell(value) -> str:
    """Prevent spreadsheet formula injection in exported CSV cells."""
    text = '' if value is None else str(value)
    if text and text[0] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + text
    return text

"""The offline entry does not use the Windows single-instance event."""
class Event:
    def __init__(self, *args, **kwargs):
        raise RuntimeError("Use preview.py for the offline console.")

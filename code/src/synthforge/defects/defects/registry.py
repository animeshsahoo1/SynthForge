"""defect_id -> class. A custom defect (FAQ Q24) only needs @register."""
_REGISTRY: dict = {}


def register(cls):
    if not cls.defect_id:
        raise ValueError(f"{cls.__name__} has no defect_id")
    _REGISTRY[cls.defect_id] = cls
    return cls


def get(defect_id: str):
    try:
        return _REGISTRY[defect_id]()
    except KeyError:
        raise KeyError(f"no implementation for defect {defect_id!r}; known: {sorted(_REGISTRY)}") from None


def registered() -> list:
    return sorted(_REGISTRY)

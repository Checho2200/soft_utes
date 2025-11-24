def sticker_prefix_from_tipo(tipo_nombre: str) -> str:
    """
    Devuelve el prefijo sugerido para el ID de sticker según el tipo de equipo.
    - PC/CPU: ID-C...
    - Impresora: ID-I...
    - Monitor: ID-M...
    - Default: ID-
    """
    if not tipo_nombre:
        return "ID-"

    tipo = tipo_nombre.strip().lower()

    if "pc" in tipo or "cpu" in tipo:
        return "ID-C"
    if "impresora" in tipo:
        return "ID-I"
    if "monitor" in tipo:
        return "ID-M"

    return "ID-"

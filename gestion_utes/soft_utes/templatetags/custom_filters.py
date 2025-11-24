from django import template

register = template.Library()


@register.filter(name='split')
def split(value, arg):
    """
    Divide un string usando el separador especificado.
    Uso: {{ "Juan Carlos Pérez"|split:" " }}
    """
    if value:
        return value.split(arg)
    return []


@register.filter(name='first_name')
def first_name(value):
    """
    Obtiene el primer nombre de un string de nombres completos.
    Uso: {{ persona.Nombres|first_name }}
    """
    if value:
        return value.split()[0] if value.split() else value
    return ""


def _first_word(value: str) -> str:
    if not value:
        return ""
    parts = value.split()
    return parts[0] if parts else ""


@register.simple_tag
def saludo_usuario(user):
    """
    Devuelve "Bienvenido <PRIMER NOMBRE> <PRIMER APELLIDO>" con
    fallback a username si no hay datos cargados.
    """
    if not user:
        return "Bienvenido"

    first = _first_word(getattr(user, "first_name", ""))
    last = _first_word(getattr(user, "last_name", ""))

    # Buscar datos del modelo Personal si falta algo
    if not first or not last:
        try:
            personal = user.personal_set.first()
        except Exception:
            personal = None

        if personal:
            if not first:
                first = _first_word(getattr(personal, "Nombres", ""))
            if not last:
                last = _first_word(getattr(personal, "ApellidoPaterno", ""))

    if not first:
        first = _first_word(getattr(user, "username", "")) or "Usuario"

    first = first.upper()
    last = last.upper()

    saludo = f"Bienvenido {first}"
    if last:
        saludo += f" {last}"

    return saludo


@register.filter(name='sticker_prefix')
def sticker_prefix(tipo_nombre):
    """
    Devuelve prefijo de sticker según tipo de equipo.
    """
    try:
        from soft_utes.utils.sticker_helpers import sticker_prefix_from_tipo
        return sticker_prefix_from_tipo(tipo_nombre)
    except Exception:
        return "ID-"

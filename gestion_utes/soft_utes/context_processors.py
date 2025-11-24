def base_template_selector(request):
    """
    Devuelve siempre el layout con el sidebar moderno.
    """
    return {'base_template': 'base.html'}

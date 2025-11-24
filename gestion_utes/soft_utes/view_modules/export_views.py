from django.contrib.auth.decorators import login_required
from django.http import HttpResponse

from ..models import RecepcionEquipo
from ..services.export_recepciones import generar_excel_recepciones


@login_required
def exportar_recepciones_excel(request) -> HttpResponse:
    """
    Exporta todas las recepciones a Excel (tabla por detalle de equipo).
    Se define aquí para mantener la vista separada de views.py.
    """
    recepciones = (
        RecepcionEquipo.objects
        .select_related(
            "idDocumento__idTipoDocumento",
            "idEstablecimiento__idMicroRed",
            "idAreaProcedencia",
            "idPersonalJefe",
            "idPersonalEnvia",
        )
        .prefetch_related(
            "detalles__idEquipoInformatico__idModelo__idMarca",
            "detalles__idEquipoInformatico__idTipoEquipo",
        )
        .order_by("-fechaDeRecepcion")
    )
    return generar_excel_recepciones(recepciones)

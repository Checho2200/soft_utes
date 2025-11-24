"""
Servicio de exportación de recepciones a Excel.
Genera un reporte tabular profesional (estilo tabla dinámica) con los campos clave.
"""

from io import BytesIO
from datetime import datetime
from typing import Iterable
from collections import Counter

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

from ..models import RecepcionEquipo


HEADER_STYLE = {
    "font": Font(color="FFFFFF", bold=True, size=11),
    "fill": PatternFill("solid", fgColor="2563EB"),
    "alignment": Alignment(horizontal="center", vertical="center", wrap_text=True),
    "border": Border(
        left=Side(border_style="thin", color="1E3A8A"),
        right=Side(border_style="thin", color="1E3A8A"),
        top=Side(border_style="thin", color="1E3A8A"),
        bottom=Side(border_style="thin", color="1E3A8A"),
    )
}

BODY_ALIGNMENT = Alignment(vertical="center", wrap_text=True)
BODY_BORDER = Border(
    left=Side(border_style="thin", color="D1D5DB"),
    right=Side(border_style="thin", color="D1D5DB"),
    top=Side(border_style="thin", color="D1D5DB"),
    bottom=Side(border_style="thin", color="D1D5DB"),
)

HEADERS = [
    "Código de Recepción",
    "Fecha de Recepción",
    "Tipo de Documento",
    "Código de Documento",
    "Fecha del Documento",
    "Establecimiento de Procedencia",
    "Microred",
    "Área solicitante",
    "Jefe que autoriza",
    "Personal que envía",
    "Tipo de Equipo",
    "Marca",
    "Número de Serie",
    "Código Patrimonial",
    "ID Sticker",
]


def _valor_fecha(fecha):
    if not fecha:
        return ""
    if isinstance(fecha, datetime):
        return fecha.strftime("%d/%m/%Y %H:%M")
    try:
        return fecha.strftime("%d/%m/%Y")
    except Exception:
        return str(fecha)


def generar_excel_recepciones(recepciones: Iterable[RecepcionEquipo]) -> HttpResponse:
    """
    Genera un archivo Excel con todas las recepciones y sus detalles.
    Cada fila corresponde a un equipo dentro de la recepción.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "Recepciones"
    total_filas = 0
    total_recepciones = 0
    equipos_por_establecimiento = Counter()
    equipos_por_microred = Counter()
    equipos_por_tipo = Counter()

    # Encabezados
    ws.append(HEADERS)
    for col_idx, _ in enumerate(HEADERS, start=1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = HEADER_STYLE["font"]
        cell.fill = HEADER_STYLE["fill"]
        cell.alignment = HEADER_STYLE["alignment"]
        cell.border = HEADER_STYLE["border"]

    # Contenido
    for recepcion in recepciones:
        total_recepciones += 1
        doc = recepcion.idDocumento
        establecimiento = recepcion.idEstablecimiento
        micro = establecimiento.idMicroRed if establecimiento else None
        area = recepcion.idAreaProcedencia
        jefe = recepcion.idPersonalJefe
        envia = recepcion.idPersonalEnvia
        try:
            detalles = list(recepcion.detalles.all())
        except Exception:
            detalles = []
        if not detalles:
            detalles = [None]

        for detalle in detalles:
            equipo = getattr(detalle, "idEquipoInformatico", None) if detalle else None
            modelo = equipo.idModelo if equipo else None
            marca = modelo.idMarca if modelo else None

            fila = [
                recepcion.CodigoRecepcion or "",
                _valor_fecha(recepcion.fechaDeRecepcion),
                doc.idTipoDocumento.nombreTipoDocumento if doc and doc.idTipoDocumento else "",
                doc.codigoDocumento if doc else "",
                _valor_fecha(doc.fechaDeDocumento) if doc else "",
                establecimiento.NombreEstablecimiento if establecimiento else "",
                micro.nombreMicroRed if micro else "",
                area.areaNombre if area else "",
                f"{jefe.Nombres} {jefe.ApellidoPaterno} {jefe.ApellidoMaterno}".strip() if jefe else "",
                f"{envia.Nombres} {envia.ApellidoPaterno} {envia.ApellidoMaterno}".strip() if envia else "",
                equipo.idTipoEquipo.nombre if equipo and equipo.idTipoEquipo else "",
                marca.nombreMarca if marca else "",
                equipo.numeroSerie if equipo else "",
                equipo.codigoPatrimonial if equipo else "",
                getattr(detalle, "stickerId", "") if detalle else "",
            ]

            ws.append(fila)
            total_filas += 1
            for col_idx, value in enumerate(fila, start=1):
                cell = ws.cell(row=ws.max_row, column=col_idx)
                cell.alignment = BODY_ALIGNMENT
                cell.border = BODY_BORDER
            if establecimiento:
                equipos_por_establecimiento[establecimiento.NombreEstablecimiento] += 1
            if micro:
                equipos_por_microred[micro.nombreMicroRed] += 1
            if equipo and equipo.idTipoEquipo:
                equipos_por_tipo[equipo.idTipoEquipo.nombre] += 1

    # Estilo adicional
    ws.freeze_panes = "A2"
    last_col = get_column_letter(len(HEADERS))
    ws.auto_filter.ref = f"A1:{last_col}{ws.max_row}"

    # Ajuste de ancho mínimo/óptimo
    for col_idx, header in enumerate(HEADERS, start=1):
        max_len = len(header)
        for row in ws.iter_rows(min_row=2, min_col=col_idx, max_col=col_idx):
            cell_val = row[0].value
            if cell_val:
                max_len = max(max_len, len(str(cell_val)))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, 50)

    # Hoja de resumen ejecutivo
    resumen = wb.create_sheet("Resumen")
    resumen["A1"] = "Reporte de Recepciones"
    resumen["A1"].font = Font(size=14, bold=True, color="0F172A")
    resumen["A2"] = f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    resumen["A2"].font = Font(size=10, color="475569")

    resumen.append([])
    resumen.append(["Métrica", "Valor"])
    resumen["A4"].font = HEADER_STYLE["font"]
    resumen["A4"].fill = HEADER_STYLE["fill"]
    resumen["A4"].alignment = HEADER_STYLE["alignment"]
    resumen["A4"].border = HEADER_STYLE["border"]
    resumen["B4"].font = HEADER_STYLE["font"]
    resumen["B4"].fill = HEADER_STYLE["fill"]
    resumen["B4"].alignment = HEADER_STYLE["alignment"]
    resumen["B4"].border = HEADER_STYLE["border"]

    resumen.append(["Total de recepciones", total_recepciones])
    resumen.append(["Total de equipos detallados", total_filas])
    resumen.append([])

    # Top por establecimiento
    resumen.append(["Top establecimientos (equipos)", "Cantidad"])
    h_row = resumen.max_row
    for col in ("A", "B"):
        resumen[f"{col}{h_row}"].font = HEADER_STYLE["font"]
        resumen[f"{col}{h_row}"].fill = HEADER_STYLE["fill"]
        resumen[f"{col}{h_row}"].alignment = HEADER_STYLE["alignment"]
        resumen[f"{col}{h_row}"].border = HEADER_STYLE["border"]

    for nombre, cant in equipos_por_establecimiento.most_common(5):
        resumen.append([nombre, cant])

    resumen.append([])
    resumen.append(["Top tipos de equipo", "Cantidad"])
    h_row = resumen.max_row
    for col in ("A", "B"):
        resumen[f"{col}{h_row}"].font = HEADER_STYLE["font"]
        resumen[f"{col}{h_row}"].fill = HEADER_STYLE["fill"]
        resumen[f"{col}{h_row}"].alignment = HEADER_STYLE["alignment"]
        resumen[f"{col}{h_row}"].border = HEADER_STYLE["border"]

    for nombre, cant in equipos_por_tipo.most_common(5):
        resumen.append([nombre, cant])

    resumen.column_dimensions["A"].width = 45
    resumen.column_dimensions["B"].width = 18

    # Construir respuesta HTTP
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    filename = f"Recepciones_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response

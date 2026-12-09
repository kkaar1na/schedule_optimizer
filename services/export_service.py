import io
from xml.sax.saxutils import escape
import zipfile


WEEKDAY_NAMES = [
    "Понедельник",
    "Вторник",
    "Среда",
    "Четверг",
    "Пятница",
    "Суббота",
    "Воскресенье"
]

LESSON_TYPE_LABELS = {
    "lecture": "Лекция",
    "practice": "Практика"
}


def _slot_label(item: dict) -> str:
    start = int(item.get("time_slot", 1))
    duration = int(item.get("duration", 1) or 1)
    if duration > 1:
        return f"{start}–{start + duration - 1}"
    return str(start)


def _col_letter(index: int) -> str:
    result = ""
    current = index
    while current > 0:
        current, remainder = divmod(current - 1, 26)
        result = chr(65 + remainder) + result
    return result


def export_schedule_xlsx(schedule_items: list[dict], title: str = "Расписание") -> bytes:
    headers = [
        "День недели",
        "Пара",
        "Предмет",
        "Формат",
        "Преподаватель",
        "Группа",
        "Аудитория",
        "Длительность"
    ]
    rows: list[list[str]] = [headers]
    ordered = sorted(
        schedule_items,
        key=lambda item: (
            int(item.get("day", 1)),
            int(item.get("time_slot", 1)),
            str(item.get("group", "")),
            str(item.get("subject", ""))
        )
    )
    for item in ordered:
        day_idx = int(item.get("day", 1)) - 1
        day_name = (
            WEEKDAY_NAMES[day_idx]
            if 0 <= day_idx < len(WEEKDAY_NAMES)
            else f"День {day_idx + 1}"
        )
        raw_type = item.get("lesson_type") or ""
        lesson_type = LESSON_TYPE_LABELS.get(raw_type, raw_type or "—")
        rows.append([
            day_name,
            _slot_label(item),
            str(item.get("subject", "")),
            lesson_type,
            str(item.get("teacher", "")),
            str(item.get("group", "")),
            str(item.get("room", "")),
            str(item.get("duration", 1))
        ])

    col_widths = [
        max(12, min(42, max(len(row[col]) for row in rows) + 3))
        for col in range(len(headers))
    ]
    cols_xml = "".join(
        f'<col min="{idx}" max="{idx}" width="{width}" customWidth="1"/>'
        for idx, width in enumerate(col_widths, start=1)
    )

    sheet_rows_xml = []
    for row_idx, row in enumerate(rows, start=1):
        style_attr = ' s="1"' if row_idx == 1 else ""
        cells = []
        for col_idx, value in enumerate(row, start=1):
            ref = f"{_col_letter(col_idx)}{row_idx}"
            cells.append(
                f'<c r="{ref}" t="inlineStr"{style_attr}>'
                f"<is><t>{escape(value)}</t></is></c>"
            )
        sheet_rows_xml.append(f'<row r="{row_idx}">{"".join(cells)}</row>')

    safe_sheet_name = "".join(
        ch for ch in title if ch not in r"[]:*?/\\"
    )[:31] or "Расписание"

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<cols>{cols_xml}</cols>"
        f'<sheetData>{"".join(sheet_rows_xml)}</sheetData>'
        "</worksheet>"
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        "</fonts>"
        '<fills count="3">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF2456A3"/></patternFill></fill>'
        "</fills>"
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
        "</cellXfs>"
        "</styleSheet>"
    )

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        "<sheets>"
        f'<sheet name="{escape(safe_sheet_name)}" sheetId="1" r:id="rId1"/>'
        "</sheets>"
        "</workbook>"
    )

    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        'Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
        "</Relationships>"
    )

    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
    )

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types_xml)
        archive.writestr("_rels/.rels", root_rels_xml)
        archive.writestr("xl/workbook.xml", workbook_xml)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml)
        archive.writestr("xl/styles.xml", styles_xml)
        archive.writestr("xl/worksheets/sheet1.xml", sheet_xml)

    return buffer.getvalue()

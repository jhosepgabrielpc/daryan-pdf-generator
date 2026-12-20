import io
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image as RLImage,
    KeepTogether,
)

# Reutilizamos el emparejador completo de la Etapa 2
from emparejador_pedido import emparejar_items_y_links, leer_mensaje_por_consola
from procesador_cola import ARCHIVO_LINKS, MAX_LINKS, leer_links_desde_archivo

CARPETA_SALIDAS = Path("salidas")

# Paleta oficial DARYAN FASHION (inspirada en tu logo)
COLOR_MAGENTA = colors.HexColor("#C90878")
COLOR_MAGENTA_OSCURO = colors.HexColor("#8E0A58")
COLOR_ROSA_FONDO = colors.HexColor("#FDF2F8")
COLOR_ROSA_TARJETA = colors.HexColor("#FCE7F3")
COLOR_ROSA_BORDE = colors.HexColor("#F3C4DF")
COLOR_TEXTO = colors.HexColor("#1F2937")
COLOR_TEXTO_SUAVE = colors.HexColor("#6B7280")


def buscar_archivo_logo() -> Path | None:
    """Busca automáticamente tu logo en la raíz del proyecto."""
    posibles = ["logo_daryan.png", "logo_daryan.jpg", "logo_daryan.jpeg", "logo.png", "logo.jpg"]
    for nombre in posibles:
        ruta = Path(nombre)
        if ruta.exists():
            return ruta
    return None


def preparar_logo_redondeado(ruta_logo: Path, size_px: int = 400) -> io.BytesIO | None:
    """
    Recorta el logo en un círculo perfecto con bordes suaves (antialiasing)
    y fondo transparente en formato PNG en memoria RAM.
    """
    if not ruta_logo or not ruta_logo.exists():
        return None

    img = Image.open(ruta_logo).convert("RGBA")

    # Recorte centrado cuadrado antes de hacer el círculo (evita deformación)
    ancho, alto = img.size
    lado = min(ancho, alto)
    izq = (ancho - lado) // 2
    arr = (alto - lado) // 2
    img = img.crop((izq, arr, izq + lado, arr + lado))

    # Redimensionar con alta calidad
    img = img.resize((size_px, size_px), Image.Resampling.LANCZOS)

    # Máscara circular con supersampling (x4) para bordes nítidos
    escala = 4
    mascara_grande = Image.new("L", (size_px * escala, size_px * escala), 0)
    draw = ImageDraw.Draw(mascara_grande)
    draw.ellipse((0, 0, size_px * escala - 1, size_px * escala - 1), fill=255)
    mascara = mascara_grande.resize((size_px, size_px), Image.Resampling.LANCZOS)

    img.putalpha(mascara)

    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


def _escapar_html(texto: str) -> str:
    return (
        (texto or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _fmt_bs(valor) -> str:
    if valor is None:
        return "—"
    if isinstance(valor, float) and valor.is_integer():
        return f"Bs. {int(valor)}"
    if isinstance(valor, float):
        return f"Bs. {valor:.2f}".rstrip("0").rstrip(".")
    return f"Bs. {valor}"


def generar_pdf_daryan_v2(
    pedido: dict,
    nombre_cliente: str,
    codigo_cliente: str,
    telefono_cliente: str,
) -> Path:
    """
    Genera el comprobante PDF profesional de DARYAN FASHION con:
    - Logo circular (sin letras extra) y fecha/hora de generación
    - Datos del cliente en tarjeta rosa suave (Clienta/e, Código, Teléfono, Total ítems)
    - Tabla: # | Imagen | Descripción | USD | Bs
    - Resumen financiero centrado extraído del mensaje de WhatsApp
    - Mensaje de agradecimiento elegante
    """
    CARPETA_SALIDAS.mkdir(parents=True, exist_ok=True)
    fecha_archivo = datetime.now().strftime("%Y%m%d_%H%M%S")
    codigo_limpio = "".join(c for c in codigo_cliente if c.isalnum() or c in ("-", "_")) or "PEDIDO"
    ruta_pdf = CARPETA_SALIDAS / f"Pedido_{codigo_limpio}_{fecha_archivo}.pdf"

    doc = SimpleDocTemplate(
        str(ruta_pdf),
        pagesize=letter,
        leftMargin=0.5 * inch,
        rightMargin=0.5 * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
        title=f"Comprobante {codigo_cliente} - DARYAN FASHION",
    )

    estilos = getSampleStyleSheet()

    st_fecha = ParagraphStyle(
        "FechaHeader",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=COLOR_TEXTO_SUAVE,
        alignment=2,  # Derecha
        leading=13,
    )
    st_titulo_comp = ParagraphStyle(
        "TituloComp",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        textColor=COLOR_MAGENTA_OSCURO,
        alignment=2,
        spaceAfter=2,
    )
    st_label = ParagraphStyle(
        "Label",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=COLOR_MAGENTA_OSCURO,
    )
    st_valor = ParagraphStyle(
        "Valor",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=COLOR_TEXTO,
    )
    st_th = ParagraphStyle(
        "TH",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=colors.white,
        alignment=1,
    )
    st_th_izq = ParagraphStyle(
        "THIzq",
        parent=st_th,
        alignment=0,
    )
    st_num = ParagraphStyle(
        "Num",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=COLOR_MAGENTA_OSCURO,
        alignment=1,
    )
    st_desc = ParagraphStyle(
        "Desc",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=8.2,
        leading=11,
        textColor=COLOR_TEXTO,
    )
    st_precio = ParagraphStyle(
        "Precio",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=COLOR_TEXTO,
        alignment=1,
    )
    st_precio_bs = ParagraphStyle(
        "PrecioBs",
        parent=st_precio,
        textColor=COLOR_MAGENTA_OSCURO,
    )
    st_sin_img = ParagraphStyle(
        "SinImg",
        parent=estilos["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=7.5,
        textColor=COLOR_TEXTO_SUAVE,
        alignment=1,
    )
    st_resumen_titulo = ParagraphStyle(
        "ResumenTitulo",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        textColor=colors.white,
        alignment=0,
    )
    st_res_lbl = ParagraphStyle(
        "ResLbl",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=8.8,
        textColor=COLOR_TEXTO,
    )
    st_res_val = ParagraphStyle(
        "ResVal",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.8,
        textColor=COLOR_TEXTO,
        alignment=2,
    )
    st_res_destacado_lbl = ParagraphStyle(
        "ResDestLbl",
        parent=st_res_lbl,
        fontName="Helvetica-Bold",
        fontSize=9.8,
        textColor=COLOR_MAGENTA_OSCURO,
    )
    st_res_destacado_val = ParagraphStyle(
        "ResDestVal",
        parent=st_res_val,
        fontSize=10.2,
        textColor=COLOR_MAGENTA,
    )
    st_gracias = ParagraphStyle(
        "Gracias",
        parent=estilos["Normal"],
        fontName="Helvetica-BoldOblique",
        fontSize=10,
        textColor=COLOR_MAGENTA_OSCURO,
        alignment=1,
        spaceBefore=6,
        spaceAfter=2,
    )
    st_gracias_sub = ParagraphStyle(
        "GraciasSub",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=8.2,
        textColor=COLOR_TEXTO_SUAVE,
        alignment=1,
    )

    elementos = []
    ancho_total = 7.5 * inch

    # ---------------------------------------------------------
    # 1. ENCABEZADO: LOGO CIRCULAR + FECHA/HORA DE GENERACIÓN
    # ---------------------------------------------------------
    fecha_legible = datetime.now().strftime("%d/%m/%Y %H:%M")
    ruta_logo = buscar_archivo_logo()
    logo_buffer = preparar_logo_redondeado(ruta_logo) if ruta_logo else None

    if logo_buffer:
        celda_logo = RLImage(logo_buffer, width=0.95 * inch, height=0.95 * inch)
    else:
        celda_logo = Paragraph("<b>LOGO</b><br/>(guarda logo_daryan.jpg)", st_sin_img)

    info_derecha = [
        Paragraph("COMPROBANTE DE PEDIDO", st_titulo_comp),
        Paragraph(f"Generado el {fecha_legible}", st_fecha),
    ]

    tabla_header = Table(
        [[celda_logo, info_derecha]],
        colWidths=[1.2 * inch, ancho_total - 1.2 * inch],
    )
    tabla_header.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (-1, -1), 2, COLOR_MAGENTA),
        ])
    )
    elementos.append(tabla_header)
    elementos.append(Spacer(1, 0.16 * inch))

    # ---------------------------------------------------------
    # 2. TARJETA DE DATOS DEL CLIENTE
    # ---------------------------------------------------------
    items = pedido.get("items", [])
    resumen = pedido.get("resumen", {})

    datos_cliente = [
        [
            Paragraph("Clienta/e:", st_label),
            Paragraph(_escapar_html(nombre_cliente), st_valor),
            Paragraph("Código:", st_label),
            Paragraph(_escapar_html(codigo_cliente), st_valor),
        ],
        [
            Paragraph("Teléfono:", st_label),
            Paragraph(_escapar_html(telefono_cliente), st_valor),
            Paragraph("Total ítems:", st_label),
            Paragraph(str(len(items)), st_valor),
        ],
    ]
    tabla_cliente = Table(
        datos_cliente,
        colWidths=[0.85 * inch, 3.65 * inch, 0.9 * inch, 2.1 * inch],
    )
    tabla_cliente.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), COLOR_ROSA_FONDO),
            ("BOX", (0, 0), (-1, -1), 1, COLOR_ROSA_BORDE),
            ("INNERGRID", (0, 0), (-1, -1), 0.3, COLOR_ROSA_BORDE),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    elementos.append(tabla_cliente)
    elementos.append(Spacer(1, 0.18 * inch))

    # ---------------------------------------------------------
    # 3. TABLA DE PRODUCTOS: # | Imagen | Descripción | USD | Bs
    # Anchos: 0.40 + 0.95 + 4.55 + 0.75 + 0.85 = 7.50 in
    # ---------------------------------------------------------
    filas_tabla = [
        [
            Paragraph("#", st_th),
            Paragraph("Imagen", st_th),
            Paragraph("Descripción del Producto", st_th_izq),
            Paragraph("USD", st_th),
            Paragraph("Bs", st_th),
        ]
    ]

    for prod in items:
        numero = Paragraph(str(prod.get("numero", "-")), st_num)

        img_buffer = prod.get("imagen_buffer")
        if img_buffer:
            img_buffer.seek(0)
            celda_img = RLImage(img_buffer, width=0.75 * inch, height=0.95 * inch, kind="proportional")
        else:
            celda_img = Paragraph("Sin imagen", st_sin_img)

        titulo_seguro = _escapar_html(prod.get("titulo") or "Producto sin título")
        if prod.get("no_llegara"):
            titulo_seguro += (
                '<br/><font color="#B91C1C"><b>'
                'Estado: Este producto no llegó / no llegará.'
                '</b></font>'
            )
        elif prod.get("en_camino"):
            titulo_seguro += (
                '<br/><font color="#B45309"><b>'
                'Estado: Pendiente de llegada / Entrega reprogramada.'
                '</b></font>'
            )
        elif prod.get("observacion"):
            titulo_seguro += (
                f'<br/><font color="#6B7280"><i>'
                f'Nota: {_escapar_html(prod["observacion"])}'
                f'</i></font>'
            )
        celda_titulo = Paragraph(titulo_seguro, st_desc)

        usd_val = prod.get("precio_usd")
        usd_txt = f"${usd_val}" if usd_val is not None else "—"
        celda_usd = Paragraph(usd_txt, st_precio)

        bs_val = prod.get("precio_bs")
        bs_txt = _fmt_bs(bs_val) if bs_val is not None else "—"
        celda_bs = Paragraph(bs_txt, st_precio_bs)

        filas_tabla.append([numero, celda_img, celda_titulo, celda_usd, celda_bs])

    tabla_productos = Table(
        filas_tabla,
        colWidths=[0.40 * inch, 0.95 * inch, 4.55 * inch, 0.75 * inch, 0.85 * inch],
        repeatRows=1,
    )
    tabla_productos.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), COLOR_MAGENTA),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COLOR_ROSA_FONDO]),
            ("GRID", (0, 0), (-1, -1), 0.45, COLOR_ROSA_BORDE),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (1, -1), "CENTER"),
            ("ALIGN", (3, 0), (4, -1), "CENTER"),
            ("LEFTPADDING", (2, 0), (2, -1), 8),
            ("RIGHTPADDING", (2, 0), (2, -1), 8),
            ("TOPPADDING", (0, 1), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
        ])
    )
    elementos.append(tabla_productos)
    elementos.append(Spacer(1, 0.2 * inch))

    # ---------------------------------------------------------
    # 4. BLOQUE RESUMEN DEL PEDIDO (CENTRADO)
    # ---------------------------------------------------------
    filas_resumen = [
        [Paragraph("RESUMEN DEL PEDIDO", st_resumen_titulo), ""],
        [Paragraph("Total del pedido:", st_res_lbl), Paragraph(_fmt_bs(resumen.get("total")), st_res_val)],
    ]

    acumulado = resumen.get("acumulado_texto")
    if acumulado:
        filas_resumen.append([
            Paragraph("Tarjeta de regalo — Acumulado:", st_res_lbl),
            Paragraph(_escapar_html(acumulado), st_res_val),
        ])
    filas_resumen.append([
        Paragraph("Perforaciones:", st_res_lbl),
        Paragraph(str(resumen.get("perforaciones", 0)), st_res_val),
    ])

    descuento = resumen.get("descuento") or 0
    if descuento > 0:
        filas_resumen.append([
            Paragraph("Descuento aplicado:", st_res_lbl),
            Paragraph(f"- {_fmt_bs(descuento)}", st_res_val),
        ])

    total_desc = resumen.get("total_con_descuento")
    if total_desc is None:
        total_desc = resumen.get("total")
    filas_resumen.append([
        Paragraph("Total con Descuento:", st_res_destacado_lbl),
        Paragraph(_fmt_bs(total_desc), st_res_destacado_val),
    ])

    tipo_pago = resumen.get("tipo_pago", "")
    lbl_adelanto = "Adelanto del 50%:" if "50%" in str(tipo_pago) else "Adelanto:"
    filas_resumen.append([
        Paragraph(lbl_adelanto, st_res_lbl),
        Paragraph(_fmt_bs(resumen.get("adelanto")), st_res_val),
    ])
    filas_resumen.append([
        Paragraph("Saldo restante:", st_res_destacado_lbl),
        Paragraph(_fmt_bs(resumen.get("saldo")), st_res_destacado_val),
    ])

    tabla_resumen = Table(
        filas_resumen,
        colWidths=[2.3 * inch, 1.9 * inch],
        hAlign="CENTER",
    )
    tabla_resumen.setStyle(
        TableStyle([
            ("SPAN", (0, 0), (1, 0)),
            ("BACKGROUND", (0, 0), (1, 0), COLOR_MAGENTA_OSCURO),
            ("BACKGROUND", (0, 1), (1, -1), COLOR_ROSA_FONDO),
            ("BOX", (0, 0), (1, -1), 1, COLOR_MAGENTA),
            ("LINEBELOW", (0, 1), (1, -2), 0.35, COLOR_ROSA_BORDE),
            ("BACKGROUND", (0, -3), (1, -3), COLOR_ROSA_TARJETA),
            ("BACKGROUND", (0, -1), (1, -1), COLOR_ROSA_TARJETA),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ])
    )

    bloque_cierre = [tabla_resumen]

    # ---------------------------------------------------------
    # 5. MENSAJE DE AGRADECIMIENTO
    # ---------------------------------------------------------
    bloque_cierre.append(Spacer(1, 0.22 * inch))
    bloque_cierre.append(Paragraph("¡Gracias por tu compra y por confiar en DARYAN FASHION!", st_gracias))
    bloque_cierre.append(Paragraph("Cualquier consulta estamos para atenderte.", st_gracias_sub))

    elementos.append(KeepTogether(bloque_cierre))

    doc.build(elementos)
    return ruta_pdf


if __name__ == "__main__":
    from validadores import (
        pedir_dato_validado_consola,
        validar_nombre_cliente,
        clasificar_codigo_pedido,
        validar_telefono,
    )

    print("=" * 65)
    print("GENERADOR DE COMPROBANTE PDF — DARYAN FASHION (ETAPA 4)")
    print("=" * 65)

    r_nombre = pedir_dato_validado_consola("Nombre de la clienta/e: ", validar_nombre_cliente)
    r_codigo = pedir_dato_validado_consola("Código de pedido      : ", clasificar_codigo_pedido)
    r_telefono = pedir_dato_validado_consola("Teléfono (8 dígitos)  : ", validar_telefono)

    nombre = r_nombre["valor"]
    codigo = r_codigo["valor"]
    telefono = r_telefono["valor"]

    print(f"  ✅ Clasificado en: {r_codigo['departamento']} (carpeta: {r_codigo['carpeta']})")

    links = leer_links_desde_archivo(ARCHIVO_LINKS, limite=MAX_LINKS)
    if not links:
        print(f"ERROR: No hay links en '{ARCHIVO_LINKS}'.")
    else:
        print(f"\nSe detectaron {len(links)} link(s) en '{ARCHIVO_LINKS}'.")
        mensaje = leer_mensaje_por_consola()
        if not mensaje.strip():
            print("ERROR: No se pegó ningún mensaje.")
        else:
            pedido = emparejar_items_y_links(mensaje, links)
            ruta_final = generar_pdf_daryan_v2(pedido, nombre, codigo, telefono)
            print("\n" + "=" * 65)
            print(f"PDF GENERADO CON ÉXITO: {ruta_final}")
            print(f"Departamento asignado : {r_codigo['departamento']} ({r_codigo['carpeta']})")
            print("=" * 65)

    from supabase_db import guardar_pedido_completo_en_supabase

    datos_validados = {
        "nombre": nombre,
        "codigo": codigo,
        "telefono": telefono,
        "prefijo": r_codigo["prefijo"],
        "departamento": r_codigo["departamento"],
        "carpeta": r_codigo["carpeta"],
    }
    res_sb = guardar_pedido_completo_en_supabase(datos_validados, pedido, ruta_final)
    print(f"✅ Guardado en Supabase | ID: {res_sb['pedido_id']}")
    print(f"   Ítems registrados : {res_sb['items_guardados']}")
    print(f"   Carpeta Storage   : {res_sb['pdf_ruta_storage']}")
    print(f"   URL del PDF       : {res_sb['pdf_url']}")
        
from datetime import datetime
from pathlib import Path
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
)

# Reutilizamos tu cola de la Etapa 3
from procesador_cola import (
    ARCHIVO_LINKS,
    MAX_LINKS,
    leer_links_desde_archivo,
    procesar_cola_links,
)

CARPETA_SALIDAS = Path("salidas")


def generar_pdf_factura(
    productos: list[dict],
    nombre_cliente: str,
    codigo_cliente: str,
    telefono_cliente: str,
    nombre_tienda: str = "DARYAN FASHION",
) -> Path:
    """
    Genera un PDF tipo factura en tamaño Carta con:
    - Cabecera de la tienda y datos del cliente (Nombre, Código, Teléfono).
    - Tabla con columnas: # | Imagen | Producto (título).
    """
    CARPETA_SALIDAS.mkdir(parents=True, exist_ok=True)
    fecha_archivo = datetime.now().strftime("%Y%m%d_%H%M%S")
    codigo_limpio = "".join(c for c in codigo_cliente if c.isalnum() or c in ("-", "_")) or "PEDIDO"
    ruta_pdf = CARPETA_SALIDAS / f"Pedido_{codigo_limpio}_{fecha_archivo}.pdf"

    # Márgenes limpios (0.5 pulgadas a los lados)
    doc = SimpleDocTemplate(
        str(ruta_pdf),
        pagesize=letter,
        leftMargin=0.5 * inch,
        rightMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
        title=f"Pedido {codigo_cliente}",
    )

    estilos = getSampleStyleSheet()

    estilo_tienda = ParagraphStyle(
        "Tienda",
        parent=estilos["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=colors.HexColor("#111827"),
        spaceAfter=2,
    )
    estilo_subtitulo = ParagraphStyle(
        "Subtitulo",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#6B7280"),
        spaceAfter=10,
    )
    estilo_label = ParagraphStyle(
        "Label",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=colors.HexColor("#374151"),
    )
    estilo_valor = ParagraphStyle(
        "Valor",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#111827"),
    )
    estilo_header_tabla = ParagraphStyle(
        "HeaderTabla",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=colors.white,
        alignment=1,  # Centrado
    )
    estilo_titulo_prod = ParagraphStyle(
        "TituloProd",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#1F2937"),
    )
    estilo_num = ParagraphStyle(
        "Num",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=colors.HexColor("#111827"),
        alignment=1,
    )
    estilo_sin_img = ParagraphStyle(
        "SinImg",
        parent=estilos["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=8,
        textColor=colors.HexColor("#9CA3AF"),
        alignment=1,
    )

    elementos = []

    # ---------------------------------------------------------
    # 1. ENCABEZADO DE LA TIENDA
    # ---------------------------------------------------------
    fecha_legible = datetime.now().strftime("%d/%m/%Y %H:%M")
    elementos.append(Paragraph(nombre_tienda, estilo_tienda))
    elementos.append(Paragraph(f"Comprobante de pedido • Generado el {fecha_legible}", estilo_subtitulo))

    # ---------------------------------------------------------
    # 2. RECUADRO DE DATOS DEL CLIENTE (ancho total = 7.5 in)
    # ---------------------------------------------------------
    datos_cliente = [
        [
            Paragraph("Cliente:", estilo_label),
            Paragraph(nombre_cliente, estilo_valor),
            Paragraph("Código:", estilo_label),
            Paragraph(codigo_cliente, estilo_valor),
        ],
        [
            Paragraph("Teléfono:", estilo_label),
            Paragraph(telefono_cliente, estilo_valor),
            Paragraph("Total ítems:", estilo_label),
            Paragraph(str(len(productos)), estilo_valor),
        ],
    ]
    tabla_cliente = Table(
        datos_cliente,
        colWidths=[0.9 * inch, 3.6 * inch, 0.9 * inch, 2.1 * inch],
    )
    tabla_cliente.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F3F4F6")),
            ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#D1D5DB")),
            ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E5E7EB")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    elementos.append(tabla_cliente)
    elementos.append(Spacer(1, 0.2 * inch))

    # ---------------------------------------------------------
    # 3. TABLA DE PRODUCTOS (# | Imagen | Descripción)
    # Ancho total = 0.45 + 1.05 + 6.00 = 7.50 pulgadas
    # ---------------------------------------------------------
    filas_tabla = [
        [
            Paragraph("#", estilo_header_tabla),
            Paragraph("Imagen", estilo_header_tabla),
            Paragraph("Descripción del Producto", estilo_header_tabla),
        ]
    ]

    for prod in productos:
        numero = Paragraph(str(prod.get("numero", "-")), estilo_num)

        # Imagen desde memoria RAM (io.BytesIO)
        img_buffer = prod.get("imagen_buffer")
        if img_buffer:
            img_buffer.seek(0)
            celda_img = RLImage(img_buffer, width=0.8 * inch, height=1.0 * inch, kind="proportional")
        else:
            celda_img = Paragraph("Sin imagen", estilo_sin_img)

        titulo_texto = prod.get("titulo") or "Producto sin título"
        # Escapar caracteres especiales básicos para que Paragraph no falle con '&' o '<'
        titulo_seguro = (
            titulo_texto
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        celda_titulo = Paragraph(titulo_seguro, estilo_titulo_prod)

        filas_tabla.append([numero, celda_img, celda_titulo])

    tabla_productos = Table(
        filas_tabla,
        colWidths=[0.45 * inch, 1.05 * inch, 6.00 * inch],
        repeatRows=1,  # Repite la cabecera si salta a una 2da página
    )

    tabla_productos.setStyle(
        TableStyle([
            # Cabecera oscura
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111827")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),

            # Filas alternadas suaves (tipo factura)
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),

            # Bordes y alineación
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (1, -1), "CENTER"),
            ("LEFTPADDING", (2, 1), (2, -1), 10),
            ("RIGHTPADDING", (2, 1), (2, -1), 10),
            ("TOPPADDING", (0, 1), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
        ])
    )

    elementos.append(tabla_productos)
    elementos.append(Spacer(1, 0.2 * inch))

    # Pie simple
    elementos.append(
        Paragraph(
            "Nota: Imágenes y títulos extraídos automáticamente desde los enlaces proporcionados.",
            estilo_subtitulo,
        )
    )

    # Construir el archivo PDF
    doc.build(elementos)
    return ruta_pdf


if __name__ == "__main__":
    print("=" * 60)
    print("GENERADOR DE PDF SHEIN (ETAPA 4)")
    print("=" * 60)

    nombre = input("Nombre del cliente: ").strip() or "Cliente Demo"
    codigo = input("Código de pedido  : ").strip() or "DF-001"
    telefono = input("Teléfono          : ").strip() or "00000000"

    links = leer_links_desde_archivo(ARCHIVO_LINKS, limite=MAX_LINKS)
    if not links:
        print("ERROR: No hay links en 'links.txt'.")
    else:
        print(f"\nProcesando {len(links)} link(s) desde 'links.txt'...")
        productos = procesar_cola_links(links)
        ruta_final = generar_pdf_factura(productos, nombre, codigo, telefono)
        print("\n" + "=" * 60)
        print(f"PDF GENERADO CON ÉXITO: {ruta_final}")
        print("=" * 60)
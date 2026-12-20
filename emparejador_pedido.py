from pathlib import Path
from parser_pedido import parsear_mensaje_pedido
from procesador_cola import (
    ARCHIVO_LINKS,
    MAX_LINKS,
    leer_links_desde_archivo,
    procesar_cola_links,
)


def emparejar_items_y_links(mensaje: str, links: list[str], solo_activos: bool = True) -> dict:
    """
    Combina el mensaje parseado (precios en Bs y USD) con los links extraídos de SHEIN.

    Reglas de emparejamiento:
    - Caso A: len(links) == len(items_todos) -> Empareja 1 a 1 con todos (incluye NO LLEGARÁ).
    - Caso B: len(links) == len(items_activos) -> Empareja solo con los que SÍ llegarán.
    - Caso C: Cualquier otra cantidad -> Empareja en orden hasta donde alcancen y deja advertencia.
    """
    datos_msg = parsear_mensaje_pedido(mensaje)
    items_todos = datos_msg["items"]
    items_activos = [it for it in items_todos if not it["no_llegara"]]

    advertencias = []

    if len(links) == len(items_todos) and len(items_todos) > 0:
        objetivos = items_todos
        modo_usado = "todos_los_items"
    elif len(links) == len(items_activos) and len(items_activos) > 0:
        objetivos = items_activos
        modo_usado = "solo_items_activos"
        omitidos = len(items_todos) - len(items_activos)
        if omitidos > 0:
            advertencias.append(
                f"Se omitieron {omitidos} ítem(s) marcados como 'NO LLEGARÁ' al emparejar con los {len(links)} link(s)."
            )
    else:
        objetivos = items_activos if solo_activos else items_todos
        modo_usado = "emparejamiento_parcial"
        advertencias.append(
            f"Atención: Tienes {len(links)} link(s) en links.txt, pero el mensaje tiene "
            f"{len(items_todos)} ítem(s) en total ({len(items_activos)} activo(s)). "
            "Se emparejarán en orden hasta donde coincidan."
        )

    # Extraer título e imágenes con Playwright (Etapa 3 de la Beta)
    print(f"\n[ETAPA 2] Modo de emparejamiento: {modo_usado}")
    for adv in advertencias:
        print(f"  ⚠️  {adv}")

    productos_scrapeados = procesar_cola_links(links)

    # Unir cada producto scrapeado con su precio Bs/USD del mensaje
    items_finales = []
    total_parejas = min(len(productos_scrapeados), len(objetivos))

    for i in range(total_parejas):
        prod = productos_scrapeados[i]
        info_precio = objetivos[i]

        items_finales.append({
            "numero": info_precio["numero"],
            "url": prod["url"],
            "titulo": prod["titulo"],
            "imagen_url": prod["imagen_url"],
            "imagen_buffer": prod["imagen_buffer"],
            "estado_scraping": prod["estado"],
            "precio_bs": info_precio["precio_bs"],
            "bs_original": info_precio["bs_original"],
            "precio_usd": info_precio["precio_usd"],
            "fue_ajustado": info_precio["fue_ajustado"],
            "no_llegara": info_precio["no_llegara"],
            "en_camino": info_precio.get("en_camino", False),
            "observacion": info_precio.get("observacion"),
        })

    # Si sobraron links sin precio en el mensaje
    for i in range(total_parejas, len(productos_scrapeados)):
        prod = productos_scrapeados[i]
        items_finales.append({
            "numero": i + 1,
            "url": prod["url"],
            "titulo": prod["titulo"],
            "imagen_url": prod["imagen_url"],
            "imagen_buffer": prod["imagen_buffer"],
            "estado_scraping": prod["estado"],
            "precio_bs": None,
            "bs_original": None,
            "precio_usd": None,
            "fue_ajustado": False,
            "no_llegara": False,
            "en_camino": info_precio.get("en_camino", False),
            "observacion": info_precio.get("observacion"),
        })

    # Si sobraron precios en el mensaje sin link
    for i in range(total_parejas, len(objetivos)):
        info_precio = objetivos[i]
        items_finales.append({
            "numero": info_precio["numero"],
            "url": None,
            "titulo": "Producto sin link proporcionado",
            "imagen_url": None,
            "imagen_buffer": None,
            "estado_scraping": "SIN_LINK",
            "precio_bs": info_precio["precio_bs"],
            "bs_original": info_precio["bs_original"],
            "precio_usd": info_precio["precio_usd"],
            "fue_ajustado": info_precio["fue_ajustado"],
            "no_llegara": info_precio["no_llegara"],
            "en_camino": info_precio.get("en_camino", False),
            "observacion": info_precio.get("observacion"),
        })

    return {
        "items": items_finales,
        "resumen": {
            "total": datos_msg["total"],
            "acumulado_texto": datos_msg["acumulado_texto"],
            "perforaciones": datos_msg["perforaciones"],
            "descuento": datos_msg["descuento"],
            "total_con_descuento": datos_msg["total_con_descuento"],
            "tipo_pago": datos_msg["tipo_pago"],
            "adelanto": datos_msg["adelanto"],
            "saldo": datos_msg["saldo"],
            "nota_entrega": datos_msg["nota_entrega"],
            "en_camino": info_precio.get("en_camino", False),
            "observacion": info_precio.get("observacion"),
        },
        "advertencias": advertencias,
    }


def leer_mensaje_por_consola() -> str:
    """Permite pegar el mensaje completo de WhatsApp en varias líneas dentro de la terminal."""
    print("\nPega el mensaje de WhatsApp del pedido.")
    print("Cuando termines, escribe la palabra FIN en una línea nueva y presiona ENTER:\n")
    lineas = []
    while True:
        try:
            linea = input()
        except EOFError:
            break
        if linea.strip().upper() == "FIN":
            break
        lineas.append(linea)
    return "\n".join(lineas)


if __name__ == "__main__":
    print("=" * 65)
    print("PRUEBA DE EMPAREJAMIENTO: MENSAJE + LINKS (ETAPA 2)")
    print("=" * 65)

    links = leer_links_desde_archivo(ARCHIVO_LINKS, limite=MAX_LINKS)
    if not links:
        print(f"ERROR: No hay links en '{ARCHIVO_LINKS}'.")
    else:
        print(f"Se detectaron {len(links)} link(s) en '{ARCHIVO_LINKS}'.")
        mensaje = leer_mensaje_por_consola()

        if not mensaje.strip():
            print("ERROR: No se pegó ningún mensaje.")
        else:
            pedido = emparejar_items_y_links(mensaje, links)

            print("\n" + "=" * 65)
            print("RESULTADO FINAL EMPAREJADO (LISTO PARA PDF)")
            print("=" * 65)
            for it in pedido["items"]:
                img_ok = "Imagen OK" if it["imagen_buffer"] else "Sin imagen"
                usd_txt = f"${it['precio_usd']} USD" if it["precio_usd"] is not None else "—"
                bs_txt = f"Bs.{it['precio_bs']}" if it["precio_bs"] is not None else "—"
                estado_no = " [NO LLEGARÁ]" if it["no_llegara"] else ""
                ajuste = f" [ajustado desde Bs.{it['bs_original']}]" if it["fue_ajustado"] else ""

                print(f"#{it['numero']} | {bs_txt:>7} | {usd_txt:>8} | {img_ok}{estado_no}{ajuste}")
                print(f"    Título: {(it['titulo'] or '')[:70]}")

            r = pedido["resumen"]
            print("-" * 65)
            print(f"Total: Bs.{r['total']} | Desc: Bs.{r['descuento']} | Total c/ Desc: Bs.{r['total_con_descuento']}")
            print(f"Tipo: {r['tipo_pago']} | Adelanto: Bs.{r['adelanto']} | Saldo: Bs.{r['saldo']}")
            print(f"Acumulado: {r['acumulado_texto']} | Perforaciones: {r['perforaciones']}")
            print("=" * 65)
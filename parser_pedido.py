import re

# TABLA 2 DE OCTUBRE 2026 (USD entero -> Bs)
TABLA_USD_A_BS = {
    1: 39, 2: 45, 3: 69, 4: 82, 5: 103, 6: 124, 7: 144, 8: 165, 9: 171, 10: 191,
    11: 211, 12: 231, 13: 252, 14: 272, 15: 292, 16: 312, 17: 332, 18: 352, 19: 372, 20: 393,
    21: 413, 22: 433, 23: 453, 24: 473, 25: 493, 26: 513, 27: 527, 28: 547, 29: 567, 30: 587,
    31: 607, 32: 627, 33: 647, 34: 658, 35: 678, 36: 698, 37: 717, 38: 737, 39: 757, 40: 776,
    41: 796, 42: 816, 43: 835, 44: 855, 45: 875, 46: 894, 47: 914, 48: 934, 49: 953, 50: 973,
    51: 993, 52: 1012, 53: 1032, 54: 1052, 55: 1071, 56: 1091, 57: 1111, 58: 1130, 59: 1150, 60: 1170,
    61: 1189, 62: 1209, 63: 1228, 64: 1248, 65: 1268, 66: 1287, 67: 1307, 68: 1327, 69: 1346, 70: 1366,
    71: 1386, 72: 1405, 73: 1425, 74: 1445, 75: 1464, 76: 1484, 77: 1504, 78: 1523, 79: 1543, 80: 1563,
    81: 1582, 82: 1602, 83: 1622, 84: 1641, 85: 1661, 86: 1681, 87: 1700, 88: 1720, 89: 1740, 90: 1759,
    91: 1779, 92: 1798,
}

TABLA_BS_A_USD = {bs: usd for usd, bs in TABLA_USD_A_BS.items()}

REGEX_ADELANTO = re.compile(
    r"(?:ADELANT\w*|ANTICIP\w*|A\s+CUENTA|PAGO\s+INICIAL|ABON\w*|SEÑA|SENA|PAG[OÓ]|CANCEL[OÓ])",
    re.IGNORECASE,
)
REGEX_SALDO = re.compile(
    r"(?:SALD\w*|RESTANT\w*|RESTA|FALTA|POR\s+PAGAR|PENDIENT\w*|DEBE)",
    re.IGNORECASE,
)
REGEX_NO_LLEGO = re.compile(
    r"(?:NO\s+LLEGAR[AÁ]|NO\s+LLEG[OÓ]|AGOTAD\w*|SIN\s+STOCK|NO\s+DISPONIBLE|REEMBOLS\w*|CANCELAD\w*|❌|✖️?|🚫|(\s|^)[xX](\s|$))",
    re.IGNORECASE,
)
REGEX_EN_CAMINO = re.compile(
    r"(?:EN\s+CAMINO|ATRASAD\w*|DEMORAD\w*|REPROGRAMAD\w*|2DA\s+ENTREGA|SEGUNDA\s+ENTREGA|⏳)",
    re.IGNORECASE,
)
REGEX_PAGO_COMPLETO = re.compile(
    r"(?:PAGO\s+COMPLETO|100%|CANCELADO\s+TOTAL|PAGADO\s+TOTAL|SIN\s+SALDO)",
    re.IGNORECASE,
)


def convertir_bs_a_usd(precio_bs: float) -> dict:
    if precio_bs in TABLA_BS_A_USD:
        return {
            "bs_original": precio_bs,
            "bs_tabla": int(precio_bs),
            "usd": TABLA_BS_A_USD[precio_bs],
            "fue_ajustado": False,
        }
    bs_mas_cercano = min(TABLA_BS_A_USD.keys(), key=lambda x: abs(x - precio_bs))
    return {
        "bs_original": precio_bs,
        "bs_tabla": bs_mas_cercano,
        "usd": TABLA_BS_A_USD[bs_mas_cercano],
        "fue_ajustado": True,
    }


def _limpiar_monto(texto: str) -> float | None:
    if not texto:
        return None
    texto = texto.strip().replace(",", ".")
    match = re.search(r"\d+(?:\.\d{1,2})?", texto)
    return float(match.group()) if match else None


def _extraer_monto_linea(linea: str) -> float | None:
    sin_porcentaje = re.sub(r"\d+\s*%", "", linea)
    m_bs = re.search(r"BS\.?\s*(\d+(?:[.,]\d{1,2})?)", sin_porcentaje, re.IGNORECASE)
    if m_bs:
        return _limpiar_monto(m_bs.group(1))
    todos = re.findall(r"\d+(?:[.,]\d{1,2})?", sin_porcentaje)
    if todos:
        return _limpiar_monto(todos[-1])
    return None


def parsear_mensaje_pedido(mensaje: str) -> dict:
    resultado = {
        "items": [],
        "total": None,
        "acumulado_texto": None,
        "perforaciones": 0,
        "descuento": 0.0,
        "total_con_descuento": None,
        "tipo_pago": "desconocido",
        "adelanto": None,
        "saldo": None,
        "nota_entrega": None,
    }

    lineas = [l.strip() for l in mensaje.splitlines() if l.strip()]
    contador_item = 0
    pago_completo_detectado = False

    for linea in lineas:
        linea_upper = linea.upper()

        if set(linea) <= {"-", "—", " ", "_"}:
            continue
        if "TARJETA DE REGALO" in linea_upper:
            continue

        # --- TOTAL CON DESCUENTO ---
        if "TOTAL CON DESCUENTO" in linea_upper or ("TOTAL" in linea_upper and "DESC" in linea_upper):
            monto = _extraer_monto_linea(linea)
            if monto is not None:
                resultado["total_con_descuento"] = monto
            continue

        # --- TOTAL ---
        if re.search(r"\bTOTAL\b", linea_upper):
            monto = _extraer_monto_linea(linea)
            if monto is not None:
                resultado["total"] = monto
            continue

        # --- ACUMULADO ---
        if "ACUMULAD" in linea_upper:
            if ":" in linea:
                resultado["acumulado_texto"] = linea.split(":", 1)[1].strip()
            else:
                resultado["acumulado_texto"] = re.sub(r".*?ACUMULAD\w*\s*", "", linea, flags=re.IGNORECASE).strip()
            continue

        # --- PERFORACIONES ---
        if "PERFORAC" in linea_upper:
            m = re.search(r"(\d+)", linea)
            if m:
                resultado["perforaciones"] = int(m.group(1))
            continue

        # --- DESCUENTO / BONO / CUPÓN ---
        if "DESCUENT" in linea_upper or re.search(r"\b(DESC|BONO|CUP[OÓ]N)\b", linea_upper):
            monto = _extraer_monto_linea(linea)
            if monto is not None:
                resultado["descuento"] = monto
            continue

        # --- NOTA DE ENTREGA SIN MONTO ---
        if ("PAGO RESTANTE" in linea_upper or "MOMENTO DE LA ENTREGA" in linea_upper) and not re.search(r"\d", linea):
            resultado["nota_entrega"] = linea.replace("➡️", "").strip()
            continue

        # --- PAGO COMPLETO / 100% ---
        if REGEX_PAGO_COMPLETO.search(linea_upper):
            pago_completo_detectado = True
            resultado["tipo_pago"] = "Completo 100%"
            continue

        # --- ADELANTO / ADELANTADO / ANTICIPO ---
        if REGEX_ADELANTO.search(linea_upper):
            monto = _extraer_monto_linea(linea)
            if monto is not None:
                resultado["adelanto"] = monto
            resultado["tipo_pago"] = "Mitad 50%" if ("50%" in linea_upper or "MITAD" in linea_upper) else "Parcial"
            continue

        # --- SALDO / RESTANTE / FALTA ---
        if REGEX_SALDO.search(linea_upper):
            monto = _extraer_monto_linea(linea)
            if monto is not None:
                resultado["saldo"] = monto
            continue

        # --- ÍTEMS (con o sin número al inicio) ---
        match_item = re.match(r"^(?:(\d+)\.\s*)?Bs\.?\s*([\d.,]+)(.*)$", linea, re.IGNORECASE)
        if match_item:
            contador_item += 1
            num = int(match_item.group(1)) if match_item.group(1) else contador_item
            monto_bs = _limpiar_monto(match_item.group(2))
            resto = (match_item.group(3) or "").strip()

            no_llegara = bool(REGEX_NO_LLEGO.search(resto))
            en_camino = (not no_llegara) and bool(REGEX_EN_CAMINO.search(resto))

            # Si no es estado especial y hay texto extra (ej. "talla M"), lo guardamos como observación
            observacion = None
            if not no_llegara and not en_camino and len(resto) >= 2:
                observacion = resto.strip(" -•|")

            conv = convertir_bs_a_usd(monto_bs)
            resultado["items"].append({
                "numero": num,
                "precio_bs": conv["bs_tabla"],
                "bs_original": conv["bs_original"],
                "precio_usd": conv["usd"],
                "no_llegara": no_llegara,
                "en_camino": en_camino,
                "observacion": observacion,
                "fue_ajustado": conv["fue_ajustado"],
            })

    # --- RESPALDO MATEMÁTICO UNIVERSAL ---
    base = resultado["total_con_descuento"] if resultado["total_con_descuento"] is not None else resultado["total"]
    if base is not None:
        if pago_completo_detectado and resultado["adelanto"] is None:
            resultado["adelanto"] = round(base, 2)
            resultado["saldo"] = 0.0
        elif resultado["adelanto"] is None and resultado["saldo"] is not None:
            resultado["adelanto"] = round(base - resultado["saldo"], 2)
        elif resultado["saldo"] is None and resultado["adelanto"] is not None:
            resultado["saldo"] = round(base - resultado["adelanto"], 2)
        elif resultado["tipo_pago"] == "Mitad 50%" and resultado["adelanto"] is None and resultado["saldo"] is None:
            resultado["adelanto"] = round(base / 2, 2)
            resultado["saldo"] = round(base - resultado["adelanto"], 2)

    return resultado
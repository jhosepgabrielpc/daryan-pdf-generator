import re

# Mapa oficial de prefijos DARYAN FASHION -> Departamento y carpeta en Supabase
DEPARTAMENTOS_POR_PREFIJO = {
    "LP": {"nombre": "La Paz", "carpeta": "la_paz"},
    "SC": {"nombre": "Santa Cruz", "carpeta": "santa_cruz"},
    "CB": {"nombre": "Cochabamba", "carpeta": "cochabamba"},
    "BN": {"nombre": "Beni", "carpeta": "beni"},
    "TJ": {"nombre": "Tarija", "carpeta": "tarija"},
    "PT": {"nombre": "Potosí", "carpeta": "potosi"},
    "OR": {"nombre": "Oruro", "carpeta": "oruro"},
    "SU": {"nombre": "Chuquisaca / Sucre", "carpeta": "chuquisaca_sucre"},
    "PN": {"nombre": "Pando", "carpeta": "pando"},
}


def validar_nombre_cliente(nombre: str) -> dict:
    """
    Valida que el nombre:
    - No esté vacío.
    - No contenga números ni símbolos inválidos.
    - Permita letras, tildes, ñ, espacios, apóstrofes y guiones.
    """
    if not nombre or not nombre.strip():
        return {"valido": False, "valor": None, "error": "El nombre de la clienta/e es obligatorio."}

    limpio = " ".join(nombre.strip().split())

    # Prohibir explícitamente cualquier dígito
    if re.search(r"\d", limpio):
        return {"valido": False, "valor": None, "error": "El nombre NO puede contener números."}

    # Permitir solo letras (incluyendo acentos y ñ/Ñ), espacios, guion y apóstrofe
    if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜáéíóúüÑñ\s'-]+", limpio):
        return {
            "valido": False,
            "valor": None,
            "error": "El nombre solo puede contener letras y espacios (sin símbolos especiales).",
        }

    if len(limpio) < 2:
        return {"valido": False, "valor": None, "error": "El nombre es demasiado corto."}

    # Capitalizar correctamente cada palabra (ej. "maría josé" -> "María José")
    nombre_formateado = limpio.title()
    return {"valido": True, "valor": nombre_formateado, "error": None}


def validar_telefono(telefono: str) -> dict:
    """
    Valida que el teléfono:
    - Contenga únicamente números.
    - Tenga exactamente 8 dígitos.
    - Comience obligatoriamente con 5, 6 o 7.
    """
    if not telefono or not telefono.strip():
        return {"valido": False, "valor": None, "error": "El teléfono es obligatorio."}

    limpio = telefono.strip()

    if not limpio.isdigit():
        return {
            "valido": False,
            "valor": None,
            "error": "El teléfono debe contener SOLO números (sin espacios, guiones ni letras).",
        }

    if len(limpio) != 8:
        return {
            "valido": False,
            "valor": None,
            "error": f"El teléfono debe tener exactamente 8 dígitos (ingresaste {len(limpio)}).",
        }

    if limpio[0] not in ("5", "6", "7"):
        return {
            "valido": False,
            "valor": None,
            "error": f"El teléfono debe comenzar con 5, 6 o 7 (comienza con {limpio[0]}).",
        }

    return {"valido": True, "valor": limpio, "error": None}


def clasificar_codigo_pedido(codigo: str) -> dict:
    """
    Valida el código de pedido y determina automáticamente el departamento
    y la carpeta correspondiente para Supabase.
    """
    if not codigo or not codigo.strip():
        return {
            "valido": False,
            "valor": None,
            "prefijo": None,
            "departamento": None,
            "carpeta": None,
            "error": "El código de pedido es obligatorio.",
        }

    limpio = codigo.strip().upper().replace(" ", "")

    if len(limpio) < 3:
        return {
            "valido": False,
            "valor": None,
            "prefijo": None,
            "departamento": None,
            "carpeta": None,
            "error": "El código es muy corto (ejemplo válido: LP-123 o LP123).",
        }

    prefijo = limpio[:2]
    info_depto = DEPARTAMENTOS_POR_PREFIJO.get(prefijo)

    if not info_depto:
        prefijos_validos = ", ".join(DEPARTAMENTOS_POR_PREFIJO.keys())
        return {
            "valido": False,
            "valor": None,
            "prefijo": prefijo,
            "departamento": None,
            "carpeta": None,
            "error": (
                f"Prefijo '{prefijo}' no reconocido. "
                f"Debe empezar con uno de estos: {prefijos_validos}."
            ),
        }

    return {
        "valido": True,
        "valor": limpio,
        "prefijo": prefijo,
        "departamento": info_depto["nombre"],
        "carpeta": info_depto["carpeta"],
        "error": None,
    }


def validar_datos_cliente_completos(nombre: str, codigo: str, telefono: str) -> dict:
    """
    Ejecuta las 3 validaciones juntas. Útil para la consola y para la interfaz web (Etapa 6).
    """
    r_nombre = validar_nombre_cliente(nombre)
    r_codigo = clasificar_codigo_pedido(codigo)
    r_telefono = validar_telefono(telefono)

    errores = []
    if not r_nombre["valido"]:
        errores.append(r_nombre["error"])
    if not r_codigo["valido"]:
        errores.append(r_codigo["error"])
    if not r_telefono["valido"]:
        errores.append(r_telefono["error"])

    return {
        "valido": len(errores) == 0,
        "errores": errores,
        "datos": {
            "nombre": r_nombre["valor"],
            "codigo": r_codigo["valor"],
            "telefono": r_telefono["valor"],
            "prefijo": r_codigo["prefijo"],
            "departamento": r_codigo["departamento"],
            "carpeta": r_codigo["carpeta"],
        } if len(errores) == 0 else None,
    }


def pedir_dato_validado_consola(prompt_texto: str, funcion_validadora) -> dict:
    """Bucle amigable en consola: repite hasta que el dato cumpla la regla."""
    while True:
        entrada = input(prompt_texto)
        res = funcion_validadora(entrada)
        if res["valido"]:
            return res
        print(f"  ❌ {res['error']}")


if __name__ == "__main__":
    print("=" * 65)
    print("PRUEBA AUTOMÁTICA DE VALIDADORES (ETAPA 4)")
    print("=" * 65)

    pruebas = [
        ("María José Peña", "lp-456", "78788379"),      # Válido (La Paz)
        ("Ana 123", "SC-10", "65432109"),               # Error: nombre con números
        ("Carla Torres", "CB99", "41234567"),           # Error: teléfono empieza con 4
        ("Lucía Gómez", "TJ01", "7123456"),             # Error: teléfono con 7 dígitos
        ("Sofía Méndez", "XX-100", "51234567"),         # Error: prefijo desconocido
        ("Elena Ramos", "pn-001", "59876543"),          # Válido (Pando)
    ]

    for nom, cod, tel in pruebas:
        r = validar_datos_cliente_completos(nom, cod, tel)
        estado = "✅ OK" if r["valido"] else "❌ ERROR"
        print(f"\nEntrada: ({nom!r}, {cod!r}, {tel!r}) -> {estado}")
        if r["valido"]:
            d = r["datos"]
            print(f"   Limpio: {d['nombre']} | {d['codigo']} | {d['telefono']} -> {d['departamento']} (carpeta: {d['carpeta']})")
        else:
            for e in r["errores"]:
                print(f"   - {e}")
    print("=" * 65)
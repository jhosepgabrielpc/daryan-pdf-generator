import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client, Client

# Cargar variables desde .env
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "").strip()
SUPABASE_BUCKET = os.getenv("SUPABASE_BUCKET", "comprobantes-pdf").strip()


def obtener_cliente_supabase() -> Client:
    """Inicializa y devuelve el cliente de Supabase."""
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise ValueError(
            "Faltan SUPABASE_URL o SUPABASE_KEY en tu archivo .env (o en variables de entorno)."
        )
    return create_client(SUPABASE_URL, SUPABASE_KEY)


def subir_pdf_por_departamento(ruta_pdf_local: Path, carpeta_depto: str) -> dict:
    """
    Sube el PDF local a Supabase Storage dentro de la carpeta del departamento.
    Ejemplo de ruta en Storage: la_paz/Pedido_LP456_20261219_213000.pdf
    """
    client = obtener_cliente_supabase()
    nombre_archivo = ruta_pdf_local.name
    ruta_storage = f"{carpeta_depto}/{nombre_archivo}"

    with open(ruta_pdf_local, "rb") as f:
        contenido = f.read()

    client.storage.from_(SUPABASE_BUCKET).upload(
        path=ruta_storage,
        file=contenido,
        file_options={"content-type": "application/pdf", "upsert": "true"},
    )

    url_publica = client.storage.from_(SUPABASE_BUCKET).get_public_url(ruta_storage)
    return {
        "ruta_storage": ruta_storage,
        "url_publica": url_publica,
    }


def guardar_pedido_completo_en_supabase(
    datos_cliente: dict,
    pedido: dict,
    ruta_pdf_local: Path | None = None,
) -> dict:
    """
    1) Sube el PDF a Storage en la carpeta del departamento (si se proporciona ruta_pdf_local).
    2) Inserta la cabecera en la tabla 'pedidos'.
    3) Inserta cada ítem individualmente en 'items_pedido' repitiendo el nombre de la clienta/e.
    """
    client = obtener_cliente_supabase()

    nombre = datos_cliente["nombre"]
    codigo = datos_cliente["codigo"]
    telefono = datos_cliente["telefono"]
    prefijo = datos_cliente["prefijo"]
    departamento = datos_cliente["departamento"]
    carpeta = datos_cliente["carpeta"]

    items = pedido.get("items", [])
    resumen = pedido.get("resumen", {})

    # 1. Subir PDF a la carpeta correspondiente del departamento
    pdf_ruta_storage = None
    pdf_url = None
    if ruta_pdf_local and Path(ruta_pdf_local).exists():
        info_pdf = subir_pdf_por_departamento(Path(ruta_pdf_local), carpeta)
        pdf_ruta_storage = info_pdf["ruta_storage"]
        pdf_url = info_pdf["url_publica"]

    # 2. Insertar cabecera en 'pedidos'
    registro_pedido = {
        "codigo_pedido": codigo,
        "prefijo": prefijo,
        "departamento": departamento,
        "carpeta": carpeta,
        "clienta_nombre": nombre,
        "telefono": telefono,
        "total_items": len(items),
        "total_bs": resumen.get("total"),
        "acumulado_texto": resumen.get("acumulado_texto"),
        "perforaciones": resumen.get("perforaciones", 0),
        "descuento_bs": resumen.get("descuento", 0),
        "total_con_descuento_bs": resumen.get("total_con_descuento") or resumen.get("total"),
        "tipo_pago": resumen.get("tipo_pago"),
        "adelanto_bs": resumen.get("adelanto"),
        "saldo_bs": resumen.get("saldo"),
        "pdf_ruta_storage": pdf_ruta_storage,
        "pdf_url": pdf_url,
    }

    resp_pedido = client.table("pedidos").insert(registro_pedido).execute()
    pedido_insertado = resp_pedido.data[0]
    pedido_id = pedido_insertado["id"]

    # 3. Insertar cada ítem en 'items_pedido' (repitiendo nombre de clienta/e en cada fila)
    filas_items = []
    for it in items:
        filas_items.append({
            "pedido_id": pedido_id,
            "codigo_pedido": codigo,
            "departamento": departamento,
            "carpeta": carpeta,
            "clienta_nombre": nombre,
            "numero_item": it.get("numero", 0),
            "titulo": it.get("titulo"),
            "precio_usd": it.get("precio_usd"),
            "precio_bs": it.get("precio_bs"),
            "no_llegara": bool(it.get("no_llegara", False)),
            "url_shein": it.get("url"),
            "imagen_url": it.get("imagen_url"),
        })

    if filas_items:
        client.table("items_pedido").insert(filas_items).execute()

    return {
        "pedido_id": pedido_id,
        "items_guardados": len(filas_items),
        "carpeta": carpeta,
        "departamento": departamento,
        "pdf_ruta_storage": pdf_ruta_storage,
        "pdf_url": pdf_url,
    }


if __name__ == "__main__":
    print("=" * 65)
    print("PRUEBA DE CONEXIÓN A SUPABASE (ETAPA 5)")
    print("=" * 65)
    try:
        sb = obtener_cliente_supabase()
        resp = sb.table("pedidos").select("id").limit(1).execute()
        print("✅ Conexión a Supabase EXITOSA.")
        print(f"   Tabla 'pedidos' accesible. Registros en muestra: {len(resp.data)}")
        print(f"   Bucket configurado: {SUPABASE_BUCKET}")
    except Exception as e:
        print(f"❌ Error conectando a Supabase: {e}")
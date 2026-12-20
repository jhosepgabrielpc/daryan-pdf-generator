import os
MODO_OCULTO = os.getenv("HEADLESS", "false").lower() == "true"
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_from_directory

from validadores import validar_datos_cliente_completos
from emparejador_pedido import emparejar_items_y_links
from generador_pdf_v2 import generar_pdf_daryan_v2, buscar_archivo_logo, CARPETA_SALIDAS
from supabase_db import guardar_pedido_completo_en_supabase

app = Flask(__name__)


@app.route("/")
def index():
    tiene_logo = buscar_archivo_logo() is not None
    return render_template("index.html", tiene_logo=tiene_logo)


@app.route("/logo")
def servir_logo():
    ruta_logo = buscar_archivo_logo()
    if not ruta_logo:
        return "Logo no encontrado", 404
    return send_from_directory(str(ruta_logo.parent.resolve()), ruta_logo.name)


@app.route("/descargar/<path:nombre_archivo>")
def descargar_pdf(nombre_archivo: str):
    return send_from_directory(
        str(CARPETA_SALIDAS.resolve()),
        nombre_archivo,
        as_attachment=True,
    )


@app.route("/generar", methods=["POST"])
def generar():
    data = request.get_json(silent=True) or {}

    nombre_raw = data.get("nombre", "")
    codigo_raw = data.get("codigo", "")
    telefono_raw = data.get("telefono", "")
    links_raw = data.get("links", "")
    mensaje_raw = data.get("mensaje", "")
    guardar_sb = bool(data.get("guardar_supabase", True))

    # 1. Validar datos del cliente (Etapa 4)
    val = validar_datos_cliente_completos(nombre_raw, codigo_raw, telefono_raw)
    if not val["valido"]:
        return jsonify({"ok": False, "errores": val["errores"]}), 400

    datos_cliente = val["datos"]

    # 2. Limpiar y validar links
    links = [
        linea.strip()
        for linea in links_raw.splitlines()
        if linea.strip() and not linea.strip().startswith("#")
    ]
    if not links:
        return jsonify({"ok": False, "error": "Debes pegar al menos un link de SHEIN."}), 400

    if not mensaje_raw.strip():
        return jsonify({"ok": False, "error": "Debes pegar el mensaje de WhatsApp del pedido."}), 400

    try:
        # 3. Emparejar links + mensaje (Etapas 1 y 2)
        pedido = emparejar_items_y_links(mensaje_raw, links[:15])

        # 4. Generar PDF con marca DARYAN FASHION (Etapa 3)
        ruta_pdf = generar_pdf_daryan_v2(
            pedido,
            datos_cliente["nombre"],
            datos_cliente["codigo"],
            datos_cliente["telefono"],
        )

        # 5. Guardar en Supabase si la casilla está activada (Etapa 5)
        info_supabase = None
        if guardar_sb:
            info_supabase = guardar_pedido_completo_en_supabase(
                datos_cliente, pedido, ruta_pdf
            )

        return jsonify({
            "ok": True,
            "nombre": datos_cliente["nombre"],
            "codigo": datos_cliente["codigo"],
            "departamento": datos_cliente["departamento"],
            "total_items": len(pedido.get("items", [])),
            "archivo": ruta_pdf.name,
            "descarga_url": f"/descargar/{ruta_pdf.name}",
            "advertencias": pedido.get("advertencias", []),
            "supabase": info_supabase,
        })

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


if __name__ == "__main__":
    puerto = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=puerto, debug=True)
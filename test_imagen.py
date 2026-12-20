import io
import re
import requests
from PIL import Image

# URL real que extrajiste en la Etapa 1 (con _thumbnail_220x293)
URL_IMAGEN_PRUEBA = "https://img.ltwebstatic.com/v4/j/spmp/2026/12/08/d3/1796720542ea9d447588ee4dcbe1bc281316485026_thumbnail_220x293.webp"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Referer": "https://es.shein.com/",
}


def mejorar_resolucion_shein(url: str) -> str:
    """
    Cambia sufijos pequeños como _thumbnail_220x293.webp por _thumbnail_900x.webp
    para obtener una imagen mucho más nítida para el PDF.
    """
    if not url:
        return url
    # Reemplaza _thumbnail_ANCHOxALTO (ej. 220x293, 405x552) por _thumbnail_900x
    url_mejorada = re.sub(r"_thumbnail_\d+x\d*", "_thumbnail_900x", url)
    return url_mejorada


def descargar_y_preparar_imagen(url: str, max_size=(300, 400)) -> io.BytesIO | None:
    """
    Descarga la imagen de SHEIN, la convierte de WEBP a PNG/JPEG en memoria
    y la redimensiona manteniendo proporción para que ReportLab la inserte directo.
    """
    if not url:
        return None

    url_alta = mejorar_resolucion_shein(url)
    intentos = [url_alta]
    # Si la versión 900x llegara a dar 404, reintenta con la URL original
    if url_alta != url:
        intentos.append(url)

    for intento_url in intentos:
        try:
            resp = requests.get(intento_url, headers=HEADERS, timeout=15)
            resp.raise_for_status()

            # Abrimos los bytes descargados con Pillow
            img = Image.open(io.BytesIO(resp.content))

            # Convertimos a RGB (necesario si la imagen viene en RGBA/P para guardar como JPEG)
            if img.mode in ("RGBA", "P", "LA"):
                fondo = Image.new("RGB", img.size, (255, 255, 255))
                if img.mode == "P":
                    img = img.convert("RGBA")
                fondo.paste(img, mask=img.split()[-1] if "A" in img.mode else None)
                img = fondo
            elif img.mode != "RGB":
                img = img.convert("RGB")

            # Redimensiona manteniendo la proporción original
            img.thumbnail(max_size, Image.Resampling.LANCZOS)

            # Guarda en memoria RAM como JPEG de buena calidad
            buffer = io.BytesIO()
            img.save(buffer, format="JPEG", quality=90)
            buffer.seek(0)  # Rebobina el cursor al inicio para que ReportLab pueda leerlo

            print(f"[OK] Descargada desde: {intento_url}")
            print(f"[OK] Tamaño final en RAM: {img.size[0]}x{img.size[1]} px | {round(len(buffer.getvalue()) / 1024, 1)} KB")
            return buffer

        except Exception as e:
            print(f"[AVISO] Falló descarga de {intento_url}: {e}")

    return None


if __name__ == "__main__":
    buffer_img = descargar_y_preparar_imagen(URL_IMAGEN_PRUEBA)

    if buffer_img:
        # Solo para que compruebes visualmente en esta prueba que sí quedó nítida
        ruta_prueba = "salidas/prueba_etapa2.jpg"
        with open(ruta_prueba, "wb") as f:
            f.write(buffer_img.getvalue())
        print(f"\nListo! Abre '{ruta_prueba}' en VS Code para verificar la calidad.")
    else:
        print("\nERROR: No se pudo descargar la imagen.")
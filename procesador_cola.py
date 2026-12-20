import random
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

# Reutilizamos la función de descarga y mejora de resolución que ya validaste en la Etapa 2
from test_imagen import descargar_y_preparar_imagen

ARCHIVO_LINKS = Path("links.txt")
PERFIL_DIR = Path("perfil_chrome").resolve()
MODO_OCULTO = False  # Déjalo en False por si SHEIN llega a pedir CAPTCHA alguna vez
MAX_LINKS = 10


def leer_links_desde_archivo(ruta: Path, limite: int = MAX_LINKS) -> list[str]:
    """
    Lee el archivo links.txt ignorando líneas vacías y comentarios (#).
    Limita la cantidad al máximo definido (por defecto 10).
    """
    if not ruta.exists():
        print(f"ERROR: No existe el archivo '{ruta}'.")
        return []

    links = []
    with open(ruta, "r", encoding="utf-8") as f:
        for linea in f:
            url = linea.strip()
            if not url or url.startswith("#"):
                continue
            links.append(url)
            if len(links) >= limite:
                break

    return links


def extraer_producto_en_pagina(page, url: str) -> dict:
    """
    Extrae título e imagen de UN solo link usando una pestaña ya abierta.
    Nunca lanza excepción hacia afuera para no romper la cola.
    """
    item = {
        "url": url,
        "titulo": None,
        "imagen_url": None,
        "imagen_buffer": None,
        "estado": "ERROR",
        "error": None,
    }

    try:
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(3500)

        # Si SHEIN dispara verificación en medio de la cola, se pausa para que la resuelvas
        if "risk/challenge" in page.url or "captcha" in page.url.lower():
            print("\n⚠️ SHEIN lanzó verificación (risk/challenge) en este link.")
            print("Resuelve el CAPTCHA en la ventana de Chrome que se abrió...")
            input("Cuando YA veas el producto en pantalla, presiona ENTER aquí: ")
            page.wait_for_timeout(3000)

        # Esperar a que aparezca el título principal
        try:
            page.wait_for_selector("h1.fsp-element, h1", timeout=15000)
        except PlaywrightTimeoutError:
            pass

        # --- TÍTULO ---
        h1 = page.locator("h1.fsp-element").first
        if h1.count() == 0:
            h1 = page.locator("xpath=//h1").first
        if h1.count() > 0:
            titulo = h1.inner_text().strip()
            if titulo:
                item["titulo"] = titulo

        # --- IMAGEN ---
        img = page.locator("img.crop-image-container__img").first
        if img.count() > 0:
            src = img.get_attribute("data-src") or img.get_attribute("src")
            if src:
                if src.startswith("//"):
                    src = "https:" + src
                item["imagen_url"] = src.strip()

        # Respaldo Open Graph si no se encontró la imagen principal
        if not item["imagen_url"]:
            og_img = page.locator('meta[property="og:image"]').first
            if og_img.count() > 0:
                src = og_img.get_attribute("content")
                if src:
                    if src.startswith("//"):
                        src = "https:" + src
                    item["imagen_url"] = src.strip()

        # Descargar y convertir imagen a JPEG en memoria (Etapa 2)
        if item["imagen_url"]:
            buffer_img = descargar_y_preparar_imagen(item["imagen_url"], max_size=(300, 400))
            if buffer_img:
                item["imagen_buffer"] = buffer_img

        # Evaluar estado final de este producto
        if item["titulo"] and item["imagen_buffer"]:
            item["estado"] = "OK"
        elif item["titulo"] and not item["imagen_buffer"]:
            item["estado"] = "SIN_IMAGEN"
            item["error"] = "Se extrajo el título pero falló la imagen."
        elif not item["titulo"] and item["imagen_buffer"]:
            item["estado"] = "SIN_TITULO"
            item["titulo"] = "Producto sin título"
            item["error"] = "Se descargó la imagen pero no se encontró el título."
        else:
            item["estado"] = "FALLO"
            item["titulo"] = "Producto no disponible"
            item["error"] = "No se pudo extraer ni título ni imagen."

    except PlaywrightTimeoutError:
        item["estado"] = "TIMEOUT"
        item["titulo"] = "Tiempo de espera agotado"
        item["error"] = "La página tardó demasiado en responder."
    except Exception as e:
        item["estado"] = "ERROR"
        item["titulo"] = "Error al procesar link"
        item["error"] = str(e)

    return item


def procesar_cola_links(links: list[str]) -> list[dict]:
    """
    Abre UNA sola instancia de Chromium con el perfil persistente y
    procesa todos los links en secuencia con pausas aleatorias.
    """
    resultados = []
    total = len(links)

    if total == 0:
        return resultados

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PERFIL_DIR),
            headless=MODO_OCULTO,
            viewport={"width": 1280, "height": 800},
            locale="es-ES",
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ],
        )
        context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        )
        page = context.pages[0] if context.pages else context.new_page()

        try:
            for idx, url in enumerate(links, start=1):
                print(f"\n[{idx}/{total}] Procesando: {url[:80]}...")
                item = extraer_producto_en_pagina(page, url)
                item["numero"] = idx
                resultados.append(item)

                print(f"    Estado: {item['estado']}")
                if item["titulo"]:
                    print(f"    Título: {item['titulo'][:70]}...")
                if item["error"]:
                    print(f"    Detalle: {item['error']}")

                # Pausa aleatoria entre links (no espera después del último)
                if idx < total:
                    pausa = round(random.uniform(2.0, 4.0), 1)
                    print(f"    Esperando {pausa}s antes del siguiente link...")
                    time.sleep(pausa)
        finally:
            context.close()

    return resultados


if __name__ == "__main__":
    links = leer_links_desde_archivo(ARCHIVO_LINKS, limite=MAX_LINKS)

    if not links:
        print("No hay links para procesar en 'links.txt'.")
    else:
        print(f"Se encontraron {len(links)} link(s) para procesar.")
        inicio = time.time()
        productos = procesar_cola_links(links)
        duracion = round(time.time() - inicio, 2)

        ok = sum(1 for p in productos if p["estado"] == "OK")
        print("\n" + "=" * 60)
        print(f"RESUMEN DE COLA (ETAPA 3) — {ok}/{len(productos)} COMPLETOS")
        print(f"Tiempo total: {duracion} segundos")
        print("=" * 60)
        for p in productos:
            img_info = "Imagen OK" if p["imagen_buffer"] else "Sin imagen"
            print(f"#{p['numero']} [{p['estado']}] | {img_info} | {p['titulo'][:55]}")
        print("=" * 60)
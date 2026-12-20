import time
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

URL_PRUEBA = "https://es.shein.com/Po-selle-Women-s-New-Fall-Winter-Jacquard-Plaid-Contrast-Trim-Bow-Ruffle-Mock-Neck-Blouse-Halloween-Christmas-New-Year-Date-Brunch-Vintage-Burgundy-p-568608599.html?imgRatio=3-4&detailBusinessFrom=0-2"

# Carpeta donde se guardarán tus cookies para no repetir el CAPTCHA
PERFIL_DIR = Path("perfil_chrome").resolve()
MODO_OCULTO = False


def extraer_datos_shein(url: str) -> dict:
    resultado = {
        "url": url,
        "titulo": None,
        "imagen_url": None,
        "metodo": None,
        "error": None
    }

    with sync_playwright() as p:
        # Perfil persistente + bandera stealth básica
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

        # Oculta la propiedad navigator.webdriver que delata a Playwright
        context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        )

        page = context.pages[0] if context.pages else context.new_page()

        try:
            print(f"\n[1/4] Abriendo link: {url}")
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(4000)

            # Detección REAL del bloqueo por URL (como se vio en tu captura)
            if "risk/challenge" in page.url or "captcha" in page.url.lower():
                print("\n⚠️ SHEIN lanzó verificación (risk/challenge).")
                print("Resuelve el CAPTCHA en la ventana de Chrome que se abrió...")
                input("Cuando YA veas el producto en pantalla, presiona ENTER aquí: ")
                page.wait_for_timeout(3000)

            print("[2/4] Esperando que carguen el título y la foto...")
            # Esperamos específicamente a los elementos de tus capturas
            try:
                page.wait_for_selector("h1.fsp-element, h1", timeout=15000)
            except PlaywrightTimeoutError:
                pass

            print("[3/4] Extrayendo título e imagen...")

            # --- TÍTULO (selector exacto de tu captura) ---
            h1 = page.locator("h1.fsp-element").first
            if h1.count() == 0:
                h1 = page.locator("xpath=//h1").first
            if h1.count() > 0:
                resultado["titulo"] = h1.inner_text().strip()
                resultado["metodo"] = "CSS h1.fsp-element"

            # --- IMAGEN (selector exacto de tu captura) ---
            img = page.locator("img.crop-image-container__img").first
            if img.count() > 0:
                # SHEIN usa lazyload: la URL buena puede estar en data-src o src
                src = img.get_attribute("data-src") or img.get_attribute("src")
                if src:
                    if src.startswith("//"):
                        src = "https:" + src
                    resultado["imagen_url"] = src.strip()
                    resultado["metodo"] = (resultado["metodo"] or "") + " | img.crop-image-container__img"

            # --- RESPALDO Open Graph por si acaso ---
            if not resultado["imagen_url"]:
                og_img = page.locator('meta[property="og:image"]').first
                if og_img.count() > 0:
                    src = og_img.get_attribute("content")
                    if src:
                        if src.startswith("//"):
                            src = "https:" + src
                        resultado["imagen_url"] = src.strip()
                        resultado["metodo"] = (resultado["metodo"] or "") + " | og:image"

            print("[4/4] Extracción finalizada.")

        except Exception as e:
            resultado["error"] = str(e)
        finally:
            context.close()

    return resultado


if __name__ == "__main__":
    inicio = time.time()
    datos = extraer_datos_shein(URL_PRUEBA)
    duracion = round(time.time() - inicio, 2)

    print("\n" + "=" * 60)
    print("RESULTADO DE LA EXTRACCIÓN (ETAPA 1 - CORREGIDA)")
    print("=" * 60)
    print(f"Tiempo : {duracion} segundos")
    print(f"Método : {datos['metodo']}")
    print(f"Título : {datos['titulo']}")
    print(f"Imagen : {datos['imagen_url']}")
    if datos["error"]:
        print(f"Error  : {datos['error']}")
    print("=" * 60)
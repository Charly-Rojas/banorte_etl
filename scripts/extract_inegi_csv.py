from pathlib import Path
from datetime import datetime
from playwright.sync_api import sync_playwright

URL = "https://www.inegi.org.mx/app/tabulados/inp/default.aspx?nc=ca66_2018a"
OUT_DIR = Path("data/raw")
OUT_DIR.mkdir(exist_ok=True)

def main():
    with sync_playwright() as p:
        print("[INFO] Iniciando navegador Firefox (headless)...")
        browser = p.firefox.launch(headless=True)
        ctx = browser.new_context(accept_downloads=True)
        page = ctx.new_page()

        print("[INFO] Abriendo página de INEGI...")
        page.goto(URL, wait_until="networkidle")

        # Aceptar cookies si aparecen
        for selector in ["text=Aceptar", "button:has-text('Aceptar')"]:
            try:
                page.locator(selector).click(timeout=2000)
            except:
                pass

        # --- CLICK EN BOTÓN CSV (por id directo) ---
        print("[INFO] Haciendo clic en el botón CSV...")
        page.locator("#aCsv").click()

        # --- ESPERA Y CLICK EN EXPORTAR ---
        print("[INFO] Esperando modal y botón Exportar...")
        page.locator("#myModal").wait_for(state="visible", timeout=15000)

        # Cambiar año final automáticamente si hay <select>
        try:
            selects = page.locator("#myModal select")
            if selects.count() >= 2:
                end_year = str(datetime.now().year)
                selects.nth(1).select_option(label=end_year)
        except Exception:
            pass

        # Descargar CSV
        print("[INFO] Haciendo clic en Exportar...")
        with page.expect_download(timeout=60000) as dl_info:
            page.locator("#myBtn").click()
        download = dl_info.value

        # Nombre base fijo
        base_filename = "ca66_2018a.csv"
        current_file = OUT_DIR / base_filename

        # Si ya existe un archivo previo, renómbralo con "_old_<fecha>"
        if current_file.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = OUT_DIR / f"inegi_ca66_2018a_old_{timestamp}.csv"
            current_file.rename(backup_file)
            print(f"[INFO] Archivo anterior renombrado a: {backup_file.name}")

        # Guardar el nuevo archivo con el nombre base
        download.save_as(current_file)
        print(f"[OK] Nuevo archivo guardado en: {current_file}")

        ctx.close()
        browser.close()

if __name__ == "__main__":
    main()


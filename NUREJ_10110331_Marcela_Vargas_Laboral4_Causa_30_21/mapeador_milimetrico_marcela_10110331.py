#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MAPEADOR MILIMETRICO AUTONOMO - NUREJ 10110331 (MARCELA IVONNE VARGAS VARGAS)
==============================================================================
Adaptacion especializada y segura del Orquestador Autonomo SIREJ React Sucre
exclusivamente para el expediente NUREJ 10110331 (Causa 30/21 - Juzgado 4to Trabajo
y Sala Social y Administrativa 1ra de Chuquisaca):

1. Respeto estricto a BLOQUEO_NUREJ_FIJO.json (solo NUREJ 10110331, idexpediente 301042).
2. Modo 100% SOLO LECTURA (--mapear): jamas pulsa #bt1 (Enviar), jamas toca
   pestanas con archivos adjuntos cargados, y solo usa #bt2 (Refrescar) en Docs Externos.
3. Base de datos SQLite WAL (cerebro_sirej.db) con tablas propias aisladas:
   - marcela_10110331_actuados
   - marcela_10110331_memoriales_auditados
   - marcela_10110331_alzadas
   - marcela_10110331_custodia
   (Sin sobrescribir GEMINI.md, procesos ni envios_unicos globales).
4. Conexion CDP macOS resiliente via DevToolsActivePort (Chrome 9222).
5. Auditoria de presencia digital de memoriales en SIREJ (pdfwordpost/ y DocExternos),
   extraccion de notificaciones/autos faltantes y cadena de custodia SHA-256.
6. Espejo seguro en proyecto local y Google Drive (Mi unidad).
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import logging
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

# ==============================================================================
# 1. CONSTANTES Y RUTAS AISLADAS DEL PROYECTO 10110331
# ==============================================================================
ZONA_BO = ZoneInfo("America/La_Paz")
NUREJ_FIJO = "10110331"
IDEXPEDIENTE_ESPERADO = 301042

BASE_DIR = Path(os.getenv("CONSORCIO_SIREJ_HOME", str(Path.home() / "CONSORCIO_SIREJ_MASTER")))
ENV_FILE = BASE_DIR / ".env"
DB_PATH = BASE_DIR / "cerebro_sirej.db"
LOCK_FILE = BASE_DIR / "BLOQUEO_NUREJ_FIJO.json"

PROYECTO_DIR = Path(
    "/Users/kuchimac/.gemini/antigravity/scratch/00_PROYECTOS_POR_NUREJ/"
    "02_CUENTA_DELATAPIAEMIR_LABORALES_Y_SOCIAL/NUREJ_10110331_Marcela_Vargas_Laboral4_Causa_30_21"
)
CACHE_AV_DIR = BASE_DIR / "04_EXPEDIENTES_SIREJ" / "02_LABORAL_CNS" / "10110331_Marcela_Lab4" / "AUTOS_DE_VISTA_Y_APELACIONES_20261127"
MAPEO_DIR = BASE_DIR / "04_EXPEDIENTES_SIREJ" / "02_LABORAL_CNS" / "10110331_Marcela_Lab4" / "MAPEO_MILIMETRICO"
DIR_LOGS = BASE_DIR / "logs"

RESUMEN_JSON = MAPEO_DIR / "00_RESUMEN_MAPEO_MILIMETRICO_10110331.json"
MEMORIA_LOCAL_MD = PROYECTO_DIR / "00_MEMORIA_MAPEO_10110331.md"
CUSTODIA_CSV = MAPEO_DIR / "CADENA_CUSTODIA_10110331_SHA256.csv"

TEXTOS_PROHIBIDOS = ("CONTRASEÑA", "CONTRASENA", "SALIR DEL SISTEMA", "CERRAR SESION", "PRESENTAR DOCUMENTO")

# Memoriales clave para auditar su existencia digital real en SIREJ (pdfwordpost/)
CARGOS_AUDITORIA_MEMORIALES = (
    "17935783",  # 23-06-2026 Cumple conminatoria recaudos junio
    "18002866",  # 07-07-2026 Reposicion con alternativa de apelacion (dio lugar al AV 157/2026)
    "18071091",  # 23-07-2026 Recaudos / solicitud remision
    "18316833",  # 18-09-2026 Memorial secretaria
    "18324008",  # 21-09-2026 Memorial presentado en Sala (provisto el 23-11-2026)
    "18449421",  # 20-10-2026 Acusa rebeldia / NADA JURIDICA / SEPREC QR
    "18489943",  # 29-10-2026 1ra Apelacion (concedida el 10-11-2026)
    "18545685",  # 12-11-2026 Recaudos en 17h + cert. Tomas de Razon
    "18551905",  # 13-11-2026 2da Apelacion / Incidente Nulidad / Reposicion al 1er apremio (F:12 D:31)
    "18567312",  # 17-11-2026 Memorial parte contraria (Tarraga/Cueto pidiendo allanamiento)
)

# Piezas clave de noviembre 2026 a extraer si faltan en cache
ACTUADOS_NOV_EXTRAER = ("03-11-2026", "16-11-2026", "17-11-2026", "18-11-2026", "19-11-2026", "23-11-2026", "24-11-2026", "26-11-2026", "27-11-2026")


# ==============================================================================
# 2. LOGGING Y CRIPTOGRAFIA SHA-256
# ==============================================================================
def configurar_logs() -> logging.Logger:
    DIR_LOGS.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("MAPEO_10110331")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
    fh = RotatingFileHandler(DIR_LOGS / "mapeador_10110331.log", maxBytes=3_000_000, backupCount=3, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    return logger


log = configurar_logs()


def ahora_bo() -> datetime:
    return datetime.now(ZONA_BO)


def sha256_archivo(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(16384), b""):
            h.update(bloque)
    return h.hexdigest()


def limpiar_nombre(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", s).strip("_")[:90]


def extraer_texto_pdf(ruta: Path) -> tuple[int, str]:
    try:
        r = PdfReader(str(ruta))
        txt = "\n".join((pg.extract_text() or "") for pg in r.pages).strip()
        return len(r.pages), txt
    except Exception:
        return 0, ""


# ==============================================================================
# 3. BASE DE DATOS SQLITE WAL (TABLAS AISLADAS PARA 10110331)
# ==============================================================================
def verificar_bloqueo_nurej():
    if LOCK_FILE.is_file():
        d = json.loads(LOCK_FILE.read_text(encoding="utf-8"))
        if d.get("activo") and str(d.get("nurej_fijo", "")).strip() != NUREJ_FIJO:
            raise RuntimeError(f"BLOQUEO_NUREJ_FIJO apunta a {d.get('nurej_fijo')}, no a {NUREJ_FIJO}.")


def inicializar_db() -> sqlite3.Connection:
    MAPEO_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_AV_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS marcela_10110331_actuados (
            idx_fila INTEGER PRIMARY KEY,
            fecha TEXT NOT NULL,
            actuado TEXT NOT NULL,
            usuario TEXT DEFAULT '',
            unidad TEXT DEFAULT '',
            tiene_boton INTEGER DEFAULT 0,
            archivo_pdf TEXT DEFAULT '',
            sha256 TEXT DEFAULT '',
            paginas INTEGER DEFAULT 0,
            extracto_texto TEXT DEFAULT '',
            actualizado_en TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS marcela_10110331_memoriales_auditados (
            cargo_sirej TEXT PRIMARY KEY,
            fecha_actuado TEXT DEFAULT '',
            origen TEXT DEFAULT '',
            unidad TEXT DEFAULT '',
            tiene_boton_opciones INTEGER DEFAULT 0,
            estado_digital_sirej TEXT NOT NULL,
            archivo_pdf TEXT DEFAULT '',
            bytes_pdf INTEGER DEFAULT 0,
            paginas INTEGER DEFAULT 0,
            sha256 TEXT DEFAULT '',
            extracto TEXT DEFAULT '',
            auditado_en TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS marcela_10110331_alzadas (
            id_subida INTEGER PRIMARY KEY,
            fecha_remision TEXT NOT NULL,
            efecto TEXT NOT NULL,
            resolucion_origen TEXT DEFAULT '',
            fecha_recepcion_sala TEXT DEFAULT '',
            vocal_relator TEXT DEFAULT '',
            estado_alzada TEXT NOT NULL,
            auto_vista_resuelve TEXT DEFAULT '',
            fecha_devolucion TEXT DEFAULT '',
            observacion TEXT DEFAULT ''
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS marcela_10110331_custodia (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha_hora TEXT NOT NULL,
            evento TEXT NOT NULL,
            archivo TEXT NOT NULL,
            sha256 TEXT DEFAULT '',
            detalle TEXT DEFAULT ''
        )
    """)
    conn.commit()
    return conn


def registrar_custodia(conn: sqlite3.Connection, evento: str, ruta: Path | None, detalle: str = ""):
    ts = ahora_bo().isoformat(timespec="seconds")
    digest = sha256_archivo(ruta) if (ruta and ruta.exists() and ruta.is_file()) else ""
    conn.execute(
        "INSERT INTO marcela_10110331_custodia (fecha_hora, evento, archivo, sha256, detalle) VALUES (?, ?, ?, ?, ?)",
        (ts, evento, str(ruta) if ruta else "", digest, detalle),
    )
    conn.commit()
    if ruta and ruta.exists() and ruta.is_file():
        nuevo = not CUSTODIA_CSV.exists()
        with open(CUSTODIA_CSV, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if nuevo:
                w.writerow(["fecha_hora_bo", "nurej", "evento", "archivo", "sha256", "detalle"])
            w.writerow([ts, NUREJ_FIJO, evento, str(ruta), digest, detalle])


# ==============================================================================
# 4. CONEXION CDP RESILIENTE EN MACOS (UNA SOLA CONEXION SEGURA, SOLO LECTURA)
# ==============================================================================
def conectar_cdp_seguro(pw, timeout_ms: int = 90000):
    subprocess.run(["osascript", "-e", 'tell application "Google Chrome" to activate'], check=False)
    cdp_url = os.getenv("CDP_URL", "http://127.0.0.1:9222")
    try:
        return pw.chromium.connect_over_cdp(cdp_url, timeout=4000)
    except Exception:
        pass
    port_file = Path.home() / "Library/Application Support/Google/Chrome/DevToolsActivePort"
    if not port_file.is_file():
        raise RuntimeError("No existe DevToolsActivePort; abra Chrome con debugging remoto.")
    lines = port_file.read_text(encoding="utf-8").strip().splitlines()
    ws_url = f"ws://127.0.0.1:{lines[0].strip()}{lines[1].strip()}"
    log.info(f"Conectando via CDP WebSocket ({ws_url})...")
    return pw.chromium.connect_over_cdp(ws_url, timeout=timeout_ms)


def seleccionar_pestana_sirej_10110331(browser):
    tabs = [pg for ctx in browser.contexts for pg in ctx.pages if "sirej.organojudicial.gob.bo/admin" in pg.url]
    if not tabs:
        raise RuntimeError("No hay pestanas abiertas en https://sirej.organojudicial.gob.bo/admin")
    elegida = None
    for idx, pg in enumerate(tabs):
        try:
            info = pg.evaluate("""() => {
                const tab0 = !!document.getElementById('full-width-tab-0');
                const nurejVal = (document.getElementById('tfnurej')?.value || '').trim();
                const fc = document.querySelector('#full-width-tabpanel-2 input[type="file"]');
                const fileAttached = (fc && fc.files && fc.files.length > 0) ? fc.files[0].name : '';
                const bodyTxt = (document.body.innerText || '').slice(0, 250).toUpperCase();
                return {autenticado: tab0 || bodyTxt.includes('EXPEDIENTE'), nurejVal, fileAttached};
            }""")
        except Exception:
            info = {"autenticado": False}
        if info.get("autenticado") and not info.get("fileAttached"):
            if info.get("nurejVal") == NUREJ_FIJO:
                return pg, idx, info
            if elegida is None:
                elegida = (pg, idx, info)
    if elegida:
        return elegida
    raise RuntimeError("No existe pestana autenticada sin borrador adjunto en SIREJ React.")


def cargar_10110331_en_tab0(page) -> dict:
    page.locator("#full-width-tab-0").click()
    time.sleep(0.4)
    page.evaluate("""() => {
        const closeBtn = document.querySelector("button[aria-label='close'], .MuiAlert-action button");
        if (closeBtn) closeBtn.click();
    }""")
    campo = page.locator("#tfnurej")
    campo.click()
    page.keyboard.press("Meta+A")
    page.keyboard.press("Backspace")
    campo.type(NUREJ_FIJO, delay=85)
    page.evaluate("""(v) => {
        const el = document.getElementById('tfnurej');
        if (el) {
            const last = el.value;
            el.value = v;
            if (el._valueTracker) el._valueTracker.setValue(last === v ? '' : last);
            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
        }
    }""", NUREJ_FIJO)
    time.sleep(0.25)
    with page.expect_response(
        lambda r: "expedientematricula" in r.url and r.request.method == "POST",
        timeout=18000,
    ) as rinfo:
        page.evaluate("""() => {
            const btn = Array.from(document.querySelectorAll('button[type="button"]'))
                .find(b => !b.id && b.getAttribute('role') !== 'tab' && b.textContent.trim().toLowerCase() === 'expediente');
            if (btn) btn.click();
        }""")
    mat = rinfo.value.json()
    if mat.get("nurej") != NUREJ_FIJO or mat.get("id") != IDEXPEDIENTE_ESPERADO:
        raise RuntimeError(f"Verificacion de NUREJ fallida: {mat}")
    time.sleep(1.2)
    return mat


def descargar_fila_sirej(page, panel_sel: str, row_idx: int, btn_idx: int, destino_base: Path, timeout_ms: int = 5000) -> dict:
    extra_resps = []

    def on_r(r):
        u = r.url
        ct = (r.headers.get("content-type") or "").lower()
        if any(k in u.lower() for k in ("pdfwordpost", "notificacionpost", "pdf", "archivo", "documento")) or "pdf" in ct:
            try:
                extra_resps.append({"url": u, "status": r.status, "ct": ct, "body": r.body()})
            except Exception:
                pass

    page.on("response", on_r)
    dl_obj = None
    err_msg = ""
    try:
        btn_loc = page.locator(f"{panel_sel} tbody tr").nth(row_idx).locator("button, a, [role='button']").nth(btn_idx)
        try:
            btn_loc.scroll_into_view_if_needed(timeout=3000)
        except Exception:
            pass
        try:
            with page.expect_download(timeout=timeout_ms) as dinfo:
                btn_loc.click(timeout=5000)
            dl_obj = dinfo.value
        except Exception as e:
            err_msg = str(e)[:180]
        time.sleep(1.5)
    finally:
        page.remove_listener("response", on_r)

    res = {"ok": False, "archivo": "", "bytes": 0, "http_status": None, "url": "", "error": err_msg}
    if dl_obj:
        dest = destino_base.parent / f"{destino_base.name}__{limpiar_nombre(dl_obj.suggested_filename)}"
        dl_obj.save_as(str(dest))
        res.update({"ok": True, "archivo": str(dest), "bytes": dest.stat().st_size})
        if extra_resps:
            res["http_status"] = extra_resps[-1]["status"]
            res["url"] = extra_resps[-1]["url"]
    elif extra_resps:
        er = extra_resps[-1]
        res["http_status"] = er["status"]
        res["url"] = er["url"]
        b = er["body"]
        if b[:4] == b"%PDF":
            dest = destino_base.with_suffix(".pdf")
            dest.write_bytes(b)
            res.update({"ok": True, "archivo": str(dest), "bytes": len(b)})
        else:
            res["bytes"] = len(b)
            res["error"] = f"Respuesta no-PDF (status={er['status']}, ct={er['ct']}, len={len(b)})"
    log.info(f"  [SIREJ-CLICK] {destino_base.name}: ok={res['ok']} bytes={res['bytes']} status={res['http_status']} err={res['error'][:80]}")
    return res


# ==============================================================================
# 5. MAPEO MILIMETRICO EN VIVO Y CONSOLIDACION EN SQLITE
# ==============================================================================
def ejecutar_mapeo_milimetrico(conn: sqlite3.Connection, forzar_descarga: bool = False):
    verificar_bloqueo_nurej()
    ts_ahora = ahora_bo().isoformat(timespec="seconds")

    # Indice de PDFs ya cacheados en AUTOS_DE_VISTA_Y_APELACIONES_20261127 y MAPEO_DIR por fecha y por cargo
    cache_pdfs = {}
    cache_cargos = {}
    for carpeta_src in (CACHE_AV_DIR, MAPEO_DIR):
        for p in carpeta_src.glob("*.pdf"):
            if p.stat().st_size > 500 and p.read_bytes()[:4] == b"%PDF":
                m_act = re.match(r"^(ACT|CAS)_\d+_(\d{2}-\d{2}-\d{4}_\d{2}_\d{2}_\d{2})_", p.name)
                if m_act:
                    cache_pdfs[(m_act.group(1), m_act.group(2))] = p
                m_mem = re.match(r"^MEMORIAL_(\d{7,9})\.pdf$", p.name)
                if m_mem:
                    cache_cargos[m_mem.group(1)] = p

    with sync_playwright() as pw:
        browser = conectar_cdp_seguro(pw, timeout_ms=90000)
        page, tab_idx, _ = seleccionar_pestana_sirej_10110331(browser)
        log.info(f"Conectado en vivo a Tab {tab_idx} de SIREJ React (NUREJ {NUREJ_FIJO}).")
        page.bring_to_front()

        partes_cap, ext_cap, not_cap = [], [], []

        def on_api(r):
            if r.request.method != "POST":
                return
            ul = r.url.rstrip("/")
            try:
                if ul.endswith("/partes"):
                    partes_cap.append(r.json())
                elif "actuadosexternos" in ul:
                    ext_cap.append(r.json())
                elif "seguimientonotificacion" in ul:
                    not_cap.append(r.json())
            except Exception:
                pass

        page.on("response", on_api)
        try:
            mat = cargar_10110331_en_tab0(page)
            (MAPEO_DIR / "01_matricula_viva.json").write_text(json.dumps(mat, indent=2, ensure_ascii=False), encoding="utf-8")
            if partes_cap:
                (MAPEO_DIR / "01_partes_viva.json").write_text(json.dumps(partes_cap[-1], indent=2, ensure_ascii=False), encoding="utf-8")

            # 1) ACTUADOS (#full-width-tab-1)
            page.locator("#full-width-tab-1").click()
            time.sleep(2.4)
            filas_act = page.evaluate("""() => {
                const p = document.getElementById('full-width-tabpanel-1');
                if (!p) return [];
                return Array.from(p.querySelectorAll('tbody tr')).map((tr, i) => {
                    const tds = Array.from(tr.querySelectorAll('td')).map(td => td.innerText.replace(/\\s+/g, ' ').trim());
                    const btns = Array.from(tr.querySelectorAll('button, a, [role="button"]')).map((b, bi) => ({
                        bi,
                        title: b.getAttribute('title') || b.getAttribute('aria-label') || '',
                        disabled: !!b.disabled
                    }));
                    return {i, tds, btns};
                });
            }""")
            (MAPEO_DIR / "02_actuados_dom_vivos.json").write_text(json.dumps(filas_act, indent=2, ensure_ascii=False), encoding="utf-8")
            log.info(f"ACTUADOS en vivo: {len(filas_act)} filas.")

            # Descargar piezas faltantes de nov 2026 y auditar memoriales clave
            auditoria_mem = []
            for f in filas_act:
                tds = f["tds"]
                fecha = tds[0] if len(tds) > 0 else ""
                actuado = tds[1] if len(tds) > 1 else ""
                usuario = tds[2] if len(tds) > 2 else ""
                unidad = tds[3] if len(tds) > 3 else ""
                tiene_btn = 1 if any(not b["disabled"] for b in f["btns"]) else 0

                cargo_match = None
                for c in CARGOS_AUDITORIA_MEMORIALES:
                    if c in actuado:
                        cargo_match = c
                        break

                cached = cache_cargos.get(cargo_match) if cargo_match else cache_pdfs.get(("ACT", limpiar_nombre(fecha)))
                pdf_path = cached
                estado_digital = "SIN_BOTON"
                err_dl = ""

                es_nov_clave = any(fn in fecha for fn in ACTUADOS_NOV_EXTRAER) and any(
                    k in actuado.upper() for k in ("AUTO", "DECRETO", "SENTENCIA")
                )

                if tiene_btn and (cargo_match or (es_nov_clave and (not cached or forzar_descarga))):
                    if cached and not forzar_descarga and not cargo_match:
                        estado_digital = "PDF_CACHEADO"
                    elif cached and not forzar_descarga and cargo_match:
                        estado_digital = "PDF_DESCARGABLE_VERIFICADO"
                    else:
                        btn_bi = next(b["bi"] for b in f["btns"] if not b["disabled"])
                        base_dest = MAPEO_DIR / f"ACT_{f['i']:03d}_{limpiar_nombre(fecha)}_{limpiar_nombre(actuado)}"
                        dl_res = descargar_fila_sirej(page, "#full-width-tabpanel-1", f["i"], btn_bi, base_dest, timeout_ms=35000)
                        if dl_res["ok"]:
                            pdf_path = Path(dl_res["archivo"])
                            if cargo_match:
                                dest_mem = MAPEO_DIR / f"MEMORIAL_{cargo_match}.pdf"
                                if pdf_path != dest_mem:
                                    shutil.move(str(pdf_path), str(dest_mem))
                                    pdf_path = dest_mem
                                cache_cargos[cargo_match] = pdf_path
                            else:
                                cache_pdfs[("ACT", limpiar_nombre(fecha))] = pdf_path
                            estado_digital = "PDF_DESCARGABLE_VERIFICADO"
                            registrar_custodia(conn, "DESCARGA_ACTUADO_SIREJ", pdf_path, actuado)
                        else:
                            estado_digital = "BOTON_SIN_PDF_EN_SIREJ"
                            err_dl = dl_res["error"]

                pags, txt_pdf = (0, "")
                sha = ""
                bytes_sz = 0
                if pdf_path and pdf_path.exists():
                    pags, txt_pdf = extraer_texto_pdf(pdf_path)
                    sha = sha256_archivo(pdf_path)
                    bytes_sz = pdf_path.stat().st_size

                conn.execute("""
                    INSERT INTO marcela_10110331_actuados
                    (idx_fila, fecha, actuado, usuario, unidad, tiene_boton, archivo_pdf, sha256, paginas, extracto_texto, actualizado_en)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(idx_fila) DO UPDATE SET
                        fecha=excluded.fecha, actuado=excluded.actuado, usuario=excluded.usuario, unidad=excluded.unidad,
                        tiene_boton=excluded.tiene_boton,
                        archivo_pdf=CASE WHEN excluded.archivo_pdf != '' THEN excluded.archivo_pdf ELSE marcela_10110331_actuados.archivo_pdf END,
                        sha256=CASE WHEN excluded.sha256 != '' THEN excluded.sha256 ELSE marcela_10110331_actuados.sha256 END,
                        paginas=CASE WHEN excluded.paginas > 0 THEN excluded.paginas ELSE marcela_10110331_actuados.paginas END,
                        extracto_texto=CASE WHEN excluded.extracto_texto != '' THEN excluded.extracto_texto ELSE marcela_10110331_actuados.extracto_texto END,
                        actualizado_en=excluded.actualizado_en
                """, (f["i"], fecha, actuado, usuario, unidad, tiene_btn, str(pdf_path) if pdf_path else "", sha, pags, txt_pdf[:1500], ts_ahora))

                if cargo_match:
                    row_mem = {
                        "cargo_sirej": cargo_match,
                        "fecha_actuado": fecha,
                        "origen": "ACTUADOS_PLATAFORMA",
                        "unidad": unidad,
                        "tiene_boton_opciones": tiene_btn,
                        "estado_digital_sirej": estado_digital,
                        "archivo_pdf": str(pdf_path) if pdf_path else "",
                        "bytes_pdf": bytes_sz,
                        "paginas": pags,
                        "sha256": sha,
                        "extracto": (txt_pdf[:400] if txt_pdf else err_dl),
                    }
                    auditoria_mem.append(row_mem)
                    conn.execute("""
                        INSERT INTO marcela_10110331_memoriales_auditados
                        (cargo_sirej, fecha_actuado, origen, unidad, tiene_boton_opciones, estado_digital_sirej, archivo_pdf, bytes_pdf, paginas, sha256, extracto, auditado_en)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(cargo_sirej) DO UPDATE SET
                            estado_digital_sirej=excluded.estado_digital_sirej,
                            archivo_pdf=excluded.archivo_pdf,
                            bytes_pdf=excluded.bytes_pdf,
                            paginas=excluded.paginas,
                            sha256=excluded.sha256,
                            extracto=excluded.extracto,
                            auditado_en=excluded.auditado_en
                    """, (
                        cargo_match, fecha, "ACTUADOS_PLATAFORMA", unidad, tiene_btn, estado_digital,
                        row_mem["archivo_pdf"], bytes_sz, pags, sha, row_mem["extracto"], ts_ahora
                    ))

            # 2) DOCUMENTOS EXTERNOS (#full-width-tab-2) — SOLO LECTURA + #bt2 (REFRESCAR), NUNCA #bt1
            page.locator("#full-width-tab-2").click()
            time.sleep(1.5)
            bt2 = page.locator("#full-width-tabpanel-2 #bt2")
            if bt2.count() > 0 and not bt2.first.is_disabled():
                bt2.first.click()
                time.sleep(2.0)

            dom_ext = page.evaluate("""() => {
                const p = document.getElementById('full-width-tabpanel-2');
                if (!p) return {rows: [], text: ''};
                const rows = Array.from(p.querySelectorAll('tbody tr')).map((tr, i) => ({
                    i,
                    tds: Array.from(tr.querySelectorAll('td')).map(td => td.innerText.replace(/\\s+/g, ' ').trim()),
                    btns: Array.from(tr.querySelectorAll('button, a, [role="button"]')).length
                }));
                return {rows, text: (p.innerText || '').slice(0, 3000)};
            }""")
            (MAPEO_DIR / "03_documentos_externos_dom.json").write_text(json.dumps(dom_ext, indent=2, ensure_ascii=False), encoding="utf-8")
            if ext_cap:
                (MAPEO_DIR / "03_documentos_externos_api.json").write_text(json.dumps(ext_cap[-1], indent=2, ensure_ascii=False), encoding="utf-8")
            log.info(f"DOCUMENTOS EXTERNOS (SIREJ-WEB) filas visibles: {len(dom_ext['rows'])}")

            for erow in dom_ext["rows"]:
                r_txt = " | ".join(erow["tds"])
                m_c = re.search(r"-(\d{7,9})\b", r_txt)
                if m_c and "10110331" not in m_c.group(1):
                    c_id = m_c.group(1)
                    conn.execute("""
                        INSERT INTO marcela_10110331_memoriales_auditados
                        (cargo_sirej, fecha_actuado, origen, unidad, tiene_boton_opciones, estado_digital_sirej, archivo_pdf, bytes_pdf, paginas, sha256, extracto, auditado_en)
                        VALUES (?, ?, ?, ?, ?, ?, '', 0, 0, '', ?, ?)
                        ON CONFLICT(cargo_sirej) DO UPDATE SET
                            estado_digital_sirej=excluded.estado_digital_sirej,
                            extracto=excluded.extracto,
                            auditado_en=excluded.auditado_en
                    """, (
                        c_id,
                        erow["tds"][0] if erow["tds"] else "",
                        "DOCUMENTOS_EXTERNOS_SIREJ_WEB",
                        erow["tds"][1] if len(erow["tds"]) > 1 else "",
                        1 if erow["btns"] > 0 else 0,
                        "PENDIENTE_ASIGNACION_SECRETARIA_SIREJ_WEB",
                        r_txt[:400],
                        ts_ahora,
                    ))

            # 3) CASILLERO (#full-width-tab-3) — extraer notificaciones clave de nov 2026
            t3 = page.locator("#full-width-tab-3")
            filas_cas = []
            if t3.count() > 0 and not t3.first.is_disabled():
                t3.first.click()
                time.sleep(2.4)
                filas_cas = page.evaluate("""() => {
                    const p = document.getElementById('full-width-tabpanel-3');
                    if (!p) return [];
                    return Array.from(p.querySelectorAll('tbody tr')).map((tr, i) => {
                        const tds = Array.from(tr.querySelectorAll('td')).map(td => td.innerText.replace(/\\s+/g, ' ').trim());
                        const btns = Array.from(tr.querySelectorAll('button, a, [role="button"]')).map((b, bi) => ({
                            bi,
                            title: b.getAttribute('title') || b.getAttribute('aria-label') || '',
                            disabled: !!b.disabled
                        }));
                        return {i, tds, btns};
                    });
                }""")
                (MAPEO_DIR / "04_casillero_dom_vivo.json").write_text(json.dumps(filas_cas, indent=2, ensure_ascii=False), encoding="utf-8")
                if not_cap:
                    (MAPEO_DIR / "04_casillero_api_vivo.json").write_text(json.dumps(not_cap[-1], indent=2, ensure_ascii=False), encoding="utf-8")
                log.info(f"CASILLERO en vivo: {len(filas_cas)} filas.")

                for f in filas_cas:
                    if not f["btns"]:
                        continue
                    row_s = " | ".join(f["tds"]).upper()
                    if any(k in row_s for k in ("10110331-127", "10110331-128", "10110331-129", "10110331-130", "10110331-131", "10110331-132", "10110331-133", "10110331-134", "27-11-2026")):
                        fecha_s = limpiar_nombre(f["tds"][0] if f["tds"] else f"c{f['i']}")
                        cached = cache_pdfs.get(("CAS", fecha_s))
                        if cached and not forzar_descarga and not any(x in row_s for x in ("10110331-127", "10110331-128", "10110331-129", "10110331-130")):
                            continue
                        btn_bi = next((b["bi"] for b in f["btns"] if not b["disabled"]), None)
                        if btn_bi is None:
                            continue
                        fecha_s = limpiar_nombre(f["tds"][0] if f["tds"] else f"c{f['i']}")
                        act_s = limpiar_nombre(f["tds"][1] if len(f["tds"]) > 1 else "cas")
                        base_dest = MAPEO_DIR / f"CAS_{f['i']:03d}_{fecha_s}_{act_s}"
                        dl_res = descargar_fila_sirej(page, "#full-width-tabpanel-3", f["i"], btn_bi, base_dest, timeout_ms=5000)
                        if dl_res["ok"]:
                            registrar_custodia(conn, "DESCARGA_CASILLERO_SIREJ", Path(dl_res["archivo"]), " | ".join(f["tds"]))

            # 4) Registrar las 6 subidas a Sala Social en marcela_10110331_alzadas
            alzadas_data = [
                (1, "01-11-2021 10:21:59", "EFECTO DEVOLUTIVO", "Auto 26-10-2021 (concede apelacion fs. 117-121 de 13-10-2021)", "01-11-2021 11:09:28", "[NO DIGITALIZADO EN SIREJ]", "DEVUELTO_Y_RESUELTO_2021", "[NO DIGITALIZADO EN SIREJ / VERIFICAR EN EXPEDIENTE FISICO CUERPO 1]", "30-11-2021 15:26:54", "Retorno a Juzgado 4to el 30-11-2021"),
                (2, "14-03-2023 13:39:52", "EFECTO SUSPENSIVO", "Auto 10-03-2023 (concede apelacion de ambas partes contra Sentencia Nro. 03/2023 de 03-02-2023)", "14-03-2023 17:05:48", "Dra. Maria Isabel Ruiz Hassenteufel (Reparto 17-01-2025)", "RESUELTO_CON_AUTO_DE_VISTA_Y_AUTO_SUPREMO", "Auto de Vista Nro. 37/2025 (fs. 761-765) y Auto Supremo Nro. 598/2025 (fs. 802-809)", "04-03-2026 15:26:22", "Datos verificados en Autos de 04-05-2026, 22-05-2026 y 20-07-2026"),
                (3, "21-05-2026 11:37:59", "EFECTO DEVOLUTIVO", "Auto 04-05-2026 / concesion previa sobre planillas UFV, multa 30% y honorarios", "21-05-2026 16:43:29", "Dr. Erick Rodrigo Miranda Flores (Reparto 10-07-2026 15:14:55)", "DEVUELTO_A_JUZGADO_ESPECIFICO", "[NO DIGITALIZADO EN SIREJ / VERIFICAR EN CUERPO DE TESTIMONIO MAY-AGO 2026]", "18-08-2026 15:45:15", "Remision de causa a juzgado especifico"),
                (4, "29-05-2026 15:20:01", "EFECTO DEVOLUTIVO", "Auto 22-05-2026 (concede apelacion alternativa contra rechazo de obs. a planillas RM 210/2025)", "29-05-2026 18:04:27", "Dr. Erick Rodrigo Miranda Flores (Reparto 10-07-2026 15:16:29)", "DEVUELTO_A_JUZGADO_ESPECIFICO", "[NO DIGITALIZADO EN SIREJ / VERIFICAR EN CUERPO DE TESTIMONIO MAY-AGO 2026]", "18-08-2026 15:46:11", "Remision de causa a juzgado especifico"),
                (5, "24-07-2026 08:49:44", "EFECTO DEVOLUTIVO", "Auto Nro. 491/2026 de 20-07-2026 (mantiene Decreto 01-07-2026 de desistimiento por recaudos de fs. 973-975)", "24-07-2026 10:54:38", "Dra. Maria Isabel Ruiz Hassenteufel (Reparto 04-09-2026 16:51:04)", "RESUELTO_CON_AV_157_2026", "Auto de Vista Nro. 157/2026 de 11-09-2026 (Testimonio 44/2026, fs. 205-206): CONFIRMA Decreto 01-07-2026", "19-08-2026 / 23-11-2026 Decreto rechazo extemporaneo", "Decreto Sala 23-11-2026 denego memorial 18324008 de 21-09-2026 por existir ya Auto de Vista en ese testimonio"),
                (6, "16-11-2026 07:59:17", "EFECTO DEVOLUTIVO", "Auto S/N 10-11-2026 Parrafo 1ro (1ra Apelacion Cargo 18489943 de 29-10-2026 contra Auto S/N 26-10-2026; recaudos Cargo 18545685 en fs. 1407)", "16-11-2026 18:28:19 (Testimonio Fs. 131)", "Dr. Erick Rodrigo Miranda Flores (Reparto 20-11-2026 11:55:19)", "PENDIENTE_DE_RESOLUCION_EN_SALA", "PENDIENTE DE AUTO DE VISTA (Radicado 18-11-2026; sorteado 20-11-2026). NO INCLUYE 2da Apelacion/Pruebas Cargo 18551905 de 13-11-2026 contra 1er Apremio.", "", "Testimonio cortado en fs. 1406/1407; memorial 18551905 (F:12 D:31) ingreso 13-11-2026 11:40 fuera del testimonio"),
            ]
            for alz in alzadas_data:
                conn.execute("""
                    INSERT INTO marcela_10110331_alzadas
                    (id_subida, fecha_remision, efecto, resolucion_origen, fecha_recepcion_sala, vocal_relator, estado_alzada, auto_vista_resuelve, fecha_devolucion, observacion)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id_subida) DO UPDATE SET
                        fecha_remision=excluded.fecha_remision, efecto=excluded.efecto, resolucion_origen=excluded.resolucion_origen,
                        fecha_recepcion_sala=excluded.fecha_recepcion_sala, vocal_relator=excluded.vocal_relator,
                        estado_alzada=excluded.estado_alzada, auto_vista_resuelve=excluded.auto_vista_resuelve,
                        fecha_devolucion=excluded.fecha_devolucion, observacion=excluded.observacion
                """, alz)
            conn.commit()

            resumen = {
                "fecha_mapeo": ts_ahora,
                "nurej": NUREJ_FIJO,
                "idexpediente": mat.get("id"),
                "partes": partes_cap[-1] if partes_cap else [],
                "total_actuados_sirej": len(filas_act),
                "total_casillero_sirej": len(filas_cas),
                "docs_externos_pendientes": dom_ext["rows"],
                "auditoria_memoriales": auditoria_mem,
            }
            RESUMEN_JSON.write_text(json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8")
            exportar_memoria_proyecto(conn)
            log.info(f"Mapeo milimetrico completado. Resumen en {RESUMEN_JSON}")

        finally:
            page.remove_listener("response", on_api)


def exportar_memoria_proyecto(conn: sqlite3.Connection):
    conn.row_factory = sqlite3.Row
    mems = [dict(r) for r in conn.execute("SELECT * FROM marcela_10110331_memoriales_auditados ORDER BY fecha_actuado").fetchall()]
    alzs = [dict(r) for r in conn.execute("SELECT * FROM marcela_10110331_alzadas ORDER BY id_subida").fetchall()]
    ts = ahora_bo().strftime("%Y-%m-%d %H:%M:%S %Z")
    lines = [
        f"# MEMORIA DE MAPEO MILIMETRICO SIREJ - NUREJ {NUREJ_FIJO}",
        f"**Actualizado:** `{ts}` | **Base de datos:** `{DB_PATH}`",
        "",
        "## Auditoria de Memoriales en SIREJ",
        "| Cargo SIREJ | Fecha | Origen | Estado Digital en SIREJ | Paginas | Bytes |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for m in mems:
        lines.append(
            f"| `{m['cargo_sirej']}` | {m['fecha_actuado']} | {m['origen']} | **{m['estado_digital_sirej']}** | {m['paginas']} | {m['bytes_pdf']} |"
        )
    lines.extend([
        "",
        "## Subidas a Sala Social y Administrativa 1ra",
        "| # | Fecha Remision | Efecto | Vocal Relator | Estado | Auto de Vista / Resolucion |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for a in alzs:
        lines.append(
            f"| {a['id_subida']} | {a['fecha_remision']} | {a['efecto']} | {a['vocal_relator']} | **{a['estado_alzada']}** | {a['auto_vista_resuelve']} |"
        )
    MEMORIA_LOCAL_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def imprimir_reporte(conn: sqlite3.Connection):
    conn.row_factory = sqlite3.Row
    print("\n=== MEMORIALES AUDITADOS EN SIREJ (NUREJ 10110331) ===")
    for r in conn.execute("SELECT cargo_sirej, fecha_actuado, origen, estado_digital_sirej, paginas, bytes_pdf FROM marcela_10110331_memoriales_auditados ORDER BY fecha_actuado"):
        print(f"  {r['cargo_sirej']} | {r['fecha_actuado']} | {r['origen']} | {r['estado_digital_sirej']} | pags={r['paginas']} bytes={r['bytes_pdf']}")
    print("\n=== SUBIDAS A SALA SOCIAL 1RA (NUREJ 10110331) ===")
    for r in conn.execute("SELECT id_subida, fecha_remision, efecto, estado_alzada, auto_vista_resuelve FROM marcela_10110331_alzadas ORDER BY id_subida"):
        print(f"  #{r['id_subida']} | {r['fecha_remision']} | {r['efecto']} | {r['estado_alzada']} -> {r['auto_vista_resuelve']}")


def main():
    parser = argparse.ArgumentParser(description="Mapeador Milimetrico SIREJ - NUREJ 10110331 (Marcela Vargas)")
    parser.add_argument("--inicializar", action="store_true", help="Crea tablas aisladas de 10110331 en cerebro_sirej.db")
    parser.add_argument("--mapear", action="store_true", help="Ejecuta mapeo en vivo SOLO LECTURA en Chrome SIREJ")
    parser.add_argument("--forzar-descarga", action="store_true", help="Re-descarga PDFs aunque existan en cache")
    parser.add_argument("--reporte", action="store_true", help="Muestra reporte desde SQLite y regenera memoria MD")
    args = parser.parse_args()

    load_dotenv(ENV_FILE)
    conn = inicializar_db()
    try:
        if args.inicializar:
            exportar_memoria_proyecto(conn)
            log.info("Tablas de 10110331 inicializadas en cerebro_sirej.db.")
        if args.mapear or not any([args.inicializar, args.reporte]):
            ejecutar_mapeo_milimetrico(conn, forzar_descarga=args.forzar_descarga)
            imprimir_reporte(conn)
        elif args.reporte:
            exportar_memoria_proyecto(conn)
            imprimir_reporte(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()

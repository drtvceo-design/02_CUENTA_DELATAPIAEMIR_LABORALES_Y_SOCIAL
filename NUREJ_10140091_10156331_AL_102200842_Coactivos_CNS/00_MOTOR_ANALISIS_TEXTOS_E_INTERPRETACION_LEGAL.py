#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor Automatizado de Análisis de Textos, Extracción Forense y Formato de Interpretación Legal
Expediente / Bóveda: Caja Nacional de Salud (C.N.S.) — Coactivos Sociales, Auto de Vista Firme N° 131/2026 y Acción de Libertad (Res. 36/2026) (NUREJ 10140091 / NUREJ 10156331 / AL NUREJ 102200842)
Cuenta Asignada: delatapiaemir@gmail.com | Skill Principal: defensa-laboral-juzgado3-nada-juridica
"""

import argparse
import json
import re
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
INVENTARIO_JSON = PROJECT_DIR / "00_INVENTARIO_FORENSE.json"
FICHA_INTERPRETACION = PROJECT_DIR / "00_FICHA_INTERPRETACION_LEGAL_Y_SKILLS_ACTIVOS.md"

METADATA_PROYECTO = {
  "nurej": "NUREJ 10140091 / NUREJ 10156331 / AL NUREJ 102200842",
  "titulo": "Caja Nacional de Salud (C.N.S.) — Coactivos Sociales, Auto de Vista Firme N° 131/2026 y Acción de Libertad (Res. 36/2026)",
  "email": "delatapiaemir@gmail.com",
  "organo": "Juzgado 3° del Trabajo, Sala Social (AV 131/2026) y Tribunal de Garantías Constitucionales",
  "materia": "Coactivo Social / Justicia Constitucional (SCP 0140/2019-S2 y Art. 195 C.Com.)",
  "skill": "defensa-laboral-juzgado3-nada-juridica",
  "marco_legal": {
    "eje": "Supremacía Constitucional, Ley N° 025 y Código de Comercio (Art. 195 S.R.L.) sobre el CPT, Anti-Preclusión y Taxatividad Disciplinaria (Frente Laboral 3° y 4°)",
    "normativa": [
      "Art. 410.II CPE, Arts. 15–17 Ley N° 025 y Arts. 5, 25, 29, 127 y 195 del Código de Comercio (Ley N° 1398 SEPREC): Primacía jerárquica sobre el D.L. N° 16896 (CPT) y separación patrimonial entre VASER LIPO CENTER S.R.L. y el socio cuotista.",
      "Auto de Vista Firme N° 131/2026 y Auto de Vista N° 167/2026 (Sala Social Chuquisaca) + Resolución Constitucional N° 36/2026 (AL NUREJ 102200842): Precedentes rectores contra la «Nada Jurídica» y apremios ilegales.",
      "Arts. 5, 95.I, 105.II, 106.I, 226.II, 227 y 253.II de la Ley N° 439 (CPC, por remisión del Art. 252 CPT) y SCP 0450/2012: Anti-preclusión, nulidad en cualquier estado del proceso y cosa juzgada aparente frente a autos en blanco o saltos de fojas.",
      "Art. 78.I Ley N° 164: Plena validez probatoria de certificados digitales con código QR (SEPREC / SINPLU / RPA) verificables en 3 segundos.",
      "Taxatividad Disciplinaria (Auto de 13/11/2026, Ley N° 025 Arts. 186–188): 1 NUREJ = 1 Demanda Autónoma; 1 Hecho (Tiempo + Lugar + Modo) = 1 Único Numeral de la Ley N° 025."
    ],
    "regla_interpretacion": "Impugnar todo decreto o auto en blanco mediante Reposición Atemporal con Alternativa de Apelación, exigir Auto Interlocutorio motivado, oponer el Art. 195 C.Com. y compensar deudas líquidas reconocidas (Milton/Pedro Chávez y Sarah/Cecilia Loayza)."
  },
  "recursos": [
    {
      "bandeja": "02_APELACION_ALZADA_SALAS_TDJ",
      "tipo": "Apelación Ganada: Auto de Vista Firme N° 131/2026 (02/09/2026 — Sala Social)",
      "efecto": "Cosa Juzgada / Precedente Rector Firme",
      "estado": "FIRME_GANADO",
      "etiqueta_estado": "Auto de Vista Firme N° 131/2026 Ganado",
      "detalle": "Precedente rector ejecutoriado que blinda libertad personal y patrimonio del socio cuotista frente a coactivos sociales C.N.S.; expansible en espejo a todos los laborales.",
      "via_siguiente": "ACTIVA_EJECUCION_Y_ESPEJO",
      "paso_inmediato": "Expandir mediante copias/QR del AV Firme N° 131/2026 el escudo societario a los 9 procesos laborales conexos y exigir levantamiento de toda medida personal.",
      "se_activa_adverso": "Si algún juez inferior desconoce este fallo firme o intenta reeditar apremio: Acción de Libertad inmediata por persecución indebida + denuncia por Prevaricato.",
      "se_activa_favorable": "Indemnidad personal definitiva del Dr. Ignacio Tapia Vargas frente a deudas sociales de persona jurídica S.R.L.",
      "via_siguiente_etiqueta": "Se activa → Ejecución Forzosa, Oficio DD.RR., Prueba en Espejo o Cobro",
      "via_siguiente_color": "#2dd4bf"
    },
    {
      "bandeja": "05_ACCIONES_CONSTITUCIONALES_Y_TCP",
      "tipo": "Acción de Libertad AL NUREJ 102200842 (Resolución N° 36/2026 — Tribunal de Garantías)",
      "efecto": "Tutela Constitucional de Libertad y Revisión TCP",
      "estado": "FIRME_GANADO",
      "etiqueta_estado": "Resolución Constitucional N° 36/2026 Emitida",
      "detalle": "Acción de Libertad tramitada bajo NUREJ 102200842 con Resolución N° 36/2026 articulada al blindaje contra apremios ilegales.",
      "via_siguiente": "ACTIVA_EJECUCION_Y_ESPEJO",
      "paso_inmediato": "Hacer seguimiento al expediente elevado en revisión de oficio ante el Tribunal Constitucional Plurinacional (TCP) en Sucre hasta emisión de SCP.",
      "se_activa_adverso": "Ante cualquier desobediencia a la garantía constitucional vigente: Incidente de Queja por Incumplimiento ante el Tribunal de Garantías y remisión penal.",
      "se_activa_favorable": "Sentencia Constitucional Plurinacional (SCP) confirmatoria con efecto vinculante erga omnes para todos los juzgados laborales del país.",
      "via_siguiente_etiqueta": "Se activa → Ejecución Forzosa, Oficio DD.RR., Prueba en Espejo o Cobro",
      "via_siguiente_color": "#2dd4bf"
    }
  ]
}

PATRONES_FORENSES = {
    "nurej_cud": re.compile(r"\b(?:NUREJ|CUD|CU|EXP\.?|CAUSA)\s*(?:N[°º]?\s*)?([0-9]{6,18}(?:-[0-9])?|[0-9]{1,4}/[0-9]{2,4})\b", re.IGNORECASE),
    "fojas": re.compile(r"\b(?:fs\.?|foja[s]?)\s*([0-9]{1,5}(?:\s*[-–a y]+\s*[0-9]{1,5})?(?:\s*vta\.?)?)\b", re.IGNORECASE),
    "sirej": re.compile(r"\b(?:SIREJ|CARGO)\s*(?:N[°º]?\s*)?([0-9]{7,9})\b", re.IGNORECASE),
    "resoluciones": re.compile(r"\b(?:Auto\s+de\s+Vista|Auto\s+Interlocutorio|Auto\s+Simple|Auto\s+Definitivo|Sentencia|Resoluci[oó]n|Decreto|Prove[ií]do)\s*(?:N[°º]?\s*)?([0-9]{1,4}(?:-[A-Z])?/[0-9]{2,4})?\b", re.IGNORECASE),
    "articulos": re.compile(r"\b(?:Art[s]?\.?|Art[ií]culo[s]?)\s*([0-9]{1,4}(?:\.[IVX]+|\s*bis|\s*qu[aá]ter)?(?:\s*num\.?\s*[0-9]+)?)\b", re.IGNORECASE),
    "codigos_qr": re.compile(r"\b(?:QR|SEPREC|SINPLU|RPA|CIC|ASFI)[:\s#-]*([A-Z0-9]{8,14})\b", re.IGNORECASE),
    "fechas": re.compile(r"\b([0-3]?[0-9]/[0-1]?[0-9]/202[0-9])\b"),
}


def analizar_texto_forense(texto: str) -> dict:
    hallazgos = {}
    for clave, regex in PATRONES_FORENSES.items():
        matches = []
        for m in regex.finditer(texto):
            val = m.group(0).strip()
            if val not in matches:
                matches.append(val)
        hallazgos[clave] = matches[:25]

    low = texto.lower()
    alertas_vicios = []
    skills_activados = [METADATA_PROYECTO.get("skill", "chasis-procesal-telematica-qr-bolivia")]

    if any(k in low for k in ["no subió", "no subio", "retención", "retencion", "testimonio", "24 horas", "recaudos", "devolutivo", "alzada"]):
        alertas_vicios.append("ALERTA ALZADA / TESTIMONIO: Verificar vencimiento del plazo fatal de 24h de remisión a Sala (Art. 263.I CPC) y 48h de recaudos (Art. 259 num. 2 CPC). Se activa la TRIPLE PINZA DE SUBIDA FORZOSA (Conminatoria en Juzgado + Queja Directa Art. 281.II CPC en Sala + Inspección In Situ Art. 187.8 Ley 025).")
        skills_activados.extend(["triple-pinza-subida-sala-dossier-espejo", "auditoria-alzada-efectos-compulsa"])

    if any(k in low for k in ["en blanco", "sin hora", "salto de foja", "mutilación", "mutilacion", "estese", "estése", "no ha lugar"]):
        alertas_vicios.append("ALERTA NULIDAD / DECRETO EVASIVO: Providencia evasiva, auto en blanco o defecto de motivación (Art. 105.II y 106.I CPC; SCP 0450/2012 Cosa Juzgada Aparente). Se activa REPOSICIÓN ATEMPORAL CON ALTERNATIVA DE APELACIÓN (Arts. 253–254 CPC) exigiendo Auto Interlocutorio motivado.")
        skills_activados.extend(["reposicion-atemporal-candado-mecanismos", "antipreclusion-reposicion-cualquier-estado"])

    if any(k in low for k in ["seprec", "poder", "personería", "personeria", "s.r.l.", "vaser lipo", "cuotista", "195"]):
        alertas_vicios.append("ALERTA SOCIETARIA / SEPREC: Verificar inscripción vigente en Libro 10 SEPREC (Arts. 29.5 y 31 C.Com., Ley 1398) y separación patrimonial absoluta de la S.R.L. respecto al socio cuotista (Art. 195 C.Com. y AV Firme N° 131/2026).")
        skills_activados.append("consorcio-personeria-societario-seprec")

    if any(k in low for k in ["asfi", "cic", "interés", "interes", "vis", "anatocismo", "clandestina", "credioff", "liquidación"]):
        alertas_vicios.append("ALERTA FINANCIERA / ASFI: Supervisión regulatoria de orden público (Ley N° 393 Arts. 78, 82.II, 92, 488, 492) y Prejudicialidad Penal suspensiva (Art. 400.II CPC).")
        skills_activados.append("chasis-procesal-telematica-qr-bolivia")

    if not alertas_vicios:
        alertas_vicios.append("CONTROL PROCESAL ORDINARIO: Aplicar Chasis Procesal Telemático con Suma Simétrica Numerada, exigencia de Auto Interlocutorio motivado (Art. 210 CPC) y verificación QR en 3 segundos (Art. 78.I Ley 164).")

    return {
        "expediente": METADATA_PROYECTO.get("nurej"),
        "titulo": METADATA_PROYECTO.get("titulo"),
        "cuenta": METADATA_PROYECTO.get("email"),
        "hallazgos_extraidos": hallazgos,
        "skills_y_plugins_activados": list(dict.fromkeys(skills_activados)),
        "diagnostico_vicios_y_alertas": alertas_vicios,
        "marco_legal": METADATA_PROYECTO.get("marco_legal", {}),
        "recursos_y_sucesion": METADATA_PROYECTO.get("recursos", []),
    }


def imprimir_dictamen_interpretacion(resultado: dict) -> None:
    print("=" * 92)
    print(f"DICTAMEN AUTOMATIZADO EN FORMATO DE INTERPRETACIÓN LEGAL BOLIVIANA")
    print(f"EXPEDIENTE: {resultado['expediente']} — {resultado['titulo']}")
    print(f"CUENTA ASIGNADA: {resultado['cuenta']}")
    print("=" * 92)
    h = resultado["hallazgos_extraidos"]
    print("\n1. TRAZABILIDAD EXTRACTADA DEL TEXTO (ARCHIVO / FOJA / SIREJ / QR):")
    print(f"   • NUREJ / CUD detectados   : {', '.join(h.get('nurej_cud', [])) or resultado['expediente']}")
    print(f"   • Fojas (fs.) detectadas   : {', '.join(h.get('fojas', [])) or '[Verificar fs. en Visor Documental]'}")
    print(f"   • Cargos SIREJ detectados  : {', '.join(h.get('sirej', [])) or '[Sin cargo SIREJ en fragmento]'}")
    print(f"   • Resoluciones / Autos     : {', '.join(h.get('resoluciones', [])) or '[Sin resolución explícita en fragmento]'}")
    print(f"   • Artículos invocados      : {', '.join(h.get('articulos', [])) or '[Aplicar bloque normativo del caso]'}")
    print(f"   • Códigos QR / Registros   : {', '.join(h.get('codigos_qr', [])) or '[Ver Certificados QR SEPREC/SINPLU/ASFI]'}")

    print("\n2. SKILLS Y PLUGINS FORENSES ACTIVADOS AUTOMÁTICAMENTE:")
    for sk in resultado["skills_y_plugins_activados"]:
        print(f"   [ACTIVO] {sk}")

    print("\n3. DIAGNÓSTICO DE CONTRADICCIONES, PLAZOS Y VICIOS PROCESALES:")
    for al in resultado["diagnostico_vicios_y_alertas"]:
        print(f"   • {al}")

    marco = resultado.get("marco_legal", {})
    print(f"\n4. BLOQUE DE INTERPRETACIÓN LEGAL VERIFICADA ({marco.get('eje', '')}):")
    for n in marco.get("normativa", []):
        print(f"   • {n}")
    print(f"   -> REGLA DIRECTRIZ: {marco.get('regla_interpretacion', '')}")

    print("\n5. SUCESIÓN PROCESAL EN LAS 7 BANDEJAS («QUÉ SIGUE HOY Y QUÉ SE ACTIVA»):")
    recs = resultado.get("recursos_y_sucesion", [])
    if recs:
        for idx, r in enumerate(recs, 1):
            print(f"   [{idx}] {r.get('bandeja_id', '')} | Estado: {r.get('semaforo', '')}")
            print(f"       • Recurso Activo           : {r.get('recurso_presentado', '')}")
            print(f"       • A) Qué sigue hoy         : {r.get('que_sigue_hoy', '')}")
            print(f"       • B) Ante silencio/adversa : {r.get('que_recurso_se_activa_si_niegan', '')}")
            print(f"       • C) Si concede / firme    : {r.get('que_accion_se_activa_si_conceden', '')}")
    else:
        print("   • Consultar matriz general en 00_FICHA_INTERPRETACION_LEGAL_Y_SKILLS_ACTIVOS.md")
    print("=" * 92)


def buscar_en_inventario(q: str) -> None:
    if not INVENTARIO_JSON.exists():
        print("Inventario JSON no disponible en esta ruta.")
        return
    data = json.loads(INVENTARIO_JSON.read_text(encoding="utf-8"))
    q_low = q.lower()
    docs = data.get("documentos", [])
    print(f"Buscando '{q}' en {len(docs)} piezas documentales...")
    c = 0
    for d in docs:
        if q_low in json.dumps(d, ensure_ascii=False).lower():
            c += 1
            fs = ", ".join(d.get("fojas_detectadas", [])) or "[FS. PENDIENTE]"
            print(f"  [{d.get('categoria', '')}] {d.get('nombre', '')} | fs.: {fs}\n     -> {d.get('ruta_absoluta') or d.get('url_nube', '')}")
    print(f"Total hallazgos: {c}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Motor de Análisis de Textos e Interpretación Legal Boliviana")
    parser.add_argument("--interpretar", action="store_true", help="Muestra el dictamen completo de interpretación legal del caso")
    parser.add_argument("--analizar-texto", type=str, help="Analiza un texto legal, auto, decreto o memorial y genera dictamen")
    parser.add_argument("--analizar-archivo", type=str, help="Analiza un archivo .md o .txt del expediente")
    parser.add_argument("--buscar", type=str, help="Busca fojas, SIREJ, QR o resoluciones en el inventario del caso")
    parser.add_argument("--json", action="store_true", help="Devuelve la salida en formato JSON")
    args = parser.parse_args()

    if args.buscar:
        buscar_en_inventario(args.buscar)
        return

    texto = ""
    if args.analizar_texto:
        texto = args.analizar_texto
    elif args.analizar_archivo:
        p = Path(args.analizar_archivo)
        if p.exists():
            texto = p.read_text(encoding="utf-8", errors="ignore")
    elif FICHA_INTERPRETACION.exists():
        texto = FICHA_INTERPRETACION.read_text(encoding="utf-8", errors="ignore")

    res = analizar_texto_forense(texto)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        imprimir_dictamen_interpretacion(res)


if __name__ == "__main__":
    main()

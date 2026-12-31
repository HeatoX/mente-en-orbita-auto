"""
Bot Analista de Crecimiento y Auto-Optimización para MENTE EN ÓRBITA (@menteenorbitapf).

Diseñado específicamente para el algoritmo de Ciencia, Misterios, Cosmos y Tecnología:
1. Separa estrictamente Shorts (<=65s) de Videos Largos (>65s) para no sesgar el algoritmo.
2. Mide Velocidad Viral real (vistas/día desde publicación) + Tasa de Interacción (likes + comentarios*3).
3. Aplica un algoritmo Multi-Armed Bandit (80% explotación de pilares ganadores / 20% exploración)
   calculando pesos dinámicos por pilar temático.
4. Usa Gemini Flash (1 llamada semanal) para extraer patrones de ganchos y títulos ganadores.
5. Guarda las directivas en `data/analytics_insights.json` y en `data/rotation_state.json`
   para retroalimentar automáticamente a FormatRotator y ProScriptwriter, y envía reporte a Telegram.
"""

from __future__ import annotations

import datetime
import json
import logging
import math
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import config
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import config

logger = logging.getLogger("MenteEnOrbita.GrowthAnalyst")

INSIGHTS_FILE = Path(config.BASE_DIR) / "data" / "analytics_insights.json"
ROTATION_STATE_FILE = Path(config.BASE_DIR) / "data" / "rotation_state.json"

PILLAR_KEYWORDS: Dict[str, List[str]] = {
    "cosmos_ciencia": ["planeta", "espacio", "agujero negro", "galaxia", "universo", "luna", "sol", "estrella", "cosmos", "marte", "saturno", "júpiter"],
    "naturaleza_extrema": ["animal", "océano", "mar", "tiburón", "calamar", "pulpo", "serpiente", "rana", "hongo", "insecto", "camarón", "abisal", "bloop"],
    "lugares_prohibidos": ["cueva", "isla", "búnker", "pozo", "prohibid", "desierto", "volcán", "lago", "pirámide", "antártida", "amazonas"],
    "tecnologia_futuro": ["ia", "inteligencia artificial", "robot", "reactor", "fusión", "batería", "cuántic", "chip", "cerebro", "futuro", "tecnolog"],
    "historia_oculta": ["antigu", "romano", "anticitera", "manuscrito", "civilización", "papiro", "enigma histórico", "milenari"],
    "quiz_ciencia": ["quiz", "trivia", "desafío", "acierta", "pregunta", "reto"],
    "ciencia_misterio": ["misterio", "enigma", "tiempo", "anomalía", "señal", "científico", "física", "secreto"],
}


def _parse_iso_duration_sec(iso_dur: str) -> int:
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", str(iso_dur or ""))
    if not m:
        return 60
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def _classify_pillar(title: str, description: str = "") -> str:
    txt = f"{title} {description}".lower()
    best_p, best_hits = "ciencia_misterio", 0
    for pillar, kws in PILLAR_KEYWORDS.items():
        hits = sum(1 for kw in kws if kw in txt)
        if hits > best_hits:
            best_p, best_hits = pillar, hits
    return best_p


def _synthesize_strategy_with_gemini(top_shorts: List[Dict], top_longs: List[Dict], weak_videos: List[Dict]) -> Dict[str, Any]:
    """Una sola llamada ligera a Gemini Flash para extraer directivas editoriales concretas."""
    key = config.get_active_gemini_key()
    if not key:
        return {"editorial_directive": "", "winning_hook_patterns": [], "avoid_angles": []}

    prompt = f"""Eres el Director de Crecimiento de YouTube para el canal de ciencia y misterios 'Mente en órbita'.
Analiza estas métricas reales del canal:
TOP SHORTS: {json.dumps(top_shorts[:5], ensure_ascii=False)}
TOP LARGOS: {json.dumps(top_longs[:3], ensure_ascii=False)}
VIDEOS CON MENOR ALCANCE: {json.dumps(weak_videos[:3], ensure_ascii=False)}

Devuelve SOLO JSON válido con directivas accionables para los próximos guiones:
{{
  "editorial_directive": "Instrucción concreta de 2 líneas sobre qué enfoque, ritmo y misterio priorizar esta semana",
  "winning_hook_patterns": ["patrón de gancho 1", "patrón de gancho 2", "patrón de gancho 3"],
  "avoid_angles": ["ángulo a evitar 1", "ángulo a evitar 2"]
}}"""

    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore
        client = genai.Client(api_key=key, http_options=types.HttpOptions(api_version="v1beta", timeout=45_000))
        resp = client.models.generate_content(
            model="gemini-flash-latest",
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.3, response_mime_type="application/json"),
        )
        raw = getattr(resp, "text", "") or ""
        m = re.search(r"\{[\s\S]*\}", raw)
        if m:
            return json.loads(m.group(0))
    except Exception as exc:
        logger.debug("Síntesis Gemini Growth omitida: %s", exc)
    return {"editorial_directive": "", "winning_hook_patterns": [], "avoid_angles": []}


def _send_telegram_report(insights: Dict[str, Any]) -> None:
    token = (os.getenv("TELEGRAM_BOT_TOKEN") or getattr(config, "TELEGRAM_BOT_TOKEN", "") or "").strip()
    chat_id = (os.getenv("TELEGRAM_CHAT_ID") or getattr(config, "TELEGRAM_CHAT_ID", "") or "").strip()
    if not token or not chat_id:
        return

    top_s = insights.get("top_shorts", [])[:3]
    weights = insights.get("pillar_weights", {})
    top_pillars = sorted(weights.items(), key=lambda x: x[1], reverse=True)[:3]

    lines = [
        "📊 *REPORTE SEMANAL — MENTE EN ÓRBITA*",
        f"Videos analizados: {insights.get('total_analyzed', 0)} | Vistas acumuladas: {insights.get('total_views', 0):,}",
        "",
        "🏆 *Top Shorts por Velocidad Viral:*",
    ]
    for i, v in enumerate(top_s, start=1):
        lines.append(f"{i}. {v['title'][:48]} — {v['views']} vistas ({v['views_per_day']:.1f}/día)")
    lines.append("")
    lines.append("🎯 *Pilares priorizados próxima semana:*")
    for p, w in top_pillars:
        lines.append(f"• `{p}` (peso {w:.2f}x)")
    directive = insights.get("editorial_directive", "")
    if directive:
        lines.append(f"\n🧠 *Directiva IA:* {directive[:260]}")

    try:
        import requests
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": "\n".join(lines), "parse_mode": "Markdown"},
            timeout=20,
        )
    except Exception as exc:
        logger.debug("Reporte Telegram omitido: %s", exc)


def load_insights() -> Dict[str, Any]:
    """Carga los insights más recientes desde analytics_insights.json o rotation_state.json."""
    for p in (INSIGHTS_FILE, ROTATION_STATE_FILE):
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if p == ROTATION_STATE_FILE:
                    data = data.get("analytics_insights") or {}
                if data and isinstance(data, dict) and data.get("pillar_weights"):
                    return data
            except Exception:
                pass
    return {}


def should_run_weekly_analysis() -> bool:
    """Devuelve True si nunca se analizó o pasaron >= 6 días desde el último análisis."""
    ins = load_insights()
    last = ins.get("updated_at", "")
    if not last:
        return True
    try:
        dt = datetime.datetime.fromisoformat(last)
        return (datetime.datetime.now() - dt).days >= 6
    except Exception:
        return True


def run_growth_analysis(max_videos: int = 35, notify_telegram: bool = True) -> Optional[Dict[str, Any]]:
    """Audita el rendimiento real del canal vía YouTube Data API v3 y actualiza pesos + directivas."""
    try:
        from pipeline.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader()
        if not uploader.authenticate() or not uploader.youtube:
            logger.info("YouTube no autenticado; análisis de crecimiento omitido.")
            return None
        yt = uploader.youtube
    except Exception as exc:
        logger.warning("No se pudo conectar YouTube API para analítica: %s", exc)
        return None

    ch = yt.channels().list(part="contentDetails,statistics", mine=True).execute()
    items = ch.get("items") or []
    if not items:
        return None

    uploads_pl = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    pl_res = yt.playlistItems().list(part="contentDetails", playlistId=uploads_pl, maxResults=min(50, max_videos)).execute()
    vid_ids = [it["contentDetails"]["videoId"] for it in (pl_res.get("items") or [])]
    if not vid_ids:
        return None

    vids_res = yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(vid_ids)).execute()
    now_utc = datetime.datetime.now(datetime.timezone.utc)

    shorts_rows: List[Dict[str, Any]] = []
    longs_rows: List[Dict[str, Any]] = []
    pillar_scores: Dict[str, List[float]] = {p: [] for p in PILLAR_KEYWORDS}
    total_views = 0

    for v in (vids_res.get("items") or []):
        snip = v.get("snippet") or {}
        stats = v.get("statistics") or {}
        cdet = v.get("contentDetails") or {}

        title = str(snip.get("title") or "")
        desc = str(snip.get("description") or "")
        views = int(stats.get("viewCount") or 0)
        likes = int(stats.get("likeCount") or 0)
        comments = int(stats.get("commentCount") or 0)
        dur_s = _parse_iso_duration_sec(cdet.get("duration", "PT60S"))
        pub_str = str(snip.get("publishedAt") or "").replace("Z", "+00:00")
        try:
            pub_dt = datetime.datetime.fromisoformat(pub_str)
            age_days = max(0.5, (now_utc - pub_dt).total_seconds() / 86400.0)
        except Exception:
            age_days = 7.0

        views_per_day = views / age_days
        eng_rate = (likes + comments * 3.0) / max(views, 1)
        # Score compuesto: velocidad viral log-suavizada + interacción ponderada
        viral_score = round(views_per_day * (1.0 + min(eng_rate * 8.0, 2.5)) + math.log1p(views) * 0.5, 2)
        pillar = _classify_pillar(title, desc)
        pillar_scores.setdefault(pillar, []).append(viral_score)
        total_views += views

        row = {
            "id": v.get("id"),
            "title": title,
            "pillar": pillar,
            "views": views,
            "likes": likes,
            "comments": comments,
            "views_per_day": round(views_per_day, 2),
            "eng_rate_pct": round(eng_rate * 100, 2),
            "viral_score": viral_score,
            "duration_s": dur_s,
        }
        if dur_s <= 65:
            shorts_rows.append(row)
        else:
            longs_rows.append(row)

    shorts_rows.sort(key=lambda r: r["viral_score"], reverse=True)
    longs_rows.sort(key=lambda r: r["viral_score"], reverse=True)
    all_sorted = sorted(shorts_rows + longs_rows, key=lambda r: r["viral_score"])

    # Calcular pesos Multi-Armed Bandit por pilar (acotados entre 0.5x y 2.8x para mantener 20% exploración)
    pillar_avgs = {p: (sum(sc) / len(sc)) if sc else 1.0 for p, sc in pillar_scores.items()}
    global_avg = max(0.5, sum(pillar_avgs.values()) / max(len(pillar_avgs), 1))
    pillar_weights = {
        p: round(max(0.55, min(2.8, avg / global_avg)), 2)
        for p, avg in pillar_avgs.items()
    }

    ai_strategy = _synthesize_strategy_with_gemini(shorts_rows[:5], longs_rows[:3], all_sorted[:3])

    insights = {
        "updated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "total_analyzed": len(shorts_rows) + len(longs_rows),
        "total_views": total_views,
        "pillar_weights": pillar_weights,
        "top_shorts": shorts_rows[:5],
        "top_longs": longs_rows[:3],
        "weak_videos": all_sorted[:3],
        "editorial_directive": ai_strategy.get("editorial_directive", ""),
        "winning_hook_patterns": ai_strategy.get("winning_hook_patterns", []),
        "avoid_angles": ai_strategy.get("avoid_angles", []),
    }

    INSIGHTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    INSIGHTS_FILE.write_text(json.dumps(insights, ensure_ascii=False, indent=2), encoding="utf-8")

    # Persistir también dentro de rotation_state.json para que el workflow actual lo guarde en GitHub automáticamente
    try:
        rstate = json.loads(ROTATION_STATE_FILE.read_text(encoding="utf-8")) if ROTATION_STATE_FILE.is_file() else {}
        rstate["analytics_insights"] = insights
        ROTATION_STATE_FILE.write_text(json.dumps(rstate, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        logger.debug("No se pudo reflejar insights en rotation_state.json: %s", exc)

    if notify_telegram:
        _send_telegram_report(insights)

    logger.info("📈 [GrowthAnalyst] Análisis semanal completado (%d videos, %d vistas).", insights["total_analyzed"], total_views)
    return insights

"""Super Analista IA Diario — MENTE EN ÓRBITA (@menteenorbitapf).

Analiza diariamente YouTube Data API v3 + YouTube Analytics API v2 (países, retención %,
horas vistas, fuentes de tráfico), auto-optimiza KidStoryBot/data/growth_brain.json con
Gemini (títulos, miniaturas, hashtags, ángulos) y envía Reporte Diario a Telegram.
"""

from __future__ import annotations

import datetime
import json
import logging
import os
import pickle
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger("MenteEnOrbita.SuperAnalyst")

ROOT = Path(__file__).resolve().parents[1]
TOKEN_FILE = ROOT / "data" / "youtube_token.pickle"
BRAIN_FILE = ROOT / "data" / "growth_brain.json"
CHANNEL_LABEL = "MENTE EN ÓRBITA"
CHANNEL_EMOJI = "🌌🧠"
CHANNEL_NICHE = "misterios cósmicos, ciencia extrema, naturaleza, tecnología futura y documentales fascinantes"


def _load_prev_brain() -> Dict[str, Any]:
    if BRAIN_FILE.is_file():
        try:
            return json.loads(BRAIN_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _get_youtube_creds():
    if not TOKEN_FILE.is_file():
        raise FileNotFoundError(f"Token OAuth no encontrado: {TOKEN_FILE}")
    from google.auth.transport.requests import Request
    raw_bytes = TOKEN_FILE.read_bytes()
    if raw_bytes.lstrip().startswith(b"{"):
        from google.oauth2.credentials import Credentials
        creds = Credentials.from_authorized_user_info(json.loads(raw_bytes.decode("utf-8")))
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
        return creds
    creds = pickle.loads(raw_bytes)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        TOKEN_FILE.write_bytes(pickle.dumps(creds))
    return creds


def _fetch_analytics_v2(creds) -> Dict[str, Any]:
    out: Dict[str, Any] = {"available": False, "countries": [], "traffic_sources": [], "avg_retention_pct": None, "watch_hours_28d": None, "subs_gained_28d": None}
    try:
        from googleapiclient.discovery import build
        yta = build("youtubeAnalytics", "v2", credentials=creds)
        end_d = datetime.date.today().isoformat()
        start_d = (datetime.date.today() - datetime.timedelta(days=28)).isoformat()
        ov = yta.reports().query(
            ids="channel==MINE", startDate=start_d, endDate=end_d,
            metrics="views,estimatedMinutesWatched,averageViewPercentage,subscribersGained",
        ).execute()
        rows = ov.get("rows") or []
        if rows:
            out["available"] = True
            out["views_28d"] = int(rows[0][0] or 0)
            out["watch_hours_28d"] = round(float(rows[0][1] or 0) / 60.0, 1)
            out["avg_retention_pct"] = round(float(rows[0][2] or 0), 1)
            out["subs_gained_28d"] = int(rows[0][3] or 0)
        c_rep = yta.reports().query(
            ids="channel==MINE", startDate=start_d, endDate=end_d,
            metrics="views,averageViewPercentage", dimensions="country", sort="-views", maxResults=5,
        ).execute()
        out["countries"] = [{"country": r[0], "views": int(r[1]), "ret_pct": round(float(r[2]), 1)} for r in (c_rep.get("rows") or [])]
        t_rep = yta.reports().query(
            ids="channel==MINE", startDate=start_d, endDate=end_d,
            metrics="views,averageViewPercentage", dimensions="insightTrafficSourceType", sort="-views", maxResults=5,
        ).execute()
        out["traffic_sources"] = [{"source": r[0], "views": int(r[1]), "ret_pct": round(float(r[2]), 1)} for r in (t_rep.get("rows") or [])]
    except Exception as exc:
        logger.info("YouTube Analytics API v2 no habilitada aún (%s).", str(exc)[:100])
    return out


def _gemini_optimize(summary_payload: Dict[str, Any]) -> Dict[str, Any]:
    keys = [os.getenv(k, "").strip() for k in ("GEMINI_API_KEY", "GEMINI_BACKUP_KEY", "GEMINI_API_KEY_1", "GEMINI_API_KEY_2")]
    keys = [k for k in dict.fromkeys(keys) if k]
    if not keys:
        return {}
    try:
        from google import genai
        from google.genai import types
    except Exception:
        return {}

    prompt = (
        f"Eres el Director de Crecimiento de YouTube de '{CHANNEL_LABEL}' ({CHANNEL_NICHE}).\n"
        f"Analiza estas métricas reales del canal:\n{json.dumps(summary_payload, ensure_ascii=False)}\n\n"
        f"Devuelve SOLO un JSON válido con estas claves exactas:\n"
        f'{{"winning_title_formulas": ["3 fórmulas concretas de títulos basadas en los top videos"], '
        f'"thumbnail_guidelines": ["3 reglas concretas de miniaturas de alto CTR"], '
        f'"recommended_hashtags": ["#tag1", "#tag2", "#tag3", "#tag4", "#tag5"], '
        f'"topics_to_double_down": ["3 temas/ángulos concretos que más funcionan"], '
        f'"angles_to_avoid": ["2 ángulos débiles a evitar"], '
        f'"estimated_monetization_date": "Mes y año aprox. para monetizar según ritmo actual y nicho (ej. Ago–Oct 2027)", "estimated_monthly_usd": "Ingreso mensual estimado en USD al monetizar según nicho/idioma/RPM y tendencia (ej. $400–$1,100 USD/mes)", "daily_action_summary": "1 frase corta (máx 140 chars) con la mejora automática aplicada hoy"}}'
    )
    for model_id in ("gemini-flash-lite-latest", "gemini-flash-latest"):
        for key in keys:
            try:
                cli = genai.Client(api_key=key, http_options=types.HttpOptions(api_version="v1beta", timeout=20_000))
                resp = cli.models.generate_content(
                    model=model_id, contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.5),
                )
                data = json.loads((resp.text or "").strip())
                if isinstance(data, list) and data and isinstance(data[0], dict):
                    data = data[0]
                if isinstance(data, dict) and data.get("winning_title_formulas"):
                    return data
            except Exception as exc:
                if "429" in str(exc):
                    time.sleep(6)
                continue
    return {}


def _send_telegram(text: str) -> None:
    tok = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    cid = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not tok or not cid:
        return
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            json={"chat_id": cid, "text": text[:3900], "parse_mode": "Markdown"},
            timeout=25,
        )
        if r.status_code != 200:
            requests.post(
                f"https://api.telegram.org/bot{tok}/sendMessage",
                json={"chat_id": cid, "text": text[:3900].replace("*", "")},
                timeout=25,
            ).raise_for_status()
        logger.info("✅ Reporte diario enviado a Telegram.")
    except Exception as exc:
        logger.warning("Error enviando reporte a Telegram: %s", exc)



def _compute_real_monetization_forecast(subs: int, total_views: int, video_count: int, v2: dict, rpm_lo: float, rpm_hi: float) -> tuple[str, str]:
    """Calcula fecha real FUTURA de monetización (YPP: 1,000 subs + 4,000h) e ingreso mensual en USD con matemática real (cero fechas inventadas)."""
    today = datetime.date.today()
    meses_es = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
    subs_28d = int((v2 or {}).get("subs_gained_28d") or 0)
    views_28d = int((v2 or {}).get("views_28d") or 0)
    hours_28d = float((v2 or {}).get("watch_hours_28d") or 0.0)

    # Ritmo real de subs/día (si aún no hay 28d en v2, estimación conservadora según ritmo actual del canal)
    subs_per_day = (subs_28d / 28.0) if subs_28d > 0 else max(0.8, (subs / 60.0) if subs > 5 else 1.2)
    rem_subs = max(0, 1000 - subs)
    days_subs = int(rem_subs / max(0.4, subs_per_day)) if rem_subs > 0 else 0

    # Ritmo real de horas vistas (meta 4,000h anuales)
    if hours_28d > 0:
        days_hours = int(max(0.0, 4000.0 - hours_28d * 3.0) / max(1.0, hours_28d / 28.0))
    else:
        days_hours = int(days_subs * 1.1)

    est_days = max(days_subs, days_hours)
    if subs >= 1000 and hours_28d >= 350:
        eta_str = "¡Listo para aplicar a YPP ahora!"
    else:
        # Ventana realista siempre en el FUTURO (mínimo +45 días, máximo +24 meses)
        est_days = max(45, min(720, est_days))
        d1 = today + datetime.timedelta(days=est_days)
        d2 = today + datetime.timedelta(days=min(780, est_days + 60))
        eta_str = f"{meses_es[d1.month-1]} {d1.year} – {meses_es[d2.month-1]} {d2.year}"

    # Proyección mensual USD al alcanzar escala de monetización (vistas mensuales actuales escaladas a 1,000+ subs)
    base_monthly_views = views_28d if views_28d > 0 else max(total_views, 15000)
    scale = max(1.0, min(8.0, 1000.0 / max(25, subs)))
    proj_views = max(40000.0, base_monthly_views * scale)
    usd_lo = int(round((proj_views / 1000.0) * rpm_lo, -1))
    usd_hi = int(round((proj_views / 1000.0) * rpm_hi, -1))
    usd_str = f"${max(50, usd_lo):,} – ${max(120, usd_hi):,} USD/mes"
    return eta_str, usd_str


def run_daily_super_analysis(notify_telegram: bool = True) -> Dict[str, Any]:
    prev = _load_prev_brain()
    creds = _get_youtube_creds()
    from googleapiclient.discovery import build
    yt = build("youtube", "v3", credentials=creds)

    ch = yt.channels().list(part="snippet,statistics,contentDetails", mine=True).execute()["items"][0]
    ch_stats = ch.get("statistics") or {}
    subs_now = int(ch_stats.get("subscriberCount") or 0)
    views_now = int(ch_stats.get("viewCount") or 0)
    videos_total = int(ch_stats.get("videoCount") or 0)
    delta_subs = subs_now - int(prev.get("subscribers", subs_now))
    delta_views = views_now - int(prev.get("total_views", views_now))

    uploads_pl = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    pl = yt.playlistItems().list(part="contentDetails", playlistId=uploads_pl, maxResults=50).execute()
    vids = [it["contentDetails"]["videoId"] for it in (pl.get("items") or [])]

    analyzed: List[Dict[str, Any]] = []
    tag_counter: Counter = Counter()
    if vids:
        v_resp = yt.videos().list(part="snippet,statistics", id=",".join(vids)).execute()
        for it in (v_resp.get("items") or []):
            sn = it.get("snippet") or {}
            st = it.get("statistics") or {}
            views = int(st.get("viewCount") or 0)
            likes = int(st.get("likeCount") or 0)
            comments = int(st.get("commentCount") or 0)
            eng = round(((likes + comments * 3) / max(1, views)) * 100.0, 2)
            pub = sn.get("publishedAt", "")[:10]
            try:
                age_d = max(1, (datetime.date.today() - datetime.date.fromisoformat(pub)).days)
            except Exception:
                age_d = 7
            vpd = round(views / age_d, 1)
            score = round(vpd * 1.5 + likes * 3.0 + comments * 8.0 + eng * 4.0, 1)
            for tg in (sn.get("tags") or [])[:10]:
                if views >= 50:
                    tag_counter[str(tg).strip().lower()] += views
            analyzed.append({
                "id": it["id"], "title": sn.get("title", "")[:85], "published": pub,
                "views": views, "likes": likes, "comments": comments, "eng_pct": eng, "vpd": vpd, "score": score,
            })

    analyzed.sort(key=lambda x: x["score"], reverse=True)
    top5 = analyzed[:5]
    bottom5 = list(reversed(analyzed[-5:])) if len(analyzed) >= 10 else analyzed[-3:]
    top_tags = [t for t, _ in tag_counter.most_common(8)]
    analytics_v2 = _fetch_analytics_v2(creds)

    ai_recs = _gemini_optimize({
        "channel": CHANNEL_LABEL, "subscribers": subs_now, "total_views": views_now,
        "top_5_videos": top5, "bottom_5_videos": bottom5, "top_tags": top_tags, "analytics_v2": analytics_v2,
    })

    _real_eta, _real_usd = _compute_real_monetization_forecast(subs_now, views_now, videos_total, analytics_v2, 2.0, 4.5)
    if isinstance(ai_recs, dict):
        ai_recs["estimated_monetization_date"] = _real_eta
        ai_recs["estimated_monthly_usd"] = _real_usd

    brain = {
        "updated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "channel": ch.get("snippet", {}).get("title", CHANNEL_LABEL),
        "subscribers": subs_now, "delta_subs": delta_subs,
        "total_views": views_now, "delta_views": delta_views,
        "video_count": videos_total,
        "top_videos": top5, "weak_videos": bottom5,
        "top_tags": top_tags, "analytics_v2": analytics_v2,
        "ai_recommendations": ai_recs,
    }
    BRAIN_FILE.parent.mkdir(parents=True, exist_ok=True)
    BRAIN_FILE.write_text(json.dumps(brain, ensure_ascii=False, indent=2), encoding="utf-8")

    if notify_telegram:
        d_sub_s = f"+{delta_subs}" if delta_subs >= 0 else str(delta_subs)
        d_vw_s = f"+{delta_views:,}" if delta_views >= 0 else f"{delta_views:,}"
        top1 = top5[0] if top5 else {"title": "N/A", "views": 0, "likes": 0, "eng_pct": 0}
        lines = [
            f"{CHANNEL_EMOJI} *REPORTE DIARIO — {CHANNEL_LABEL}*",
            f"👥 *Subs:* {subs_now:,} ({d_sub_s})  |  👁️ *Vistas:* {views_now:,} ({d_vw_s})",
            f"🎬 *Videos:* {videos_total}  |  🏆 *Top:* _{top1['title'][:52]}_ ({top1['views']:,} v / {top1['likes']} ❤️ / {top1['eng_pct']}% eng)",
        ]
        if analytics_v2.get("available"):
            c_str = ", ".join(f"{c['country']}({c['views']})" for c in analytics_v2.get("countries", [])[:3]) or "N/A"
            t_str = analytics_v2["traffic_sources"][0]["source"] if analytics_v2.get("traffic_sources") else "N/A"
            lines.append(f"⏱️ *Retención 28d:* {analytics_v2['avg_retention_pct']}% | *Horas:* {analytics_v2['watch_hours_28d']}h | *Subs 28d:* +{analytics_v2['subs_gained_28d']}")
            lines.append(f"🌍 *Países:* {c_str}  |  🚦 *Tráfico #1:* `{t_str}`")
        if ai_recs:
            act = ai_recs.get("daily_action_summary") or ""
            f_tit = (ai_recs.get("winning_title_formulas") or [""])[0]
            tags_s = " ".join((ai_recs.get("recommended_hashtags") or [])[:4])
            mon_eta = ai_recs.get("estimated_monetization_date") or ""
            mon_usd = ai_recs.get("estimated_monthly_usd") or ""
            if mon_eta or mon_usd:
                lines.append(f"💰 *Monetización est.:* {mon_eta}  |  💵 *Ingreso mensual:* {mon_usd}")
            if act:
                lines.append(f"🧠 *Auto-mejora IA:* {act}")
            if f_tit:
                lines.append(f"✍️ *Fórmula título:* _{f_tit[:90]}_")
            if tags_s:
                lines.append(f"🏷️ *Hashtags top:* {tags_s}")
        _send_telegram("\n".join(lines))

    logger.info("✨ Super Analista %s completado: subs=%d (%+d) | vistas=%d (%+d)", CHANNEL_LABEL, subs_now, delta_subs, views_now, delta_views)
    return brain


if __name__ == "__main__":
    run_daily_super_analysis(notify_telegram=True)

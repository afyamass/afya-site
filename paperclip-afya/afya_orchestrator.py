#!/usr/bin/env python3
"""
AFYA MAÇONNERIE SARL — Independent Multi-Agent Paperclip Orchestrator,
Live HTML Devis Preview Server & Gmail Opportunity Follow-Up Bridge.

100% isolated from any other company. Zero external dependencies (Python 3 stdlib only).

Pipeline:
  1. Commercial searches & studies masonry opportunities across France (with exact current date)
     -> Auto-handoff to Métreur (with exact Emission Date & +30d Validity Date)
  2. Métreur (or any specialist drafting an email/devis) produces a ```html``` block
     -> Orchestrator wraps it in AFYA's corporate HTML Devis layout (enforcing exact date)
     -> Hosts instant HTML preview on built-in local server (default http://127.0.0.1:3190)
     -> Creates Native Paperclip Inbox Approval with Opportunity Summary + HTML Preview link
     -> Fires macOS notification banner
  3. Director clicks Approve in Paperclip Inbox (or comments "موافق" / "APPROUVÉ")
     -> Sends polished HTML Devis to the exact opportunity email via AFYA Gmail SMTP
     -> Automatically hands off to Comptable (to log the sent Devis in accounting)
  4. Gmail IMAP Follow-Up monitors incoming replies on sent opportunities
     -> Smart Router assigns replies to Métreur / Comptable / Conducteur / Achats / Secrétaire
     -> If client accepts the Devis: triggers Comptable + Conducteur de travaux + Achats!
"""

import argparse
import datetime
import email
import functools
import http.server
import imaplib
import json
import os
import re
import smtplib
import socketserver
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from email.header import decode_header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import parseaddr
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PREVIEWS_DIR = BASE_DIR / "previews"
SENT_REGISTRY_FILE = BASE_DIR / ".afya-sent-registry.json"
PROCESSED_IMAP_FILE = BASE_DIR / ".afya-processed-imap.json"

DEFAULT_COMPANY_ID = "87696537-79a3-4c95-8214-6569cd936a82"
DEFAULT_ROSTER = {
    "direction": "76f10866-9932-442d-a1d2-358d3c238b29",
    "commercial": "b28067cc-8765-4604-9cc4-91dee3837016",
    "metreur": "4cfc2dbb-2e1f-4369-8996-1c40a22c04f2",
    "secretaire": "85d3b0c1-a7b1-4f70-90dc-5ca005321ac7",
    "comptable": "9fc0af3e-86b8-4390-989f-d2bffcb19a3b",
    "conducteur": "c5e47dab-7e8b-4a98-b17d-3cd8158d7d13",
    "achats": "ab91505d-4d92-462b-9916-b4ffa7845751",
    "marketing": "ede941b6-b315-4370-96cc-7d0eb4be9e72",
}

ZW_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
HTML_BLOCK_RE = re.compile(r"```(?:html)?\s*(<[^>]+>.*?)```", re.DOTALL | re.IGNORECASE)
REF_RE = re.compile(r"AFYA-(?:OPP|DEV|REP)-\d{8}-[A-Z0-9]+")
PLACEHOLDER_DOMAINS = ("example.com", "example.org", "example.net", "test.com", "invalid", "localhost")
APPROVAL_PROJECT_NAME = "✉️ عروض أسعار وموافقات AFYA"
_cached_approval_project_id = ""


def today_dates() -> tuple:
    """Return (today_fr, validity_30d_fr, compact_ymd) using live system date."""
    now = datetime.datetime.now()
    valid = now + datetime.timedelta(days=30)
    return now.strftime("%d/%m/%Y"), valid.strftime("%d/%m/%Y"), now.strftime("%Y%m%d")


def load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def get_roster() -> dict:
    return {
        "direction": os.environ.get("AFYA_DIRECTION_AGENT_ID", DEFAULT_ROSTER["direction"]).strip(),
        "commercial": os.environ.get("AFYA_COMMERCIAL_AGENT_ID", DEFAULT_ROSTER["commercial"]).strip(),
        "metreur": os.environ.get("AFYA_METREUR_AGENT_ID", DEFAULT_ROSTER["metreur"]).strip(),
        "secretaire": os.environ.get("AFYA_SECRETAIRE_AGENT_ID", DEFAULT_ROSTER["secretaire"]).strip(),
        "comptable": os.environ.get("AFYA_COMPTABLE_AGENT_ID", DEFAULT_ROSTER["comptable"]).strip(),
        "conducteur": os.environ.get("AFYA_CONDUCTEUR_AGENT_ID", DEFAULT_ROSTER["conducteur"]).strip(),
        "achats": os.environ.get("AFYA_ACHATS_AGENT_ID", DEFAULT_ROSTER["achats"]).strip(),
        "marketing": os.environ.get("AFYA_MARKETING_AGENT_ID", DEFAULT_ROSTER["marketing"]).strip(),
    }


def http_json(url: str, method: str = "GET", headers=None, payload=None, timeout: int = 20):
    req_headers = {"Accept": "application/json", "User-Agent": "AFYA-Paperclip-Orchestrator/1.0"}
    if headers:
        req_headers.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} on {method} {url}: {err_body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Connection failed on {method} {url}: {exc.reason}") from exc


def pc_headers(api_key: str) -> dict:
    return {"Authorization": f"Bearer {api_key}"} if api_key else {}


def is_placeholder_email(addr: str, own_email: str = "") -> bool:
    if not addr or "@" not in addr:
        return True
    low = addr.strip().lower()
    if own_email and low == own_email.strip().lower():
        return True
    domain = low.split("@", 1)[-1]
    return domain in PLACEHOLDER_DOMAINS or any(domain.endswith("." + d) for d in PLACEHOLDER_DOMAINS)


def start_preview_server(port: int) -> None:
    """Serve generated AFYA HTML Devis previews locally on http://127.0.0.1:<port>/preview/<file>."""
    PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

    handler = functools.partial(QuietHandler, directory=str(PREVIEWS_DIR))

    class ReusableTCPServer(socketserver.TCPServer):
        allow_reuse_address = True

    def serve():
        try:
            with ReusableTCPServer(("0.0.0.0", port), handler) as httpd:
                print(f"[OK] AFYA HTML Devis Preview Server listening on http://127.0.0.1:{port}/")
                httpd.serve_forever()
        except OSError as exc:
            print(f"[WARN] Preview server port {port} already in use ({exc}); assuming already running.", file=sys.stderr)

    t = threading.Thread(target=serve, daemon=True)
    t.start()


def get_all_issues(pc_url: str, company_id: str, api_key: str) -> list:
    _, data = http_json(f"{pc_url}/api/companies/{company_id}/issues", headers=pc_headers(api_key))
    if isinstance(data, dict):
        return data.get("issues") or data.get("items") or data.get("data") or []
    return data or []


def get_issue_comments(pc_url: str, issue_id: str, api_key: str) -> list:
    _, data = http_json(f"{pc_url}/api/issues/{issue_id}/comments", headers=pc_headers(api_key))
    if isinstance(data, dict):
        return data.get("comments") or data.get("items") or []
    return data or []


def get_latest_agent_comment(pc_url: str, issue_id: str, api_key: str) -> str:
    comments = get_issue_comments(pc_url, issue_id, api_key)
    for c in reversed(comments):
        if c.get("authorAgentId") and (c.get("body") or "").strip():
            return c["body"].strip()
    return ""


def ensure_approval_project(pc_url: str, company_id: str, api_key: str) -> str:
    global _cached_approval_project_id
    if _cached_approval_project_id:
        return _cached_approval_project_id
    try:
        _, projects = http_json(f"{pc_url}/api/companies/{company_id}/projects", headers=pc_headers(api_key))
        if isinstance(projects, dict):
            projects = projects.get("projects") or projects.get("items") or []
        for p in projects:
            if (p.get("name") or "").strip() == APPROVAL_PROJECT_NAME:
                _cached_approval_project_id = p.get("id") or ""
                return _cached_approval_project_id
        _, created = http_json(
            f"{pc_url}/api/companies/{company_id}/projects",
            method="POST",
            headers=pc_headers(api_key),
            payload={
                "name": APPROVAL_PROJECT_NAME,
                "description": "فرص العمل ومعاينة HTML لعروض الأسعار (Devis) بانتظار موافقة الإدارة قبل الإرسال.",
                "status": "in_progress",
                "color": "#0057B8",
            },
        )
        _cached_approval_project_id = created.get("id") or ""
    except Exception as exc:
        print(f"[WARN] Could not ensure AFYA approval project: {exc}", file=sys.stderr)
    return _cached_approval_project_id


def extract_opportunity_meta(text: str, own_email: str = "") -> dict:
    clean = ZW_RE.sub("", text or "")
    meta = {"client": "", "location": "", "email": "", "source": "", "deadline": "", "works": ""}
    patterns = {
        "client": r"(?:Client|Maître d'ouvrage|العميل)[^:\n]*[:：]\s*([^\n]+)",
        "location": r"(?:Localisation|Ville|الموقع)[^:\n]*[:：]\s*([^\n]+)",
        "source": r"(?:Source|Lien|الرابط)[^:\n]*[:：]\s*(https?://[^\s\)\]>]+)",
        "deadline": r"(?:Date limite|Échéance|الموعد النهائي)[^:\n]*[:：]\s*([^\n]+)",
        "works": r"(?:Nature des travaux|Travaux|نوع الأعمال)[^:\n]*[:：]\s*([^\n]+)",
    }
    for k, pat in patterns.items():
        m = re.search(pat, clean, re.IGNORECASE)
        if m:
            meta[k] = m.group(1).strip().strip("*` ")
    for m_em in EMAIL_RE.finditer(clean):
        cand = m_em.group(0)
        if not is_placeholder_email(cand, own_email):
            meta["email"] = cand
            break
    return meta


def polish_afya_devis_html(raw_html: str, ref: str, to_addr: str, opp_summary: str = "") -> str:
    """Wrap Métreur/agent HTML in AFYA Maçonnerie's official corporate Devis layout with exact live date."""
    today_fr, valid_fr, _ = today_dates()
    body = (raw_html or "").strip()
    m_body = re.search(r"<body[^>]*>(.*?)</body>", body, re.DOTALL | re.IGNORECASE)
    if m_body:
        body = m_body.group(1).strip()

    # Strip redundant header lines or BROUILLON tags before client send
    body = re.sub(
        r"<(p|div)[^>]*>\s*(?:<strong[^>]*>)?\s*(?:À|To|Objet|Subject|إلى|الموضوع)\s*[:：].*?</\1>",
        "",
        body,
        flags=re.DOTALL | re.IGNORECASE,
    )
    body = re.sub(r"\s*[\(\[]\s*BROUILLON\s*[\)\]]\s*", " ", body, flags=re.IGNORECASE)

    # Polish tables for email & browser rendering
    body = re.sub(
        r"<table\b[^>]*>",
        '<table width="100%" cellpadding="0" cellspacing="0" style="width:100%;border-collapse:collapse;margin:18px 0 22px;border:1px solid #d8e2ee;">',
        body,
        flags=re.IGNORECASE,
    )
    body = re.sub(
        r"<th\b([^>]*)>",
        '<th\\1 style="background:#f3f6fa;color:#0A1E3C;font-weight:700;font-size:13px;padding:11px 12px;border-bottom:2px solid #0057B8;text-align:left;">',
        body,
        flags=re.IGNORECASE,
    )
    body = re.sub(
        r"<td\b([^>]*)>",
        '<td\\1 style="padding:10px 12px;border-bottom:1px solid #e6edf5;font-size:13.5px;line-height:1.6;color:#101A28;vertical-align:top;">',
        body,
        flags=re.IGNORECASE,
    )
    body = re.sub(
        r"(\d[\d\s.,]*\s?€)",
        r'<span style="white-space:nowrap;font-weight:700;color:#0057B8;">\1</span>',
        body,
    )

    from_email = os.environ.get("AFYA_SMTP_FROM_EMAIL", os.environ.get("AFYA_SMTP_USER", "")).strip()
    reply_cta = (
        f'<div style="text-align:center;margin:26px 0 8px;">'
        f'<a href="mailto:{from_email}?subject={urllib.parse.quote("Validation " + ref)}" '
        f'style="display:inline-block;padding:12px 26px;border-radius:4px;background:#0057B8;color:#ffffff;font-size:13.5px;font-weight:700;text-decoration:none;">'
        f'Valider ce devis ou nous répondre</a></div>'
        if from_email
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="fr" dir="ltr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Devis AFYA Maçonnerie — {ref}</title>
</head>
<body style="margin:0;padding:24px 12px;background:#eef3f8;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#101A28;">
  <table width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:700px;margin:0 auto;background:#ffffff;border-radius:6px;overflow:hidden;border:1px solid #d8e2ee;box-shadow:0 14px 36px rgba(10,30,60,0.09);">
    <tr>
      <td style="background:#0A1E3C;padding:24px 30px;color:#ffffff;">
        <table width="100%" cellpadding="0" cellspacing="0" border="0">
          <tr>
            <td style="vertical-align:middle;">
              <div style="font-size:24px;font-weight:800;letter-spacing:1.2px;color:#ffffff;">AFYA MAÇONNERIE</div>
              <div style="font-size:12px;color:#b8cde6;margin-top:3px;">SARL · Construction de murs, cloisons &amp; gros œuvre — Intervention toute la France</div>
            </td>
            <td style="text-align:right;vertical-align:middle;">
              <div style="display:inline-block;padding:6px 12px;border-radius:3px;background:#0057B8;color:#ffffff;font-size:12px;font-weight:700;white-space:nowrap;">{ref}</div>
            </td>
          </tr>
        </table>
      </td>
    </tr>
    <tr>
      <td style="background:#f3f6fa;padding:12px 30px;border-bottom:1px solid #dce5f0;font-size:12.5px;color:#334155;">
        <table width="100%" cellpadding="0" cellspacing="0" border="0">
          <tr>
            <td><strong>Date d'émission :</strong> {today_fr}</td>
            <td style="text-align:center;"><strong>Valable jusqu'au :</strong> {valid_fr}</td>
            <td style="text-align:right;"><strong>Destinataire :</strong> {to_addr or 'Client'}</td>
          </tr>
        </table>
      </td>
    </tr>
    <tr>
      <td style="padding:26px 30px 18px;font-size:14px;line-height:1.72;color:#101A28;">
        {body}
        {reply_cta}
      </td>
    </tr>
    <tr>
      <td style="padding:18px 30px;background:#061326;color:#cbd5e1;font-size:11.5px;line-height:1.6;">
        <strong style="color:#ffffff;font-size:12.5px;">AFYA MAÇONNERIE — SARL au capital de 1 000 €</strong><br />
        Siège social : 20 rue Mirabeau, 41000 BLOIS, France · Intervention dans toute la France<br />
        Murs porteurs &amp; non porteurs en parpaings, briques, pierres et blocs béton · Cloisons · Murs de clôture
      </td>
    </tr>
  </table>
</body>
</html>"""


def handoff_opportunity_to_metreur(pc_url: str, company_id: str, api_key: str, roster: dict, issues: list) -> int:
    """Step 1: Commercial finished studying an opportunity -> automatically assign Devis creation to Métreur."""
    metreur_id = roster.get("metreur")
    if not metreur_id:
        return 0

    existing_devis_refs = set()
    for iss in issues:
        t = iss.get("title") or ""
        if t.startswith("[Devis "):
            m = REF_RE.search(t)
            if m:
                existing_devis_refs.add(m.group(0))

    today_fr, valid_fr, ymd = today_dates()
    own_email = os.environ.get("AFYA_SMTP_FROM_EMAIL", os.environ.get("AFYA_SMTP_USER", "")).strip()
    handed = 0

    for iss in issues:
        t = iss.get("title") or ""
        if not t.startswith("[Opportunité ") or iss.get("status") != "done":
            continue
        m = REF_RE.search(t)
        ref = m.group(0) if m else f"AFYA-OPP-{ymd}-{iss.get('identifier', '01')}"
        if ref in existing_devis_refs:
            continue

        study_output = get_latest_agent_comment(pc_url, iss["id"], api_key)
        if not study_output:
            continue
        # Respect No-Go decisions from Commercial
        if re.search(r"\bNO[\s-]?GO\b", study_output, re.IGNORECASE) and not re.search(r"\bGO\b(?!\s*/\s*NO)", study_output, re.IGNORECASE):
            continue

        meta = extract_opportunity_meta(f"{iss.get('description', '')}\n{study_output}", own_email)
        suffix = t.split("]", 1)[-1].strip() if "]" in t else (meta["client"] or ref)

        desc = "\n".join([
            f"## Création du Devis HTML pour opportunité qualifiée (`{ref}`)",
            "",
            f"- **Date d'émission obligatoire :** {today_fr}",
            f"- **Date de validité obligatoire (+30 jours) :** {valid_fr}",
            f"- **Client / Maître d'ouvrage :** {meta['client'] or suffix}",
            f"- **Localisation :** {meta['location'] or 'France'}",
            f"- **Email destinataire de l'opportunité :** {meta['email'] or '(vérifier dans l’étude ci-dessous)'}",
            f"- **Source / Lien :** {meta['source'] or '—'}",
            f"- **Date limite :** {meta['deadline'] or '—'}",
            "",
            "---",
            "### Étude de l'opportunité réalisée par Commercial",
            study_output[:3800],
            "",
            "---",
            "### Instructions obligatoires pour Métreur",
            f"1. Utilise impérativement la **Date d'émission : {today_fr}** et **Valable jusqu'au : {valid_fr}**.",
            "2. Rédige d'abord un **résumé interne en arabe** pour le dirigeant (التكلفة، الهامش الداخلي السري، المخاطر).",
            "3. Indique ensuite clairement :",
            f"   - `À : {meta['email'] or '<email_reel_opportunite>'}`",
            f"   - `Objet : Devis AFYA Maçonnerie — {suffix} ({ref})`",
            f"   - `Date : {today_fr}`",
            "4. Produis le **Devis complet en HTML** dans un bloc ```` ```html ```` (tableau prestations, quantités, unités, PU HT, Total HT, TVA, Total TTC, acompte 30 %, sans afficher la marge interne ni de noms personnels).",
            "5. Clôture en **done** — l'orchestrateur générera automatiquement la **prévisualisation HTML** et la notification d'approbation dans **Inbox**.",
        ])

        _, created = http_json(
            f"{pc_url}/api/companies/{company_id}/issues",
            method="POST",
            headers=pc_headers(api_key),
            payload={
                "title": f"[Devis {ref}] {suffix}",
                "description": desc,
                "status": "todo",
                "assigneeAgentId": metreur_id,
            },
        )
        existing_devis_refs.add(ref)
        handed += 1
        print(f"[OK] Handed off Opportunity {ref} -> Métreur ({created.get('id')})")

    return handed


def fire_macos_notification(title: str, body: str) -> None:
    try:
        safe_t = title.replace('"', "'")
        safe_b = body.replace('"', "'")
        subprocess.run(
            ["osascript", "-e", f'display notification "{safe_b}" with title "{safe_t}" sound name "Glass"'],
            check=False,
            timeout=5,
        )
    except Exception:
        pass


def publish_devis_previews_and_inbox_approvals(
    pc_url: str,
    company_id: str,
    api_key: str,
    issues: list,
    approval_project_id: str,
    preview_base_url: str,
) -> int:
    """Step 2: Publish live HTML Devis preview + Native Paperclip Inbox Approval with Opportunity + Preview link."""
    to_re = re.compile(r"(?:À|To|المستلم|إلى)\s*[:：]\s*([^\n]+)", re.IGNORECASE)
    subj_re = re.compile(r"(?:Objet|Subject|الموضوع)\s*[:：]\s*([^\n]+)", re.IGNORECASE)
    own_email = os.environ.get("AFYA_SMTP_FROM_EMAIL", os.environ.get("AFYA_SMTP_USER", "")).strip()
    today_fr, valid_fr, ymd = today_dates()

    PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    published = 0

    for iss in issues:
        title = iss.get("title") or ""
        if not any(title.startswith(p) for p in ("[Devis ", "[Réponse ", "[Email ")):
            continue
        if iss.get("status") not in ("done", "in_review", "blocked"):
            continue
        iid = iss.get("id")
        if not iid:
            continue

        comments = get_issue_comments(pc_url, iid, api_key)
        if any("AFYA_PREVIEW_READY" in (c.get("body") or "") for c in comments):
            continue

        html_code = ""
        meta_to = ""
        meta_subj = ""
        for c in reversed(comments):
            body = ZW_RE.sub("", c.get("body") or "")
            m_html = HTML_BLOCK_RE.search(body)
            if m_html:
                html_code = m_html.group(1).strip()
                mt = to_re.search(body)
                ms = subj_re.search(body)
                if mt:
                    me = EMAIL_RE.search(mt.group(1))
                    meta_to = me.group(0) if me else mt.group(1).strip().strip("*` ")
                if ms:
                    meta_subj = ms.group(1).strip().strip("*` ")
                break

        if not html_code:
            continue

        desc_txt = iss.get("description") or ""
        opp_meta = extract_opportunity_meta(desc_txt, own_email)
        if is_placeholder_email(meta_to, own_email) and opp_meta["email"]:
            meta_to = opp_meta["email"]

        m_ref = REF_RE.search(title)
        ref = m_ref.group(0) if m_ref else f"AFYA-DEV-{ymd}-{iss.get('identifier', '01')}"
        clean_subj = re.sub(r"\s*[\(\[]\s*BROUILLON\s*[\)\]]\s*", " ", meta_subj or title, flags=re.IGNORECASE).strip()

        polished_html = polish_afya_devis_html(html_code, ref, meta_to)
        filename = f"{re.sub(r'[^A-Za-z0-9_-]', '_', ref)}.html"
        (PREVIEWS_DIR / filename).write_text(polished_html, encoding="utf-8")
        preview_url = f"{preview_base_url.rstrip('/')}/{filename}"

        opp_lines = [
            f"- **العميل / الجهة:** {opp_meta['client'] or title}",
            f"- **البريد المستهدف للإرسال:** `{meta_to or '⚠️ يرجى إضافة البريد'}`",
            f"- **الموقع:** {opp_meta['location'] or 'فرنسا'}",
            f"- **تاريخ عرض السعر الصحيح:** `{today_fr}` *(صالح حتى `{valid_fr}`)*",
        ]
        if opp_meta["source"]:
            opp_lines.append(f"- **رابط فرصة العمل:** {opp_meta['source']}")

        comment_body = "\n".join([
            "---",
            f"## ✉️ عرض السعر (Devis) جاهز للمعاينة والموافقة — `{ref}`",
            "",
            "### 📋 ملخص فرصة العمل",
            *opp_lines,
            "",
            f"1. 👁️ **معاينة HTML لعرض السعر قبل الإرسال:** **[اضغط هنا لفتح Devis HTML]({preview_url})**",
            "2. ✅ **للموافقة والإرسال التلقائي إلى عنوان الفرصة:** اضغط **`Approve`** في **`Inbox`** أو اكتب هنا كلمة **`موافق`** *(أو `APPROUVÉ`)*.",
            "",
            "`AFYA_PREVIEW_READY`",
            "---",
        ])
        http_json(
            f"{pc_url}/api/issues/{iid}/comments",
            method="POST",
            headers=pc_headers(api_key),
            payload={"body": comment_body},
        )

        patch_body = {"status": "in_review"}
        if approval_project_id:
            patch_body["projectId"] = approval_project_id
        http_json(
            f"{pc_url}/api/issues/{iid}",
            method="PATCH",
            headers=pc_headers(api_key),
            payload=patch_body,
        )

        # Create Native Paperclip Inbox Approval with BOTH Opportunity details & HTML Preview link!
        ap_summary = "\n".join([
            f"📋 فرصة العمل: {opp_meta['client'] or title} ({opp_meta['location'] or 'France'})",
            f"📧 الإرسال إلى: {meta_to or '—'}",
            f"📅 تاريخ الإصدار الصحيح: {today_fr} (صالح حتى {valid_fr})",
            f"🔗 رابط الفرصة: {opp_meta['source'] or '—'}",
            f"👁️ معاينة HTML لـ Devis: {preview_url}",
            "اضغط Approve للموافقة وإرسال عرض السعر مباشرة إلى العنوان المطلوب.",
        ])
        try:
            http_json(
                f"{pc_url}/api/companies/{company_id}/approvals",
                method="POST",
                headers=pc_headers(api_key),
                payload={
                    "type": "request_board_approval",
                    "requestedByAgentId": iss.get("assigneeAgentId"),
                    "issueIds": [iid],
                    "payload": {
                        "title": f"✉️ موافقة إرسال Devis إلى {meta_to or 'العميل'} ({ref})",
                        "summary": ap_summary,
                        "previewUrl": preview_url,
                        "opportunityUrl": opp_meta["source"],
                        "to": meta_to,
                        "subject": clean_subj,
                        "date": today_fr,
                        "issueId": iid,
                    },
                },
            )
        except Exception as exc:
            print(f"[WARN] Could not create AFYA Inbox approval for {ref}: {exc}", file=sys.stderr)

        fire_macos_notification(
            "AFYA MAÇONNERIE — بانتظار موافقتك",
            f"عرض سعر {ref} جاهز إلى {meta_to or 'العميل'} — افتح Inbox للمعاينة والموافقة",
        )
        published += 1
        print(f"[OK] Published HTML preview + Inbox approval for {ref} -> {preview_url}")

    return published


def send_smtp_html(to_addr: str, subject: str, html_body: str, reply_to_msgid: str = "") -> None:
    smtp_host = os.environ.get("AFYA_SMTP_HOST", "smtp.gmail.com").strip()
    smtp_port = int(os.environ.get("AFYA_SMTP_PORT", "465").strip() or "465")
    smtp_user = os.environ.get("AFYA_SMTP_USER", "").strip()
    smtp_pass = os.environ.get("AFYA_SMTP_APP_PASSWORD", "").replace(" ", "").strip()
    from_email = os.environ.get("AFYA_SMTP_FROM_EMAIL", smtp_user).strip()
    from_name = os.environ.get("AFYA_SMTP_FROM_NAME", "AFYA Maçonnerie").strip()

    if not smtp_user or not smtp_pass:
        raise RuntimeError("AFYA_SMTP_USER or AFYA_SMTP_APP_PASSWORD not configured in .env.afya")

    msg = MIMEMultipart("alternative")
    msg["From"] = f"{from_name} <{from_email}>"
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg["Reply-To"] = from_email
    if reply_to_msgid:
        msg["In-Reply-To"] = reply_to_msgid
        msg["References"] = reply_to_msgid

    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html_body)).strip()
    msg.attach(MIMEText(plain, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=20) as server:
        server.login(smtp_user, smtp_pass)
        server.sendmail(from_email, [to_addr], msg.as_string())


def record_sent_opportunity(ref: str, to_addr: str, subject: str, title: str) -> None:
    try:
        reg = json.loads(SENT_REGISTRY_FILE.read_text(encoding="utf-8")) if SENT_REGISTRY_FILE.exists() else {}
    except Exception:
        reg = {}
    today_fr, _, _ = today_dates()
    reg[ref] = {"to": to_addr.lower(), "subject": subject, "title": title, "sentDate": today_fr}
    SENT_REGISTRY_FILE.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")


def send_approved_devis_and_notify_accounting(
    pc_url: str, company_id: str, api_key: str, roster: dict, issues: list
) -> int:
    """Step 3: On director approval in Inbox (or 'موافق' comment), send HTML Devis via SMTP & notify Comptable."""
    smtp_pass = os.environ.get("AFYA_SMTP_APP_PASSWORD", "").strip()
    if not smtp_pass:
        return 0

    own_email = os.environ.get("AFYA_SMTP_FROM_EMAIL", os.environ.get("AFYA_SMTP_USER", "")).strip()
    approval_words = ("موافق", "ارسل", "أرسل", "إرسال", "اعتمد", "approuvé", "approuve", "approve", "approved", "envoyer", "send")
    subj_re = re.compile(r"(?:Objet|Subject|الموضوع)\s*[:：]\s*([^\n]+)", re.IGNORECASE)
    msgid_re = re.compile(r"Original-Message-ID:\s*(<[^>]+>)", re.IGNORECASE)

    approvals_by_issue = {}
    try:
        _, ap_list = http_json(f"{pc_url}/api/companies/{company_id}/approvals", headers=pc_headers(api_key))
        if isinstance(ap_list, dict):
            ap_list = ap_list.get("approvals") or ap_list.get("items") or []
        for ap in ap_list or []:
            ap_iid = (ap.get("payload") or {}).get("issueId")
            if ap_iid:
                approvals_by_issue.setdefault(ap_iid, []).append(ap)
    except Exception:
        pass

    sent_count = 0
    today_fr, _, ymd = today_dates()

    for iss in issues:
        title = iss.get("title") or ""
        if not any(title.startswith(p) for p in ("[Devis ", "[Réponse ", "[Email ")):
            continue
        iid = iss.get("id")
        if not iid:
            continue

        comments = sorted(get_issue_comments(pc_url, iid, api_key), key=lambda c: c.get("createdAt") or "")
        last_sent_ts = ""
        last_approval_ts = ""
        last_html_ts = ""
        html_code = ""
        to_addr = ""
        subject = ""

        for c in comments:
            ts = c.get("createdAt") or ""
            body = ZW_RE.sub("", c.get("body") or "")
            if "AFYA_EMAIL_SENT_OK" in body:
                last_sent_ts = ts
                continue
            m_html = HTML_BLOCK_RE.search(body)
            if m_html:
                last_html_ts = ts
                html_code = m_html.group(1).strip()
                ms = subj_re.search(body)
                if ms:
                    subject = ms.group(1).strip().strip("*` ")
                for ln in body.splitlines()[:20]:
                    if any(k in ln.lower() for k in ("à :", "à:", "to:", "المستلم", "إلى")):
                        me = EMAIL_RE.search(ln)
                        if me and not is_placeholder_email(me.group(0), own_email):
                            to_addr = me.group(0)
                            break
            if c.get("authorAgentId") is None:
                low = body.strip().lower()
                if any(w in low for w in approval_words) and len(low) <= 140:
                    last_approval_ts = ts

        issue_approvals = approvals_by_issue.get(iid, [])
        for ap in issue_approvals:
            if ap.get("status") == "approved":
                ap_ts = ap.get("decidedAt") or ap.get("updatedAt") or ap.get("createdAt") or ""
                if ap_ts > last_approval_ts:
                    last_approval_ts = ap_ts

        if not html_code or not last_approval_ts or last_approval_ts <= last_sent_ts:
            continue
        if last_sent_ts and last_html_ts <= last_sent_ts:
            continue

        desc_txt = ZW_RE.sub("", iss.get("description") or "")
        if is_placeholder_email(to_addr, own_email):
            opp_meta = extract_opportunity_meta(desc_txt, own_email)
            to_addr = opp_meta["email"]
        if is_placeholder_email(to_addr, own_email):
            continue

        m_ref = REF_RE.search(title)
        ref = m_ref.group(0) if m_ref else f"AFYA-DEV-{ymd}-{iss.get('identifier', '01')}"
        subject = re.sub(r"\s*[\(\[]\s*BROUILLON\s*[\)\]]\s*", " ", subject or title, flags=re.IGNORECASE).strip()
        m_mid = msgid_re.search(desc_txt)
        reply_to_msgid = m_mid.group(1).strip() if m_mid else ""
        polished_html = polish_afya_devis_html(html_code, ref, to_addr)

        try:
            send_smtp_html(to_addr, subject, polished_html, reply_to_msgid=reply_to_msgid)
            record_sent_opportunity(ref, to_addr, subject, title)

            http_json(
                f"{pc_url}/api/issues/{iid}/comments",
                method="POST",
                headers=pc_headers(api_key),
                payload={"body": f"✔ **تم إرسال عرض السعر بنجاح** إلى `{to_addr}` بتاريخ `{today_fr}`.\n\n`AFYA_EMAIL_SENT_OK`"},
            )
            http_json(
                f"{pc_url}/api/issues/{iid}",
                method="PATCH",
                headers=pc_headers(api_key),
                payload={"status": "done"},
            )

            # Clear pending native approval if user approved via comment
            for ap in issue_approvals:
                if ap.get("status") == "pending" and ap.get("id"):
                    try:
                        http_json(
                            f"{pc_url}/api/approvals/{ap['id']}/approve",
                            method="POST",
                            headers=pc_headers(api_key),
                            payload={"decisionNote": "Approved via comment & sent"},
                        )
                    except Exception:
                        pass

            # Automatically log sent Devis with Comptable!
            comptable_id = roster.get("comptable")
            if comptable_id and title.startswith("[Devis "):
                http_json(
                    f"{pc_url}/api/companies/{company_id}/issues",
                    method="POST",
                    headers=pc_headers(api_key),
                    payload={
                        "title": f"[Comptabilité {ref}] Suivi devis envoyé — {to_addr}",
                        "description": (
                            f"## Enregistrement comptable d'un devis envoyé (`{ref}`)\n\n"
                            f"- **Date d'envoi :** {today_fr}\n"
                            f"- **Destinataire :** {to_addr}\n"
                            f"- **Objet :** {subject}\n\n"
                            "### Instructions pour Comptable\n"
                            "1. Enregistre ce devis envoyé dans le tableau de suivi commercial/comptable par chantier.\n"
                            "2. Prépare le suivi de l'acompte (30 %) en cas d'acceptation client.\n"
                            "3. Clôture en **done** une fois le suivi enregistré."
                        ),
                        "status": "todo",
                        "assigneeAgentId": comptable_id,
                    },
                )

            sent_count += 1
            print(f"[OK] Sent approved AFYA Devis {ref} -> {to_addr} & notified Comptable")
        except Exception as exc:
            print(f"[WARN] Failed sending AFYA email for {ref}: {exc}", file=sys.stderr)

    return sent_count


def decode_mime_header(value: str) -> str:
    if not value:
        return ""
    out = []
    for chunk, charset in decode_header(value):
        out.append(chunk.decode(charset or "utf-8", errors="replace") if isinstance(chunk, bytes) else str(chunk))
    return "".join(out).strip()


def extract_clean_body(msg) -> str:
    text = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition") or "").lower():
                p = part.get_payload(decode=True)
                if p:
                    text = p.decode(part.get_content_charset() or "utf-8", errors="replace")
                    break
        if not text:
            for part in msg.walk():
                if part.get_content_type() == "text/html":
                    p = part.get_payload(decode=True)
                    if p:
                        text = re.sub(r"<[^>]+>", " ", p.decode(part.get_content_charset() or "utf-8", errors="replace"))
                        break
    else:
        p = msg.get_payload(decode=True)
        if p:
            text = p.decode(msg.get_content_charset() or "utf-8", errors="replace")
    lines = []
    for ln in text.splitlines():
        if ln.strip().startswith(">"):
            continue
        if re.match(r"^(On .+ wrote:|Le .+ a écrit\s*:|في .+ كتب)", ln.strip(), re.IGNORECASE):
            break
        lines.append(ln)
    return "\n".join(lines).strip()[:3000]


def route_incoming_reply_specialist(body: str) -> tuple:
    """Route incoming client/opportunity email to the exact AFYA specialist."""
    low = (body or "").lower()
    is_accepted = any(k in low for k in ("bon pour accord", "j'accepte", "nous acceptons", "validé", "devis signé", "موافق", "نقبل العرض"))
    if is_accepted:
        return "comptable", "Comptable", True
    if any(k in low for k in ("facture", "acompte", "virement", "paiement", "rib", "tva", "ttc", "فاتورة", "دفع", "حساب")):
        return "comptable", "Comptable", False
    if any(k in low for k in ("prix", "tarif", "remise", "moins cher", "m²", "quantité", "devis", "سعر", "تخفيض", "كمية")):
        return "metreur", "Métreur", False
    if any(k in low for k in ("planning", "date de début", "échafaudage", "accès", "chantier", "délai", "تخطيط", "ورشة")):
        return "conducteur", "Conducteur de travaux", False
    if any(k in low for k in ("fournisseur", "parpaing", "palette", "livraison", "matériaux", "مورد", "مواد")):
        return "achats", "Achats", False
    return "secretaire", "Secrétaire", False


def poll_afya_gmail_replies(pc_url: str, company_id: str, api_key: str, roster: dict) -> int:
    """Step 4: Monitor AFYA Gmail IMAP for incoming replies on opportunities and route to the right specialist."""
    smtp_user = os.environ.get("AFYA_SMTP_USER", "").strip()
    smtp_pass = os.environ.get("AFYA_SMTP_APP_PASSWORD", "").replace(" ", "").strip()
    if not smtp_user or not smtp_pass:
        return 0

    try:
        processed = set(json.loads(PROCESSED_IMAP_FILE.read_text(encoding="utf-8"))) if PROCESSED_IMAP_FILE.exists() else set()
    except Exception:
        processed = set()

    try:
        sent_reg = json.loads(SENT_REGISTRY_FILE.read_text(encoding="utf-8")) if SENT_REGISTRY_FILE.exists() else {}
    except Exception:
        sent_reg = {}
    tracked_emails = {v.get("to", "").lower() for v in sent_reg.values() if v.get("to")}

    blocked = (smtp_user.lower(), "no-reply", "noreply", "mailer-daemon", "postmaster@", "newsletter", "notifications@")
    today_fr, valid_fr, ymd = today_dates()
    routed = 0

    try:
        with imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=15) as imap:
            imap.login(smtp_user, smtp_pass)
            imap.select("INBOX")
            since_date = time.strftime("%d-%b-%Y", time.gmtime(time.time() - 86400 * 3))
            status, data = imap.search(None, "SINCE", since_date)
            if status != "OK" or not data or not data[0]:
                return 0

            for num in data[0].split()[-20:]:
                st, raw_data = imap.fetch(num, "(BODY.PEEK[])")
                if st != "OK" or not raw_data or not isinstance(raw_data[0], tuple):
                    continue
                msg = email.message_from_bytes(raw_data[0][1])
                msg_id = (msg.get("Message-ID") or f"uid-{num.decode()}").strip()
                if msg_id in processed:
                    continue

                from_name, from_email = parseaddr(decode_mime_header(msg.get("From") or ""))
                if not from_email or any(b in from_email.lower() for b in blocked):
                    processed.add(msg_id)
                    continue
                if msg.get("List-Unsubscribe") or (msg.get("Auto-Submitted") or "").lower() not in ("", "no"):
                    processed.add(msg_id)
                    continue

                subject = decode_mime_header(msg.get("Subject") or "(Sans objet)")
                body = extract_clean_body(msg)
                if len(body) < 2:
                    processed.add(msg_id)
                    continue

                is_opportunity_reply = bool(
                    from_email.lower() in tracked_emails
                    or REF_RE.search(subject + " " + body)
                    or msg.get("In-Reply-To")
                    or re.match(r"^\s*(re|tr|fwd)\s*:", subject, re.IGNORECASE)
                )
                if not is_opportunity_reply:
                    continue

                role_key, spec_label, is_accepted = route_incoming_reply_specialist(body)
                target_agent = roster.get(role_key) or roster.get("secretaire")
                m_ref = REF_RE.search(subject + " " + body)
                uniq = hex(abs(hash(msg_id)))[2:6].upper()
                ref = m_ref.group(0) if m_ref else f"AFYA-REP-{ymd}-{uniq}"
                sender = from_name.strip() or from_email

                desc = "\n".join([
                    f"## Réponse reçue sur opportunité (`{ref}`)",
                    "",
                    f"- **Date de réception :** {today_fr}",
                    f"- **Expéditeur :** {sender}",
                    f"- **Email :** {from_email}",
                    f"- **Objet original :** {subject}",
                    f"- **Original-Message-ID:** {msg_id}",
                    f"- **Spécialiste assigné :** {spec_label}",
                    f"- **Statut détecté :** {'🎉 ACCEPTATION DEVIS DÉTECTÉE' if is_accepted else 'Suivi client / opportunité'}",
                    "",
                    "### Message reçu",
                    body,
                    "",
                    "---",
                    f"### Instructions pour {spec_label}",
                    f"1. Respecte la date du jour (`{today_fr}`).",
                    "2. Prépare une synthèse en arabe pour le dirigeant + la réponse professionnelle en français (`À :`, `Objet :`, et bloc ```` ```html ````) pour prévisualisation et validation dans **Inbox**.",
                    "3. Clôture en **done**.",
                ])

                http_json(
                    f"{pc_url}/api/companies/{company_id}/issues",
                    method="POST",
                    headers=pc_headers(api_key),
                    payload={
                        "title": f"[Réponse {ref}] {spec_label} — {sender}",
                        "description": desc,
                        "status": "todo",
                        "assigneeAgentId": target_agent,
                    },
                )

                # If client ACCEPTED the quote -> also trigger Conducteur de travaux & Achats automatically!
                if is_accepted:
                    for extra_role, extra_title in (
                        ("conducteur", f"[Planification {ref}] Préparation chantier — {sender}"),
                        ("achats", f"[Achats {ref}] Comparatif fournisseurs NF/CE — {sender}"),
                    ):
                        eid = roster.get(extra_role)
                        if eid:
                            http_json(
                                f"{pc_url}/api/companies/{company_id}/issues",
                                method="POST",
                                headers=pc_headers(api_key),
                                payload={
                                    "title": extra_title,
                                    "description": f"Devis accepté par {sender} (`{from_email}`) le {today_fr}.\n\n### Message\n{body}",
                                    "status": "todo",
                                    "assigneeAgentId": eid,
                                },
                            )

                processed.add(msg_id)
                routed += 1
                print(f"[OK] Routed incoming AFYA email ({from_email}) -> {spec_label} ({ref})")
    except Exception as exc:
        print(f"[WARN] AFYA Gmail IMAP poll skipped: {exc}", file=sys.stderr)
    finally:
        try:
            PROCESSED_IMAP_FILE.write_text(json.dumps(list(processed)[-500:]), encoding="utf-8")
        except Exception:
            pass

    return routed


def trigger_opportunity_search(pc_url: str, company_id: str, api_key: str, roster: dict, query: str) -> None:
    today_fr, _, ymd = today_dates()
    uniq = hex(int(time.time()))[-4:].upper()
    ref = f"AFYA-OPP-{ymd}-{uniq}"
    comm_id = roster.get("commercial")
    desc = "\n".join([
        f"## Mission de prospection & étude d'opportunité (`{ref}`)",
        "",
        f"- **Date du jour :** {today_fr}",
        f"- **Cible de recherche :** {query}",
        "- **Zone :** Toute la France (siège central Blois 41000)",
        "",
        "### Instructions pour Commercial",
        "1. Utilise `web_search` pour trouver une opportunité réelle de maçonnerie / gros œuvre / murs / clôtures avec une **date limite postérieure au " + today_fr + "**.",
        "2. Étudie la faisabilité (Go / No-Go), indique le lien source vérifié, l'email de contact réel, les travaux estimés et la recommandation en arabe.",
        "3. Clôture en **done** — l'orchestrateur transférera automatiquement l'opportunité au **Métreur** pour créer le **Devis HTML** et la demande d'approbation dans **Inbox**.",
    ])
    _, created = http_json(
        f"{pc_url}/api/companies/{company_id}/issues",
        method="POST",
        headers=pc_headers(api_key),
        payload={
            "title": f"[Opportunité {ref}] {query}",
            "description": desc,
            "status": "todo",
            "assigneeAgentId": comm_id,
        },
    )
    print(f"[OK] Created opportunity search {ref} -> Commercial ({created.get('id')})")


def sync_once() -> int:
    pc_url = os.environ.get("AFYA_PAPERCLIP_URL", "http://127.0.0.1:3100").rstrip("/")
    api_key = os.environ.get("AFYA_PAPERCLIP_API_KEY", "").strip()
    company_id = os.environ.get("AFYA_COMPANY_ID", DEFAULT_COMPANY_ID).strip()
    preview_port = int(os.environ.get("AFYA_PREVIEW_PORT", "3190").strip() or "3190")
    preview_base = os.environ.get("AFYA_PREVIEW_BASE_URL", f"http://127.0.0.1:{preview_port}").strip()
    roster = get_roster()

    issues = get_all_issues(pc_url, company_id, api_key)
    approval_project_id = ensure_approval_project(pc_url, company_id, api_key)

    n1 = handoff_opportunity_to_metreur(pc_url, company_id, api_key, roster, issues)
    if n1:
        issues = get_all_issues(pc_url, company_id, api_key)
    n2 = publish_devis_previews_and_inbox_approvals(pc_url, company_id, api_key, issues, approval_project_id, preview_base)
    n3 = send_approved_devis_and_notify_accounting(pc_url, company_id, api_key, roster, issues)
    n4 = poll_afya_gmail_replies(pc_url, company_id, api_key, roster)
    return n1 + n2 + n3 + n4


def main() -> None:
    parser = argparse.ArgumentParser(description="AFYA Maçonnerie Independent Paperclip Multi-Agent Orchestrator")
    parser.add_argument("--env", type=str, default=str(BASE_DIR / ".env.afya"), help="Path to .env.afya")
    parser.add_argument("--watch", action="store_true", help="Run continuously with HTML preview server")
    parser.add_argument("--once", action="store_true", help="Run one sync pass and exit")
    parser.add_argument("--interval", type=int, default=30, help="Polling interval in seconds")
    parser.add_argument("--trigger-search", type=str, default="", help="Create a new Commercial opportunity search task")
    args = parser.parse_args()

    load_env_file(Path(args.env))
    pc_url = os.environ.get("AFYA_PAPERCLIP_URL", "http://127.0.0.1:3100").rstrip("/")
    api_key = os.environ.get("AFYA_PAPERCLIP_API_KEY", "").strip()
    company_id = os.environ.get("AFYA_COMPANY_ID", DEFAULT_COMPANY_ID).strip()

    if args.trigger_search:
        trigger_opportunity_search(pc_url, company_id, api_key, get_roster(), args.trigger_search)
        return

    if args.once or not args.watch:
        total = sync_once()
        print(f"AFYA sync pass complete. Processed {total} action(s).")
        return

    preview_port = int(os.environ.get("AFYA_PREVIEW_PORT", "3190").strip() or "3190")
    start_preview_server(preview_port)
    print(f"AFYA Maçonnerie Orchestrator watching every {args.interval}s -> {pc_url} (company={company_id})")
    while True:
        try:
            total = sync_once()
            if total:
                print(f"[AFYA] Processed {total} autonomous action(s).")
        except Exception as exc:
            print(f"[WARN] AFYA sync tick failed: {exc}", file=sys.stderr)
        time.sleep(max(5, args.interval))


if __name__ == "__main__":
    main()

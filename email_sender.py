"""
email_sender.py — Envío de reportes de insights por correo (SMTP).

Configuración en config.py:
    EMAIL_SENDER   = "tu_cuenta@gmail.com"
    EMAIL_PASSWORD = "tu_app_password"   # App Password de Google, NO tu contraseña normal
    EMAIL_SMTP     = "smtp.gmail.com"    # Cambiar si usas Outlook, etc.
    EMAIL_PORT     = 587

Para Gmail necesitas un "App Password":
  1. Activa verificación en 2 pasos en tu cuenta Google
  2. Ve a myaccount.google.com → Seguridad → Contraseñas de aplicaciones
  3. Genera una contraseña para "Correo" → "Otra aplicación"
  4. Pégala en EMAIL_PASSWORD en config.py
"""

import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
import io

try:
    from config import EMAIL_SENDER, EMAIL_PASSWORD, EMAIL_SMTP, EMAIL_PORT
except ImportError:
    EMAIL_SENDER = EMAIL_PASSWORD = EMAIL_SMTP = ""
    EMAIL_PORT   = 587


# ── HTML template for the email body ──────────────────────────────────────────
def _build_html(report: dict) -> str:
    sections_html = ""

    categories = [
        ("🚨 Anomalías",               "anomalies",     "#FF441F"),
        ("📉 Tendencias Preocupantes",  "trends",        "#FFB300"),
        ("🏆 Benchmarking",             "benchmarking",  "#2196F3"),
        ("🔗 Correlaciones",            "correlations",  "#9C27B0"),
        ("🚀 Oportunidades",            "opportunities", "#00C853"),
    ]

    for title, key, color in categories:
        items = report.get(key, [])
        if not items:
            continue
        items_html = ""
        for item in items:
            items_html += f"""
            <div style="background:#FAFAFA;border-left:4px solid {color};
                        border-radius:6px;padding:14px 16px;margin:10px 0;">
              <div style="font-weight:700;font-size:15px;color:#1A1A1A;margin-bottom:4px;">
                {item['title']}
              </div>
              <div style="font-size:14px;color:#444;line-height:1.6;">
                {item['description']}
              </div>
              <div style="font-size:13px;color:{color};margin-top:8px;font-style:italic;">
                💡 {item['recommendation']}
              </div>
            </div>"""

        sections_html += f"""
        <div style="margin-top:28px;">
          <h2 style="font-size:17px;font-weight:700;color:#1A1A1A;
                     border-bottom:2px solid {color};padding-bottom:6px;margin-bottom:12px;">
            {title}
          </h2>
          {items_html}
        </div>"""

    total = sum(len(report.get(k, [])) for _, k, _ in categories)

    return f"""
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="margin:0;padding:0;background:#F7F7F7;font-family:Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#F7F7F7;padding:32px 0;">
    <tr><td align="center">
      <table width="620" cellpadding="0" cellspacing="0"
             style="background:white;border-radius:16px;overflow:hidden;
                    box-shadow:0 2px 12px rgba(0,0,0,0.08);">

        <!-- Header -->
        <tr>
          <td style="background:linear-gradient(120deg,#FF441F 0%,#FF6B35 60%,#FFB300 100%);
                     padding:28px 32px;">
            <div style="font-size:26px;font-weight:800;color:white;letter-spacing:-0.5px;">
              🛵 Rappi Analytics Bot
            </div>
            <div style="font-size:14px;color:rgba(255,255,255,0.88);margin-top:4px;">
              Reporte de Insights Automáticos · {report['generated_at']}
            </div>
          </td>
        </tr>

        <!-- Body -->
        <tr>
          <td style="padding:28px 32px;">

            <!-- Summary pill -->
            <div style="background:#FFF5F3;border:1px solid #FF441F33;border-radius:10px;
                        padding:16px 20px;margin-bottom:24px;">
              <div style="font-size:12px;font-weight:600;color:#FF441F;text-transform:uppercase;
                          letter-spacing:0.06em;margin-bottom:6px;">
                Resumen Ejecutivo
              </div>
              <div style="font-size:14px;color:#1A1A1A;line-height:1.7;">
                {report.get('executive_summary','').replace(chr(10),'<br>').replace('**','<b>').replace('**','</b>')}
              </div>
            </div>

            <!-- Stat strip -->
            <div style="display:flex;gap:12px;margin-bottom:24px;">
              <div style="flex:1;background:#FFF5F3;border-radius:8px;padding:12px;text-align:center;">
                <div style="font-size:22px;font-weight:800;color:#FF441F;">
                  {len(report.get('anomalies',[]))}
                </div>
                <div style="font-size:11px;color:#888;">Anomalías</div>
              </div>
              <div style="flex:1;background:#FFFBF0;border-radius:8px;padding:12px;text-align:center;">
                <div style="font-size:22px;font-weight:800;color:#FFB300;">
                  {len(report.get('trends',[]))}
                </div>
                <div style="font-size:11px;color:#888;">Tendencias</div>
              </div>
              <div style="flex:1;background:#F0FFF6;border-radius:8px;padding:12px;text-align:center;">
                <div style="font-size:22px;font-weight:800;color:#00C853;">
                  {len(report.get('opportunities',[]))}
                </div>
                <div style="font-size:11px;color:#888;">Oportunidades</div>
              </div>
              <div style="flex:1;background:#F0F6FF;border-radius:8px;padding:12px;text-align:center;">
                <div style="font-size:22px;font-weight:800;color:#2196F3;">
                  {total}
                </div>
                <div style="font-size:11px;color:#888;">Total hallazgos</div>
              </div>
            </div>

            {sections_html}

          </td>
        </tr>

        <!-- Footer -->
        <tr>
          <td style="background:#F7F7F7;padding:16px 32px;text-align:center;">
            <div style="font-size:12px;color:#aaa;">
              Generado automáticamente por Rappi Analytics Bot ·
              {report['generated_at']}
            </div>
          </td>
        </tr>

      </table>
    </td></tr>
  </table>
</body>
</html>"""


def _build_plain(report: dict) -> str:
    """Plain-text fallback."""
    lines = [
        f"RAPPI ANALYTICS BOT — Reporte de Insights",
        f"Generado: {report['generated_at']}",
        "=" * 60,
        "",
        "RESUMEN EJECUTIVO",
        report.get("executive_summary", ""),
        "",
    ]
    for cat, key in [("ANOMALÍAS", "anomalies"), ("TENDENCIAS", "trends"),
                      ("BENCHMARKING", "benchmarking"), ("CORRELACIONES", "correlations"),
                      ("OPORTUNIDADES", "opportunities")]:
        items = report.get(key, [])
        if items:
            lines += [f"\n{cat}", "-" * 40]
            for item in items:
                lines += [f"• {item['title']}", f"  {item['description']}",
                          f"  💡 {item['recommendation']}", ""]
    return "\n".join(lines)


# ── Public function ────────────────────────────────────────────────────────────
def send_insights_email(
    to_emails: list[str],
    report: dict,
    markdown_content: str,
    sender: str = EMAIL_SENDER,
    password: str = EMAIL_PASSWORD,
    smtp_host: str = EMAIL_SMTP,
    smtp_port: int = EMAIL_PORT,
) -> tuple[bool, str]:
    """
    Sends the insights report by email.

    Returns:
        (success: bool, message: str)
    """
    if not sender or not password:
        return False, "Configura EMAIL_SENDER y EMAIL_PASSWORD en config.py."
    if not to_emails:
        return False, "No se especificaron destinatarios."

    try:
        msg = MIMEMultipart("alternative")
        date_str  = datetime.now().strftime("%d/%m/%Y")
        msg["Subject"] = f"🛵 Rappi Insights Report — {date_str}"
        msg["From"]    = f"Rappi Analytics Bot <{sender}>"
        msg["To"]      = ", ".join(to_emails)

        # Plain text + HTML parts
        msg.attach(MIMEText(_build_plain(report), "plain", "utf-8"))
        msg.attach(MIMEText(_build_html(report),  "html",  "utf-8"))

        # Attach .md file
        md_bytes = markdown_content.encode("utf-8")
        attachment = MIMEBase("application", "octet-stream")
        attachment.set_payload(md_bytes)
        encoders.encode_base64(attachment)
        fname = f"rappi_insights_{datetime.now().strftime('%Y%m%d')}.md"
        attachment.add_header("Content-Disposition", f'attachment; filename="{fname}"')
        msg.attach(attachment)

        context = ssl.create_default_context()
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.ehlo()
            server.starttls(context=context)
            server.login(sender, password)
            server.sendmail(sender, to_emails, msg.as_string())

        return True, f"✅ Reporte enviado exitosamente a {', '.join(to_emails)}"

    except smtplib.SMTPAuthenticationError:
        return False, ("❌ Error de autenticación. Verifica EMAIL_SENDER y EMAIL_PASSWORD en config.py.\n"
                       "Para Gmail usa un App Password (no tu contraseña normal).")
    except smtplib.SMTPException as e:
        return False, f"❌ Error SMTP: {e}"
    except Exception as e:
        return False, f"❌ Error inesperado: {e}"

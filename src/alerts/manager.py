import logging
import os
import json
import asyncio
import httpx
from typing import Dict, Any
from src.core.time_utils import get_now, diff_seconds, to_iso
from src.events.event_bus import bus, Event, EventType

class AlertManager:
    def __init__(self, db_manager, deduplication_window: int = 300, config: dict = None):
        self.db_manager = db_manager
        self.deduplication_window = deduplication_window
        
        # Load alerting configuration
        from src.core.config_loader import ConfigLoader
        self.config = config or ConfigLoader().get_alerting_config()
        
        # key: (rule_id, source_ip), value: last_alert_time
        self.recent_alerts: Dict[tuple, Any] = {}
        self.logger = logging.getLogger("AlertManager")

    async def handle_alert(self, event: Event):
        alert = event.data
        rule_id = alert['rule_id']
        source_ip = alert['source_ip']
        key = (rule_id, source_ip)
        
        now = get_now()
        if key in self.recent_alerts:
            last_alert_time = self.recent_alerts[key]
            if diff_seconds(now, last_alert_time) < self.deduplication_window:
                return # Deduplicated

        self.recent_alerts[key] = now
        self.logger.warning(f"NEW ALERT: {alert['rule_name']} from {source_ip}")
        
        # Save to DB
        try:
            saved_alert = self.db_manager.add_alert(alert)
            # Dispatch notifications to Slack, Discord, Email, and Webhook
            await self.dispatch_alert(saved_alert)
        except Exception as e:
            self.logger.error(f"Failed to save and dispatch alert: {e}")

    async def dispatch_alert(self, alert: Dict[str, Any]):
        """
        Dispatches alerts asynchronously across all configured notification channels.
        """
        # Run Slack, Discord, custom webhook, and Email dispatching concurrently
        tasks = [
            self._send_discord(alert),
            self._send_slack(alert),
            self._send_custom_webhook(alert),
            self._send_email(alert)
        ]
        await asyncio.gather(*tasks, return_exceptions=True)

    def _get_severity_color(self, severity: str) -> int:
        # Returns integer color for Discord embeds
        sev = severity.lower()
        if sev == "critical":
            return 15158332  # Red
        elif sev == "high":
            return 15105570  # Orange
        elif sev == "medium":
            return 16776960  # Yellow
        return 3447003      # Blue

    async def _send_discord(self, alert: Dict[str, Any]):
        url = os.environ.get("DISCORD_WEBHOOK_URL") or self.config.get("channels", {}).get("discord", {}).get("webhook_url")
        # Check if explicitly enabled in environment or config
        enabled = os.environ.get("DISCORD_ENABLED", "").lower() == "true" or self.config.get("channels", {}).get("discord", {}).get("enabled", False)
        
        # If webhook URL is set but enabled is not set, we default to enabled if URL is not empty
        if url and not (os.environ.get("DISCORD_ENABLED") or "enabled" in self.config.get("channels", {}).get("discord", {})):
            enabled = True

        if not enabled or not url:
            return

        payload = {
            "embeds": [{
                "title": f"🚨 NetSentryX Alert - {alert['rule_name']}",
                "description": alert['description'],
                "color": self._get_severity_color(alert['severity']),
                "fields": [
                    {"name": "Severity", "value": alert['severity'].upper(), "inline": True},
                    {"name": "Source IP", "value": alert['source_ip'], "inline": True},
                    {"name": "Timestamp", "value": str(alert['timestamp']), "inline": True},
                    {"name": "Metrics", "value": f"```json\n{json.dumps(alert.get('metrics', {}), indent=2)}\n```", "inline": False}
                ]
            }]
        }
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(url, json=payload, timeout=5.0)
                if resp.status_code >= 400:
                    self.logger.error(f"Discord webhook failed: {resp.status_code} - {resp.text}")
                else:
                    self.logger.info("Discord alert notification dispatched successfully.")
        except Exception as e:
            self.logger.error(f"Discord webhook transmission error: {e}")

    async def _send_slack(self, alert: Dict[str, Any]):
        url = os.environ.get("SLACK_WEBHOOK_URL") or self.config.get("channels", {}).get("slack", {}).get("webhook_url")
        enabled = os.environ.get("SLACK_ENABLED", "").lower() == "true" or self.config.get("channels", {}).get("slack", {}).get("enabled", False)

        if url and not (os.environ.get("SLACK_ENABLED") or "enabled" in self.config.get("channels", {}).get("slack", {})):
            enabled = True

        if not enabled or not url:
            return

        payload = {
            "text": f"🚨 *NetSentryX Alert - {alert['rule_name']}*",
            "blocks": [
                {
                    "type": "header",
                    "text": {"type": "plain_text", "text": "🚨 NetSentryX Security Alert"}
                },
                {
                    "type": "section",
                    "fields": [
                        {"type": "mrkdwn", "text": f"*Rule:*\n{alert['rule_name']}"},
                        {"type": "mrkdwn", "text": f"*Source IP:*\n{alert['source_ip']}"},
                        {"type": "mrkdwn", "text": f"*Severity:*\n{alert['severity'].upper()}"},
                        {"type": "mrkdwn", "text": f"*Timestamp:*\n{str(alert['timestamp'])}"}
                    ]
                },
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"*Description:*\n{alert['description']}"}
                },
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"*Metrics:*\n```json\n{json.dumps(alert.get('metrics', {}), indent=2)}\n```"}
                }
            ]
        }
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(url, json=payload, timeout=5.0)
                if resp.status_code >= 400:
                    self.logger.error(f"Slack webhook failed: {resp.status_code} - {resp.text}")
                else:
                    self.logger.info("Slack alert notification dispatched successfully.")
        except Exception as e:
            self.logger.error(f"Slack webhook transmission error: {e}")

    async def _send_custom_webhook(self, alert: Dict[str, Any]):
        url = os.environ.get("CUSTOM_WEBHOOK_URL") or self.config.get("channels", {}).get("webhook", {}).get("url")
        enabled = os.environ.get("CUSTOM_WEBHOOK_ENABLED", "").lower() == "true" or self.config.get("channels", {}).get("webhook", {}).get("enabled", False)

        if url and not (os.environ.get("CUSTOM_WEBHOOK_ENABLED") or "enabled" in self.config.get("channels", {}).get("webhook", {})):
            enabled = True

        if not enabled or not url:
            return

        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(url, json=alert, timeout=5.0)
                if resp.status_code >= 400:
                    self.logger.error(f"Custom webhook failed: {resp.status_code} - {resp.text}")
                else:
                    self.logger.info("Custom webhook alert notification dispatched successfully.")
        except Exception as e:
            self.logger.error(f"Custom webhook transmission error: {e}")

    async def _send_email(self, alert: Dict[str, Any]):
        smtp_cfg = self.config.get("channels", {}).get("email", {})
        enabled = os.environ.get("SMTP_ENABLED", "").lower() == "true" or smtp_cfg.get("enabled", False)
        
        if not enabled:
            return
            
        smtp_server = os.environ.get("SMTP_SERVER") or smtp_cfg.get("smtp_server")
        smtp_port = int(os.environ.get("SMTP_PORT") or smtp_cfg.get("smtp_port", 587))
        username = os.environ.get("SMTP_USERNAME") or smtp_cfg.get("username")
        password = os.environ.get("SMTP_PASSWORD") or smtp_cfg.get("password")
        from_email = os.environ.get("SMTP_FROM_EMAIL") or smtp_cfg.get("from_email")
        to_email = os.environ.get("SMTP_TO_EMAIL") or smtp_cfg.get("to_email")
        
        if not (smtp_server and username and password and from_email and to_email):
            self.logger.warning("SMTP configurations missing or incomplete. Skipping email alert dispatch.")
            return

        def send_sync():
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart

            msg = MIMEMultipart()
            msg['From'] = from_email
            msg['To'] = to_email
            msg['Subject'] = f"[NetSentryX ALERT] {alert['severity'].upper()}: {alert['rule_name']}"

            body = f"""NetSentryX Alert Notification

Severity: {alert['severity'].upper()}
Rule Name: {alert['rule_name']}
Source IP: {alert['source_ip']}
Description: {alert['description']}
Timestamp: {alert['timestamp']}

Metrics:
{json.dumps(alert.get('metrics', {}), indent=2)}
"""
            msg.attach(MIMEText(body, 'plain'))
            
            with smtplib.SMTP(smtp_server, smtp_port) as server:
                server.starttls()
                server.login(username, password)
                server.send_message(msg)

        try:
            # Shift blocking smtplib execution to a worker thread
            await asyncio.to_thread(send_sync)
            self.logger.info(f"Email alert notification sent to {to_email} successfully.")
        except Exception as e:
            self.logger.error(f"SMTP transmission failed: {e}")

    async def start(self):
        bus.subscribe(EventType.ALERT_EVENT, self.handle_alert)
        self.logger.info("Alert Manager started with multi-channel alerting support.")

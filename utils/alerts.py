"""
Alerts module - handles notifications via Telegram, Discord, and Email.
"""
import requests
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
from core.config import config
from utils.logs import app_logger


class AlertManager:
    """Manages alerts and notifications."""
    
    def __init__(self):
        """Initialize alert manager."""
        self.telegram_enabled = bool(config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID)
        self.discord_enabled = bool(config.DISCORD_WEBHOOK_URL)
        self.email_enabled = bool(config.EMAIL_SMTP_SERVER and config.EMAIL_FROM and config.EMAIL_TO)
    
    def send_telegram(self, message: str) -> bool:
        """
        Send alert via Telegram.
        
        Args:
            message: Message to send
        
        Returns:
            True if successful, False otherwise
        """
        if not self.telegram_enabled:
            return False
        
        try:
            url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
            payload = {
                "chat_id": config.TELEGRAM_CHAT_ID,
                "text": message,
                "parse_mode": "Markdown"
            }
            
            response = requests.post(url, json=payload, timeout=10)
            
            if response.status_code == 200:
                app_logger.info("Telegram alert sent successfully")
                return True
            else:
                app_logger.error(f"Telegram alert failed: {response.status_code}")
                return False
                
        except Exception as e:
            app_logger.error(f"Telegram alert error: {e}")
            return False
    
    def send_discord(self, message: str) -> bool:
        """
        Send alert via Discord webhook.
        
        Args:
            message: Message to send
        
        Returns:
            True if successful, False otherwise
        """
        if not self.discord_enabled:
            return False
        
        try:
            payload = {
                "content": message,
                "username": "Delta-Neutral LP Hedge"
            }
            
            response = requests.post(
                config.DISCORD_WEBHOOK_URL,
                json=payload,
                timeout=10
            )
            
            if response.status_code in [200, 204]:
                app_logger.info("Discord alert sent successfully")
                return True
            else:
                app_logger.error(f"Discord alert failed: {response.status_code}")
                return False
                
        except Exception as e:
            app_logger.error(f"Discord alert error: {e}")
            return False
    
    def send_email(self, subject: str, message: str) -> bool:
        """
        Send alert via email.
        
        Args:
            subject: Email subject
            message: Email message
        
        Returns:
            True if successful, False otherwise
        """
        if not self.email_enabled:
            return False
        
        try:
            msg = MIMEMultipart()
            msg['From'] = config.EMAIL_FROM
            msg['To'] = config.EMAIL_TO
            msg['Subject'] = subject
            
            msg.attach(MIMEText(message, 'plain'))
            
            with smtplib.SMTP(config.EMAIL_SMTP_SERVER, config.EMAIL_SMTP_PORT) as server:
                server.starttls()
                if config.EMAIL_PASSWORD:
                    server.login(config.EMAIL_FROM, config.EMAIL_PASSWORD)
                server.send_message(msg)
            
            app_logger.info("Email alert sent successfully")
            return True
            
        except Exception as e:
            app_logger.error(f"Email alert error: {e}")
            return False
    
    def send_alert(
        self,
        message: str,
        subject: Optional[str] = None,
        channels: list = None
    ) -> dict:
        """
        Send alert to all configured channels.
        
        Args:
            message: Alert message
            subject: Email subject (optional, defaults to message first line)
            channels: List of channels to use (default: all enabled)
        
        Returns:
            Dictionary with results for each channel
        """
        if channels is None:
            channels = ['telegram', 'discord', 'email']
        
        if subject is None:
            subject = message.split('\n')[0][:50]
        
        results = {}
        
        if 'telegram' in channels:
            results['telegram'] = self.send_telegram(message)
        
        if 'discord' in channels:
            results['discord'] = self.send_discord(message)
        
        if 'email' in channels:
            results['email'] = self.send_email(subject, message)
        
        return results
    
    def alert_out_of_range(self, deviation_pct: float, current_price: float):
        """Alert when price moves out of range."""
        message = f"""
🚨 **Price Out of Range Alert**

Current deviation: {deviation_pct*100:.2f}%
Current price: {current_price:.6f}
Action: Recenter recommended

Delta-Neutral LP Hedge
"""
        self.send_alert(message, subject="Price Out of Range Alert")
    
    def alert_recenter_ready(self):
        """Alert when recenter is ready to execute."""
        message = """
✅ **Recenter Ready**

All safety checks passed.
Recenter operation is ready for execution.

Delta-Neutral LP Hedge
"""
        self.send_alert(message, subject="Recenter Ready")
    
    def alert_execution_complete(self, success: bool, details: str = ""):
        """Alert when execution completes."""
        if success:
            message = f"""
✅ **Execution Completed Successfully**

{details}

Delta-Neutral LP Hedge
"""
        else:
            message = f"""
❌ **Execution Failed**

{details}

Delta-Neutral LP Hedge
"""
        
        self.send_alert(message, subject="Execution Status")
    
    def alert_auto_execution(self, action: str, result: str):
        """Alert when auto mode executes an action."""
        message = f"""
🤖 **Auto Execution Alert**

Action: {action}
Result: {result}

Delta-Neutral LP Hedge
"""
        self.send_alert(message, subject="Auto Execution Alert")


# Singleton instance
alert_manager = AlertManager()

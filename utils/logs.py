"""
Logging utilities - structured logging for the application.
"""
import logging
import json
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path


class StructuredLogger:
    """Structured logger with JSON output support."""
    
    def __init__(self, name: str, log_dir: str = "logs"):
        """
        Initialize structured logger.
        
        Args:
            name: Logger name
            log_dir: Directory for log files
        """
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.INFO)
        
        # Create log directory if it doesn't exist
        Path(log_dir).mkdir(exist_ok=True)
        
        # File handler for JSON logs
        json_handler = logging.FileHandler(f"{log_dir}/{name}.json.log")
        json_handler.setFormatter(JsonFormatter())
        self.logger.addHandler(json_handler)
        
        # File handler for text logs
        text_handler = logging.FileHandler(f"{log_dir}/{name}.log")
        text_handler.setFormatter(
            logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        )
        self.logger.addHandler(text_handler)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(
            logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        )
        self.logger.addHandler(console_handler)
    
    def info(self, message: str, **kwargs):
        """Log info message with optional structured data."""
        self.logger.info(message, extra={"data": kwargs})
    
    def warning(self, message: str, **kwargs):
        """Log warning message with optional structured data."""
        self.logger.warning(message, extra={"data": kwargs})
    
    def error(self, message: str, **kwargs):
        """Log error message with optional structured data."""
        self.logger.error(message, extra={"data": kwargs})
    
    def debug(self, message: str, **kwargs):
        """Log debug message with optional structured data."""
        self.logger.debug(message, extra={"data": kwargs})


class JsonFormatter(logging.Formatter):
    """JSON formatter for structured logging."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        
        # Add extra data if present
        if hasattr(record, 'data'):
            log_data.update(record.data)
        
        return json.dumps(log_data)


class ExecutionLogger:
    """Logger specifically for execution events."""
    
    def __init__(self, log_file: str = "data/exec_logs.csv"):
        """
        Initialize execution logger.
        
        Args:
            log_file: Path to CSV log file
        """
        self.log_file = log_file
        Path(log_file).parent.mkdir(exist_ok=True)
        
        # Create file with header if it doesn't exist
        if not Path(log_file).exists():
            with open(log_file, 'w') as f:
                f.write("timestamp,action,tx_hash,details_json\n")
    
    def log_execution(
        self,
        action: str,
        tx_hash: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        """
        Log an execution event.
        
        Args:
            action: Action performed (e.g., "recenter", "equalize_shorts")
            tx_hash: Transaction hash
            details: Additional details as dictionary
        """
        timestamp = datetime.now().isoformat()
        details_json = json.dumps(details or {})
        
        with open(self.log_file, 'a') as f:
            f.write(f'{timestamp},{action},{tx_hash or ""},"{details_json}"\n')
    
    def get_recent_executions(self, limit: int = 10) -> list:
        """
        Get recent execution logs.
        
        Args:
            limit: Maximum number of logs to return
        
        Returns:
            List of execution log dictionaries
        """
        import csv
        
        if not Path(self.log_file).exists():
            return []
        
        with open(self.log_file, 'r') as f:
            reader = csv.DictReader(f)
            logs = list(reader)
        
        # Return most recent first
        return logs[-limit:][::-1]


# Global logger instances
app_logger = StructuredLogger("app")
execution_logger = ExecutionLogger()

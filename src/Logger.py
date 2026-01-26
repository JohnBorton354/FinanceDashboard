"""
Logger Module
Provides logging functionality with multiple levels for the Finance Dashboard application.
"""

import os
import sys
from datetime import datetime
from enum import IntEnum
from typing import Optional


class LogLevel(IntEnum):
    """Logging levels in order of severity."""
    DEBUG = 10
    INFO = 20
    WARNING = 30
    ERROR = 40
    CRITICAL = 50


class Logger:
    """
    Logger class for Finance Dashboard application.

    Supports multiple logging levels and writes to both file and optionally console.
    Log files are named: FinanceDashboard_YYYY-MM-DD_HH-MM-SS.log
    """

    # Singleton instance
    _instance: Optional['Logger'] = None

    # Level name mapping for output
    _level_names = {
        LogLevel.DEBUG: "DEBUG",
        LogLevel.INFO: "INFO",
        LogLevel.WARNING: "WARNING",
        LogLevel.ERROR: "ERROR",
        LogLevel.CRITICAL: "CRITICAL"
    }

    def __init__(self, output_dir: Optional[str] = None, level: LogLevel = LogLevel.INFO,
                 console_output: bool = False):
        """
        Initialize the logger.

        Args:
            output_dir: Directory for log files. If None, uses default Logs folder.
            level: Minimum logging level to record.
            console_output: Whether to also print logs to console.
        """
        self.level = level
        self.console_output = console_output
        self._log_file = None
        self._log_path = None

        # Determine log directory
        if output_dir:
            self._log_dir = output_dir
        else:
            self._log_dir = self._get_default_log_dir()

        # Create log directory if needed
        if not os.path.exists(self._log_dir):
            os.makedirs(self._log_dir)

        # Create log file
        self._create_log_file()

    @classmethod
    def get_instance(cls) -> Optional['Logger']:
        """Get the singleton logger instance."""
        return cls._instance

    @classmethod
    def initialize(cls, output_dir: Optional[str] = None, level: LogLevel = LogLevel.INFO,
                   console_output: bool = False) -> 'Logger':
        """
        Initialize the singleton logger instance.

        Args:
            output_dir: Directory for log files.
            level: Minimum logging level.
            console_output: Whether to print to console.

        Returns:
            The logger instance.
        """
        if cls._instance is None:
            cls._instance = cls(output_dir, level, console_output)
        return cls._instance

    def _get_default_log_dir(self) -> str:
        """Get the default log directory based on execution context."""
        if getattr(sys, 'frozen', False):
            # Running as executable
            base_path = os.path.dirname(sys.executable)
        else:
            # Running in development
            base_path = os.getcwd()
        return os.path.join(base_path, "Logs")

    def _create_log_file(self):
        """Create a new log file with timestamp in the name."""
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"FinanceDashboard_{timestamp}.log"
        self._log_path = os.path.join(self._log_dir, filename)

        try:
            self._log_file = open(self._log_path, 'w', encoding='utf-8')
            self._write_header()
        except Exception as e:
            print(f"Failed to create log file: {e}")
            self._log_file = None

    def _write_header(self):
        """Write header information to the log file."""
        if self._log_file:
            self._log_file.write("=" * 70 + "\n")
            self._log_file.write(f"Finance Dashboard Log\n")
            self._log_file.write(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            self._log_file.write(f"Log Level: {self._level_names.get(self.level, 'UNKNOWN')}\n")
            self._log_file.write("=" * 70 + "\n\n")
            self._log_file.flush()

    def _format_message(self, level: LogLevel, message: str) -> str:
        """Format a log message with timestamp and level."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        level_name = self._level_names.get(level, "UNKNOWN")
        return f"[{timestamp}] [{level_name:8}] {message}"

    def _log(self, level: LogLevel, message: str):
        """
        Internal method to log a message at a specific level.

        Args:
            level: The logging level.
            message: The message to log.
        """
        if level < self.level:
            return

        formatted = self._format_message(level, message)

        # Write to file
        if self._log_file:
            try:
                self._log_file.write(formatted + "\n")
                self._log_file.flush()
            except Exception:
                pass

        # Write to console if enabled
        if self.console_output:
            print(formatted)

    def debug(self, message: str):
        """Log a debug message."""
        self._log(LogLevel.DEBUG, message)

    def info(self, message: str):
        """Log an info message."""
        self._log(LogLevel.INFO, message)

    def warning(self, message: str):
        """Log a warning message."""
        self._log(LogLevel.WARNING, message)

    def error(self, message: str):
        """Log an error message."""
        self._log(LogLevel.ERROR, message)

    def critical(self, message: str):
        """Log a critical message."""
        self._log(LogLevel.CRITICAL, message)

    def exception(self, message: str, exc_info: Optional[Exception] = None):
        """
        Log an error message with exception traceback.

        Args:
            message: The error message.
            exc_info: Optional exception object. If None, uses current exception.
        """
        import traceback

        self.error(message)

        if exc_info:
            tb_str = ''.join(traceback.format_exception(type(exc_info), exc_info, exc_info.__traceback__))
        else:
            tb_str = traceback.format_exc()

        # Log each line of traceback
        for line in tb_str.strip().split('\n'):
            self._log(LogLevel.ERROR, f"  {line}")

    def set_level(self, level: LogLevel):
        """
        Set the minimum logging level.

        Args:
            level: The new minimum level.
        """
        self.level = level
        self.info(f"Log level changed to {self._level_names.get(level, 'UNKNOWN')}")

    def get_log_path(self) -> Optional[str]:
        """Get the path to the current log file."""
        return self._log_path

    def close(self):
        """Close the log file and write footer."""
        if self._log_file:
            self._log_file.write("\n" + "=" * 70 + "\n")
            self._log_file.write(f"Log ended: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            self._log_file.write("=" * 70 + "\n")
            self._log_file.close()
            self._log_file = None

    def __del__(self):
        """Destructor to ensure log file is closed."""
        self.close()


# Convenience functions for module-level logging
def get_logger() -> Optional[Logger]:
    """Get the global logger instance."""
    return Logger.get_instance()


def debug(message: str):
    """Log a debug message using the global logger."""
    logger = get_logger()
    if logger:
        logger.debug(message)


def info(message: str):
    """Log an info message using the global logger."""
    logger = get_logger()
    if logger:
        logger.info(message)


def warning(message: str):
    """Log a warning message using the global logger."""
    logger = get_logger()
    if logger:
        logger.warning(message)


def error(message: str):
    """Log an error message using the global logger."""
    logger = get_logger()
    if logger:
        logger.error(message)


def critical(message: str):
    """Log a critical message using the global logger."""
    logger = get_logger()
    if logger:
        logger.critical(message)


def exception(message: str, exc_info: Optional[Exception] = None):
    """Log an exception using the global logger."""
    logger = get_logger()
    if logger:
        logger.exception(message, exc_info)

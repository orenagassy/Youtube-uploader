"""
Centralized logging system with verbosity control for YouTube upload script.

This module provides a comprehensive logging system that respects verbosity levels
and provides color-coded output for better readability. All output in the application
should go through this logging system instead of direct print statements.
"""

import sys
import datetime
from typing import Optional, Any
from config import VERBOSITY_LEVELS, DEFAULT_VERBOSITY, COLORS


class Logger:
    """
    Centralized logger with verbosity control and color-coded output.
    
    This class manages all output for the application, providing different
    verbosity levels and colored console output for better user experience.
    """
    
    def __init__(self, verbosity: str = DEFAULT_VERBOSITY, enable_colors: bool = True):
        """
        Initialize the logger with specified verbosity level.
        
        Args:
            verbosity (str): Verbosity level from VERBOSITY_LEVELS
            enable_colors (bool): Whether to use colored output
        """
        self.verbosity_level = VERBOSITY_LEVELS.get(verbosity.upper(), VERBOSITY_LEVELS[DEFAULT_VERBOSITY])
        self.enable_colors = enable_colors
        self.current_verbosity_name = verbosity.upper()
        
        # Validate verbosity level
        if verbosity.upper() not in VERBOSITY_LEVELS:
            self._log_internal(f"Warning: Unknown verbosity level '{verbosity}', using default '{DEFAULT_VERBOSITY}'", 'WARNING')
    
    def _get_timestamp(self) -> str:
        """
        Get formatted timestamp for log entries.
        
        Returns:
            str: Formatted timestamp string
        """
        return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    def _colorize(self, text: str, color: str) -> str:
        """
        Apply color formatting to text if colors are enabled.
        
        Args:
            text (str): Text to colorize
            color (str): Color code from COLORS dictionary
            
        Returns:
            str: Colorized text or plain text if colors disabled
        """
        if not self.enable_colors:
            return text
        return f"{COLORS.get(color, '')}{text}{COLORS['RESET']}"
    
    def _log_internal(self, message: str, level: str, file=None):
        """
        Internal logging method that handles the actual output.
        
        Args:
            message (str): Message to log
            level (str): Log level (ERROR, WARNING, INFO, DEBUG, VERBOSE)
            file: Output file handle (defaults to stderr for errors, stdout for others)
        """
        if file is None:
            file = sys.stderr if level == 'ERROR' else sys.stdout
            
        timestamp = self._get_timestamp()
        
        # Format the log message with timestamp and level
        if self.verbosity_level >= VERBOSITY_LEVELS['DEBUG']:
            # Include timestamp and level in debug mode and above
            formatted_message = f"[{timestamp}] [{level}] {message}"
        else:
            # Just the message for lower verbosity levels
            formatted_message = message
        
        # Apply color coding based on level
        color_map = {
            'ERROR': 'RED',
            'WARNING': 'YELLOW', 
            'INFO': 'BLUE',
            'DEBUG': 'PURPLE',
            'VERBOSE': 'CYAN',
            'SUCCESS': 'GREEN'
        }
        
        color = color_map.get(level, 'WHITE')
        colored_message = self._colorize(formatted_message, color)
        
        print(colored_message, file=file)
        file.flush()  # Ensure immediate output
    
    def silent(self, message: str, *args, **kwargs):
        """
        Log message only if verbosity is above SILENT (which it always should be).
        This method exists for completeness but typically won't be used.
        
        Args:
            message (str): Message to log
            *args: Additional arguments for string formatting
            **kwargs: Additional keyword arguments
        """
        if self.verbosity_level > VERBOSITY_LEVELS['SILENT']:
            formatted_message = message.format(*args, **kwargs) if args or kwargs else message
            self._log_internal(formatted_message, 'INFO')
    
    def error(self, message: str, *args, **kwargs):
        """
        Log error message (shown at ERROR level and above).
        
        Args:
            message (str): Error message to log
            *args: Additional arguments for string formatting
            **kwargs: Additional keyword arguments
        """
        if self.verbosity_level >= VERBOSITY_LEVELS['ERROR']:
            formatted_message = message.format(*args, **kwargs) if args or kwargs else message
            self._log_internal(formatted_message, 'ERROR')
    
    def warning(self, message: str, *args, **kwargs):
        """
        Log warning message (shown at WARNING level and above).
        
        Args:
            message (str): Warning message to log
            *args: Additional arguments for string formatting
            **kwargs: Additional keyword arguments
        """
        if self.verbosity_level >= VERBOSITY_LEVELS['WARNING']:
            formatted_message = message.format(*args, **kwargs) if args or kwargs else message
            self._log_internal(formatted_message, 'WARNING')
    
    def info(self, message: str, *args, **kwargs):
        """
        Log informational message (shown at INFO level and above).
        
        Args:
            message (str): Info message to log
            *args: Additional arguments for string formatting
            **kwargs: Additional keyword arguments
        """
        if self.verbosity_level >= VERBOSITY_LEVELS['INFO']:
            formatted_message = message.format(*args, **kwargs) if args or kwargs else message
            self._log_internal(formatted_message, 'INFO')
    
    def debug(self, message: str, *args, **kwargs):
        """
        Log debug message (shown at DEBUG level and above).
        
        Args:
            message (str): Debug message to log
            *args: Additional arguments for string formatting
            **kwargs: Additional keyword arguments
        """
        if self.verbosity_level >= VERBOSITY_LEVELS['DEBUG']:
            formatted_message = message.format(*args, **kwargs) if args or kwargs else message
            self._log_internal(formatted_message, 'DEBUG')
    
    def verbose(self, message: str, *args, **kwargs):
        """
        Log verbose message (shown only at VERBOSE level).
        
        Args:
            message (str): Verbose message to log
            *args: Additional arguments for string formatting
            **kwargs: Additional keyword arguments
        """
        if self.verbosity_level >= VERBOSITY_LEVELS['VERBOSE']:
            formatted_message = message.format(*args, **kwargs) if args or kwargs else message
            self._log_internal(formatted_message, 'VERBOSE')
    
    def success(self, message: str, *args, **kwargs):
        """
        Log success message (shown at INFO level and above, with green color).
        
        Args:
            message (str): Success message to log
            *args: Additional arguments for string formatting
            **kwargs: Additional keyword arguments
        """
        if self.verbosity_level >= VERBOSITY_LEVELS['INFO']:
            formatted_message = message.format(*args, **kwargs) if args or kwargs else message
            self._log_internal(formatted_message, 'SUCCESS')
    
    def set_verbosity(self, verbosity: str):
        """
        Change the verbosity level dynamically.
        
        Args:
            verbosity (str): New verbosity level
        """
        if verbosity.upper() in VERBOSITY_LEVELS:
            self.verbosity_level = VERBOSITY_LEVELS[verbosity.upper()]
            self.current_verbosity_name = verbosity.upper()
            self.debug(f"Verbosity level changed to: {verbosity.upper()}")
        else:
            self.warning(f"Invalid verbosity level: {verbosity}")
    
    def get_verbosity(self) -> str:
        """
        Get current verbosity level name.
        
        Returns:
            str: Current verbosity level name
        """
        return self.current_verbosity_name
    
    def enable_color_output(self, enable: bool = True):
        """
        Enable or disable colored output.
        
        Args:
            enable (bool): Whether to enable colored output
        """
        self.enable_colors = enable
        status = "enabled" if enable else "disabled"
        self.debug(f"Color output {status}")


# Global logger instance - can be imported and used throughout the application
_global_logger: Optional[Logger] = None


def get_logger(verbosity: Optional[str] = None, enable_colors: bool = True) -> Logger:
    """
    Get the global logger instance, creating it if it doesn't exist.
    
    This function provides a singleton pattern for the logger, ensuring
    consistent logging behavior throughout the application.
    
    Args:
        verbosity (str, optional): Verbosity level (only used on first call)
        enable_colors (bool): Whether to enable colored output (only used on first call)
        
    Returns:
        Logger: The global logger instance
    """
    global _global_logger
    
    if _global_logger is None:
        _global_logger = Logger(verbosity or DEFAULT_VERBOSITY, enable_colors)
    elif verbosity is not None:
        # If verbosity is specified and logger exists, update the verbosity
        _global_logger.set_verbosity(verbosity)
    
    return _global_logger


def set_global_verbosity(verbosity: str):
    """
    Set verbosity for the global logger instance.
    
    Args:
        verbosity (str): New verbosity level
    """
    logger = get_logger()
    logger.set_verbosity(verbosity)
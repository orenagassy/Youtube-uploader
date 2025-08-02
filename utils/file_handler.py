"""
File handling utilities for YouTube video upload script.

This module provides comprehensive file validation, processing, and handling
functionality for video files that will be uploaded to YouTube. It includes
format validation, size checking, metadata extraction, and defensive programming practices.
"""

import os
import mimetypes
from typing import Optional, Dict, Any, List, Tuple
from pathlib import Path

from config import (
    SUPPORTED_VIDEO_FORMATS, 
    MAX_FILE_SIZE_MB, 
    VALIDATE_FILE_EXISTS,
    VALIDATE_FILE_FORMAT,
    VALIDATE_FILE_SIZE
)
from .logger import get_logger


class FileHandler:
    """
    Handles file operations and validation for video uploads.
    
    This class provides comprehensive file handling functionality including
    validation, metadata extraction, and defensive programming practices
    to ensure robust file processing.
    """
    
    def __init__(self):
        """Initialize the file handler."""
        self.logger = get_logger()
        self.logger.debug("FileHandler initialized")
    
    def validate_file_exists(self, file_path: str) -> bool:
        """
        Validate that the specified file exists and is accessible.
        
        Args:
            file_path (str): Path to the file to validate
            
        Returns:
            bool: True if file exists and is accessible, False otherwise
        """
        if not VALIDATE_FILE_EXISTS:
            self.logger.debug("File existence validation disabled in config")
            return True
        
        try:
            # Check if path exists
            if not os.path.exists(file_path):
                self.logger.error("File does not exist: {}", file_path)
                return False
            
            # Check if it's actually a file (not a directory)
            if not os.path.isfile(file_path):
                self.logger.error("Path is not a file: {}", file_path)
                return False
            
            # Check if file is readable
            if not os.access(file_path, os.R_OK):
                self.logger.error("File is not readable: {}", file_path)
                return False
            
            self.logger.debug("File existence validation passed: {}", file_path)
            return True
            
        except Exception as e:
            self.logger.error("Error validating file existence: {}", str(e))
            return False
    
    def validate_file_format(self, file_path: str) -> bool:
        """
        Validate that the file has a supported video format.
        
        Args:
            file_path (str): Path to the file to validate
            
        Returns:
            bool: True if format is supported, False otherwise
        """
        if not VALIDATE_FILE_FORMAT:
            self.logger.debug("File format validation disabled in config")
            return True
        
        try:
            # Get file extension
            file_extension = Path(file_path).suffix.lower()
            
            # Check against supported formats
            if file_extension not in SUPPORTED_VIDEO_FORMATS:
                self.logger.error("Unsupported file format: {} (supported: {})", 
                                file_extension, ', '.join(SUPPORTED_VIDEO_FORMATS))
                return False
            
            # Additional MIME type validation
            mime_type, _ = mimetypes.guess_type(file_path)
            if mime_type and not mime_type.startswith('video/'):
                self.logger.warning("File MIME type is not video: {}", mime_type)
                # Don't fail here as MIME detection can be unreliable
            
            self.logger.debug("File format validation passed: {} ({})", file_extension, mime_type or 'unknown MIME')
            return True
            
        except Exception as e:
            self.logger.error("Error validating file format: {}", str(e))
            return False
    
    def validate_file_size(self, file_path: str) -> bool:
        """
        Validate that the file size is within YouTube's limits.
        
        Args:
            file_path (str): Path to the file to validate
            
        Returns:
            bool: True if size is acceptable, False otherwise
        """
        if not VALIDATE_FILE_SIZE:
            self.logger.debug("File size validation disabled in config")
            return True
        
        try:
            # Get file size in bytes
            file_size_bytes = os.path.getsize(file_path)
            file_size_mb = file_size_bytes / (1024 * 1024)  # Convert to MB
            
            # Check against maximum size
            if file_size_mb > MAX_FILE_SIZE_MB:
                self.logger.error("File too large: {:.2f} MB (max: {} MB)", 
                                file_size_mb, MAX_FILE_SIZE_MB)
                return False
            
            # Check for empty files
            if file_size_bytes == 0:
                self.logger.error("File is empty: {}", file_path)
                return False
            
            self.logger.debug("File size validation passed: {:.2f} MB", file_size_mb)
            return True
            
        except Exception as e:
            self.logger.error("Error validating file size: {}", str(e))
            return False
    
    def get_file_info(self, file_path: str) -> Optional[Dict[str, Any]]:
        """
        Extract comprehensive information about the video file.
        
        Args:
            file_path (str): Path to the file to analyze
            
        Returns:
            dict: File information or None if extraction failed
        """
        try:
            if not os.path.exists(file_path):
                self.logger.error("Cannot get file info - file does not exist: {}", file_path)
                return None
            
            # Basic file statistics
            stat_info = os.stat(file_path)
            path_obj = Path(file_path)
            
            # MIME type detection
            mime_type, encoding = mimetypes.guess_type(file_path)
            
            file_info = {
                # Basic file information
                'file_path': os.path.abspath(file_path),
                'filename': path_obj.name,
                'file_extension': path_obj.suffix.lower(),
                'file_size_bytes': stat_info.st_size,
                'file_size_mb': round(stat_info.st_size / (1024 * 1024), 2),
                'file_size_gb': round(stat_info.st_size / (1024 * 1024 * 1024), 2),
                
                # MIME information
                'mime_type': mime_type,
                'encoding': encoding,
                
                # File timestamps
                'created_time': stat_info.st_ctime,
                'modified_time': stat_info.st_mtime,
                'accessed_time': stat_info.st_atime,
                
                # File permissions
                'is_readable': os.access(file_path, os.R_OK),
                'is_writable': os.access(file_path, os.W_OK),
                'file_mode': oct(stat_info.st_mode),
                
                # Validation results
                'format_supported': self.validate_file_format(file_path),
                'size_valid': self.validate_file_size(file_path),
                'exists_and_readable': self.validate_file_exists(file_path)
            }
            
            self.logger.debug("File info extracted successfully for: {}", path_obj.name)
            return file_info
            
        except Exception as e:
            self.logger.error("Error extracting file information: {}", str(e))
            return None
    
    def validate_file_complete(self, file_path: str) -> Tuple[bool, List[str]]:
        """
        Perform complete file validation including all checks.
        
        Args:
            file_path (str): Path to the file to validate
            
        Returns:
            tuple: (is_valid, list_of_errors)
        """
        errors = []
        
        try:
            self.logger.debug("Starting complete file validation for: {}", file_path)
            
            # Check file existence and accessibility
            if not self.validate_file_exists(file_path):
                errors.append("File does not exist or is not accessible")
            
            # Check file format
            if not self.validate_file_format(file_path):
                errors.append("File format is not supported")
            
            # Check file size
            if not self.validate_file_size(file_path):
                errors.append("File size is invalid")
            
            # Additional checks if file exists
            if os.path.exists(file_path):
                # Check if file appears to be corrupted (very basic check)
                try:
                    with open(file_path, 'rb') as f:
                        # Try to read first few bytes
                        header = f.read(100)
                        if len(header) == 0:
                            errors.append("File appears to be empty or corrupted")
                except Exception as e:
                    errors.append(f"Cannot read file: {str(e)}")
            
            is_valid = len(errors) == 0
            
            if is_valid:
                self.logger.success("Complete file validation passed: {}", file_path)
            else:
                self.logger.error("File validation failed with {} errors: {}", len(errors), file_path)
                for error in errors:
                    self.logger.error("  - {}", error)
            
            return is_valid, errors
            
        except Exception as e:
            error_msg = f"Unexpected error during file validation: {str(e)}"
            self.logger.error(error_msg)
            errors.append(error_msg)
            return False, errors
    
    def prepare_file_for_upload(self, file_path: str) -> Optional[Dict[str, Any]]:
        """
        Prepare a file for YouTube upload by validating and extracting all necessary information.
        
        Args:
            file_path (str): Path to the file to prepare
            
        Returns:
            dict: Prepared file information or None if preparation failed
        """
        self.logger.info("Preparing file for upload: {}", file_path)
        
        # Perform complete validation
        is_valid, errors = self.validate_file_complete(file_path)
        
        if not is_valid:
            self.logger.error("File preparation failed - validation errors found")
            return None
        
        # Get comprehensive file information
        file_info = self.get_file_info(file_path)
        
        if not file_info:
            self.logger.error("File preparation failed - could not extract file information")
            return None
        
        # Add upload-specific information
        upload_info = {
            **file_info,
            'upload_ready': True,
            'validation_passed': True,
            'validation_errors': [],
            'suggested_title': Path(file_path).stem,  # Filename without extension
            'upload_timestamp': None,  # Will be set during upload
            'upload_status': 'prepared'
        }
        
        self.logger.success("File prepared successfully for upload: {}", file_info['filename'])
        self.logger.info("File size: {:.2f} MB, Format: {}", 
                        file_info['file_size_mb'], file_info['file_extension'])
        
        return upload_info
    
    def cleanup_after_upload(self, file_path: str, delete_original: bool = False) -> bool:
        """
        Perform cleanup operations after file upload.
        
        Args:
            file_path (str): Path to the uploaded file
            delete_original (bool): Whether to delete the original file
            
        Returns:
            bool: True if cleanup successful, False otherwise
        """
        try:
            self.logger.debug("Starting post-upload cleanup for: {}", file_path)
            
            if delete_original:
                self.logger.warning("Deleting original file as requested: {}", file_path)
                
                # Verify file exists before attempting deletion
                if not os.path.exists(file_path):
                    self.logger.warning("File already does not exist: {}", file_path)
                    return True
                
                # Delete the file
                os.remove(file_path)
                
                # Verify deletion was successful (defensive programming)
                if os.path.exists(file_path):
                    self.logger.error("File deletion failed - file still exists: {}", file_path)
                    return False
                else:
                    self.logger.success("Original file deleted successfully: {}", file_path)
            
            self.logger.debug("Post-upload cleanup completed successfully")
            return True
            
        except Exception as e:
            self.logger.error("Error during post-upload cleanup: {}", str(e))
            return False
    
    @staticmethod
    def get_supported_formats() -> List[str]:
        """
        Get list of supported video formats.
        
        Returns:
            list: List of supported file extensions
        """
        return SUPPORTED_VIDEO_FORMATS.copy()
    
    @staticmethod
    def format_file_size(size_bytes: int) -> str:
        """
        Format file size in human-readable format.
        
        Args:
            size_bytes (int): File size in bytes
            
        Returns:
            str: Formatted file size string
        """
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        elif size_bytes < 1024 * 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
        else:
            return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"
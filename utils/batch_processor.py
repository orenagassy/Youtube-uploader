"""
Batch processing utility for YouTube video uploads.

This module provides functionality for processing multiple video files from a directory,
including file discovery, upload coordination, delay management with countdown timers,
and post-upload cleanup. It follows defensive programming practices and provides
comprehensive error handling and logging.
"""

import os
import time
import random
import sys
from typing import List, Optional, Dict, Any, Callable
from pathlib import Path

from config import (
    DEFAULT_BATCH_DIRECTORY,
    BATCH_RECURSIVE_SCAN,
    DELETE_AFTER_SUCCESS,
    BATCH_DELAY_MIN_SECONDS,
    BATCH_DELAY_MAX_SECONDS,
    SHOW_COUNTDOWN_TIMER,
    BATCH_CONTINUE_ON_FAILURE,
    BATCH_SORT_FILES,
    BATCH_SHUFFLE_FILES,
    MAX_BATCH_SIZE,
    BATCH_LOG_FILE,
    SUPPORTED_VIDEO_FORMATS
)
from .logger import get_logger
from .file_handler import FileHandler


class CountdownTimer:
    """
    Utility class for displaying countdown timers with progress indicators.
    
    This class provides visual feedback during delays between uploads,
    showing remaining time and progress.
    """
    
    def __init__(self, logger):
        """
        Initialize the countdown timer.
        
        Args:
            logger: Logger instance for output
        """
        self.logger = logger
    
    def countdown(self, seconds: int, message: str = "Waiting"):
        """
        Display a countdown timer with progress bar.
        
        Args:
            seconds (int): Number of seconds to count down
            message (str): Message to display during countdown
        """
        if not SHOW_COUNTDOWN_TIMER:
            # Silent wait if countdown display is disabled
            time.sleep(seconds)
            return
        
        self.logger.info("{} for {} seconds...", message, seconds)
        
        # Calculate progress bar parameters
        bar_width = 50
        total_seconds = seconds
        
        for remaining in range(seconds, 0, -1):
            # Calculate progress
            progress = (total_seconds - remaining) / total_seconds
            filled_width = int(bar_width * progress)
            
            # Create progress bar
            bar = "█" * filled_width + "░" * (bar_width - filled_width)
            
            # Format time display
            minutes, secs = divmod(remaining, 60)
            time_str = f"{minutes:02d}:{secs:02d}"
            
            # Display progress line (overwrite previous line)
            sys.stdout.write(f"\r[{bar}] {time_str} remaining")
            sys.stdout.flush()
            
            time.sleep(1)
        
        # Clear the progress line and show completion
        sys.stdout.write("\r" + " " * (bar_width + 20) + "\r")
        sys.stdout.flush()
        self.logger.success("Wait completed!")


class BatchProcessor:
    """
    Handles batch processing of video files for YouTube upload.
    
    This class manages the complete batch upload workflow including file discovery,
    upload coordination, delay management, error handling, and cleanup operations.
    """
    
    def __init__(self, uploader, batch_directory: Optional[str] = None):
        """
        Initialize the batch processor.
        
        Args:
            uploader: YouTubeUploader instance for handling uploads
            batch_directory (str, optional): Directory to scan for videos
        """
        self.logger = get_logger()
        self.uploader = uploader
        self.file_handler = FileHandler()
        self.countdown_timer = CountdownTimer(self.logger)
        
        # Configuration
        self.batch_directory = batch_directory or DEFAULT_BATCH_DIRECTORY
        self.recursive_scan = BATCH_RECURSIVE_SCAN
        self.delete_after_success = DELETE_AFTER_SUCCESS
        self.delay_min = BATCH_DELAY_MIN_SECONDS
        self.delay_max = BATCH_DELAY_MAX_SECONDS
        self.continue_on_failure = BATCH_CONTINUE_ON_FAILURE
        self.sort_files = BATCH_SORT_FILES
        self.shuffle_files = BATCH_SHUFFLE_FILES
        self.max_batch_size = MAX_BATCH_SIZE
        
        # Statistics tracking
        self.stats = {
            'total_files': 0,
            'processed_files': 0,
            'successful_uploads': 0,
            'failed_uploads': 0,
            'deleted_files': 0,
            'skipped_files': 0,
            'total_upload_time': 0.0,
            'total_delay_time': 0.0,
            'start_time': None,
            'end_time': None
        }
        
        self.logger.debug("BatchProcessor initialized with directory: {}", self.batch_directory)
    
    def _validate_batch_directory(self) -> bool:
        """
        Validate that the batch directory exists and is accessible.
        
        Returns:
            bool: True if directory is valid, False otherwise
        """
        if not os.path.exists(self.batch_directory):
            self.logger.error("Batch directory does not exist: {}", self.batch_directory)
            return False
        
        if not os.path.isdir(self.batch_directory):
            self.logger.error("Path is not a directory: {}", self.batch_directory)
            return False
        
        if not os.access(self.batch_directory, os.R_OK):
            self.logger.error("Batch directory is not readable: {}", self.batch_directory)
            return False
        
        self.logger.debug("Batch directory validation passed: {}", self.batch_directory)
        return True
    
    def _discover_video_files(self) -> List[str]:
        """
        Discover video files in the batch directory.
        
        Returns:
            list: List of video file paths
        """
        video_files = []
        
        try:
            self.logger.info("Scanning for video files in: {}", self.batch_directory)
            
            if self.recursive_scan:
                # Recursive scan using pathlib
                path_obj = Path(self.batch_directory)
                for ext in SUPPORTED_VIDEO_FORMATS:
                    pattern = f"**/*{ext}"
                    files = path_obj.glob(pattern)
                    video_files.extend([str(f) for f in files if f.is_file()])
            else:
                # Non-recursive scan
                for item in os.listdir(self.batch_directory):
                    item_path = os.path.join(self.batch_directory, item)
                    if os.path.isfile(item_path):
                        file_ext = Path(item_path).suffix.lower()
                        if file_ext in SUPPORTED_VIDEO_FORMATS:
                            video_files.append(item_path)
            
            # Remove duplicates and sort
            video_files = list(set(video_files))
            
            # Apply sorting/shuffling
            if self.shuffle_files:
                random.shuffle(video_files)
                self.logger.debug("Video files shuffled randomly")
            elif self.sort_files:
                video_files.sort()
                self.logger.debug("Video files sorted alphabetically")
            
            # Apply batch size limit
            if self.max_batch_size > 0 and len(video_files) > self.max_batch_size:
                video_files = video_files[:self.max_batch_size]
                self.logger.info("Limited batch to {} files (max batch size)", self.max_batch_size)
            
            self.logger.info("Found {} video files for processing", len(video_files))
            
            # Log discovered files in debug mode
            for i, file_path in enumerate(video_files, 1):
                self.logger.debug("{}. {}", i, os.path.basename(file_path))
            
            return video_files
            
        except Exception as e:
            self.logger.error("Error discovering video files: {}", str(e))
            return []
    
    def _calculate_delay(self) -> int:
        """
        Calculate random delay between uploads.
        
        Returns:
            int: Delay in seconds
        """
        if self.delay_min >= self.delay_max:
            return self.delay_min
        
        delay = random.randint(self.delay_min, self.delay_max)
        self.logger.debug("Calculated delay: {} seconds", delay)
        return delay
    
    def _safe_delete_file(self, file_path: str) -> bool:
        """
        Safely delete a file after successful upload.
        
        Args:
            file_path (str): Path to file to delete
            
        Returns:
            bool: True if deletion successful, False otherwise
        """
        if not self.delete_after_success:
            self.logger.debug("File deletion disabled in configuration")
            return False
        
        try:
            self.logger.warning("Deleting file after successful upload: {}", os.path.basename(file_path))
            
            # Verify file exists before deletion
            if not os.path.exists(file_path):
                self.logger.warning("File already does not exist: {}", file_path)
                return True
            
            # Delete the file
            os.remove(file_path)
            
            # Verify deletion was successful (defensive programming)
            if os.path.exists(file_path):
                self.logger.error("File deletion failed - file still exists: {}", file_path)
                return False
            
            self.logger.success("File deleted successfully: {}", os.path.basename(file_path))
            self.stats['deleted_files'] += 1
            return True
            
        except Exception as e:
            self.logger.error("Error deleting file {}: {}", file_path, str(e))
            return False
    
    def _log_batch_progress(self, current: int, total: int, file_path: str):
        """
        Log progress information for batch processing.
        
        Args:
            current (int): Current file number (1-based)
            total (int): Total number of files
            file_path (str): Current file path
        """
        percentage = (current / total) * 100 if total > 0 else 0
        filename = os.path.basename(file_path)
        
        self.logger.info("=" * 60)
        self.logger.info("BATCH PROGRESS: {} of {} ({:.1f}%)", current, total, percentage)
        self.logger.info("Processing: {}", filename)
        self.logger.info("=" * 60)
    
    def _log_batch_summary(self):
        """Log comprehensive batch processing summary."""
        duration = self.stats['end_time'] - self.stats['start_time'] if self.stats['end_time'] and self.stats['start_time'] else 0
        
        self.logger.info("=" * 60)
        self.logger.info("BATCH PROCESSING SUMMARY")
        self.logger.info("=" * 60)
        self.logger.info("Total files found: {}", self.stats['total_files'])
        self.logger.info("Files processed: {}", self.stats['processed_files'])
        self.logger.info("Successful uploads: {}", self.stats['successful_uploads'])
        self.logger.info("Failed uploads: {}", self.stats['failed_uploads'])
        self.logger.info("Files deleted: {}", self.stats['deleted_files'])
        self.logger.info("Files skipped: {}", self.stats['skipped_files'])
        self.logger.info("Total processing time: {:.1f} minutes", duration / 60)
        self.logger.info("Total upload time: {:.1f} minutes", self.stats['total_upload_time'] / 60)
        self.logger.info("Total delay time: {:.1f} minutes", self.stats['total_delay_time'] / 60)
        
        # Success rate
        if self.stats['processed_files'] > 0:
            success_rate = (self.stats['successful_uploads'] / self.stats['processed_files']) * 100
            self.logger.info("Success rate: {:.1f}%", success_rate)
        
        self.logger.info("=" * 60)
    
    def process_batch(self, directory: Optional[str] = None, 
                     delete_after_success: Optional[bool] = None,
                     delay_min: Optional[int] = None,
                     delay_max: Optional[int] = None) -> Dict[str, Any]:
        """
        Process all video files in the batch directory.
        
        Args:
            directory (str, optional): Override batch directory
            delete_after_success (bool, optional): Override delete setting
            delay_min (int, optional): Override minimum delay
            delay_max (int, optional): Override maximum delay
            
        Returns:
            dict: Processing results and statistics
        """
        # Override settings if provided
        if directory:
            self.batch_directory = directory
        if delete_after_success is not None:
            self.delete_after_success = delete_after_success
        if delay_min is not None:
            self.delay_min = delay_min
        if delay_max is not None:
            self.delay_max = delay_max
        
        # Initialize statistics
        self.stats['start_time'] = time.time()
        
        try:
            self.logger.info("Starting batch processing...")
            self.logger.info("Directory: {}", self.batch_directory)
            self.logger.info("Delete after upload: {}", "YES" if self.delete_after_success else "NO")
            self.logger.info("Delay range: {} - {} seconds", self.delay_min, self.delay_max)
            
            # Validate batch directory
            if not self._validate_batch_directory():
                return {'success': False, 'error': 'Invalid batch directory', 'stats': self.stats}
            
            # Discover video files
            video_files = self._discover_video_files()
            if not video_files:
                self.logger.warning("No video files found in batch directory")
                return {'success': True, 'message': 'No files to process', 'stats': self.stats}
            
            self.stats['total_files'] = len(video_files)
            
            # Process each video file
            for i, file_path in enumerate(video_files, 1):
                self.stats['processed_files'] += 1
                
                try:
                    # Log progress
                    self._log_batch_progress(i, len(video_files), file_path)
                    
                    # Record upload start time
                    upload_start_time = time.time()
                    
                    # Upload the video
                    result = self.uploader.upload_video(file_path)
                    
                    # Record upload duration
                    upload_duration = time.time() - upload_start_time
                    self.stats['total_upload_time'] += upload_duration
                    
                    if result and result.get('success'):
                        # Upload successful
                        self.stats['successful_uploads'] += 1
                        self.logger.success("Upload successful: {}", os.path.basename(file_path))
                        
                        # Delete file if configured
                        if self.delete_after_success:
                            if not self._safe_delete_file(file_path):
                                self.logger.warning("File uploaded successfully but deletion failed")
                        
                    else:
                        # Upload failed - check if it's a daily limit error
                        error_msg = result.get('error', 'Unknown error') if result else 'Upload returned None'
                        
                        # Try to handle daily limit error if present
                        if self.uploader.youtube_client.handle_daily_limit_if_needed(str(error_msg)):
                            self.logger.info("Daily limit handled - retrying upload: {}", os.path.basename(file_path))
                            
                            # Retry the upload after daily limit wait
                            retry_start_time = time.time()
                            retry_result = self.uploader.upload_video(file_path)
                            retry_duration = time.time() - retry_start_time
                            self.stats['total_upload_time'] += retry_duration
                            
                            if retry_result and retry_result.get('success'):
                                # Retry successful
                                self.stats['successful_uploads'] += 1
                                self.logger.success("Upload successful after daily limit wait: {}", os.path.basename(file_path))
                                
                                # Delete file if configured
                                if self.delete_after_success:
                                    if not self._safe_delete_file(file_path):
                                        self.logger.warning("File uploaded successfully but deletion failed")
                            else:
                                # Retry also failed
                                self.stats['failed_uploads'] += 1
                                retry_error = retry_result.get('error', 'Unknown error') if retry_result else 'Retry returned None'
                                self.logger.error("Upload failed even after daily limit wait: {} - {}", os.path.basename(file_path), retry_error)
                                
                                if not self.continue_on_failure:
                                    self.logger.error("Stopping batch processing due to failure after daily limit wait")
                                    break
                        else:
                            # Not a daily limit error or handling failed
                            self.stats['failed_uploads'] += 1
                            self.logger.error("Upload failed: {} - {}", os.path.basename(file_path), error_msg)
                            
                            if not self.continue_on_failure:
                                self.logger.error("Stopping batch processing due to failure")
                                break
                    
                    # Add delay before next upload (except for last file)
                    if i < len(video_files):
                        delay_seconds = self._calculate_delay()
                        self.stats['total_delay_time'] += delay_seconds
                        
                        self.countdown_timer.countdown(
                            delay_seconds, 
                            f"Waiting before next upload ({i+1}/{len(video_files)})"
                        )
                
                except Exception as e:
                    self.logger.error("Unexpected error processing {}: {}", os.path.basename(file_path), str(e))
                    self.stats['failed_uploads'] += 1
                    
                    if not self.continue_on_failure:
                        self.logger.error("Stopping batch processing due to error")
                        break
            
            # Record end time and log summary
            self.stats['end_time'] = time.time()
            self._log_batch_summary()
            
            return {
                'success': True,
                'message': f"Batch processing completed. {self.stats['successful_uploads']} uploads successful, {self.stats['failed_uploads']} failed.",
                'stats': self.stats
            }
            
        except Exception as e:
            self.stats['end_time'] = time.time()
            self.logger.error("Batch processing failed: {}", str(e))
            return {'success': False, 'error': str(e), 'stats': self.stats}
    
    def dry_run(self, directory: Optional[str] = None) -> Dict[str, Any]:
        """
        Perform a dry run to show what files would be processed without actually uploading.
        
        Args:
            directory (str, optional): Override batch directory
            
        Returns:
            dict: Dry run results
        """
        if directory:
            self.batch_directory = directory
        
        self.logger.info("Performing dry run for batch processing...")
        self.logger.info("Directory: {}", self.batch_directory)
        
        # Validate directory
        if not self._validate_batch_directory():
            return {'success': False, 'error': 'Invalid batch directory'}
        
        # Discover files
        video_files = self._discover_video_files()
        
        if not video_files:
            self.logger.info("No video files found for processing")
            return {'success': True, 'files': [], 'count': 0}
        
        self.logger.info("DRY RUN RESULTS:")
        self.logger.info("Found {} video files that would be processed:", len(video_files))
        
        for i, file_path in enumerate(video_files, 1):
            file_info = self.file_handler.get_file_info(file_path)
            if file_info:
                self.logger.info("{}. {} ({:.1f} MB)", 
                               i, os.path.basename(file_path), file_info['file_size_mb'])
            else:
                self.logger.info("{}. {} (size unknown)", i, os.path.basename(file_path))
        
        return {
            'success': True,
            'files': video_files,
            'count': len(video_files),
            'delete_after_success': self.delete_after_success,
            'delay_range': (self.delay_min, self.delay_max)
        }
"""
YouTube API client for video upload functionality.

This module provides a comprehensive YouTube API client that handles video uploads,
metadata management, and API interactions. It includes defensive programming practices,
comprehensive error handling, and progress tracking.
"""

import os
import random
import time
import sys
from typing import Optional, Dict, Any, Callable
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials

from config import (
    YOUTUBE_API_SERVICE_NAME,
    YOUTUBE_API_VERSION,
    DEFAULT_VIDEO_PRIVACY,
    DEFAULT_VIDEO_CATEGORY,
    DEFAULT_VIDEO_TITLE,
    DEFAULT_VIDEO_DESCRIPTION,
    DEFAULT_VIDEO_TAGS,
    CHUNK_SIZE,
    MAX_RETRY_ATTEMPTS,
    RETRY_DELAY_SECONDS,
    SHOW_UPLOAD_PROGRESS,
    PROGRESS_UPDATE_INTERVAL,
    UPLOAD_TIMEOUT,
    API_REQUEST_TIMEOUT,
    DAILY_LIMIT_WAIT_HOURS,
    HANDLE_DAILY_LIMIT_AUTO,
    SHOW_DAILY_LIMIT_COUNTDOWN
)
from .logger import get_logger
from .auth_manager import AuthManager


class YouTubeClient:
    """
    YouTube API client for video upload and management operations.
    
    This class provides a comprehensive interface to YouTube's Data API v3,
    with focus on video upload functionality, error handling, and progress tracking.
    """
    
    def __init__(self, auth_manager: Optional[AuthManager] = None):
        """
        Initialize the YouTube client.
        
        Args:
            auth_manager (AuthManager, optional): Authentication manager instance
        """
        self.logger = get_logger()
        self.auth_manager = auth_manager or AuthManager()
        self.service = None
        self.credentials = None
        
        # Upload tracking
        self.upload_progress_callback: Optional[Callable] = None
        self.current_upload_info: Optional[Dict[str, Any]] = None
        self.last_progress_time = 0
        self.progress_update_interval = 1.0  # Update progress every 1 second
        
        self.logger.debug("YouTubeClient initialized")
    
    def authenticate(self, force_reauth: bool = False) -> bool:
        """
        Authenticate with YouTube API and build service client.
        
        Args:
            force_reauth (bool): Force re-authentication
            
        Returns:
            bool: True if authentication successful, False otherwise
        """
        try:
            self.logger.info("Authenticating with YouTube API")
            
            # Get authenticated credentials
            self.credentials = self.auth_manager.get_authenticated_credentials(force_reauth)
            
            if not self.credentials:
                self.logger.error("Failed to obtain valid credentials")
                return False
            
            # Build YouTube service client
            self.service = build(
                YOUTUBE_API_SERVICE_NAME,
                YOUTUBE_API_VERSION,
                credentials=self.credentials,
                cache_discovery=False  # Disable caching to avoid issues
            )
            
            # Test the connection with a simple API call
            try:
                # Try to get the authenticated user's channel info
                channels_response = self.service.channels().list(
                    part='snippet',
                    mine=True
                ).execute()
                
                if 'items' in channels_response and len(channels_response['items']) > 0:
                    channel_title = channels_response['items'][0]['snippet']['title']
                    self.logger.success("Successfully authenticated as: {}", channel_title)
                else:
                    self.logger.warning("Authentication successful but no channel found")
                
            except HttpError as e:
                self.logger.error("API test call failed: {}", str(e))
                return False
            
            self.logger.success("YouTube API authentication completed successfully")
            return True
            
        except Exception as e:
            self.logger.error("Authentication failed: {}", str(e))
            return False
    
    def set_upload_progress_callback(self, callback: Callable[[int, int], None]):
        """
        Set callback function for upload progress updates.
        
        Args:
            callback: Function that takes (bytes_uploaded, total_bytes) as parameters
        """
        self.upload_progress_callback = callback
        self.logger.debug("Upload progress callback set")
    
    def _handle_upload_progress(self, bytes_uploaded: int, total_bytes: int):
        """
        Handle upload progress updates with countdown-style progress bar.
        
        Args:
            bytes_uploaded (int): Number of bytes uploaded so far
            total_bytes (int): Total number of bytes to upload
        """
        if total_bytes <= 0:
            return
            
        current_time = time.time()
        
        # Throttle progress updates to avoid spam
        if current_time - self.last_progress_time < self.progress_update_interval:
            return
        
        self.last_progress_time = current_time
        
        if SHOW_UPLOAD_PROGRESS:
            progress_percent = (bytes_uploaded / total_bytes) * 100
            
            # Create progress bar similar to countdown timer
            bar_width = 50
            filled_width = int(bar_width * (bytes_uploaded / total_bytes))
            bar = "█" * filled_width + "░" * (bar_width - filled_width)
            
            # Format file sizes
            mb_uploaded = bytes_uploaded / (1024 * 1024)
            mb_total = total_bytes / (1024 * 1024)
            
            # Calculate upload speed and ETA
            if self.current_upload_info and 'start_time' in self.current_upload_info:
                elapsed_time = current_time - self.current_upload_info['start_time']
                if elapsed_time > 0:
                    speed_mbps = mb_uploaded / elapsed_time
                    remaining_mb = mb_total - mb_uploaded
                    eta_seconds = remaining_mb / speed_mbps if speed_mbps > 0 else 0
                    
                    # Format ETA
                    eta_minutes, eta_secs = divmod(int(eta_seconds), 60)
                    eta_str = f"ETA {eta_minutes:02d}:{eta_secs:02d}"
                    speed_str = f"{speed_mbps:.1f} MB/s"
                else:
                    eta_str = "ETA --:--"
                    speed_str = "-- MB/s"
            else:
                eta_str = "ETA --:--"
                speed_str = "-- MB/s"
            
            # Display progress line (overwrite previous line) - exactly like delay countdown
            sys.stdout.write(f"\r[{bar}] {progress_percent:.1f}% ({mb_uploaded:.1f}/{mb_total:.1f} MB) {speed_str} {eta_str}")
            sys.stdout.flush()
        
        # Call custom progress callback if set
        if self.upload_progress_callback:
            try:
                self.upload_progress_callback(bytes_uploaded, total_bytes)
            except Exception as e:
                self.logger.warning("Error in progress callback: {}", str(e))
    
    def _clear_progress_line(self):
        """Clear the progress line from console output - exactly like delay countdown."""
        if SHOW_UPLOAD_PROGRESS:
            # Clear the progress line using same pattern as countdown timer
            bar_width = 50
            sys.stdout.write("\r" + " " * (bar_width + 60) + "\r")
            sys.stdout.flush()
    
    def _is_daily_limit_error(self, error_response: str) -> bool:
        """
        Check if the error response indicates daily upload limit exceeded.
        
        Args:
            error_response (str): Error response from YouTube API
            
        Returns:
            bool: True if daily limit error, False otherwise
        """
        try:
            # Check for specific error patterns that indicate daily limit
            daily_limit_indicators = [
                "uploadLimitExceeded",
                "The user has exceeded the number of videos they may upload",
                "quotaExceeded",
                "dailyLimitExceeded"
            ]
            
            error_lower = error_response.lower()
            return any(indicator.lower() in error_lower for indicator in daily_limit_indicators)
            
        except Exception as e:
            self.logger.debug("Error checking daily limit pattern: {}", str(e))
            return False
    
    def _wait_for_daily_limit_reset(self) -> bool:
        """
        Wait for the daily upload limit to reset with countdown timer.
        
        Returns:
            bool: True if wait completed successfully, False if interrupted
        """
        if not HANDLE_DAILY_LIMIT_AUTO:
            self.logger.error("Daily upload limit reached. Automatic retry is disabled.")
            return False
        
        wait_seconds = DAILY_LIMIT_WAIT_HOURS * 3600  # Convert hours to seconds
        
        self.logger.warning("Daily upload limit reached! Waiting {} hours for reset...", DAILY_LIMIT_WAIT_HOURS)
        
        if not SHOW_DAILY_LIMIT_COUNTDOWN:
            # Silent wait
            time.sleep(wait_seconds)
            return True
        
        try:
            # Calculate progress bar parameters
            bar_width = 50
            total_seconds = wait_seconds
            start_time = time.time()
            
            for elapsed in range(0, wait_seconds):
                remaining = wait_seconds - elapsed
                
                # Calculate progress
                progress = elapsed / total_seconds
                filled_width = int(bar_width * progress)
                
                # Create progress bar
                bar = "█" * filled_width + "░" * (bar_width - filled_width)
                
                # Format time displays
                remaining_hours, remaining_mins = divmod(remaining // 60, 60)
                remaining_secs = remaining % 60
                remaining_str = f"{remaining_hours:02d}:{remaining_mins:02d}:{remaining_secs:02d}"
                
                elapsed_hours, elapsed_mins = divmod(elapsed // 60, 60)
                elapsed_secs = elapsed % 60
                elapsed_str = f"{elapsed_hours:02d}:{elapsed_mins:02d}:{elapsed_secs:02d}"
                
                # Display progress line (overwrite previous line)
                sys.stdout.write(f"\r[{bar}] Daily limit wait: {remaining_str} remaining ({elapsed_str} elapsed)")
                sys.stdout.flush()
                
                time.sleep(1)
            
            # Clear the progress line and show completion
            sys.stdout.write("\r" + " " * (bar_width + 80) + "\r")
            sys.stdout.flush()
            
            self.logger.success("Daily limit wait period completed! Resuming uploads...")
            return True
            
        except KeyboardInterrupt:
            # Clear progress line before showing interruption message
            sys.stdout.write("\r" + " " * (bar_width + 80) + "\r")
            sys.stdout.flush()
            
            self.logger.warning("Daily limit wait interrupted by user")
            return False
        except Exception as e:
            # Clear progress line before showing error
            sys.stdout.write("\r" + " " * (bar_width + 80) + "\r")
            sys.stdout.flush()
            
            self.logger.error("Error during daily limit wait: {}", str(e))
            return False
    
    def _validate_video_metadata(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate and sanitize video metadata.
        
        Args:
            metadata (dict): Video metadata to validate
            
        Returns:
            dict: Validated and sanitized metadata
        """
        validated = {}
        
        # Title validation
        title = metadata.get('title', DEFAULT_VIDEO_TITLE).strip()
        if not title:
            title = DEFAULT_VIDEO_TITLE
        elif len(title) > 100:  # YouTube title limit
            title = title[:97] + '...'
            self.logger.warning("Title truncated to 100 characters")
        validated['title'] = title
        
        # Description validation
        description = metadata.get('description', DEFAULT_VIDEO_DESCRIPTION).strip()
        if len(description) > 5000:  # YouTube description limit
            description = description[:4997] + '...'
            self.logger.warning("Description truncated to 5000 characters")
        validated['description'] = description
        
        # Tags validation
        tags = metadata.get('tags', DEFAULT_VIDEO_TAGS)
        if isinstance(tags, str):
            tags = [tag.strip() for tag in tags.split(',') if tag.strip()]
        elif not isinstance(tags, list):
            tags = DEFAULT_VIDEO_TAGS
        
        # Limit tags and validate each one
        validated_tags = []
        for tag in tags[:30]:  # YouTube allows max 30 tags
            tag = tag.strip()
            if tag and len(tag) <= 30:  # Individual tag limit
                validated_tags.append(tag)
        validated['tags'] = validated_tags
        
        # Privacy status validation
        privacy = metadata.get('privacy', DEFAULT_VIDEO_PRIVACY).lower()
        valid_privacy_options = ['private', 'public', 'unlisted']
        if privacy not in valid_privacy_options:
            privacy = DEFAULT_VIDEO_PRIVACY
            self.logger.warning("Invalid privacy setting, using default: {}", privacy)
        validated['privacy'] = privacy
        
        # Category validation
        category = str(metadata.get('category', DEFAULT_VIDEO_CATEGORY))
        validated['category'] = category
        
        self.logger.debug("Video metadata validated successfully")
        return validated
    
    def _create_upload_body(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create the request body for video upload.
        
        Args:
            metadata (dict): Validated video metadata
            
        Returns:
            dict: Upload request body
        """
        return {
            'snippet': {
                'title': metadata['title'],
                'description': metadata['description'],
                'tags': metadata['tags'],
                'categoryId': metadata['category']
            },
            'status': {
                'privacyStatus': metadata['privacy']
            }
        }
    
    def _perform_resumable_upload(self, insert_request, file_path: str) -> Optional[Dict[str, Any]]:
        """
        Perform resumable upload with retry logic and progress tracking.
        
        Args:
            insert_request: YouTube API insert request
            file_path (str): Path to file being uploaded
            
        Returns:
            dict: Upload response or None if failed
        """
        response = None
        error = None
        retry_count = 0
        
        while response is None and retry_count < MAX_RETRY_ATTEMPTS:
            try:
                self.logger.debug("Starting upload attempt {} of {}", retry_count + 1, MAX_RETRY_ATTEMPTS)
                
                status, response = insert_request.next_chunk()
                
                if status:
                    self._handle_upload_progress(status.resumable_progress, status.total_size)
                
            except HttpError as e:
                if e.resp.status in [500, 502, 503, 504]:
                    # Recoverable HTTP errors - retry
                    # Clear progress line before showing retry messages
                    self._clear_progress_line()
                    
                    error = f"HTTP Error {e.resp.status}: {e.content}"
                    self.logger.warning("Recoverable error occurred: {}", error)
                    retry_count += 1
                    
                    if retry_count < MAX_RETRY_ATTEMPTS:
                        wait_time = RETRY_DELAY_SECONDS * (2 ** (retry_count - 1))  # Exponential backoff
                        self.logger.info("Retrying in {} seconds... (attempt {} of {})", 
                                       wait_time, retry_count + 1, MAX_RETRY_ATTEMPTS)
                        time.sleep(wait_time)
                    
                else:
                    # Non-recoverable error
                    # Clear progress line before showing error
                    self._clear_progress_line()
                    
                    error = f"Non-recoverable HTTP Error {e.resp.status}: {e.content}"
                    
                    # Check if this is a daily limit error
                    if self._is_daily_limit_error(str(e.content)):
                        self.logger.warning("Daily upload limit exceeded detected")
                        
                        # Wait for limit reset and retry if successful
                        if self._wait_for_daily_limit_reset():
                            self.logger.info("Retrying upload after daily limit wait...")
                            retry_count = 0  # Reset retry count after limit wait
                            continue
                        else:
                            self.logger.error("Daily limit wait failed or was interrupted")
                            break
                    else:
                        self.logger.error("Non-recoverable error: {}", error)
                        break
                    
            except Exception as e:
                # Clear progress line before showing error
                self._clear_progress_line()
                
                error = f"Unexpected error: {str(e)}"
                self.logger.error("Unexpected upload error: {}", error)
                break
        
        if response is None:
            self.logger.error("Upload failed after {} attempts. Last error: {}", 
                            retry_count, error or "Unknown error")
            return None
        
        return response
    
    def _validate_upload_channel(self) -> bool:
        """
        Validate that we have a valid channel selected for upload.
        
        Returns:
            bool: True if channel is valid, False otherwise
        """
        if not self.auth_manager:
            self.logger.error("No auth manager available for channel validation")
            return False
        
        # Get the selected channel information
        selected_channel = self.auth_manager.get_selected_channel()
        
        if not selected_channel:
            self.logger.warning("No channel selected. Attempting to use default channel...")
            
            # Try to get available channels and select first one
            channels = self.auth_manager.get_available_channels()
            if not channels:
                self.logger.error("No channels available for upload")
                return False
            
            # Use the first channel as default
            if self.auth_manager.select_channel(channels[0]['channel_id']):
                selected_channel = channels[0]
                self.logger.info("Using default channel: {}", selected_channel['title'])
            else:
                self.logger.error("Failed to select default channel")
                return False
        
        # Log which channel will be used for upload
        self.logger.info("Uploading to channel: {} ({})", 
                        selected_channel['title'], selected_channel['channel_id'])
        
        return True
    
    def upload_video(self, file_path: str, metadata: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """
        Upload a video file to YouTube.
        
        Args:
            file_path (str): Path to the video file to upload
            metadata (dict, optional): Video metadata (title, description, tags, etc.)
            
        Returns:
            dict: Upload result information or None if failed
        """
        if not self.service:
            self.logger.error("YouTube service not initialized. Call authenticate() first.")
            return None
        
        # Validate file exists
        if not os.path.exists(file_path):
            self.logger.error("Video file not found: {}", file_path)
            return None
        
        # Validate upload channel
        if not self._validate_upload_channel():
            return None
        
        try:
            self.logger.info("Starting video upload: {}", os.path.basename(file_path))
            
            # Validate and prepare metadata
            metadata = metadata or {}
            validated_metadata = self._validate_video_metadata(metadata)
            upload_body = self._create_upload_body(validated_metadata)
            
            self.logger.debug("Upload metadata: Title='{}', Privacy={}", 
                            validated_metadata['title'], validated_metadata['privacy'])
            
            # Create media upload object
            media = MediaFileUpload(
                file_path,
                chunksize=CHUNK_SIZE,
                resumable=True,
                mimetype=None  # Let Google detect the MIME type
            )
            
            # Create the upload request
            insert_request = self.service.videos().insert(
                part=','.join(upload_body.keys()),
                body=upload_body,
                media_body=media
            )
            
            # Store current upload info for tracking
            self.current_upload_info = {
                'file_path': file_path,
                'filename': os.path.basename(file_path),
                'metadata': validated_metadata,
                'start_time': time.time()
            }
            
            # Perform the upload
            self.logger.info("Beginning file upload...")
            response = self._perform_resumable_upload(insert_request, file_path)
            
            if response:
                # Upload successful
                video_id = response.get('id')
                upload_duration = time.time() - self.current_upload_info['start_time']
                
                result = {
                    'success': True,
                    'video_id': video_id,
                    'video_url': f'https://www.youtube.com/watch?v={video_id}',
                    'title': validated_metadata['title'],
                    'privacy': validated_metadata['privacy'],
                    'upload_duration_seconds': round(upload_duration, 2),
                    'file_path': file_path,
                    'filename': os.path.basename(file_path),
                    'upload_response': response
                }
                
                # Clear progress line before showing success messages
                self._clear_progress_line()
                
                self.logger.success("Video uploaded successfully!")
                self.logger.success("Video ID: {}", video_id)
                self.logger.success("Video URL: {}", result['video_url'])
                self.logger.info("Upload completed in {:.1f} seconds", upload_duration)
                
                return result
            else:
                # Upload failed - clear progress line before showing error
                self._clear_progress_line()
                
                self.logger.error("Video upload failed")
                return {
                    'success': False,
                    'error': 'Upload failed after multiple attempts',
                    'file_path': file_path,
                    'filename': os.path.basename(file_path)
                }
                
        except Exception as e:
            # Clear progress line before showing error
            self._clear_progress_line()
            
            self.logger.error("Unexpected error during video upload: {}", str(e))
            return {
                'success': False,
                'error': str(e),
                'file_path': file_path,
                'filename': os.path.basename(file_path)
            }
        
        finally:
            # Clear progress line and current upload info
            self._clear_progress_line()
            self.current_upload_info = None
    
    def get_video_info(self, video_id: str) -> Optional[Dict[str, Any]]:
        """
        Get information about an uploaded video.
        
        Args:
            video_id (str): YouTube video ID
            
        Returns:
            dict: Video information or None if not found
        """
        if not self.service:
            self.logger.error("YouTube service not initialized")
            return None
        
        try:
            self.logger.debug("Retrieving video information for ID: {}", video_id)
            
            request = self.service.videos().list(
                part='snippet,status,statistics',
                id=video_id
            )
            
            response = request.execute()
            
            if 'items' in response and len(response['items']) > 0:
                video = response['items'][0]
                
                info = {
                    'video_id': video_id,
                    'title': video['snippet']['title'],
                    'description': video['snippet']['description'],
                    'channel_title': video['snippet']['channelTitle'],
                    'published_at': video['snippet']['publishedAt'],
                    'privacy_status': video['status']['privacyStatus'],
                    'upload_status': video['status']['uploadStatus'],
                    'video_url': f'https://www.youtube.com/watch?v={video_id}'
                }
                
                # Add statistics if available
                if 'statistics' in video:
                    stats = video['statistics']
                    info.update({
                        'view_count': stats.get('viewCount', 0),
                        'like_count': stats.get('likeCount', 0),
                        'comment_count': stats.get('commentCount', 0)
                    })
                
                self.logger.debug("Video information retrieved successfully")
                return info
            else:
                self.logger.warning("Video not found: {}", video_id)
                return None
                
        except HttpError as e:
            self.logger.error("HTTP error retrieving video info: {}", str(e))
            return None
        except Exception as e:
            self.logger.error("Error retrieving video info: {}", str(e))
            return None
    
    def is_authenticated(self) -> bool:
        """
        Check if the client is properly authenticated.
        
        Returns:
            bool: True if authenticated, False otherwise
        """
        return self.service is not None and self.credentials is not None
    
    def get_upload_channel_info(self) -> Optional[Dict[str, Any]]:
        """
        Get information about the channel that will be used for uploads.
        
        Returns:
            dict: Channel information or None if not available
        """
        if not self.auth_manager:
            return None
        
        return self.auth_manager.get_selected_channel()
    
    def list_available_channels(self) -> bool:
        """
        List all available channels for the authenticated user.
        
        Returns:
            bool: True if channels were listed successfully
        """
        if not self.auth_manager:
            self.logger.error("No auth manager available")
            return False
        
        return self.auth_manager.list_channels()
    
    def select_upload_channel(self, channel_id: str) -> bool:
        """
        Select a specific channel for uploads.
        
        Args:
            channel_id (str): Channel ID to select
            
        Returns:
            bool: True if selection successful
        """
        if not self.auth_manager:
            self.logger.error("No auth manager available")
            return False
        
        return self.auth_manager.select_channel(channel_id)
    
    def select_upload_channel_by_index(self, index: int) -> bool:
        """
        Select a channel by its index in the available channels list.
        
        Args:
            index (int): 1-based index of the channel to select
            
        Returns:
            bool: True if selection successful
        """
        if not self.auth_manager:
            self.logger.error("No auth manager available")
            return False
        
        return self.auth_manager.select_channel_by_index(index)
    
    def handle_daily_limit_if_needed(self, error_message: str) -> bool:
        """
        Check if error is daily limit and handle it if configured to do so.
        
        Args:
            error_message (str): Error message to check
            
        Returns:
            bool: True if daily limit was handled and caller should retry, False otherwise
        """
        if self._is_daily_limit_error(error_message):
            self.logger.warning("Daily upload limit detected in batch processing")
            return self._wait_for_daily_limit_reset()
        return False
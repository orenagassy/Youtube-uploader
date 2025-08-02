"""
YouTube Video Uploader - Main Script

This script provides a complete solution for uploading video files to YouTube
using the YouTube Data API v3. It includes comprehensive error handling,
progress tracking, file validation, and OAuth authentication.

Usage:
    python youtube_uploader.py [video_file] [options]

Features:
    - OAuth 2.0 authentication with token persistence
    - File validation (format, size, existence)
    - Resumable uploads with progress tracking
    - Comprehensive logging with verbosity control
    - Defensive programming practices
    - Configuration-based parameter management
"""

import sys
import argparse
import os
import json
import subprocess
from typing import Optional, Dict, Any
from pathlib import Path

# Import configuration and utilities
from config import (
    DEFAULT_VERBOSITY,
    VERBOSITY_LEVELS,
    DEFAULT_VIDEO_TITLE,
    DEFAULT_VIDEO_DESCRIPTION,
    DEFAULT_VIDEO_TAGS,
    DEFAULT_VIDEO_PRIVACY,
    UPLOAD_HISTORY_FILE,
    DEFAULT_BATCH_DIRECTORY
)
from utils import get_logger, YouTubeClient, FileHandler, AuthManager, BatchProcessor, GeminiClient


class YouTubeUploader:
    """
    Main YouTube uploader class that orchestrates the entire upload process.
    
    This class brings together all the utility components to provide a
    complete video upload solution with comprehensive error handling
    and user feedback.
    """
    
    def __init__(self, verbosity: str = DEFAULT_VERBOSITY):
        """
        Initialize the YouTube uploader.
        
        Args:
            verbosity (str): Logging verbosity level
        """
        # Initialize logging
        self.logger = get_logger(verbosity)
        self.logger.info("YouTube Uploader initializing...")
        
        # Initialize components
        self.file_handler = FileHandler()
        self.auth_manager = AuthManager()
        self.youtube_client = YouTubeClient(self.auth_manager)
        self.gemini_client = GeminiClient()
        
        # Upload tracking
        self.upload_history = []
        self._load_upload_history()
        
        self.logger.debug("YouTube Uploader initialized successfully")
        
        # Set initial PowerShell window title
        self._set_powershell_title("YT Upload - Initializing...")
    
    def _set_powershell_title(self, title: str):
        """
        Set the PowerShell window title.
        
        Args:
            title (str): Title to set for the PowerShell window
        """
        try:
            # Check if running in PowerShell or Command Prompt on Windows
            if os.name == 'nt':  # Windows
                # Use the title command to set window title
                subprocess.run(['title', title], shell=True, check=False)
                self.logger.debug("Updated PowerShell title: {}", title)
        except Exception as e:
            # Don't let title updates break the application
            self.logger.debug("Failed to update PowerShell title: {}", str(e))
    
    def _load_upload_history(self):
        """Load upload history from file if it exists."""
        try:
            if os.path.exists(UPLOAD_HISTORY_FILE):
                with open(UPLOAD_HISTORY_FILE, 'r') as f:
                    self.upload_history = json.load(f)
                    self.logger.debug("Loaded {} previous uploads from history", len(self.upload_history))
            else:
                self.logger.debug("No upload history file found, starting with empty history")
        except Exception as e:
            self.logger.warning("Failed to load upload history: {}", str(e))
            self.upload_history = []
    
    def _save_upload_history(self):
        """Save upload history to file."""
        try:
            with open(UPLOAD_HISTORY_FILE, 'w') as f:
                json.dump(self.upload_history, f, indent=2, default=str)
            self.logger.debug("Upload history saved successfully")
        except Exception as e:
            self.logger.warning("Failed to save upload history: {}", str(e))
    
    def _add_to_history(self, upload_result: Dict[str, Any]):
        """
        Add upload result to history.
        
        Args:
            upload_result (dict): Result from upload operation
        """
        import datetime
        
        history_entry = {
            **upload_result,
            'timestamp': datetime.datetime.now().isoformat(),
            'uploader_version': '1.0.0'
        }
        
        self.upload_history.append(history_entry)
        self._save_upload_history()
    
    
    def authenticate(self, force_reauth: bool = False) -> bool:
        """
        Authenticate with YouTube API.
        
        Args:
            force_reauth (bool): Force re-authentication
            
        Returns:
            bool: True if authentication successful
        """
        self.logger.info("Starting authentication process...")
        
        # Perform authentication
        if self.youtube_client.authenticate(force_reauth):
            self.logger.success("Authentication completed successfully")
            
            # Get and display user info
            user_info = self.auth_manager.get_user_info()
            if user_info:
                channel_name = user_info['channel_title']
                self.logger.info("Authenticated as: {} (Channel ID: {})", 
                               channel_name, user_info['channel_id'])
                
                # Update PowerShell title with channel name
                self._set_powershell_title(f"YT Upload - {channel_name}")
            
            return True
        else:
            self.logger.error("Authentication failed")
            return False
    
    def validate_file(self, file_path: str) -> bool:
        """
        Validate video file for upload.
        
        Args:
            file_path (str): Path to video file
            
        Returns:
            bool: True if file is valid for upload
        """
        self.logger.info("Validating video file: {}", os.path.basename(file_path))
        
        is_valid, errors = self.file_handler.validate_file_complete(file_path)
        
        if not is_valid:
            self.logger.error("File validation failed:")
            for error in errors:
                self.logger.error("  - {}", error)
            return False
        
        # Get and display file info
        file_info = self.file_handler.get_file_info(file_path)
        if file_info:
            self.logger.info("File validation passed:")
            self.logger.info("  Size: {:.2f} MB", file_info['file_size_mb'])
            self.logger.info("  Format: {}", file_info['file_extension'])
            self.logger.info("  MIME Type: {}", file_info.get('mime_type', 'Unknown'))
        
        return True
    
    def prepare_metadata(self, file_path: str, title: Optional[str] = None, 
                        description: Optional[str] = None, tags: Optional[list] = None,
                        privacy: Optional[str] = None) -> Dict[str, Any]:
        """
        Prepare video metadata for upload.
        
        This method will use Gemini AI to generate titles and descriptions when not explicitly provided,
        falling back to filename-based defaults if AI generation fails or is disabled.
        
        Args:
            file_path (str): Path to video file
            title (str, optional): Video title (if provided, AI generation is skipped)
            description (str, optional): Video description (if provided, AI generation is skipped)
            tags (list, optional): Video tags
            privacy (str, optional): Privacy setting
            
        Returns:
            dict: Prepared metadata
        """
        filename = Path(file_path).stem
        
        # Check if user provided explicit title or description
        user_provided_title = title is not None
        user_provided_description = description is not None
        
        # If both title and description are provided by user, skip AI generation
        if user_provided_title and user_provided_description:
            self.logger.debug("Using provided title and description")
            final_title = title
            final_description = description
        else:
            # Use optimized AI generation for missing title/description
            self.logger.info("Generating metadata with optimized AI workflow...")
            
            try:
                # Generate title and description in single optimized workflow
                ai_title, ai_description = self.gemini_client.generate_metadata(filename, file_path)
                
                # Use AI-generated values for missing fields, provided values for explicit ones
                final_title = title if user_provided_title else ai_title
                final_description = description if user_provided_description else ai_description
                
                # Log what was generated vs provided
                if not user_provided_title:
                    try:
                        self.logger.info("Generated AI title: {}", final_title)
                    except UnicodeEncodeError:
                        self.logger.info("Generated AI title ({} characters)", len(final_title))
                if not user_provided_description:
                    self.logger.info("Generated AI description ({} characters)", len(final_description))
                    
            except Exception as e:
                # AI generation failed - use fallbacks
                try:
                    error_msg = str(e)
                except UnicodeEncodeError:
                    error_msg = "Character encoding error in AI response"
                self.logger.warning("AI metadata generation failed: {}", error_msg)
                final_title = title if user_provided_title else (filename or DEFAULT_VIDEO_TITLE)
                final_description = description if user_provided_description else DEFAULT_VIDEO_DESCRIPTION
                self.logger.debug("Using fallback title and description")
        
        # Create final metadata
        metadata = {
            'title': final_title,
            'description': final_description,
            'tags': tags or DEFAULT_VIDEO_TAGS,
            'privacy': privacy or DEFAULT_VIDEO_PRIVACY
        }
        
        self.logger.debug("Prepared metadata for upload:")
        self.logger.debug("  Title: {}", metadata['title'])
        self.logger.debug("  Description: {} characters", len(metadata['description']))
        self.logger.debug("  Tags: {}", ', '.join(metadata['tags']) if metadata['tags'] else 'None')
        self.logger.debug("  Privacy: {}", metadata['privacy'])
        
        return metadata
    
    def upload_video(self, file_path: str, title: Optional[str] = None,
                    description: Optional[str] = None, tags: Optional[list] = None,
                    privacy: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Upload a video to YouTube.
        
        Args:
            file_path (str): Path to video file
            title (str, optional): Video title
            description (str, optional): Video description
            tags (list, optional): Video tags
            privacy (str, optional): Privacy setting
            
        Returns:
            dict: Upload result or None if failed
        """
        try:
            filename = os.path.basename(file_path)
            self.logger.info("Starting video upload process for: {}", filename)
            
            # Update title to show current upload
            channel_info = self.youtube_client.get_upload_channel_info()
            if channel_info:
                self._set_powershell_title(f"YT Upload - {channel_info['title']} - Uploading: {filename}")
            
            # Step 1: Validate file
            if not self.validate_file(file_path):
                return None
            
            # Step 2: Ensure authentication
            if not self.youtube_client.is_authenticated():
                self.logger.info("Not authenticated, starting authentication...")
                if not self.authenticate():
                    return None
            
            # Step 3: Prepare metadata
            metadata = self.prepare_metadata(file_path, title, description, tags, privacy)
            
            # Step 4: Perform upload
            self.logger.info("Beginning upload to YouTube...")
            upload_result = self.youtube_client.upload_video(file_path, metadata)
            
            # Step 5: Handle result
            if upload_result and upload_result.get('success'):
                self.logger.success("Upload completed successfully!")
                self.logger.success("Video URL: {}", upload_result['video_url'])
                
                # Update title to show success
                channel_info = self.youtube_client.get_upload_channel_info()
                if channel_info:
                    self._set_powershell_title(f"YT Upload - {channel_info['title']} - Upload Complete!")
                
                # Add to history
                self._add_to_history(upload_result)
                
                return upload_result
            else:
                self.logger.error("Upload failed")
                if upload_result:
                    self.logger.error("Error: {}", upload_result.get('error', 'Unknown error'))
                return None
                
        except Exception as e:
            self.logger.error("Unexpected error during upload: {}", str(e))
            return None
    
    def show_upload_history(self, limit: int = 10):
        """
        Display recent upload history.
        
        Args:
            limit (int): Maximum number of entries to show
        """
        if not self.upload_history:
            self.logger.info("No upload history found")
            return
        
        self.logger.info("Recent upload history (showing last {} entries):", 
                        min(limit, len(self.upload_history)))
        
        # Show most recent entries first
        recent_uploads = self.upload_history[-limit:][::-1]
        
        for i, entry in enumerate(recent_uploads, 1):
            status = "✓" if entry.get('success') else "✗"
            self.logger.info("{}. {} {} - {} ({})", 
                           i, status, entry.get('filename', 'Unknown'),
                           entry.get('title', 'No title'),
                           entry.get('timestamp', 'No timestamp'))
            
            if entry.get('success') and entry.get('video_url'):
                self.logger.info("   URL: {}", entry['video_url'])
    
    def clear_authentication(self) -> bool:
        """
        Clear stored authentication credentials.
        
        Returns:
            bool: True if successful
        """
        try:
            self.logger.info("Clearing stored authentication credentials...")
            
            if self.auth_manager.revoke_credentials():
                self.logger.success("Authentication credentials cleared successfully")
                # Reset YouTube client
                self.youtube_client = YouTubeClient(self.auth_manager)
                return True
            else:
                self.logger.error("Failed to clear authentication credentials")
                return False
                
        except Exception as e:
            self.logger.error("Error clearing authentication: {}", str(e))
            return False
    
    def list_channels(self) -> bool:
        """
        List all available channels for the authenticated user.
        
        Returns:
            bool: True if successful
        """
        try:
            self.logger.info("Retrieving available YouTube channels...")
            
            # Ensure authentication
            if not self.youtube_client.is_authenticated():
                self.logger.info("Not authenticated, starting authentication...")
                if not self.authenticate():
                    return False
            
            # List channels
            return self.youtube_client.list_available_channels()
            
        except Exception as e:
            self.logger.error("Error listing channels: {}", str(e))
            return False
    
    def show_selected_channel(self) -> bool:
        """
        Show the currently selected channel.
        
        Returns:
            bool: True if successful
        """
        try:
            # Ensure authentication
            if not self.youtube_client.is_authenticated():
                self.logger.info("Not authenticated, starting authentication...")
                if not self.authenticate():
                    return False
            
            # Get selected channel info
            channel_info = self.youtube_client.get_upload_channel_info()
            
            if channel_info:
                self.logger.info("Currently selected channel:")
                self.logger.info("  Title: {}", channel_info['title'])
                self.logger.info("  Channel ID: {}", channel_info['channel_id'])
                self.logger.info("  Subscribers: {}", channel_info['subscriber_count'])
                self.logger.info("  Videos: {}", channel_info['video_count'])
                if channel_info.get('custom_url'):
                    self.logger.info("  URL: https://youtube.com/{}", channel_info['custom_url'])
                return True
            else:
                self.logger.warning("No channel currently selected")
                return False
                
        except Exception as e:
            self.logger.error("Error showing selected channel: {}", str(e))
            return False
    
    def select_channel(self, channel_id: str) -> bool:
        """
        Select a specific channel for uploads.
        
        Args:
            channel_id (str): Channel ID to select
            
        Returns:
            bool: True if successful
        """
        try:
            self.logger.info("Selecting channel: {}", channel_id)
            
            # Ensure authentication
            if not self.youtube_client.is_authenticated():
                self.logger.info("Not authenticated, starting authentication...")
                if not self.authenticate():
                    return False
            
            # Select channel
            if self.youtube_client.select_upload_channel(channel_id):
                self.logger.success("Channel selected successfully")
                return True
            else:
                self.logger.error("Failed to select channel")
                return False
                
        except Exception as e:
            self.logger.error("Error selecting channel: {}", str(e))
            return False
    
    def select_channel_by_index(self, index: int) -> bool:
        """
        Select a channel by its index in the available channels list.
        
        Args:
            index (int): 1-based index of the channel to select
            
        Returns:
            bool: True if successful
        """
        try:
            self.logger.info("Selecting channel by index: {}", index)
            
            # Ensure authentication
            if not self.youtube_client.is_authenticated():
                self.logger.info("Not authenticated, starting authentication...")
                if not self.authenticate():
                    return False
            
            # Select channel by index
            if self.youtube_client.select_upload_channel_by_index(index):
                self.logger.success("Channel selected successfully")
                return True
            else:
                self.logger.error("Failed to select channel")
                return False
                
        except Exception as e:
            self.logger.error("Error selecting channel by index: {}", str(e))
            return False
    
    def process_batch(self, directory: str, delete_after_success: bool = False,
                     delay_min: Optional[int] = None, delay_max: Optional[int] = None,
                     show_countdown: bool = True, continue_on_failure: bool = True) -> bool:
        """
        Process all video files in a directory for batch upload.
        
        Args:
            directory (str): Directory containing video files
            delete_after_success (bool): Delete files after successful upload
            delay_min (int, optional): Minimum delay between uploads
            delay_max (int, optional): Maximum delay between uploads
            show_countdown (bool): Show countdown timer during delays
            continue_on_failure (bool): Continue processing if upload fails
            
        Returns:
            bool: True if batch processing completed successfully
        """
        try:
            self.logger.info("Starting batch processing for directory: {}", directory)
            
            # Update title for batch processing
            channel_info = self.youtube_client.get_upload_channel_info() if self.youtube_client.is_authenticated() else None
            if channel_info:
                self._set_powershell_title(f"YT Upload - {channel_info['title']} - Batch Processing")
            else:
                self._set_powershell_title("YT Upload - Batch Processing")
            
            # Override countdown setting temporarily if requested
            import config
            original_countdown = config.SHOW_COUNTDOWN_TIMER
            if not show_countdown:
                config.SHOW_COUNTDOWN_TIMER = False
            
            try:
                # Create batch processor
                batch_processor = BatchProcessor(self, directory)
                
                # Process the batch
                result = batch_processor.process_batch(
                    directory=directory,
                    delete_after_success=delete_after_success,
                    delay_min=delay_min,
                    delay_max=delay_max
                )
                
                if result['success']:
                    self.logger.success("Batch processing completed successfully")
                    stats = result['stats']
                    self.logger.info("Results: {} successful, {} failed out of {} total files",
                                   stats['successful_uploads'], stats['failed_uploads'], stats['total_files'])
                    
                    # Update title to show batch completion
                    channel_info = self.youtube_client.get_upload_channel_info() if self.youtube_client.is_authenticated() else None
                    if channel_info:
                        self._set_powershell_title(f"YT Upload - {channel_info['title']} - Batch Complete ({stats['successful_uploads']}/{stats['total_files']})")
                    else:
                        self._set_powershell_title(f"YT Upload - Batch Complete ({stats['successful_uploads']}/{stats['total_files']})")
                    
                    return True
                else:
                    self.logger.error("Batch processing failed: {}", result.get('error', 'Unknown error'))
                    return False
                    
            finally:
                # Restore original countdown setting
                config.SHOW_COUNTDOWN_TIMER = original_countdown
                
        except Exception as e:
            self.logger.error("Error during batch processing: {}", str(e))
            return False
    
    def batch_dry_run(self, directory: str) -> bool:
        """
        Perform a dry run to show what files would be processed in batch mode.
        
        Args:
            directory (str): Directory to scan for video files
            
        Returns:
            bool: True if dry run completed successfully
        """
        try:
            self.logger.info("Performing batch dry run for directory: {}", directory)
            
            # Create batch processor
            batch_processor = BatchProcessor(self, directory)
            
            # Perform dry run
            result = batch_processor.dry_run(directory)
            
            if result['success']:
                self.logger.success("Dry run completed successfully")
                if result['count'] > 0:
                    self.logger.info("Found {} files that would be processed", result['count'])
                    if result.get('delete_after_success'):
                        self.logger.warning("Files would be DELETED after successful upload!")
                    delay_min, delay_max = result.get('delay_range', (0, 0))
                    self.logger.info("Delay between uploads: {} - {} seconds", delay_min, delay_max)
                else:
                    self.logger.info("No files found for processing")
                return True
            else:
                self.logger.error("Dry run failed: {}", result.get('error', 'Unknown error'))
                return False
                
        except Exception as e:
            self.logger.error("Error during batch dry run: {}", str(e))
            return False


def create_argument_parser() -> argparse.ArgumentParser:
    """
    Create and configure the command line argument parser.
    
    Returns:
        ArgumentParser: Configured argument parser
    """
    parser = argparse.ArgumentParser(
        description='Upload video files to YouTube using the YouTube Data API v3 (defaults to batch processing)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python youtube_uploader.py                    # Default: batch process configured directory
  python youtube_uploader.py --delay-min 30 --delay-max 120  # Batch with custom delays
  python youtube_uploader.py --delete-after-upload           # Batch with file deletion
  python youtube_uploader.py video.mp4                       # Single file upload
  python youtube_uploader.py video.mp4 --title "My Video" --privacy public
  python youtube_uploader.py video.mp4 --title "My Video" --description "Video description" --tags "tag1,tag2,tag3"
  python youtube_uploader.py --batch ./videos                # Batch specific directory
  python youtube_uploader.py --batch-dry-run ./videos        # Preview files without uploading
  python youtube_uploader.py --authenticate
  python youtube_uploader.py --list-channels
  python youtube_uploader.py --select-channel UC1234567890abcdef
  python youtube_uploader.py --show-channel
  python youtube_uploader.py --history
        """
    )
    
    # Positional arguments
    parser.add_argument('file', 
                       nargs='?',
                       help='Video file to upload (optional - defaults to batch processing)')
    
    # Video metadata options
    parser.add_argument('--title', '-t',
                       help='Video title')
    parser.add_argument('--description', '-d',
                       help='Video description')
    parser.add_argument('--tags',
                       help='Video tags (comma-separated)')
    parser.add_argument('--privacy', '-p',
                       choices=['private', 'public', 'unlisted'],
                       default=DEFAULT_VIDEO_PRIVACY,
                       help=f'Video privacy setting (default: {DEFAULT_VIDEO_PRIVACY})')
    
    # Authentication options
    parser.add_argument('--authenticate', '--auth',
                       action='store_true',
                       help='Authenticate with YouTube (without uploading)')
    parser.add_argument('--force-reauth',
                       action='store_true',
                       help='Force re-authentication')
    parser.add_argument('--clear-auth',
                       action='store_true',
                       help='Clear stored authentication credentials')
    
    # Channel selection options
    parser.add_argument('--list-channels',
                       action='store_true',
                       help='List available YouTube channels')
    parser.add_argument('--select-channel',
                       help='Select channel by ID for uploads')
    parser.add_argument('--select-channel-index',
                       type=int,
                       help='Select channel by index (1-based) from channel list')
    parser.add_argument('--show-channel',
                       action='store_true',
                       help='Show currently selected channel')
    
    # Batch processing options
    parser.add_argument('--batch',
                       help='Process all video files in the specified directory')
    parser.add_argument('--batch-dry-run',
                       help='Show what files would be processed without uploading')
    parser.add_argument('--delete-after-upload',
                       action='store_true',
                       help='Delete video files after successful upload (DANGEROUS!)')
    parser.add_argument('--delay-min',
                       type=int,
                       help='Minimum delay between uploads in seconds')
    parser.add_argument('--delay-max',
                       type=int,
                       help='Maximum delay between uploads in seconds')
    parser.add_argument('--no-countdown',
                       action='store_true',
                       help='Disable countdown timer during delays')
    parser.add_argument('--continue-on-failure',
                       action='store_true',
                       help='Continue batch processing if an upload fails')
    
    # Utility options
    parser.add_argument('--history',
                       action='store_true',
                       help='Show upload history')
    parser.add_argument('--verbosity', '-v',
                       choices=list(VERBOSITY_LEVELS.keys()),
                       default=DEFAULT_VERBOSITY,
                       help=f'Set verbosity level (default: {DEFAULT_VERBOSITY})')
    
    return parser


def main():
    """Main entry point for the YouTube uploader script."""
    # Parse command line arguments
    parser = create_argument_parser()
    args = parser.parse_args()
    
    # Initialize uploader with specified verbosity
    uploader = YouTubeUploader(args.verbosity)
    
    try:
        # Handle utility commands first
        if args.clear_auth:
            success = uploader.clear_authentication()
            sys.exit(0 if success else 1)
        
        if args.history:
            uploader.show_upload_history()
            sys.exit(0)
        
        if args.authenticate:
            success = uploader.authenticate(args.force_reauth)
            sys.exit(0 if success else 1)
        
        # Handle channel management commands
        if args.list_channels:
            success = uploader.list_channels()
            sys.exit(0 if success else 1)
        
        if args.show_channel:
            success = uploader.show_selected_channel()
            sys.exit(0 if success else 1)
        
        if args.select_channel:
            success = uploader.select_channel(args.select_channel)
            sys.exit(0 if success else 1)
        
        if args.select_channel_index:
            success = uploader.select_channel_by_index(args.select_channel_index)
            sys.exit(0 if success else 1)
        
        # Handle batch processing commands
        if args.batch_dry_run:
            success = uploader.batch_dry_run(args.batch_dry_run)
            sys.exit(0 if success else 1)
        
        if args.batch:
            # Validate delay arguments
            delay_min = args.delay_min
            delay_max = args.delay_max
            
            # Validate delay range
            if delay_min is not None and delay_max is not None:
                if delay_min > delay_max:
                    uploader.logger.error("Minimum delay cannot be greater than maximum delay")
                    sys.exit(1)
                if delay_min < 0 or delay_max < 0:
                    uploader.logger.error("Delay values cannot be negative")
                    sys.exit(1)
            
            # Process batch
            success = uploader.process_batch(
                directory=args.batch,
                delete_after_success=args.delete_after_upload,
                delay_min=delay_min,
                delay_max=delay_max,
                show_countdown=not args.no_countdown,
                continue_on_failure=args.continue_on_failure
            )
            sys.exit(0 if success else 1)
        
        # Handle single file upload OR default to batch processing
        if args.file:
            # Single file upload mode
            if not os.path.exists(args.file):
                uploader.logger.error("Video file not found: {}", args.file)
                sys.exit(1)
                
            # Parse tags if provided
            tags = None
            if args.tags:
                tags = [tag.strip() for tag in args.tags.split(',') if tag.strip()]
            
            # Perform single upload
            result = uploader.upload_video(
                file_path=args.file,
                title=args.title,
                description=args.description,
                tags=tags,
                privacy=args.privacy
            )
            
            if result and result.get('success'):
                uploader.logger.success("Upload process completed successfully!")
                sys.exit(0)
            else:
                uploader.logger.error("Upload process failed")
                sys.exit(1)
        else:
            # Default to batch processing mode
            uploader.logger.info("No file specified, defaulting to batch processing mode")
            uploader.logger.info("Processing directory: {}", DEFAULT_BATCH_DIRECTORY)
            
            # Use batch processing with default settings
            success = uploader.process_batch(
                directory=DEFAULT_BATCH_DIRECTORY,
                delete_after_success=args.delete_after_upload if args.delete_after_upload else None,
                delay_min=args.delay_min,
                delay_max=args.delay_max,
                show_countdown=not args.no_countdown if args.no_countdown else True,
                continue_on_failure=args.continue_on_failure if args.continue_on_failure else True
            )
            sys.exit(0 if success else 1)
            
    except KeyboardInterrupt:
        uploader.logger.warning("Upload interrupted by user")
        sys.exit(1)
    except Exception as e:
        uploader.logger.error("Unexpected error: {}", str(e))
        sys.exit(1)


if __name__ == '__main__':
    main()
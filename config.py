"""
Configuration file for YouTube video upload script.

This file contains all general parameters and settings for the YouTube upload functionality.
All user-configurable options should be defined here to avoid hardcoding values in the source code.
"""

# Verbosity and Logging Configuration
VERBOSITY_LEVELS = {
    'SILENT': 0,      # No output except critical errors
    'ERROR': 1,       # Only error messages
    'WARNING': 2,     # Warnings and errors
    'INFO': 3,        # General information, warnings, and errors
    'DEBUG': 4,       # Debug information and above
    'VERBOSE': 5      # All possible output including detailed traces
}

# Default verbosity level - can be overridden via command line or environment
DEFAULT_VERBOSITY = 'INFO'

# Color codes for console output
COLORS = {
    'RESET': '\033[0m',
    'RED': '\033[91m',      # Errors
    'YELLOW': '\033[93m',   # Warnings
    'GREEN': '\033[92m',    # Success messages
    'BLUE': '\033[94m',     # Info messages
    'PURPLE': '\033[95m',   # Debug messages
    'CYAN': '\033[96m',     # Verbose messages
    'WHITE': '\033[97m'     # General text
}

# YouTube API Configuration
YOUTUBE_API_SERVICE_NAME = 'youtube'
YOUTUBE_API_VERSION = 'v3'

# OAuth 2.0 Configuration
OAUTH_SCOPE = [
    'https://www.googleapis.com/auth/youtube.upload',
    'https://www.googleapis.com/auth/youtube.readonly'
]
CLIENT_SECRETS_FILE = 'client_secrets.json'  # Path to OAuth credentials file
OAUTH_TOKEN_FILE = 'youtube_oauth_token.json'  # Path to store OAuth tokens

# Upload Configuration
DEFAULT_VIDEO_PRIVACY = 'public'  # Options: 'private', 'public', 'unlisted'
DEFAULT_VIDEO_CATEGORY = '22'      # Category ID for "People & Blogs"

# Video metadata defaults
DEFAULT_VIDEO_TITLE = 'Can you tell how bad I needed this?'
DEFAULT_VIDEO_DESCRIPTION = ''
DEFAULT_VIDEO_TAGS = ['smoking', 'smoking woman', 'cigarette', 'hot']

# File handling configuration
SUPPORTED_VIDEO_FORMATS = ['.mp4', '.avi', '.mov', '.mkv', '.flv', '.wmv', '.webm']
MAX_FILE_SIZE_MB = 128 * 1024  # 128 GB (YouTube's maximum file size)
CHUNK_SIZE = 1024 * 1024  # 1MB chunks for resumable uploads

# Retry configuration
MAX_RETRY_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 6

# Progress reporting
SHOW_UPLOAD_PROGRESS = True
PROGRESS_UPDATE_INTERVAL = 10  # seconds

# Validation settings
VALIDATE_FILE_EXISTS = True
VALIDATE_FILE_FORMAT = True
VALIDATE_FILE_SIZE = True

# Output file paths
LOG_FILE_PATH = 'youtube_upload.log'
UPLOAD_HISTORY_FILE = 'upload_history.json'

# Timeout settings (in seconds)
OAUTH_TIMEOUT = 300        # 5 minutes for OAuth flow
UPLOAD_TIMEOUT = 3600      # 1 hour for video upload
API_REQUEST_TIMEOUT = 30   # 30 seconds for regular API requests

# Channel Selection Configuration
CHANNEL_SELECTION_FILE = 'selected_channel.json'  # File to store selected channel
REMEMBER_CHANNEL_SELECTION = True  # Whether to remember the last selected channel
SHOW_CHANNEL_LIST_ON_AUTH = True   # Show available channels during authentication

# Batch Processing Configuration
DEFAULT_BATCH_DIRECTORY = 'G:\\My Drive\\src\\python\\Youtube_post\\tiktok'  # Default directory to scan for videos
BATCH_RECURSIVE_SCAN = False           # Scan subdirectories recursively
DELETE_AFTER_SUCCESS = True          # Delete video files after successful upload (DANGEROUS!)
BATCH_DELAY_MIN_SECONDS = 500         # Minimum delay between uploads (seconds)
BATCH_DELAY_MAX_SECONDS = 5000        # Maximum delay between uploads (seconds)
SHOW_COUNTDOWN_TIMER = True          # Show countdown timer during delays
BATCH_CONTINUE_ON_FAILURE = True     # Continue batch processing if one upload fails
BATCH_SORT_FILES = True              # Sort files alphabetically before processing
BATCH_SHUFFLE_FILES = False          # Randomly shuffle files before processing (overrides sort)
MAX_BATCH_SIZE = 0                   # Maximum number of files to process (0 = unlimited)
BATCH_LOG_FILE = 'batch_processing.log'  # Log file for batch operations

# Daily Limit Handling Configuration
DAILY_LIMIT_WAIT_HOURS = 6           # Hours to wait when daily upload limit is reached
HANDLE_DAILY_LIMIT_AUTO = True       # Automatically wait and retry when daily limit hit
SHOW_DAILY_LIMIT_COUNTDOWN = True    # Show countdown timer during daily limit wait

# AI Content Generation Configuration
USE_GEMINI_FOR_TITLES = True         # Use Gemini to generate video titles
USE_GEMINI_FOR_DESCRIPTIONS = True   # Use Gemini to generate video descriptions
USE_GEMINI_VISION_ANALYSIS = True    # Use Gemini Vision to analyze video frames for better descriptions
GEMINI_MODEL_NAME = 'gemini-2.5-flash-preview-05-20'     # Gemini text model to use
GEMINI_VISION_MODEL_NAME = 'gemini-2.5-flash'            # Gemini vision model to use
GEMINI_REQUEST_TIMEOUT = 30          # Timeout for Gemini API requests (seconds)
GEMINI_MAX_RETRIES = 3               # Maximum retries for failed Gemini requests
GEMINI_CACHE_RESULTS = True          # Cache Gemini results to avoid re-generating for same filename
GEMINI_CACHE_FILE = 'gemini_cache.json'  # File to store cached Gemini results

# Video Frame Extraction Configuration (for vision analysis)
FRAME_EXTRACTION_ENABLED = True      # Enable frame extraction for vision analysis
FRAME_EXTRACTION_POSITION = 'middle' # Frame position: 'beginning', 'middle', 'end', or frame number
FRAME_EXTRACTION_CLEANUP = True      # Delete extracted frame files after analysis
FRAME_EXTRACTION_FORMAT = 'png'      # Image format for extracted frames
FRAME_EXTRACTION_DIRECTORY = 'temp_frames'  # Directory for temporary frame files
# YouTube Video Uploader with AI Content Generation

A comprehensive Python script for uploading video files to YouTube using the YouTube Data API v3. This tool provides a complete solution with OAuth authentication, **AI-powered content generation**, computer vision analysis, file validation, progress tracking, and robust error handling. **Defaults to batch processing mode** for automated uploads with intelligent video analysis.

## 🚀 Key Features

### 🤖 **AI-Powered Content Generation**
- **Gemini Vision Analysis**: Extracts video frames and analyzes content using Google's Gemini Vision AI
- **Smart Title Generation**: Creates engaging, SEO-friendly titles based on video content
- **Creative Descriptions**: Generates compelling, narrative-style descriptions from visual analysis
- **Optimized API Usage**: Single API call generates both title and description for maximum efficiency
- **Intelligent Caching**: Avoids duplicate AI processing with comprehensive caching system
- **Fallback System**: 4-level fallback ensures uploads never fail due to AI issues

### 🎯 **Advanced Upload Management**
- **OAuth 2.0 Authentication**: Secure authentication with persistent token storage
- **Multi-Channel Support**: List, select, and manage multiple YouTube channels
- **Channel Selection**: Choose which channel to upload to with persistent selection
- **PowerShell Integration**: Dynamic window title updates showing upload progress and channel info
- **Batch Processing**: Process entire directories of videos with automated uploads
- **Smart Delays**: Configurable random delays between uploads (20-200 seconds) with countdown timer
- **Daily Limit Handling**: Automatic detection and waiting for YouTube's daily upload limits
- **File Management**: Option to automatically delete files after successful upload

### 💻 **Technical Excellence**
- **File Validation**: Comprehensive validation of video files (format, size, accessibility)
- **Resumable Uploads**: Handles large files with resumable upload capability
- **Clean Progress Tracking**: Single-line progress updates with real-time upload statistics
- **Error Handling**: Robust error handling with retry logic and detailed logging
- **Verbosity Control**: Configurable logging levels with color-coded output
- **Upload History**: Tracks upload history with success/failure status
- **Defensive Programming**: Extensive validation and error checking throughout
- **Configuration Management**: Centralized configuration with separate secrets management

## Supported Video Formats

- MP4, AVI, MOV, MKV, FLV, WMV, WebM
- Maximum file size: 128 GB (YouTube's limit)
- Automatic MIME type detection

## 📦 Installation

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd Youtube_post
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up Google Cloud credentials** (see [SETUP.md](SETUP.md) for detailed instructions):
   - Create a Google Cloud project
   - Enable YouTube Data API v3
   - Create OAuth 2.0 credentials
   - Download `client_secrets.json`

4. **Configure AI content generation** (optional but recommended):
   - Get a Gemini API key from [Google AI Studio](https://ai.google.dev)
   - Add your API key to `secrets.py`:
     ```python
     GEMINI_API_KEY = 'your-api-key-here'
     ```

## ⚡ Quick Start

1. **Authenticate with YouTube**:
   ```bash
   python youtube_uploader.py --authenticate
   ```

2. **Default batch processing with AI** (processes all videos in configured directory):
   ```bash
   python youtube_uploader.py
   ```
   > 🤖 **AI-Powered**: Automatically generates titles and descriptions for each video using computer vision analysis!

3. **Upload a single video with AI**:
   ```bash
   python youtube_uploader.py path/to/your/video.mp4
   ```
   > 🎯 **Smart Content**: Video frame analyzed by Gemini Vision, then creative title and description generated automatically!

4. **Batch with custom settings**:
   ```bash
   python youtube_uploader.py --delay-min 30 --delay-max 120 --delete-after-upload
   ```

## 🤖 AI Content Generation Workflow

The script features an advanced AI-powered content generation system that creates professional titles and descriptions:

### **Vision-Based Generation** (Most Advanced)
1. **🎬 Frame Extraction**: Extracts key frame from video using OpenCV
2. **👁️ Vision Analysis**: Gemini Vision model analyzes the frame content
3. **✍️ Creative Generation**: Single API call generates both title and description based on visual analysis
4. **💾 Smart Caching**: Results cached to avoid duplicate processing

### **Filename-Based Generation** (Fallback)
1. **📝 Intelligent Processing**: Uses filename context for content generation
2. **🎯 Single API Call**: Optimized workflow generates title and description together
3. **💡 Creative Prompts**: Uses sophisticated prompts for engaging content

### **Fallback System** (Always Works)
- **4-Level Fallback**: Vision → Filename → Individual → Simple defaults
- **Never Fails**: Uploads proceed even if AI is unavailable
- **Error Resilient**: Handles API limits, network issues, safety blocks

### **Example AI Output**
```
Input: "amazing_dance_moves.mp4"
Vision Analysis: "Person performing energetic dance moves in colorful outfit..."

Generated Title: "🔥 Mind-Blowing Dance Moves That Will Leave You Speechless!"
Generated Description: "Get ready to be absolutely mesmerized! This video showcases 
incredible choreography that combines grace, power, and pure artistry. From the first 
beat drop to the final pose, every movement tells a story... #dance #amazing #viral"
```

## 📱 Usage Examples

### Default Batch Processing with AI
```bash
python youtube_uploader.py
# Processes all videos in the configured directory with AI content generation
```

### Single File Upload
```bash
python youtube_uploader.py video.mp4
```

### Upload with Metadata
```bash
python youtube_uploader.py video.mp4 \
  --title "My Awesome Video" \
  --description "This is a description of my video" \
  --tags "python,youtube,api,upload" \
  --privacy public
```

### Show Upload History
```bash
python youtube_uploader.py --history
```

### Clear Authentication
```bash
python youtube_uploader.py --clear-auth
```

### Channel Management

#### List Available Channels
```bash
python youtube_uploader.py --list-channels
```

#### Show Currently Selected Channel
```bash
python youtube_uploader.py --show-channel
```

#### Select Channel by ID
```bash
python youtube_uploader.py --select-channel UC1234567890abcdef
```

#### Select Channel by Index
```bash
python youtube_uploader.py --select-channel-index 2
```

### Batch Processing

#### Process All Videos in Directory
```bash
python youtube_uploader.py --batch ./videos
```

#### Batch with Custom Delays
```bash
python youtube_uploader.py --batch ./videos --delay-min 30 --delay-max 120
```

#### Batch with File Deletion (DANGEROUS!)
```bash
python youtube_uploader.py --batch ./videos --delete-after-upload
```

#### Dry Run (Preview Files Without Uploading)
```bash
python youtube_uploader.py --batch-dry-run ./videos
```

#### Batch with No Countdown Timer
```bash
python youtube_uploader.py --batch ./videos --no-countdown
```

### Debug Mode
```bash
python youtube_uploader.py video.mp4 --verbosity DEBUG
```

## Command Line Options

```
positional arguments:
  file                  Video file to upload

optional arguments:
  -h, --help            show this help message and exit
  --title TITLE, -t TITLE
                        Video title
  --description DESCRIPTION, -d DESCRIPTION
                        Video description
  --tags TAGS           Video tags (comma-separated)
  --privacy {private,public,unlisted}, -p {private,public,unlisted}
                        Video privacy setting (default: private)
  --authenticate, --auth
                        Authenticate with YouTube (without uploading)
  --force-reauth        Force re-authentication
  --clear-auth          Clear stored authentication credentials
  --list-channels       List available YouTube channels
  --select-channel CHANNEL_ID
                        Select channel by ID for uploads
  --select-channel-index INDEX
                        Select channel by index (1-based) from channel list
  --show-channel        Show currently selected channel
  --batch DIRECTORY     Process all video files in the specified directory
  --batch-dry-run DIRECTORY
                        Show what files would be processed without uploading
  --delete-after-upload Delete video files after successful upload (DANGEROUS!)
  --delay-min SECONDS   Minimum delay between uploads in seconds
  --delay-max SECONDS   Maximum delay between uploads in seconds
  --no-countdown        Disable countdown timer during delays
  --continue-on-failure Continue batch processing if an upload fails
  --history             Show upload history
  --verbosity {SILENT,ERROR,WARNING,INFO,DEBUG,VERBOSE}, -v {SILENT,ERROR,WARNING,INFO,DEBUG,VERBOSE}
                        Set verbosity level (default: INFO)
```

## Configuration

The script uses two main configuration files:

- **`config.py`**: General settings (verbosity, defaults, file limits, etc.)
- **`secrets.py`**: OAuth credentials and sensitive information

### Key Configuration Options

- **Verbosity levels**: SILENT, ERROR, WARNING, INFO, DEBUG, VERBOSE
- **Default privacy**: private, public, unlisted
- **Channel selection**: Configure default channel and selection persistence
- **File size limits**: Configurable maximum file size
- **Retry settings**: Number of attempts and delay intervals
- **Progress tracking**: Enable/disable progress updates

### Channel Selection Configuration

You can configure channel selection behavior:

**In `config.py`** (general settings):
```python
# Channel Selection Configuration
REMEMBER_CHANNEL_SELECTION = True      # Remember last selected channel
SHOW_CHANNEL_LIST_ON_AUTH = True       # Show channels during authentication
```

**In `secrets.py`** (channel preference):
```python
# Channel Selection
DEFAULT_CHANNEL_ID = None              # Set to specific channel ID as default
# Example: DEFAULT_CHANNEL_ID = 'UC1234567890abcdef'
```

The selected channel is saved in `selected_channel.json` and will be remembered between sessions if `REMEMBER_CHANNEL_SELECTION` is True.

### Batch Processing Configuration

You can configure batch processing behavior in `config.py`:

```python
# Batch Processing Configuration
DEFAULT_BATCH_DIRECTORY = './videos'     # Default directory to scan
BATCH_RECURSIVE_SCAN = True              # Scan subdirectories
DELETE_AFTER_SUCCESS = False             # Delete files after upload (DANGEROUS!)
BATCH_DELAY_MIN_SECONDS = 20            # Minimum delay between uploads
BATCH_DELAY_MAX_SECONDS = 200           # Maximum delay between uploads  
SHOW_COUNTDOWN_TIMER = True             # Show countdown during delays
BATCH_CONTINUE_ON_FAILURE = True        # Continue if upload fails
BATCH_SORT_FILES = True                 # Sort files alphabetically
MAX_BATCH_SIZE = 0                      # Max files to process (0 = unlimited)

# Daily Limit Handling
DAILY_LIMIT_WAIT_HOURS = 6              # Hours to wait when daily limit reached
HANDLE_DAILY_LIMIT_AUTO = True          # Auto-wait and retry on daily limits
```

### AI Content Generation Configuration

Configure AI-powered content generation in `config.py`:

```python
# AI Content Generation
USE_GEMINI_FOR_TITLES = True            # Enable AI title generation
USE_GEMINI_FOR_DESCRIPTIONS = True      # Enable AI description generation
USE_GEMINI_VISION_ANALYSIS = True       # Enable computer vision analysis
GEMINI_MODEL_NAME = 'gemini-2.5-flash-preview-05-20'  # Text generation model
GEMINI_VISION_MODEL_NAME = 'gemini-2.5-flash'         # Vision analysis model
GEMINI_CACHE_RESULTS = True            # Cache AI results to optimize API usage

# Video Frame Extraction
FRAME_EXTRACTION_ENABLED = True        # Enable frame extraction for vision analysis
FRAME_EXTRACTION_POSITION = 'middle'   # Frame position: 'beginning', 'middle', 'end'
FRAME_EXTRACTION_CLEANUP = True        # Delete temp frames after analysis
```

**In `secrets.py`** (AI API configuration):
```python
# Gemini AI Configuration
GEMINI_API_KEY = 'your-gemini-api-key-here'

# Customizable AI prompts for creative content generation
GEMINI_COMBINED_VISION_PROMPT = """Your custom vision-based prompt..."""
GEMINI_COMBINED_FILENAME_PROMPT = """Your custom filename-based prompt..."""
```

## 💻 PowerShell Integration

The script provides dynamic PowerShell window title updates for enhanced user experience:

### **Title Updates Throughout Process:**
- **Initialization**: `"YT Upload - Initializing..."`
- **After Authentication**: `"YT Upload - [Channel Name]"`
- **During Upload**: `"YT Upload - [Channel Name] - Uploading: [filename]"`
- **Upload Complete**: `"YT Upload - [Channel Name] - Upload Complete!"`
- **Batch Processing**: `"YT Upload - [Channel Name] - Batch Processing"`
- **Batch Complete**: `"YT Upload - [Channel Name] - Batch Complete (15/20)"`

### **Benefits:**
- **Easy Monitoring**: See upload status at a glance in taskbar
- **Multi-tasking Friendly**: Know what's happening without switching windows
- **Progress Tracking**: Batch completion shows success ratio
- **Channel Identification**: Always know which channel you're uploading to

**Important Safety Notes:**
- **File Deletion**: The `--delete-after-upload` option will permanently delete your video files after successful upload. Use with extreme caution!
- **Delays**: Random delays help avoid hitting YouTube's rate limits and appearing like automated spam
- **Dry Run**: Always test with `--batch-dry-run` first to see what files will be processed
- **AI Costs**: Gemini API usage incurs costs - caching helps minimize API calls

## 📁 Project Structure

```
Youtube_post/
├── youtube_uploader.py      # Main script with PowerShell integration
├── config.py                # General configuration including AI settings
├── secrets.py               # OAuth credentials and Gemini API key (keep secure!)
├── requirements.txt         # Python dependencies (includes OpenCV, Gemini AI)
├── utils/                   # Utility modules
│   ├── __init__.py
│   ├── logger.py           # Advanced logging system with color coding
│   ├── auth_manager.py     # OAuth authentication with multi-channel support
│   ├── file_handler.py     # File validation and handling
│   ├── youtube_client.py   # YouTube API client with daily limit handling
│   ├── batch_processor.py  # Batch processing with countdown timers
│   └── gemini_client.py    # AI content generation with vision analysis
├── temp_frames/            # Temporary directory for extracted video frames
├── gemini_cache.json       # AI-generated content cache (auto-created)
├── selected_channel.json   # Channel selection persistence (auto-created)
├── upload_history.json     # Upload history tracking (auto-created)
├── README.md               # This file
├── SETUP.md                # Detailed setup instructions
├── CLAUDE.md               # Development guidelines
└── .gitignore              # Git ignore rules with AI cache exclusions
```

## Security Considerations

- **Never commit `client_secrets.json`** to version control
- **Keep `secrets.py` secure** and don't share it publicly
- **OAuth tokens are stored locally** - protect your system
- **Use private uploads for testing** to avoid accidental public uploads

## Error Handling

The script includes comprehensive error handling for:

- **Authentication failures**: Clear messages and re-authentication options
- **File validation errors**: Detailed validation with specific error messages
- **Network issues**: Retry logic with exponential backoff
- **API quota limits**: Clear error messages and guidance
- **Upload interruptions**: Resumable uploads handle network interruptions

## Logging and Debugging

The script provides detailed logging with configurable verbosity:

- **SILENT**: No output except critical errors
- **ERROR**: Only error messages
- **WARNING**: Warnings and errors
- **INFO**: General information (default)
- **DEBUG**: Debug information with timestamps
- **VERBOSE**: All possible output including API traces

Logs include:
- Color-coded output for better readability
- Timestamps for debugging
- Upload progress tracking
- Detailed error information

## Upload History

The script maintains a history of uploads in `upload_history.json`:

- **Success/failure status** for each upload
- **Video URLs** for successful uploads
- **Upload timestamps** and duration
- **File information** and metadata used

## 📚 Dependencies

### **Core YouTube API**
- `google-api-python-client`: YouTube Data API client
- `google-auth`: Google authentication library
- `google-auth-oauthlib`: OAuth 2.0 flow implementation
- `google-auth-httplib2`: HTTP transport for Google Auth

### **AI Content Generation**
- `google-generativeai`: Gemini AI for content generation and vision analysis
- `opencv-python`: Video frame extraction and computer vision processing

### **System Integration**
- Standard Python libraries for PowerShell integration, file handling, and caching

## Contributing

1. Follow the coding guidelines in `CLAUDE.md`
2. Add comprehensive comments to all code
3. Implement defensive programming practices
4. Update configuration files for new parameters
5. Maintain the logging system for all output

## Troubleshooting

### Common Issues

1. **"Client secrets file not found"**
   - Ensure `client_secrets.json` is in the correct location
   - Check the path in `secrets.py`

2. **"Authentication failed"**
   - Clear stored credentials: `--clear-auth`
   - Re-authenticate: `--authenticate --force-reauth`

3. **"File format not supported"**
   - Check supported formats in `config.py`
   - Verify file is not corrupted

4. **"Quota exceeded"**
   - Check YouTube Data API quota in Google Cloud Console
   - Wait for quota reset (daily limits apply)

5. **"Daily upload limit exceeded"**
   - Script automatically waits 6 hours (configurable)
   - Shows countdown timer during wait
   - Resumes automatically after wait period

### AI-Related Issues

6. **"Gemini AI not available"**
   - Check `GEMINI_API_KEY` in `secrets.py`
   - Verify API key is valid at [Google AI Studio](https://ai.google.dev)
   - Script falls back to filename-based titles/descriptions

7. **"Frame extraction failed"**
   - Ensure OpenCV is installed: `pip install opencv-python`
   - Video file may be corrupted or unsupported format
   - Script falls back to filename-based generation

8. **"Vision analysis blocked by safety policy"**
   - Gemini's safety filters blocked the content
   - Script automatically falls back to filename-based generation
   - No action needed - upload continues normally

9. **"AI generation taking too long"**
   - Check internet connection
   - Gemini API may be experiencing high load
   - Increase `GEMINI_REQUEST_TIMEOUT` in config.py

### Getting Help

- Use `--verbosity DEBUG` for detailed troubleshooting information
- Check `upload_history.json` for previous upload attempts
- Review Google Cloud Console for API usage and errors
- Ensure OAuth consent screen is properly configured

## 🎯 What Makes This Special

This isn't just another YouTube uploader - it's a complete **AI-powered content creation and upload automation system**:

- **🤖 Computer Vision**: Analyzes your video content to understand what it's actually about
- **✍️ Creative AI**: Generates engaging, human-like titles and descriptions that get clicks
- **⚡ Optimized Performance**: Single API calls, intelligent caching, robust error handling
- **🔧 Production Ready**: PowerShell integration, batch processing, daily limit handling
- **🛡️ Never Fails**: 4-level fallback system ensures uploads always succeed

Whether you're uploading one video or processing hundreds, this tool combines the power of AI with rock-solid automation to make your YouTube workflow effortless and professional.

## License

This project is for educational and personal use. Ensure compliance with YouTube's Terms of Service and Google's API Terms of Service when using this script.

## Support

For setup assistance, see [SETUP.md](SETUP.md) for detailed instructions.

For development guidelines, see [CLAUDE.md](CLAUDE.md).

---

**🚀 Ready to revolutionize your YouTube uploads with AI? Get started today!**
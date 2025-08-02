"""
Gemini AI client for generating video metadata.

This module provides functionality for using Google's Gemini AI to generate
YouTube video titles and descriptions based on filenames. It includes caching,
retry logic, and comprehensive error handling.
"""

import os
import json
import time
import hashlib
import tempfile
from typing import Optional, Dict, Any, Tuple
from pathlib import Path

try:
    import google.generativeai as genai
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

from config import (
    USE_GEMINI_FOR_TITLES,
    USE_GEMINI_FOR_DESCRIPTIONS,
    USE_GEMINI_VISION_ANALYSIS,
    GEMINI_MODEL_NAME,
    GEMINI_VISION_MODEL_NAME,
    GEMINI_REQUEST_TIMEOUT,
    GEMINI_MAX_RETRIES,
    GEMINI_CACHE_RESULTS,
    GEMINI_CACHE_FILE,
    FRAME_EXTRACTION_ENABLED,
    FRAME_EXTRACTION_POSITION,
    FRAME_EXTRACTION_CLEANUP,
    FRAME_EXTRACTION_FORMAT,
    FRAME_EXTRACTION_DIRECTORY,
    SUPPORTED_VIDEO_FORMATS
)
from secrets import (
    GEMINI_API_KEY,
    GEMINI_TITLE_PROMPT,
    GEMINI_DESCRIPTION_PROMPT,
    GEMINI_COMBINED_VISION_PROMPT,
    GEMINI_COMBINED_FILENAME_PROMPT
)
from .logger import get_logger


class GeminiClient:
    """
    Client for generating video metadata using Google's Gemini AI.
    
    This class handles AI-powered generation of video titles and descriptions,
    with caching, retry logic, and comprehensive error handling.
    """
    
    def __init__(self):
        """Initialize the Gemini client."""
        self.logger = get_logger()
        self.model = None
        self.vision_model = None
        self.cache = {}
        self.cache_file_path = GEMINI_CACHE_FILE
        
        # Load cache if it exists
        self._load_cache()
        
        # Initialize Gemini if available and configured
        if self._is_available():
            self._initialize_gemini()
        else:
            self.logger.warning("Gemini AI not available - will use fallback methods")
    
    def _is_available(self) -> bool:
        """
        Check if Gemini AI is available and properly configured.
        
        Returns:
            bool: True if Gemini is available, False otherwise
        """
        if not GENAI_AVAILABLE:
            self.logger.debug("google-generativeai package not installed")
            return False
        
        if not GEMINI_API_KEY:
            self.logger.debug("Gemini API key not configured")
            return False
        
        return True
    
    def _initialize_gemini(self) -> bool:
        """
        Initialize the Gemini AI models (text and vision).
        
        Returns:
            bool: True if initialization successful, False otherwise
        """
        try:
            self.logger.debug("Initializing Gemini AI models - Text: {}, Vision: {}", 
                            GEMINI_MODEL_NAME, GEMINI_VISION_MODEL_NAME)
            
            # Configure the API key
            genai.configure(api_key=GEMINI_API_KEY)
            
            # Initialize the text model
            self.model = genai.GenerativeModel(GEMINI_MODEL_NAME)
            
            # Initialize the vision model if vision analysis is enabled
            if USE_GEMINI_VISION_ANALYSIS:
                self.vision_model = genai.GenerativeModel(GEMINI_VISION_MODEL_NAME)
                self.logger.debug("Vision model initialized for frame analysis")
            
            self.logger.debug("Gemini AI initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error("Failed to initialize Gemini AI: {}", str(e))
            self.model = None
            self.vision_model = None
            return False
    
    def _load_cache(self):
        """Load cached Gemini results from file."""
        if not GEMINI_CACHE_RESULTS:
            return
        
        try:
            if os.path.exists(self.cache_file_path):
                with open(self.cache_file_path, 'r', encoding='utf-8') as f:
                    self.cache = json.load(f)
                    self.logger.debug("Loaded {} cached Gemini results", len(self.cache))
            else:
                self.logger.debug("No Gemini cache file found, starting with empty cache")
        except Exception as e:
            self.logger.warning("Failed to load Gemini cache: {}", str(e))
            self.cache = {}
    
    def _save_cache(self):
        """Save cached Gemini results to file."""
        if not GEMINI_CACHE_RESULTS:
            return
        
        try:
            with open(self.cache_file_path, 'w', encoding='utf-8') as f:
                json.dump(self.cache, f, indent=2, ensure_ascii=False)
            self.logger.debug("Saved {} Gemini results to cache", len(self.cache))
        except Exception as e:
            self.logger.warning("Failed to save Gemini cache: {}", str(e))
    
    def _get_cache_key(self, filename: str, content_type: str) -> str:
        """
        Generate a cache key for the given filename and content type.
        
        Args:
            filename (str): Video filename
            content_type (str): Type of content ('title' or 'description')
            
        Returns:
            str: Cache key
        """
        # Create a hash of filename + content type for consistent caching
        cache_input = f"{filename}_{content_type}_{GEMINI_MODEL_NAME}"
        return hashlib.md5(cache_input.encode('utf-8')).hexdigest()
    
    def _get_from_cache(self, filename: str, content_type: str) -> Optional[str]:
        """
        Get cached result for filename and content type.
        
        Args:
            filename (str): Video filename
            content_type (str): Type of content ('title' or 'description')
            
        Returns:
            str: Cached result or None if not found
        """
        if not GEMINI_CACHE_RESULTS:
            return None
        
        cache_key = self._get_cache_key(filename, content_type)
        cached_result = self.cache.get(cache_key)
        
        if cached_result:
            self.logger.debug("Found cached {} for filename: {}", content_type, filename)
            return cached_result.get('content')
        
        return None
    
    def _save_to_cache(self, filename: str, content_type: str, content: str):
        """
        Save result to cache.
        
        Args:
            filename (str): Video filename
            content_type (str): Type of content ('title' or 'description')
            content (str): Generated content to cache
        """
        if not GEMINI_CACHE_RESULTS:
            return
        
        cache_key = self._get_cache_key(filename, content_type)
        self.cache[cache_key] = {
            'filename': filename,
            'content_type': content_type,
            'content': content,
            'timestamp': time.time(),
            'model': GEMINI_MODEL_NAME
        }
        
        # Save cache to file
        self._save_cache()
        self.logger.debug("Cached {} for filename: {}", content_type, filename)
    
    def _make_gemini_request(self, prompt: str, filename: str) -> Optional[str]:
        """
        Make a request to Gemini AI with retry logic.
        
        Args:
            prompt (str): Prompt to send to Gemini
            filename (str): Filename context for debugging
            
        Returns:
            str: Generated content or None if failed
        """
        if not self.model:
            self.logger.error("Gemini model not initialized")
            return None
        
        for attempt in range(GEMINI_MAX_RETRIES):
            try:
                self.logger.debug("Making Gemini request (attempt {} of {}) for: {}", 
                                attempt + 1, GEMINI_MAX_RETRIES, filename)
                
                # Format the prompt with filename
                formatted_prompt = prompt.format(filename=filename)
                
                # Generate content with timeout
                response = self.model.generate_content(
                    formatted_prompt,
                    generation_config=genai.types.GenerationConfig(
                        temperature=0.7,
                        max_output_tokens=200,
                        top_p=0.8,
                        top_k=40
                    )
                )
                
                if response and response.text:
                    content = response.text.strip()
                    self.logger.debug("Gemini request successful for: {}", filename)
                    return content
                else:
                    self.logger.warning("Gemini returned empty response for: {}", filename)
                    
            except genai.types.StopCandidateException as e:
                # Handle safety policy violations specifically
                self.logger.warning("Gemini content blocked by safety policy for {}: {}", 
                                  filename, e.args[0].finish_reason if e.args else "Safety policy violation")
                # Don't retry for safety policy violations - use fallback instead
                return None
                    
            except Exception as e:
                self.logger.warning("Gemini request failed (attempt {} of {}) for {}: {}", 
                                  attempt + 1, GEMINI_MAX_RETRIES, filename, str(e))
                
                if attempt < GEMINI_MAX_RETRIES - 1:
                    # Wait before retry with exponential backoff
                    wait_time = (2 ** attempt) * 2  # 2, 4, 8 seconds
                    self.logger.debug("Waiting {} seconds before retry...", wait_time)
                    time.sleep(wait_time)
        
        self.logger.error("All Gemini requests failed for: {}", filename)
        return None
    
    def _generate_fallback_title(self, filename: str) -> str:
        """
        Generate a fallback title when Gemini is not available.
        
        Args:
            filename (str): Video filename
            
        Returns:
            str: Fallback title
        """
        # Remove extension and clean up filename
        title = Path(filename).stem
        
        # Replace underscores and hyphens with spaces
        title = title.replace('_', ' ').replace('-', ' ')
        
        # Capitalize words
        title = ' '.join(word.capitalize() for word in title.split())
        
        self.logger.debug("Generated fallback title for {}: {}", filename, title)
        return title
    
    def _generate_fallback_description(self, filename: str) -> str:
        """
        Generate a fallback description when Gemini is not available.
        
        Args:
            filename (str): Video filename
            
        Returns:
            str: Fallback description
        """
        title = self._generate_fallback_title(filename)
        description = f"Check out this video: {title}\n\n#video #content #youtube"
        
        self.logger.debug("Generated fallback description for {}: {}", filename, description)
        return description
    
    def _is_video_file(self, file_path: str) -> bool:
        """
        Check if file is a video file based on extension.
        
        Args:
            file_path (str): Path to file
            
        Returns:
            bool: True if file is a video file
        """
        file_ext = Path(file_path).suffix.lower()
        return file_ext in SUPPORTED_VIDEO_FORMATS
    
    def _get_frame_number(self, video_path: str, position: str) -> int:
        """
        Calculate frame number based on position setting.
        
        Args:
            video_path (str): Path to video file
            position (str): Position setting ('beginning', 'middle', 'end', or frame number)
            
        Returns:
            int: Frame number to extract
        """
        if not CV2_AVAILABLE:
            self.logger.warning("OpenCV not available, using frame 0")
            return 0
        
        try:
            # Get video properties
            vidcap = cv2.VideoCapture(video_path)
            if not vidcap.isOpened():
                self.logger.warning("Cannot open video for frame counting, using frame 0")
                return 0
            
            total_frames = int(vidcap.get(cv2.CAP_PROP_FRAME_COUNT))
            vidcap.release()
            
            if isinstance(position, int) or (isinstance(position, str) and position.isdigit()):
                # Specific frame number
                frame_num = int(position)
                return min(frame_num, total_frames - 1)
            elif position == 'beginning':
                return 0
            elif position == 'end':
                return max(0, total_frames - 1)
            else:  # 'middle' or default
                return total_frames // 2
                
        except Exception as e:
            self.logger.warning("Error calculating frame number: {}", str(e))
            return 0
    
    def _extract_video_frame(self, video_path: str, output_path: str) -> bool:
        """
        Extract a frame from video file using OpenCV (based on your sample).
        
        Args:
            video_path (str): Path to video file
            output_path (str): Path where to save extracted frame
            
        Returns:
            bool: True if extraction successful, False otherwise
        """
        if not CV2_AVAILABLE:
            self.logger.error("OpenCV not available for frame extraction")
            return False
        
        try:
            # Validate video file exists
            if not os.path.exists(video_path):
                raise FileNotFoundError(f"Video file not found at '{video_path}'")

            self.logger.debug("Opening video file for frame extraction: {}", video_path)
            vidcap = cv2.VideoCapture(video_path)
            if not vidcap.isOpened():
                raise IOError("Could not open video file")

            # Calculate frame number to extract
            frame_number = self._get_frame_number(video_path, FRAME_EXTRACTION_POSITION)
            self.logger.debug("Extracting frame {} from video", frame_number)
            
            # Set frame position and read
            vidcap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
            success, image = vidcap.read()
            vidcap.release()

            if not success:
                raise ValueError(f"Could not read frame {frame_number} from the video")

            # Save the frame
            cv2.imwrite(output_path, image)
            self.logger.debug("Successfully extracted and saved frame {} as '{}'", frame_number, output_path)
            return True

        except Exception as e:
            self.logger.error("Error during video frame extraction: {}", str(e))
            return False
    
    def _analyze_frame_with_vision(self, image_path: str) -> Optional[str]:
        """
        Analyze extracted frame using Gemini Vision model (based on your sample).
        
        Args:
            image_path (str): Path to extracted frame image
            
        Returns:
            str: Image description or None if failed
        """
        if not self.vision_model:
            self.logger.error("Vision model not initialized")
            return None
        
        try:
            self.logger.debug("Analyzing frame with Gemini Vision: {}", image_path)
            
            # Prepare image for Gemini (based on your sample)
            image_for_gemini = {
                'mime_type': f'image/{FRAME_EXTRACTION_FORMAT}',
                'data': open(image_path, 'rb').read()
            }
            
            # Send to Gemini Vision for description
            response = self.vision_model.generate_content([
                "Describe what you see in this image.", 
                image_for_gemini
            ])
            
            if response and response.text:
                description = response.text.strip()
                self.logger.debug("Vision analysis successful: {} characters", len(description))
                return description
            else:
                self.logger.warning("Vision model returned empty response")
                return None
                
        except genai.types.StopCandidateException as e:
            self.logger.warning("Vision analysis blocked by safety policy: {}", 
                              e.args[0].finish_reason if e.args else "Safety policy violation")
            return None
        except Exception as e:
            self.logger.error("Error during vision analysis: {}", str(e))
            return None
    
    def _generate_description_from_vision(self, vision_description: str, filename: str) -> Optional[str]:
        """
        Generate YouTube description from vision analysis using text model (based on your sample).
        
        Args:
            vision_description (str): Description from vision analysis
            filename (str): Original filename for context
            
        Returns:
            str: Generated description or None if failed
        """
        if not self.model:
            self.logger.error("Text model not initialized")
            return None
        
        try:
            self.logger.debug("Generating description from vision analysis for: {}", filename)
            
            # Use the creative prompt from your sample
            prompt = (
                "You are a creative first-year female college student writing a YouTube video description. "
                "Write an engaging, narrative story based on the following description of a video frame. "
                "The description should be exciting, friendly. no need to mention anything about you just base the story on the frame description"
                f"\n\nDescription: {vision_description}"
            )
            
            # Generate description using text model
            response = self.model.generate_content(prompt)
            
            if response and response.text:
                description = response.text.strip()
                self.logger.debug("Vision-based description generated: {} characters", len(description))
                return description
            else:
                self.logger.warning("Text model returned empty response for vision-based description")
                return None
                
        except genai.types.StopCandidateException as e:
            self.logger.warning("Vision-based description blocked by safety policy: {}", 
                              e.args[0].finish_reason if e.args else "Safety policy violation")
            return None
        except Exception as e:
            self.logger.error("Error generating vision-based description: {}", str(e))
            return None
    
    def _parse_combined_response(self, response_text: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Parse combined title+description response from Gemini.
        
        Args:
            response_text (str): Raw response from Gemini
            
        Returns:
            tuple: (title, description) or (None, None) if parsing failed
        """
        try:
            lines = response_text.strip().split('\n')
            title = None
            description_lines = []
            
            # Find title line
            for i, line in enumerate(lines):
                if line.startswith('TITLE:'):
                    title = line.replace('TITLE:', '').strip()
                    break
            
            # Find description lines
            description_started = False
            for line in lines:
                if line.startswith('DESCRIPTION:'):
                    description_lines.append(line.replace('DESCRIPTION:', '').strip())
                    description_started = True
                elif description_started and line.strip():
                    description_lines.append(line.strip())
            
            description = '\n'.join(description_lines).strip() if description_lines else None
            
            # Validate results
            if title and len(title) > 100:
                title = title[:97] + "..."
                self.logger.warning("Title truncated to 100 characters")
            
            if description and len(description) > 5000:
                description = description[:4997] + "..."
                self.logger.warning("Description truncated to 5000 characters")
            
            self.logger.debug("Parsed combined response - Title: {} chars, Description: {} chars", 
                            len(title) if title else 0, len(description) if description else 0)
            
            return title, description
            
        except Exception as e:
            self.logger.error("Error parsing combined response: {}", str(e))
            return None, None
    
    def _generate_combined_from_vision(self, vision_description: str, filename: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Generate both title and description from vision analysis in a single API call.
        
        Args:
            vision_description (str): Description from vision analysis
            filename (str): Original filename for context
            
        Returns:
            tuple: (title, description) or (None, None) if failed
        """
        if not self.model:
            self.logger.error("Text model not initialized")
            return None, None
        
        try:
            self.logger.debug("Generating combined title+description from vision analysis for: {}", filename)
            
            # Use the combined vision prompt
            prompt = GEMINI_COMBINED_VISION_PROMPT.format(
                vision_description=vision_description,
                filename=filename
            )
            
            # Generate combined content using text model
            response = self.model.generate_content(prompt)
            
            if response and response.text:
                title, description = self._parse_combined_response(response.text)
                
                if title and description:
                    self.logger.success("Generated combined vision-based content for {}: Title ({} chars), Description ({} chars)", 
                                      filename, len(title), len(description))
                    return title, description
                else:
                    self.logger.warning("Failed to parse combined vision-based response")
                    return None, None
            else:
                self.logger.warning("Text model returned empty response for combined vision-based generation")
                return None, None
                
        except genai.types.StopCandidateException as e:
            self.logger.warning("Combined vision-based generation blocked by safety policy: {}", 
                              e.args[0].finish_reason if e.args else "Safety policy violation")
            return None, None
        except Exception as e:
            self.logger.error("Error generating combined vision-based content: {}", str(e))
            return None, None
    
    def _generate_combined_from_filename(self, filename: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Generate both title and description from filename in a single API call.
        
        Args:
            filename (str): Video filename
            
        Returns:
            tuple: (title, description) or (None, None) if failed
        """
        if not self.model:
            self.logger.error("Text model not initialized")
            return None, None
        
        try:
            self.logger.debug("Generating combined title+description from filename for: {}", filename)
            
            # Use the combined filename prompt
            prompt = GEMINI_COMBINED_FILENAME_PROMPT.format(filename=filename)
            
            # Generate combined content using text model
            response = self.model.generate_content(prompt)
            
            if response and response.text:
                title, description = self._parse_combined_response(response.text)
                
                if title and description:
                    self.logger.success("Generated combined filename-based content for {}: Title ({} chars), Description ({} chars)", 
                                      filename, len(title), len(description))
                    return title, description
                else:
                    self.logger.warning("Failed to parse combined filename-based response")
                    return None, None
            else:
                self.logger.warning("Text model returned empty response for combined filename-based generation")
                return None, None
                
        except genai.types.StopCandidateException as e:
            self.logger.warning("Combined filename-based generation blocked by safety policy: {}", 
                              e.args[0].finish_reason if e.args else "Safety policy violation")
            return None, None
        except Exception as e:
            self.logger.error("Error generating combined filename-based content: {}", str(e))
            return None, None
    
    def generate_title(self, filename: str) -> str:
        """
        Generate a title for the video using Gemini AI or fallback.
        
        Args:
            filename (str): Video filename
            
        Returns:
            str: Generated title
        """
        # Check if Gemini is enabled for titles
        if not USE_GEMINI_FOR_TITLES:
            self.logger.debug("Gemini titles disabled, using fallback for: {}", filename)
            return self._generate_fallback_title(filename)
        
        # Check cache first
        cached_title = self._get_from_cache(filename, 'title')
        if cached_title:
            return cached_title
        
        # Try to generate with Gemini
        if self._is_available() and self.model:
            generated_title = self._make_gemini_request(GEMINI_TITLE_PROMPT, filename)
            
            if generated_title:
                # Clean up the generated title
                generated_title = generated_title.strip()
                
                # Ensure it's not too long (YouTube limit is 100 characters)
                if len(generated_title) > 100:
                    generated_title = generated_title[:97] + "..."
                
                # Cache the result
                self._save_to_cache(filename, 'title', generated_title)
                
                self.logger.info("Generated title for {}: {}", filename, generated_title)
                return generated_title
        
        # Fall back to filename-based title
        self.logger.debug("Using fallback title generation for: {}", filename)
        fallback_title = self._generate_fallback_title(filename)
        return fallback_title
    
    def generate_description(self, filename: str, video_path: Optional[str] = None) -> str:
        """
        Generate a description for the video using Gemini AI with optional vision analysis.
        
        This method implements the workflow from your sample:
        1. If video_path provided and vision enabled: extract frame, analyze with vision, generate description
        2. Otherwise: use filename-based generation or fallback
        
        Args:
            filename (str): Video filename
            video_path (str, optional): Full path to video file for vision analysis
            
        Returns:
            str: Generated description
        """
        # Check if Gemini is enabled for descriptions
        if not USE_GEMINI_FOR_DESCRIPTIONS:
            self.logger.debug("Gemini descriptions disabled, using fallback for: {}", filename)
            return self._generate_fallback_description(filename)
        
        # Check cache first
        cache_key_suffix = 'vision_description' if (video_path and USE_GEMINI_VISION_ANALYSIS) else 'description'
        cached_description = self._get_from_cache(filename, cache_key_suffix)
        if cached_description:
            return cached_description
        
        # Try vision-based generation if video path provided and vision enabled
        if (video_path and USE_GEMINI_VISION_ANALYSIS and FRAME_EXTRACTION_ENABLED 
            and self._is_video_file(video_path) and self._is_available() 
            and self.vision_model and CV2_AVAILABLE):
            
            self.logger.info("Attempting vision-based description generation for: {}", filename)
            
            # Create temp directory for frame extraction
            temp_dir = Path(FRAME_EXTRACTION_DIRECTORY)
            temp_dir.mkdir(exist_ok=True)
            
            # Generate unique filename for extracted frame
            frame_filename = f"frame_{hashlib.md5(video_path.encode()).hexdigest()}.{FRAME_EXTRACTION_FORMAT}"
            frame_path = temp_dir / frame_filename
            
            try:
                # Step 1: Extract frame from video (your sample Part 1)
                if self._extract_video_frame(video_path, str(frame_path)):
                    
                    # Step 2: Analyze frame with vision model (your sample Part 2)
                    vision_description = self._analyze_frame_with_vision(str(frame_path))
                    
                    if vision_description:
                        # Step 3: Generate YouTube description from vision analysis (your sample Part 3)
                        final_description = self._generate_description_from_vision(vision_description, filename)
                        
                        if final_description:
                            # Clean up and validate the generated description
                            final_description = final_description.strip()
                            
                            # Ensure it's not too long (YouTube limit is 5000 characters)
                            if len(final_description) > 5000:
                                final_description = final_description[:4997] + "..."
                            
                            # Cache the result
                            self._save_to_cache(filename, cache_key_suffix, final_description)
                            
                            self.logger.success("Generated vision-based description for {}: {} characters", 
                                              filename, len(final_description))
                            return final_description
                        else:
                            self.logger.warning("Vision-based description generation failed, falling back to filename-based")
                    else:
                        self.logger.warning("Frame analysis failed, falling back to filename-based generation")
                else:
                    self.logger.warning("Frame extraction failed, falling back to filename-based generation")
                    
            finally:
                # Clean up extracted frame if configured
                if FRAME_EXTRACTION_CLEANUP and frame_path.exists():
                    try:
                        frame_path.unlink()
                        self.logger.debug("Cleaned up extracted frame: {}", frame_path)
                    except Exception as e:
                        self.logger.warning("Failed to clean up frame file: {}", str(e))
        
        # Fall back to filename-based generation if vision failed or not available
        if self._is_available() and self.model:
            generated_description = self._make_gemini_request(GEMINI_DESCRIPTION_PROMPT, filename)
            
            if generated_description:
                # Clean up the generated description
                generated_description = generated_description.strip()
                
                # Ensure it's not too long (YouTube limit is 5000 characters)
                if len(generated_description) > 5000:
                    generated_description = generated_description[:4997] + "..."
                
                # Cache the result
                self._save_to_cache(filename, 'description', generated_description)
                
                self.logger.info("Generated filename-based description for {}: {} characters", 
                               filename, len(generated_description))
                return generated_description
        
        # Final fallback to simple description
        self.logger.debug("Using fallback description generation for: {}", filename)
        fallback_description = self._generate_fallback_description(filename)
        return fallback_description
    
    def generate_metadata(self, filename: str, video_path: Optional[str] = None) -> Tuple[str, str]:
        """
        Generate both title and description for a video in a single optimized workflow.
        
        This is the primary method that handles the complete optimized generation process:
        1. Vision-based generation (single API call for both title + description)
        2. Filename-based generation (single API call for both title + description)  
        3. Individual fallbacks for each
        
        Args:
            filename (str): Video filename
            video_path (str, optional): Full path to video file for vision analysis
            
        Returns:
            tuple: (title, description)
        """
        self.logger.info("Starting optimized metadata generation for: {}", filename)
        
        # Check if AI generation is enabled
        if not (USE_GEMINI_FOR_TITLES or USE_GEMINI_FOR_DESCRIPTIONS):
            self.logger.debug("AI generation disabled, using fallbacks")
            title = self._generate_fallback_title(filename)
            description = self._generate_fallback_description(filename)
            return title, description
        
        # Try vision-based generation first (single API call for both title + description)
        if (video_path and USE_GEMINI_VISION_ANALYSIS and FRAME_EXTRACTION_ENABLED 
            and self._is_video_file(video_path) and self._is_available() 
            and self.vision_model and CV2_AVAILABLE):
            
            # Check cache for combined vision-based content
            cache_key_vision = 'combined_vision_metadata'
            cached_content = self._get_from_cache(filename, cache_key_vision)
            if cached_content:
                # Parse cached combined content
                try:
                    title, description = cached_content.split('|||SEPARATOR|||', 1)
                    self.logger.info("Using cached vision-based metadata for: {}", filename)
                    return title, description
                except:
                    self.logger.warning("Failed to parse cached vision metadata, regenerating")
            
            self.logger.info("Attempting vision-based metadata generation for: {}", filename)
            
            # Create temp directory for frame extraction
            temp_dir = Path(FRAME_EXTRACTION_DIRECTORY)
            temp_dir.mkdir(exist_ok=True)
            
            # Generate unique filename for extracted frame
            frame_filename = f"frame_{hashlib.md5(video_path.encode()).hexdigest()}.{FRAME_EXTRACTION_FORMAT}"
            frame_path = temp_dir / frame_filename
            
            try:
                # Step 1: Extract frame from video
                if self._extract_video_frame(video_path, str(frame_path)):
                    
                    # Step 2: Analyze frame with vision model
                    vision_description = self._analyze_frame_with_vision(str(frame_path))
                    
                    if vision_description:
                        # Step 3: Generate BOTH title and description from vision analysis (SINGLE API CALL)
                        ai_title, ai_description = self._generate_combined_from_vision(vision_description, filename)
                        
                        if ai_title and ai_description:
                            # Cache the combined result
                            combined_content = f"{ai_title}|||SEPARATOR|||{ai_description}"
                            self._save_to_cache(filename, cache_key_vision, combined_content)
                            
                            self.logger.success("VISION-BASED: Generated optimized metadata with single API call!")
                            return ai_title, ai_description
                        else:
                            self.logger.warning("Combined vision-based generation failed, falling back to filename-based")
                    else:
                        self.logger.warning("Frame analysis failed, falling back to filename-based generation")
                else:
                    self.logger.warning("Frame extraction failed, falling back to filename-based generation")
                    
            finally:
                # Clean up extracted frame if configured
                if FRAME_EXTRACTION_CLEANUP and frame_path.exists():
                    try:
                        frame_path.unlink()
                        self.logger.debug("Cleaned up extracted frame: {}", frame_path)
                    except Exception as e:
                        self.logger.warning("Failed to clean up frame file: {}", str(e))
        
        # Fall back to filename-based generation (single API call for both title + description)
        if self._is_available() and self.model:
            # Check cache for combined filename-based content
            cache_key_filename = 'combined_filename_metadata'
            cached_content = self._get_from_cache(filename, cache_key_filename)
            if cached_content:
                # Parse cached combined content
                try:
                    title, description = cached_content.split('|||SEPARATOR|||', 1)
                    self.logger.info("Using cached filename-based metadata for: {}", filename)
                    return title, description
                except:
                    self.logger.warning("Failed to parse cached filename metadata, regenerating")
            
            # Generate both title and description in single API call
            ai_title, ai_description = self._generate_combined_from_filename(filename)
            
            if ai_title and ai_description:
                # Cache the combined result
                combined_content = f"{ai_title}|||SEPARATOR|||{ai_description}"
                self._save_to_cache(filename, cache_key_filename, combined_content)
                
                self.logger.success("FILENAME-BASED: Generated optimized metadata with single API call!")
                return ai_title, ai_description
            else:
                self.logger.warning("Combined filename-based generation failed, using individual fallbacks")
        
        # Individual fallbacks if combined generation failed
        title = self.generate_title(filename) if USE_GEMINI_FOR_TITLES else self._generate_fallback_title(filename)
        description = self.generate_description(filename, video_path) if USE_GEMINI_FOR_DESCRIPTIONS else self._generate_fallback_description(filename)
        
        self.logger.info("FALLBACK: Used individual generation methods")
        return title, description
    
    def clear_cache(self) -> bool:
        """
        Clear the Gemini cache.
        
        Returns:
            bool: True if successful
        """
        try:
            self.cache = {}
            if os.path.exists(self.cache_file_path):
                os.remove(self.cache_file_path)
            self.logger.info("Gemini cache cleared successfully")
            return True
        except Exception as e:
            self.logger.error("Failed to clear Gemini cache: {}", str(e))
            return False
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the cache.
        
        Returns:
            dict: Cache statistics
        """
        title_count = sum(1 for entry in self.cache.values() if entry.get('content_type') == 'title')
        description_count = sum(1 for entry in self.cache.values() if entry.get('content_type') == 'description')
        
        return {
            'total_entries': len(self.cache),
            'title_entries': title_count,
            'description_entries': description_count,
            'cache_file_exists': os.path.exists(self.cache_file_path),
            'gemini_available': self._is_available(),
            'model_initialized': self.model is not None
        }
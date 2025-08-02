"""
OAuth authentication manager for YouTube API access.

This module handles OAuth 2.0 authentication flow for YouTube Data API,
including token storage, refresh, and validation. It provides a secure
way to authenticate users and maintain persistent authentication sessions.
"""

import os
import json
import pickle
from typing import Optional, Dict, Any
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config import (
    OAUTH_SCOPE, CLIENT_SECRETS_FILE, OAUTH_TOKEN_FILE, OAUTH_TIMEOUT,
    CHANNEL_SELECTION_FILE, REMEMBER_CHANNEL_SELECTION,
    SHOW_CHANNEL_LIST_ON_AUTH
)
from secrets import CLIENT_SECRETS_JSON_PATH, OAUTH_TOKEN_STORAGE_PATH, DEFAULT_CHANNEL_ID
from .logger import get_logger


class AuthManager:
    """
    Manages OAuth 2.0 authentication for YouTube API access.
    
    This class handles the complete OAuth flow including initial authentication,
    token storage, refresh, and validation. It provides a simple interface
    for obtaining authenticated credentials for API access.
    """
    
    def __init__(self, client_secrets_path: Optional[str] = None, token_storage_path: Optional[str] = None):
        """
        Initialize the authentication manager.
        
        Args:
            client_secrets_path (str, optional): Path to client secrets JSON file
            token_storage_path (str, optional): Path to store OAuth tokens
        """
        self.logger = get_logger()
        
        # Use provided paths or fall back to configuration
        self.client_secrets_path = client_secrets_path or CLIENT_SECRETS_JSON_PATH
        self.token_storage_path = token_storage_path or OAUTH_TOKEN_STORAGE_PATH
        
        # OAuth configuration
        self.scopes = OAUTH_SCOPE
        self.credentials: Optional[Credentials] = None
        
        # Channel management
        self.available_channels: Optional[list] = None
        self.selected_channel_id: Optional[str] = None
        self.channel_selection_path = CHANNEL_SELECTION_FILE
        
        # Load previously selected channel if configuration allows
        if REMEMBER_CHANNEL_SELECTION:
            self._load_selected_channel()
        
        self.logger.debug("AuthManager initialized with client_secrets: {}, token_storage: {}", 
                         self.client_secrets_path, self.token_storage_path)
    
    def _validate_client_secrets_file(self) -> bool:
        """
        Validate that the client secrets file exists and is readable.
        
        Returns:
            bool: True if file is valid, False otherwise
        """
        if not os.path.exists(self.client_secrets_path):
            self.logger.error("Client secrets file not found: {}", self.client_secrets_path)
            self.logger.error("Please download OAuth credentials from Google Cloud Console")
            return False
        
        try:
            with open(self.client_secrets_path, 'r') as f:
                secrets_data = json.load(f)
                
            # Validate required fields in client secrets
            if 'installed' not in secrets_data and 'web' not in secrets_data:
                self.logger.error("Invalid client secrets file format")
                return False
                
            self.logger.debug("Client secrets file validation successful")
            return True
            
        except json.JSONDecodeError as e:
            self.logger.error("Client secrets file is not valid JSON: {}", str(e))
            return False
        except Exception as e:
            self.logger.error("Error reading client secrets file: {}", str(e))
            return False
    
    def _load_stored_credentials(self) -> Optional[Credentials]:
        """
        Load previously stored OAuth credentials from file.
        
        Returns:
            Credentials: Loaded credentials or None if not found/invalid
        """
        if not os.path.exists(self.token_storage_path):
            self.logger.debug("No stored credentials found at: {}", self.token_storage_path)
            return None
        
        try:
            # Try loading as JSON first (newer format)
            with open(self.token_storage_path, 'r') as f:
                creds_data = json.load(f)
                credentials = Credentials.from_authorized_user_info(creds_data, self.scopes)
                self.logger.debug("Successfully loaded JSON credentials from storage")
                return credentials
                
        except (json.JSONDecodeError, ValueError):
            # Fallback to pickle format (legacy)
            try:
                with open(self.token_storage_path, 'rb') as f:
                    credentials = pickle.load(f)
                    self.logger.debug("Successfully loaded pickled credentials from storage")
                    return credentials
            except Exception as e:
                self.logger.warning("Failed to load credentials from storage: {}", str(e))
                return None
        
        except Exception as e:
            self.logger.error("Error loading stored credentials: {}", str(e))
            return None
    
    def _save_credentials(self, credentials: Credentials) -> bool:
        """
        Save OAuth credentials to persistent storage.
        
        Args:
            credentials (Credentials): Credentials to save
            
        Returns:
            bool: True if save successful, False otherwise
        """
        try:
            # Save as JSON (preferred format)
            creds_data = {
                'token': credentials.token,
                'refresh_token': credentials.refresh_token,
                'token_uri': credentials.token_uri,
                'client_id': credentials.client_id,
                'client_secret': credentials.client_secret,
                'scopes': credentials.scopes
            }
            
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.token_storage_path) if os.path.dirname(self.token_storage_path) else '.', exist_ok=True)
            
            with open(self.token_storage_path, 'w') as f:
                json.dump(creds_data, f, indent=2)
            
            self.logger.debug("Credentials saved successfully to: {}", self.token_storage_path)
            return True
            
        except Exception as e:
            self.logger.error("Failed to save credentials: {}", str(e))
            return False
    
    def _refresh_credentials(self, credentials: Credentials) -> bool:
        """
        Refresh expired OAuth credentials.
        
        Args:
            credentials (Credentials): Credentials to refresh
            
        Returns:
            bool: True if refresh successful, False otherwise
        """
        try:
            self.logger.debug("Attempting to refresh expired credentials")
            credentials.refresh(Request())
            
            # Save refreshed credentials
            if self._save_credentials(credentials):
                self.logger.debug("Credentials refreshed and saved successfully")
                return True
            else:
                self.logger.error("Failed to save refreshed credentials")
                return False
                
        except Exception as e:
            self.logger.error("Failed to refresh credentials: {}", str(e))
            return False
    
    def _perform_oauth_flow(self) -> Optional[Credentials]:
        """
        Perform the OAuth 2.0 authorization flow to get new credentials.
        
        Returns:
            Credentials: New credentials or None if flow failed
        """
        try:
            self.logger.info("Starting OAuth 2.0 authorization flow")
            self.logger.info("A web browser will open for authentication")
            
            # Create the OAuth flow
            flow = InstalledAppFlow.from_client_secrets_file(
                self.client_secrets_path, 
                self.scopes
            )
            
            # Run the OAuth flow
            # This will open a web browser for user authentication
            credentials = flow.run_local_server(
                port=0,  # Use any available port
                timeout_seconds=OAUTH_TIMEOUT,
                open_browser=True
            )
            
            self.logger.success("OAuth authorization completed successfully")
            
            # Save the credentials for future use
            if self._save_credentials(credentials):
                self.logger.success("Credentials saved for future use")
            else:
                self.logger.warning("Failed to save credentials - will need to re-authenticate next time")
            
            return credentials
            
        except Exception as e:
            self.logger.error("OAuth authorization flow failed: {}", str(e))
            return None
    
    def get_authenticated_credentials(self, force_reauth: bool = False) -> Optional[Credentials]:
        """
        Get valid authenticated credentials for YouTube API access.
        
        This method handles the complete authentication process:
        1. Load stored credentials if available
        2. Refresh credentials if expired
        3. Perform OAuth flow if no valid credentials exist
        
        Args:
            force_reauth (bool): Force re-authentication even if valid credentials exist
            
        Returns:
            Credentials: Valid credentials or None if authentication failed
        """
        # Validate client secrets file exists
        if not self._validate_client_secrets_file():
            return None
        
        # Force re-authentication if requested
        if force_reauth:
            self.logger.info("Forcing re-authentication as requested")
            self.credentials = None
        else:
            # Try to load stored credentials
            self.credentials = self._load_stored_credentials()
        
        # Check if we have valid credentials
        if self.credentials and self.credentials.valid:
            self.logger.debug("Using existing valid credentials")
            return self.credentials
        
        # Try to refresh expired credentials
        if self.credentials and self.credentials.expired and self.credentials.refresh_token:
            self.logger.debug("Credentials expired, attempting refresh")
            if self._refresh_credentials(self.credentials):
                return self.credentials
            else:
                self.logger.warning("Failed to refresh credentials, will re-authenticate")
        
        # Perform OAuth flow to get new credentials
        self.logger.info("No valid credentials found, starting authentication process")
        self.credentials = self._perform_oauth_flow()
        
        if self.credentials:
            self.logger.success("Authentication successful")
            return self.credentials
        else:
            self.logger.error("Authentication failed")
            return None
    
    def revoke_credentials(self) -> bool:
        """
        Revoke stored credentials and delete the token file.
        
        Returns:
            bool: True if revocation successful, False otherwise
        """
        try:
            # Revoke the credentials with Google if possible
            if self.credentials and hasattr(self.credentials, 'revoke'):
                try:
                    self.credentials.revoke(Request())
                    self.logger.debug("Credentials revoked with Google")
                except Exception as e:
                    self.logger.warning("Failed to revoke credentials with Google: {}", str(e))
            
            # Remove stored token file
            if os.path.exists(self.token_storage_path):
                os.remove(self.token_storage_path)
                self.logger.debug("Token file removed: {}", self.token_storage_path)
            
            # Clear in-memory credentials
            self.credentials = None
            
            self.logger.success("Credentials revoked successfully")
            return True
            
        except Exception as e:
            self.logger.error("Failed to revoke credentials: {}", str(e))
            return False
    
    def is_authenticated(self) -> bool:
        """
        Check if we currently have valid authenticated credentials.
        
        Returns:
            bool: True if authenticated, False otherwise
        """
        return self.credentials is not None and self.credentials.valid
    
    def get_user_info(self) -> Optional[Dict[str, Any]]:
        """
        Get basic information about the authenticated user.
        
        Returns:
            dict: User information or None if not available
        """
        if not self.is_authenticated():
            self.logger.warning("Cannot get user info - not authenticated")
            return None
        
        try:
            # Build YouTube service to get user info
            service = build('youtube', 'v3', credentials=self.credentials)
            
            # Get channel information for the authenticated user
            request = service.channels().list(
                part='snippet,statistics',
                mine=True
            )
            
            response = request.execute()
            
            if 'items' in response and len(response['items']) > 0:
                channel = response['items'][0]
                user_info = {
                    'channel_id': channel['id'],
                    'channel_title': channel['snippet']['title'],
                    'description': channel['snippet'].get('description', ''),
                    'subscriber_count': channel['statistics'].get('subscriberCount', 'N/A'),
                    'video_count': channel['statistics'].get('videoCount', 'N/A'),
                    'view_count': channel['statistics'].get('viewCount', 'N/A')
                }
                
                self.logger.debug("Retrieved user info for channel: {}", user_info['channel_title'])
                return user_info
            else:
                self.logger.warning("No channel information found for authenticated user")
                return None
                
        except HttpError as e:
            self.logger.error("YouTube API error getting user info: {}", str(e))
            return None
        except Exception as e:
            self.logger.error("Error getting user info: {}", str(e))
            return None
    
    def _load_selected_channel(self) -> Optional[str]:
        """
        Load previously selected channel from storage.
        
        Returns:
            str: Channel ID or None if not found
        """
        try:
            if os.path.exists(self.channel_selection_path):
                with open(self.channel_selection_path, 'r') as f:
                    data = json.load(f)
                    self.selected_channel_id = data.get('selected_channel_id')
                    self.logger.debug("Loaded selected channel: {}", self.selected_channel_id)
                    return self.selected_channel_id
        except Exception as e:
            self.logger.warning("Failed to load selected channel: {}", str(e))
        return None
    
    def _save_selected_channel(self, channel_id: str) -> bool:
        """
        Save selected channel to storage.
        
        Args:
            channel_id (str): Channel ID to save
            
        Returns:
            bool: True if save successful
        """
        try:
            data = {
                'selected_channel_id': channel_id,
                'saved_at': json.dumps(None, default=str)  # Will be timestamp
            }
            
            # Import datetime here to avoid circular imports
            import datetime
            data['saved_at'] = datetime.datetime.now().isoformat()
            
            with open(self.channel_selection_path, 'w') as f:
                json.dump(data, f, indent=2)
            
            self.selected_channel_id = channel_id
            self.logger.debug("Saved selected channel: {}", channel_id)
            return True
            
        except Exception as e:
            self.logger.error("Failed to save selected channel: {}", str(e))
            return False
    
    def get_available_channels(self, force_refresh: bool = False) -> Optional[list]:
        """
        Get list of all channels available to the authenticated user.
        
        Args:
            force_refresh (bool): Force refresh of channel list
            
        Returns:
            list: List of channel information dictionaries
        """
        if not self.is_authenticated():
            self.logger.warning("Cannot get channels - not authenticated")
            return None
        
        # Return cached channels if available and not forcing refresh
        if self.available_channels and not force_refresh:
            return self.available_channels
        
        try:
            self.logger.debug("Fetching available channels from YouTube API")
            
            # Build YouTube service
            service = build('youtube', 'v3', credentials=self.credentials)
            
            # Get all channels for the authenticated user
            request = service.channels().list(
                part='snippet,statistics,brandingSettings',
                mine=True,
                maxResults=50  # YouTube typically has much fewer channels per user
            )
            
            response = request.execute()
            
            if 'items' in response and len(response['items']) > 0:
                channels = []
                
                for item in response['items']:
                    channel_info = {
                        'channel_id': item['id'],
                        'title': item['snippet']['title'],
                        'description': item['snippet'].get('description', ''),
                        'custom_url': item['snippet'].get('customUrl', ''),
                        'published_at': item['snippet']['publishedAt'],
                        'thumbnail_url': item['snippet']['thumbnails'].get('default', {}).get('url', ''),
                        'subscriber_count': item['statistics'].get('subscriberCount', '0'),
                        'video_count': item['statistics'].get('videoCount', '0'),
                        'view_count': item['statistics'].get('viewCount', '0'),
                        'is_linked': item.get('brandingSettings', {}).get('channel', {}).get('unsubscribedTrailer') is not None
                    }
                    channels.append(channel_info)
                
                self.available_channels = channels
                self.logger.debug("Found {} available channels", len(channels))
                
                # If we don't have a selected channel, use the default logic
                if not self.selected_channel_id:
                    if DEFAULT_CHANNEL_ID:
                        # Check if the configured default exists
                        for channel in channels:
                            if channel['channel_id'] == DEFAULT_CHANNEL_ID:
                                self.selected_channel_id = DEFAULT_CHANNEL_ID
                                self.logger.debug("Using configured default channel: {}", DEFAULT_CHANNEL_ID)
                                break
                    
                    # If no default configured or default not found, use first channel
                    if not self.selected_channel_id and channels:
                        self.selected_channel_id = channels[0]['channel_id']
                        self.logger.debug("Using first available channel as default: {}", self.selected_channel_id)
                
                return channels
            else:
                self.logger.warning("No channels found for authenticated user")
                return []
                
        except HttpError as e:
            self.logger.error("YouTube API error getting channels: {}", str(e))
            return None
        except Exception as e:
            self.logger.error("Error getting channels: {}", str(e))
            return None
    
    def list_channels(self, show_details: bool = True) -> bool:
        """
        Display list of available channels to the user.
        
        Args:
            show_details (bool): Whether to show detailed channel information
            
        Returns:
            bool: True if channels were listed successfully
        """
        channels = self.get_available_channels()
        
        if not channels:
            self.logger.error("No channels available or failed to fetch channels")
            return False
        
        self.logger.info("Available YouTube channels:")
        self.logger.info("-" * 60)
        
        for i, channel in enumerate(channels, 1):
            # Mark the currently selected channel
            marker = " [SELECTED]" if channel['channel_id'] == self.selected_channel_id else ""
            
            self.logger.info("{}. {}{}", i, channel['title'], marker)
            self.logger.info("   Channel ID: {}", channel['channel_id'])
            
            if show_details:
                self.logger.info("   Subscribers: {}", channel['subscriber_count'])
                self.logger.info("   Videos: {}", channel['video_count'])
                if channel['custom_url']:
                    self.logger.info("   URL: https://youtube.com/{}", channel['custom_url'])
                self.logger.info("")  # Empty line for spacing
        
        return True
    
    def select_channel(self, channel_id: str) -> bool:
        """
        Select a specific channel for uploads.
        
        Args:
            channel_id (str): Channel ID to select
            
        Returns:
            bool: True if selection successful
        """
        channels = self.get_available_channels()
        
        if not channels:
            self.logger.error("No channels available")
            return False
        
        # Validate that the channel ID exists
        for channel in channels:
            if channel['channel_id'] == channel_id:
                self.selected_channel_id = channel_id
                
                # Save selection if configured to remember
                if REMEMBER_CHANNEL_SELECTION:
                    self._save_selected_channel(channel_id)
                
                self.logger.success("Selected channel: {} ({})", channel['title'], channel_id)
                return True
        
        self.logger.error("Channel ID not found: {}", channel_id)
        return False
    
    def select_channel_by_index(self, index: int) -> bool:
        """
        Select a channel by its index in the available channels list.
        
        Args:
            index (int): 1-based index of the channel to select
            
        Returns:
            bool: True if selection successful
        """
        channels = self.get_available_channels()
        
        if not channels:
            self.logger.error("No channels available")
            return False
        
        # Convert to 0-based index and validate
        zero_based_index = index - 1
        if zero_based_index < 0 or zero_based_index >= len(channels):
            self.logger.error("Invalid channel index: {}. Available channels: 1-{}", index, len(channels))
            return False
        
        selected_channel = channels[zero_based_index]
        return self.select_channel(selected_channel['channel_id'])
    
    def get_selected_channel(self) -> Optional[Dict[str, Any]]:
        """
        Get information about the currently selected channel.
        
        Returns:
            dict: Selected channel information or None if not selected
        """
        if not self.selected_channel_id:
            return None
        
        channels = self.get_available_channels()
        if not channels:
            return None
        
        # Find the selected channel in the available channels
        for channel in channels:
            if channel['channel_id'] == self.selected_channel_id:
                return channel
        
        # Selected channel not found in available channels (shouldn't happen)
        self.logger.warning("Selected channel ID not found in available channels: {}", self.selected_channel_id)
        return None
    
    def get_selected_channel_id(self) -> Optional[str]:
        """
        Get the currently selected channel ID.
        
        Returns:
            str: Selected channel ID or None if not selected
        """
        return self.selected_channel_id
    
    def clear_channel_selection(self) -> bool:
        """
        Clear the selected channel and remove stored selection.
        
        Returns:
            bool: True if successful
        """
        try:
            self.selected_channel_id = None
            
            # Remove stored selection file
            if os.path.exists(self.channel_selection_path):
                os.remove(self.channel_selection_path)
                self.logger.debug("Channel selection file removed")
            
            self.logger.success("Channel selection cleared")
            return True
            
        except Exception as e:
            self.logger.error("Error clearing channel selection: {}", str(e))
            return False
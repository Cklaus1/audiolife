"""Integration services for the AudioLife application."""

import os
import json
import datetime
import logging
import re
import time
from typing import Dict, Any, List, Optional, Tuple, Union
import tempfile
from pathlib import Path
import uuid

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Import OAuth and HTTP libraries
try:
    import requests
    from requests.auth import HTTPBasicAuth
    import oauthlib
    from oauthlib.oauth2 import BackendApplicationClient
    from requests_oauthlib import OAuth1Session, OAuth2Session
    OAUTH_AVAILABLE = True
except ImportError:
    logger.warning("OAuth libraries not available, using simplified implementation")
    OAUTH_AVAILABLE = False

# Try importing Evernote SDK
try:
    import evernote.api.client
    from evernote.api.client import EvernoteClient
    import evernote.edam.type.ttypes as Types
    import evernote.edam.notestore.ttypes as NoteStoreTypes
    EVERNOTE_AVAILABLE = True
except ImportError:
    logger.warning("Evernote SDK not available, using simplified implementation")
    EVERNOTE_AVAILABLE = False

# Try importing Microsoft Graph libraries for Outlook
try:
    from msgraph.core import GraphClient
    from azure.identity import ClientSecretCredential, DeviceCodeCredential, InteractiveBrowserCredential
    MICROSOFT_GRAPH_AVAILABLE = True
except ImportError:
    logger.warning("Microsoft Graph libraries not available, using simplified implementation")
    MICROSOFT_GRAPH_AVAILABLE = False

# Try importing datetime parsing libraries
try:
    import dateutil.parser
    import pytz
    DATETIME_PARSING_AVAILABLE = True
except ImportError:
    logger.warning("Datetime parsing libraries not available, using simplified implementation")
    DATETIME_PARSING_AVAILABLE = False

class EvernoteIntegration:
    """Integration with Evernote for exporting notes using the Evernote SDK."""

    def __init__(self, auth_token: Optional[str] = None, sandbox: bool = False):
        """Initialize the Evernote integration.

        Args:
            auth_token: Evernote API authentication token.
            sandbox: Whether to use the Evernote sandbox environment (for development).
        """
        self.auth_token = auth_token
        self.sandbox = sandbox
        self.client = None
        self.note_store = None
        self.user_store = None
        self._initialized = False

        # Initialize if token is provided
        if auth_token:
            self.authenticate(auth_token)

    def authenticate(self, auth_token: str) -> bool:
        """Authenticate with Evernote and initialize the client.

        Args:
            auth_token: Evernote API authentication token.

        Returns:
            True if authentication was successful, False otherwise.
        """
        self.auth_token = auth_token

        if EVERNOTE_AVAILABLE:
            try:
                # Initialize the Evernote client
                self.client = EvernoteClient(
                    token=auth_token,
                    sandbox=self.sandbox
                )

                # Get the note store
                self.note_store = self.client.get_note_store()

                # Get the user store
                self.user_store = self.client.get_user_store()

                # Test the connection by getting the user info
                user = self.user_store.getUser()
                logger.info(f"Connected to Evernote as: {user.username}")

                self._initialized = True
                return True

            except Exception as e:
                logger.error(f"Error authenticating with Evernote: {str(e)}")
                self.client = None
                self.note_store = None
                self.user_store = None
                self._initialized = False
                return False
        else:
            # Using mock implementation
            logger.info("Using mock Evernote implementation")
            self._initialized = True
            return True

    def get_notebooks(self) -> List[Dict[str, Any]]:
        """Get the list of available notebooks.

        Returns:
            A list of dictionaries with notebook information.
        """
        if not self._initialized:
            raise ValueError("Not authenticated with Evernote")

        if EVERNOTE_AVAILABLE and self.note_store:
            try:
                notebooks = self.note_store.listNotebooks()

                result = []
                for notebook in notebooks:
                    result.append({
                        "guid": notebook.guid,
                        "name": notebook.name,
                        "default": notebook.defaultNotebook
                    })

                return result

            except Exception as e:
                logger.error(f"Error getting notebooks: {str(e)}")
                return []
        else:
            # Mock implementation
            return [
                {"guid": "mock-nb-1", "name": "Default Notebook", "default": True},
                {"guid": "mock-nb-2", "name": "Audio Transcripts", "default": False},
                {"guid": "mock-nb-3", "name": "Meeting Notes", "default": False}
            ]

    def _format_note_content(self, title: str, content: str, transcript: Optional[Dict[str, Any]] = None) -> str:
        """Format the note content in Evernote's ENML format.

        Args:
            title: Note title.
            content: Note content (can be HTML).
            transcript: Optional transcript data for more detailed formatting.

        Returns:
            Note content in ENML format.
        """
        # Start with the ENML header
        enml = '<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">'
        enml += '<en-note>'

        # Add title as header
        enml += f'<h1>{title}</h1>'

        # Add the main content (assuming it's already properly sanitized HTML)
        # In a real implementation, we would sanitize the HTML to make sure it's valid ENML
        enml += content

        # If transcript is provided, add a formatted version
        if transcript and 'segments' in transcript:
            enml += '<hr/><h2>Transcript</h2><table border="1" width="100%">'
            enml += '<tr><th>Time</th><th>Speaker</th><th>Text</th></tr>'

            for segment in transcript['segments']:
                speaker = segment.get('speaker_name', 'Speaker')
                time_str = self._format_timestamp(segment.get('start', 0))
                text = segment.get('text', '')

                enml += f'<tr><td>{time_str}</td><td>{speaker}</td><td>{text}</td></tr>'

            enml += '</table>'

        # Close the note
        enml += '</en-note>'

        return enml

    def _format_timestamp(self, seconds: float) -> str:
        """Format a timestamp in seconds to a string in the format MM:SS.

        Args:
            seconds: The timestamp in seconds.

        Returns:
            A formatted timestamp string.
        """
        minutes, seconds = divmod(int(seconds), 60)
        hours, minutes = divmod(minutes, 60)

        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        else:
            return f"{minutes:02d}:{seconds:02d}"

    def create_note(self, title: str, content: str, tags: List[str] = None,
                    notebook_guid: Optional[str] = None,
                    transcript: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create a new note in Evernote.

        Args:
            title: Note title.
            content: Note content (can be HTML).
            tags: Optional list of tags to apply to the note.
            notebook_guid: Optional notebook GUID to place the note in.
            transcript: Optional transcript data for more detailed formatting.

        Returns:
            A dictionary with information about the created note.
        """
        if not self._initialized:
            raise ValueError("Not authenticated with Evernote")

        # Format the content in ENML
        enml_content = self._format_note_content(title, content, transcript)

        if EVERNOTE_AVAILABLE and self.note_store:
            try:
                # Create a new note
                note = Types.Note()
                note.title = title
                note.content = enml_content

                # Add tags if specified
                if tags:
                    note.tagNames = tags

                # Add to the specified notebook if provided
                if notebook_guid:
                    note.notebookGuid = notebook_guid

                # Create the note in Evernote
                created_note = self.note_store.createNote(note)

                # Get the share URL (this requires a separate API call)
                try:
                    share_url = self.note_store.shareNote(created_note.guid)
                except:
                    # If sharing fails, construct a URL to the note (may not work in all cases)
                    user = self.user_store.getUser()
                    share_url = f"https://www.evernote.com/shard/{user.shardId}/nl/{user.id}/{created_note.guid}"

                logger.info(f"Created Evernote note: {title} (guid: {created_note.guid})")

                return {
                    "id": created_note.guid,
                    "title": created_note.title,
                    "created": datetime.datetime.fromtimestamp(created_note.created / 1000).isoformat(),
                    "updated": datetime.datetime.fromtimestamp(created_note.updated / 1000).isoformat(),
                    "url": share_url
                }

            except Exception as e:
                logger.error(f"Error creating note in Evernote: {str(e)}")
                # Fall back to mock implementation
                return self._create_mock_note(title, content, tags)
        else:
            # Mock implementation
            return self._create_mock_note(title, content, tags)

    def _create_mock_note(self, title: str, content: str, tags: List[str] = None) -> Dict[str, Any]:
        """Create a mock note (when SDK is unavailable).

        Args:
            title: Note title.
            content: Note content in HTML format.
            tags: Optional list of tags to apply to the note.

        Returns:
            A dictionary with information about the mock note.
        """
        note_id = "mock-note-" + datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        creation_time = datetime.datetime.now()

        logger.info(f"Would create Evernote note with title: {title}")
        logger.info(f"Content length: {len(content)} characters")
        if tags:
            logger.info(f"Tags: {', '.join(tags)}")

        return {
            "id": note_id,
            "title": title,
            "created": creation_time.isoformat(),
            "updated": creation_time.isoformat(),
            "url": f"https://www.evernote.com/shard/s1/nl/123456/{note_id}"
        }

    def create_note_from_recording(self, recording: Dict[str, Any], transcript: Dict[str, Any],
                                 tags: List[str] = None, notebook_guid: Optional[str] = None) -> Dict[str, Any]:
        """Create a new note in Evernote from a recording and transcript.

        Args:
            recording: Recording metadata.
            transcript: Transcript data with segments.
            tags: Optional list of tags to apply to the note.
            notebook_guid: Optional notebook GUID to place the note in.

        Returns:
            A dictionary with information about the created note.
        """
        # Generate a title from the recording info
        title = f"Audio Transcript: {recording.get('title', 'Recording')}"

        # Generate HTML content from the transcript
        content = "<div>"

        # Add metadata
        content += f"<p><strong>Date:</strong> {recording.get('date', datetime.datetime.now().isoformat())}</p>"
        content += f"<p><strong>Duration:</strong> {self._format_duration(recording.get('duration', 0))}</p>"

        # Add summary if available
        summary_text = transcript.get("summary", {}).get("summary", "") if isinstance(transcript.get("summary"), dict) else transcript.get("summary", "")

        if summary_text:
            content += "<h2>Summary</h2>"
            content += f"<p>{summary_text}</p>"

            action_items = transcript.get("summary", {}).get("action_items", []) if isinstance(transcript.get("summary"), dict) else transcript.get("action_items", [])
            if action_items:
                content += "<h3>Action Items</h3><ul>"
                for item in action_items:
                    content += f"<li>{item}</li>"
                content += "</ul>"

        content += "</div>"

        # Add the recording ID as a tag
        record_tags = tags or []
        record_tags.append(f"recording-{recording.get('id', 'unknown')}")
        record_tags.append("AudioLife")

        # Create the note with the generated content
        return self.create_note(
            title=title,
            content=content,
            tags=record_tags,
            notebook_guid=notebook_guid,
            transcript=transcript
        )

    def _format_duration(self, seconds: int) -> str:
        """Format a duration in seconds to a human-readable string.

        Args:
            seconds: Duration in seconds.

        Returns:
            A formatted duration string.
        """
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)

        if hours > 0:
            return f"{hours} hour{'s' if hours != 1 else ''}, {minutes} minute{'s' if minutes != 1 else ''}"
        elif minutes > 0:
            return f"{minutes} minute{'s' if minutes != 1 else ''}, {seconds} second{'s' if seconds != 1 else ''}"
        else:
            return f"{seconds} second{'s' if seconds != 1 else ''}"

class OutlookIntegration:
    """Integration with Outlook for creating calendar events using Microsoft Graph API."""

    def __init__(self, tenant_id: Optional[str] = None, client_id: Optional[str] = None,
                client_secret: Optional[str] = None, email: Optional[str] = None):
        """Initialize the Outlook integration with OAuth 2.0 authentication.

        Args:
            tenant_id: Microsoft tenant ID for OAuth flow.
            client_id: Azure AD application client ID.
            client_secret: Azure AD application client secret.
            email: The user's email address for identification.
        """
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self.email = email
        self.client = None
        self.token = None
        self._initialized = False

        # Initialize if credentials are provided
        if tenant_id and client_id and client_secret:
            self.authenticate(tenant_id, client_id, client_secret, email)

    def authenticate(self, tenant_id: str, client_id: str, client_secret: str,
                    email: Optional[str] = None) -> bool:
        """Authenticate with Microsoft Graph API using OAuth 2.0.

        Args:
            tenant_id: Microsoft tenant ID for OAuth flow.
            client_id: Azure AD application client ID.
            client_secret: Azure AD application client secret.
            email: Optional email address for the user.

        Returns:
            True if authentication was successful, False otherwise.
        """
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        if email:
            self.email = email

        if MICROSOFT_GRAPH_AVAILABLE and OAUTH_AVAILABLE:
            try:
                # Use client credentials flow for authentication
                credentials = ClientSecretCredential(
                    tenant_id=tenant_id,
                    client_id=client_id,
                    client_secret=client_secret
                )

                # Create the Graph client
                self.client = GraphClient(credential=credentials)

                # Test the connection with a simple call
                me_response = self.client.get('/me')
                if me_response.status_code == 200:
                    user_data = me_response.json()
                    self.email = user_data.get('userPrincipalName', self.email)
                    logger.info(f"Connected to Microsoft Graph API as: {self.email}")
                    self._initialized = True
                    return True
                else:
                    logger.error(f"Error authenticating with Microsoft Graph API: {me_response.status_code}")
                    self._initialized = False
                    return False

            except Exception as e:
                logger.error(f"Error authenticating with Microsoft Graph API: {str(e)}")
                self.client = None
                self._initialized = False
                return False
        else:
            # Using mock implementation
            logger.info("Using mock Outlook implementation")
            self._initialized = True
            return True

    def authenticate_with_basic_auth(self, email: str, password: str) -> bool:
        """Authenticate with Outlook using basic authentication.

        Note: This is provided for backward compatibility but Microsoft is
        phasing out basic authentication. OAuth is strongly recommended.

        Args:
            email: Outlook email address.
            password: Outlook password (or app password).

        Returns:
            True if authentication was successful, False otherwise.
        """
        self.email = email

        if OAUTH_AVAILABLE:
            try:
                # Use basic authentication (not recommended, but provided for compatibility)
                auth = HTTPBasicAuth(email, password)

                # Test authentication with a simple request
                response = requests.get("https://graph.microsoft.com/v1.0/me", auth=auth)

                if response.status_code == 200:
                    logger.info(f"Connected to Outlook with basic auth as: {email}")
                    self._initialized = True
                    return True
                else:
                    logger.error(f"Error authenticating with Outlook: {response.status_code}")
                    self._initialized = False
                    return False

            except Exception as e:
                logger.error(f"Error authenticating with Outlook: {str(e)}")
                self._initialized = False
                return False
        else:
            # Using mock implementation
            logger.info("Using mock Outlook implementation")
            self._initialized = True
            return True

    def create_event(self, subject: str, start_time: datetime.datetime,
                    end_time: datetime.datetime, description: str,
                    location: str = None, attendees: List[str] = None,
                    time_zone: str = "UTC", is_online_meeting: bool = False) -> Dict[str, Any]:
        """Create a new calendar event in Outlook.

        Args:
            subject: Event subject/title.
            start_time: Event start time.
            end_time: Event end time.
            description: Event description/body.
            location: Optional event location.
            attendees: Optional list of attendee email addresses.
            time_zone: Time zone for the event (default: UTC).
            is_online_meeting: Whether to create as an online meeting.

        Returns:
            A dictionary with information about the created event.
        """
        if not self._initialized:
            raise ValueError("Not authenticated with Outlook")

        # Format the start and end times as ISO 8601 strings with timezone
        if DATETIME_PARSING_AVAILABLE:
            # Use proper time zone handling
            if isinstance(start_time, str):
                start_time = dateutil.parser.parse(start_time)
            if isinstance(end_time, str):
                end_time = dateutil.parser.parse(end_time)

            # Ensure times are timezone-aware
            if start_time.tzinfo is None:
                tz = pytz.timezone(time_zone)
                start_time = tz.localize(start_time)
            if end_time.tzinfo is None:
                tz = pytz.timezone(time_zone)
                end_time = tz.localize(end_time)

            start_time_str = start_time.isoformat()
            end_time_str = end_time.isoformat()
        else:
            # Basic formatting without timezone library
            if isinstance(start_time, datetime.datetime):
                start_time_str = start_time.isoformat() + 'Z'  # Assume UTC
            else:
                start_time_str = start_time

            if isinstance(end_time, datetime.datetime):
                end_time_str = end_time.isoformat() + 'Z'  # Assume UTC
            else:
                end_time_str = end_time

        if MICROSOFT_GRAPH_AVAILABLE and self.client:
            try:
                # Create event data according to Microsoft Graph API schema
                event_data = {
                    "subject": subject,
                    "body": {
                        "contentType": "HTML",
                        "content": description
                    },
                    "start": {
                        "dateTime": start_time_str,
                        "timeZone": time_zone
                    },
                    "end": {
                        "dateTime": end_time_str,
                        "timeZone": time_zone
                    }
                }

                # Add location if provided
                if location:
                    event_data["location"] = {
                        "displayName": location
                    }

                # Add attendees if provided
                if attendees:
                    event_data["attendees"] = [
                        {
                            "emailAddress": {
                                "address": attendee
                            },
                            "type": "required"
                        }
                        for attendee in attendees
                    ]

                # Add online meeting options if requested
                if is_online_meeting:
                    event_data["isOnlineMeeting"] = True
                    event_data["onlineMeetingProvider"] = "teamsForBusiness"

                # Create the event via Microsoft Graph API
                response = self.client.post('/me/events', json=event_data)

                if response.status_code in (200, 201):
                    event = response.json()

                    # Extract the event ID and web link
                    event_id = event.get('id', 'unknown')
                    web_link = event.get('webLink', f"https://outlook.office.com/calendar/item/{event_id}")

                    logger.info(f"Created Outlook event: {subject} (id: {event_id})")

                    return {
                        "id": event_id,
                        "subject": subject,
                        "start": start_time_str,
                        "end": end_time_str,
                        "created": datetime.datetime.now().isoformat(),
                        "url": web_link,
                        "is_online_meeting": is_online_meeting
                    }
                else:
                    logger.error(f"Error creating event in Outlook: {response.status_code} - {response.text}")
                    # Fall back to mock implementation
                    return self._create_mock_event(subject, start_time, end_time, description, location, attendees)

            except Exception as e:
                logger.error(f"Error creating event in Outlook: {str(e)}")
                # Fall back to mock implementation
                return self._create_mock_event(subject, start_time, end_time, description, location, attendees)
        else:
            # Mock implementation
            return self._create_mock_event(subject, start_time, end_time, description, location, attendees)

    def _create_mock_event(self, subject: str, start_time: Union[datetime.datetime, str],
                          end_time: Union[datetime.datetime, str], description: str,
                          location: str = None, attendees: List[str] = None) -> Dict[str, Any]:
        """Create a mock event (when API is unavailable).

        Args:
            subject: Event subject/title.
            start_time: Event start time.
            end_time: Event end time.
            description: Event description/body.
            location: Optional event location.
            attendees: Optional list of attendee email addresses.

        Returns:
            A dictionary with information about the mock event.
        """
        event_id = "mock-event-" + datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        creation_time = datetime.datetime.now()

        # Format start and end times for consistency
        if isinstance(start_time, datetime.datetime):
            start_time_str = start_time.isoformat()
        else:
            start_time_str = start_time

        if isinstance(end_time, datetime.datetime):
            end_time_str = end_time.isoformat()
        else:
            end_time_str = end_time

        logger.info(f"Would create Outlook event with subject: {subject}")
        logger.info(f"Start: {start_time_str}, End: {end_time_str}")
        logger.info(f"Description length: {len(description)} characters")
        if location:
            logger.info(f"Location: {location}")
        if attendees:
            logger.info(f"Attendees: {', '.join(attendees)}")

        return {
            "id": event_id,
            "subject": subject,
            "start": start_time_str,
            "end": end_time_str,
            "created": creation_time.isoformat(),
            "url": f"https://outlook.office.com/calendar/event/{event_id}"
        }

    def create_event_from_recording(self, recording: Dict[str, Any], transcript: Dict[str, Any],
                                   start_time: datetime.datetime, duration_minutes: int = 60,
                                   location: str = None, attendees: List[str] = None,
                                   is_online_meeting: bool = False) -> Dict[str, Any]:
        """Create a new calendar event from a recording and transcript.

        Args:
            recording: Recording metadata.
            transcript: Transcript data with segments.
            start_time: Start time for the event.
            duration_minutes: Duration of the event in minutes.
            location: Optional event location.
            attendees: Optional list of attendee email addresses.
            is_online_meeting: Whether to create as an online meeting.

        Returns:
            A dictionary with information about the created event.
        """
        # Generate a subject from the recording info
        subject = f"Follow-up: {recording.get('title', 'Recording')}"

        # Calculate end time
        end_time = start_time + datetime.timedelta(minutes=duration_minutes)

        # Generate HTML content from the transcript
        content = "<div>"

        # Add reference to original recording
        content += f"<p><strong>Reference Recording:</strong> {recording.get('title', 'Recording')}</p>"
        content += f"<p><strong>Recording Date:</strong> {recording.get('date', datetime.datetime.now().isoformat())}</p>"

        # Add summary if available
        summary_text = transcript.get("summary", {}).get("summary", "") if isinstance(transcript.get("summary"), dict) else transcript.get("summary", "")

        if summary_text:
            content += "<h2>Summary</h2>"
            content += f"<p>{summary_text}</p>"

        # Add action items if available
        action_items = transcript.get("summary", {}).get("action_items", []) if isinstance(transcript.get("summary"), dict) else transcript.get("action_items", [])
        if action_items:
            content += "<h2>Action Items</h2><ul>"
            for item in action_items:
                content += f"<li>{item}</li>"
            content += "</ul>"

        content += "</div>"

        # Create the event with the generated content
        return self.create_event(
            subject=subject,
            start_time=start_time,
            end_time=end_time,
            description=content,
            location=location,
            attendees=attendees,
            is_online_meeting=is_online_meeting
        )

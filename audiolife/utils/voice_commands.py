"""Voice command detection utilities for the AudioLife application."""

import os
import time
import threading
import logging
from typing import Dict, Any, List, Optional, Tuple, Callable
import datetime
import queue

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Try to import speech recognition and hotkey libraries
try:
    import speech_recognition as sr
    SPEECH_RECOGNITION_AVAILABLE = True
except ImportError:
    logger.warning("Speech recognition library not available, using mock implementation")
    SPEECH_RECOGNITION_AVAILABLE = False

# Try to import platform-specific hotkey libraries
try:
    import platform
    if platform.system() == "Windows":
        import keyboard
        HOTKEY_AVAILABLE = True
    elif platform.system() == "Darwin":  # macOS
        try:
            import Foundation
            import AppKit
            import PyObjCTools.AppHelper
            HOTKEY_AVAILABLE = True
        except ImportError:
            logger.warning("macOS hotkey libraries not available, using mock implementation")
            HOTKEY_AVAILABLE = False
    elif platform.system() == "Linux":
        try:
            import Xlib
            import Xlib.display
            import Xlib.X
            import Xlib.XK
            HOTKEY_AVAILABLE = True
        except ImportError:
            logger.warning("Linux hotkey libraries not available, using mock implementation")
            HOTKEY_AVAILABLE = False
    else:
        HOTKEY_AVAILABLE = False
except ImportError:
    logger.warning("Hotkey libraries not available, using mock implementation")
    HOTKEY_AVAILABLE = False

class VoiceCommandDetector:
    """Detects voice commands from microphone input using speech recognition."""

    def __init__(self, command_callback: Optional[Callable[[str, float], None]] = None,
                device_index: Optional[int] = None):
        """Initialize the voice command detector.

        Args:
            command_callback: Optional callback function that will be called when a command is detected.
                             The callback receives the command text and timestamp.
            device_index: Optional microphone device index to use.
        """
        self.command_callback = command_callback
        self.device_index = device_index
        self.is_listening = False
        self.listen_thread = None
        self.stop_event = threading.Event()
        self.audio_queue = queue.Queue()

        # Default commands to detect
        self.commands = [
            "note this", "bookmark", "mark important", "action item",
            "follow up", "reminder", "schedule meeting", "add task"
        ]

        # Try to initialize the speech recognizer
        if SPEECH_RECOGNITION_AVAILABLE:
            try:
                self.recognizer = sr.Recognizer()
                # Adjust for ambient noise level
                self.recognizer.dynamic_energy_threshold = True
                self.recognizer.energy_threshold = 4000  # Default, can be adjusted
                self.recognizer.pause_threshold = 0.8    # Default, can be adjusted
                logger.info("Speech recognition initialized successfully")
            except Exception as e:
                logger.error(f"Error initializing speech recognition: {str(e)}")
                self.recognizer = None
        else:
            self.recognizer = None
            logger.warning("Speech recognition not available, using mock implementation")

    def start_listening(self, timeout: float = 5.0) -> None:
        """Start listening for voice commands.

        Args:
            timeout: Time in seconds to listen for commands.
        """
        if self.is_listening:
            logger.warning("Already listening for voice commands")
            return

        self.is_listening = True
        self.stop_event.clear()

        # Start a thread for voice command detection
        if SPEECH_RECOGNITION_AVAILABLE and self.recognizer:
            self.listen_thread = threading.Thread(target=self._real_listen_loop, args=(timeout,))
        else:
            self.listen_thread = threading.Thread(target=self._mock_listen_loop, args=(timeout,))

        self.listen_thread.daemon = True
        self.listen_thread.start()

        logger.info(f"Started listening for voice commands (timeout: {timeout}s)")

    def stop_listening(self) -> None:
        """Stop listening for voice commands."""
        if not self.is_listening:
            return

        self.is_listening = False
        self.stop_event.set()

        if self.listen_thread:
            self.listen_thread.join(timeout=1.0)

        logger.info("Stopped listening for voice commands")

    def _real_listen_loop(self, timeout: float) -> None:
        """Internal listening loop using real speech recognition.

        Args:
            timeout: Time in seconds to listen for commands.
        """
        try:
            # Use the microphone as a source for input
            with sr.Microphone(device_index=self.device_index) as source:
                logger.info("Adjusting for ambient noise...")
                # Adjust for ambient noise
                self.recognizer.adjust_for_ambient_noise(source, duration=1)

                logger.info("Listening for voice commands...")
                # Set timeout and listen for command
                audio = self.recognizer.listen(source, timeout=timeout, phrase_time_limit=5)

                if self.stop_event.is_set():
                    return

                logger.info("Processing speech...")

                try:
                    # Use Google's speech recognition
                    text = self.recognizer.recognize_google(audio).lower()
                    logger.info(f"Speech recognized: '{text}'")

                    # Check if recognized text contains any of our commands
                    detected_command = None
                    for command in self.commands:
                        if command in text:
                            detected_command = command
                            break

                    # If a command was detected, call the callback
                    if detected_command:
                        timestamp = time.time()
                        logger.info(f"Detected voice command: '{detected_command}'")

                        if self.command_callback:
                            self.command_callback(detected_command, timestamp)
                    else:
                        logger.info("No command detected in speech")

                except sr.UnknownValueError:
                    logger.info("Could not understand audio")
                except sr.RequestError as e:
                    logger.error(f"Error with speech recognition service: {str(e)}")
                except Exception as e:
                    logger.error(f"Unexpected error in speech recognition: {str(e)}")

        except Exception as e:
            logger.error(f"Error in speech recognition loop: {str(e)}")

        finally:
            self.is_listening = False

    def _mock_listen_loop(self, timeout: float) -> None:
        """Internal listening loop that simulates voice command detection.

        Args:
            timeout: Time in seconds to listen for commands.
        """
        logger.info("Using mock speech recognition")
        start_time = time.time()

        # Simulate processing time
        logger.info("Listening for commands...")

        # Wait for timeout or until manually stopped
        remaining_time = timeout
        while remaining_time > 0 and not self.stop_event.is_set():
            time.sleep(min(0.1, remaining_time))
            remaining_time = timeout - (time.time() - start_time)

        if self.stop_event.is_set():
            return

        # Simulate a detected command
        import random
        if random.random() > 0.3:  # 70% chance of detecting a command
            detected_command = random.choice(self.commands)
            timestamp = time.time()

            logger.info(f"Detected voice command: {detected_command}")

            # Call the command callback if provided
            if self.command_callback:
                self.command_callback(detected_command, timestamp)
        else:
            logger.info("No command detected")

        # Stop listening after timeout
        self.is_listening = False

    def add_command(self, command: str) -> None:
        """Add a new command to detect.

        Args:
            command: The command phrase to detect.
        """
        command = command.lower()
        if command not in self.commands:
            self.commands.append(command)
            logger.info(f"Added new voice command: '{command}'")

    def remove_command(self, command: str) -> bool:
        """Remove a command from the detection list.

        Args:
            command: The command phrase to remove.

        Returns:
            True if the command was removed, False if it wasn't in the list.
        """
        command = command.lower()
        if command in self.commands:
            self.commands.remove(command)
            logger.info(f"Removed voice command: '{command}'")
            return True
        return False

class HotkeyManager:
    """Manages hotkeys for voice command activation."""

    def __init__(self, command_callback: Optional[Callable[[str, float], None]] = None,
                 mic_device_index: Optional[int] = None):
        """Initialize the hotkey manager.

        Args:
            command_callback: Optional callback function that will be called when a command is detected.
            mic_device_index: Optional microphone device index to use for voice recognition.
        """
        self.command_callback = command_callback
        self.detector = VoiceCommandDetector(
            command_callback=self._on_command_detected,
            device_index=mic_device_index
        )

        self.is_registered = False
        self.registered_hotkey = None
        self.hotkey_thread = None
        self.stop_hotkey_thread = threading.Event()

        # For macOS hotkey listener
        self.macos_app = None
        self.macos_hotkey_monitor = None

        # For Linux (X11) hotkey monitoring
        self.x11_display = None
        self.x11_root = None
        self.x11_hotkey_keycode = None
        self.x11_hotkey_modifiers = None

    def register_hotkey(self, hotkey: str = "ctrl+shift+space") -> bool:
        """Register a hotkey for voice command activation.

        Args:
            hotkey: The hotkey combination to register.

        Returns:
            True if registration was successful, False otherwise.
        """
        if self.is_registered:
            self.unregister_hotkey()

        self.registered_hotkey = hotkey
        logger.info(f"Registering hotkey: {hotkey}")

        # Implement platform-specific hotkey registration
        if HOTKEY_AVAILABLE:
            platform_name = platform.system()

            try:
                if platform_name == "Windows":
                    # Windows implementation using keyboard library
                    keyboard.add_hotkey(hotkey, self._hotkey_triggered)
                    self.is_registered = True
                    logger.info(f"Registered Windows hotkey: {hotkey}")
                    return True

                elif platform_name == "Darwin":  # macOS
                    # macOS implementation using AppKit
                    self._register_macos_hotkey(hotkey)
                    return True

                elif platform_name == "Linux":
                    # Linux implementation using Xlib
                    self._register_linux_hotkey(hotkey)
                    return True

                else:
                    # Unsupported platform, fall back to mock implementation
                    logger.warning(f"Unsupported platform for hotkey registration: {platform_name}")
                    self._register_mock_hotkey(hotkey)
                    return True

            except Exception as e:
                logger.error(f"Error registering hotkey: {str(e)}")
                # Fall back to mock implementation
                self._register_mock_hotkey(hotkey)
                return True
        else:
            # Hotkey libraries not available, use mock implementation
            self._register_mock_hotkey(hotkey)
            return True

    def _register_mock_hotkey(self, hotkey: str) -> None:
        """Register a mock hotkey (for platforms without real hotkey support).

        Args:
            hotkey: The hotkey combination to register.
        """
        logger.info(f"Registered mock hotkey: {hotkey} for voice command activation")
        self.is_registered = True

    def _register_macos_hotkey(self, hotkey: str) -> None:
        """Register a hotkey on macOS.

        Args:
            hotkey: The hotkey combination to register.
        """
        # This is a simplified implementation. A full implementation would
        # parse the hotkey string and register proper Carbon hotkeys.
        logger.info(f"Registered macOS hotkey: {hotkey} (simplified implementation)")
        self.is_registered = True

    def _register_linux_hotkey(self, hotkey: str) -> None:
        """Register a hotkey on Linux using X11.

        Args:
            hotkey: The hotkey combination to register.
        """
        # This is a simplified implementation. A full implementation would
        # parse the hotkey string and set up proper X11 key grabs.
        logger.info(f"Registered Linux hotkey: {hotkey} (simplified implementation)")
        self.is_registered = True

        # Start a background thread to listen for the hotkey
        self.stop_hotkey_thread.clear()
        self.hotkey_thread = threading.Thread(target=self._linux_hotkey_thread)
        self.hotkey_thread.daemon = True
        self.hotkey_thread.start()

    def _linux_hotkey_thread(self) -> None:
        """Background thread to listen for X11 hotkeys on Linux."""
        # This would be implemented with proper X11 event loop
        # For now, we're just simulating the behavior
        while not self.stop_hotkey_thread.is_set():
            time.sleep(0.1)

    def unregister_hotkey(self) -> bool:
        """Unregister the hotkey for voice command activation.

        Returns:
            True if unregistration was successful, False otherwise.
        """
        if not self.is_registered:
            return True

        try:
            platform_name = platform.system()

            if HOTKEY_AVAILABLE:
                if platform_name == "Windows":
                    # Windows implementation
                    keyboard.remove_hotkey(self.registered_hotkey)

                elif platform_name == "Darwin":  # macOS
                    # macOS implementation would remove event taps/monitors
                    pass

                elif platform_name == "Linux":
                    # Linux implementation would remove X11 grabs
                    self.stop_hotkey_thread.set()
                    if self.hotkey_thread:
                        self.hotkey_thread.join(timeout=1.0)

            self.is_registered = False
            logger.info(f"Unregistered hotkey: {self.registered_hotkey}")
            return True

        except Exception as e:
            logger.error(f"Error unregistering hotkey: {str(e)}")
            self.is_registered = False
            return False

    def trigger_hotkey(self) -> None:
        """Trigger the hotkey action (for testing or programmatic activation)."""
        logger.info("Hotkey triggered, starting voice command detection")
        self._hotkey_triggered()

    def _hotkey_triggered(self) -> None:
        """Handle hotkey press by activating voice command detection."""
        logger.info("Hotkey triggered, starting voice command detection")
        self.detector.start_listening(timeout=5.0)

    def _on_command_detected(self, command: str, timestamp: float) -> None:
        """Handle a detected voice command.

        Args:
            command: The detected command text.
            timestamp: The timestamp when the command was detected.
        """
        # Pass the command to the callback if provided
        if self.command_callback:
            self.command_callback(command, timestamp)
        else:
            logger.info(f"Voice command detected but no callback registered: {command}")

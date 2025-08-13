"""Microphone monitoring utilities for the AudioLife application."""

import os
import time
import threading
import logging
import numpy as np
from typing import Dict, Any, List, Optional, Tuple, Callable
import datetime
from PIL import Image

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Try to import PyAudio and related libraries
try:
    import pyaudio
    import audioop
    import wave
    PYAUDIO_AVAILABLE = True
except ImportError:
    logger.warning("PyAudio not available, using mock implementation")
    PYAUDIO_AVAILABLE = False

# Try to import system tray libraries for Windows/Linux
try:
    if os.name == 'nt':  # Windows
        import pystray
        from PIL import Image, ImageDraw
        TRAY_AVAILABLE = True
    elif os.name == 'posix':  # Linux/macOS
        # Could use AppIndicator3 for Linux
        # For now, assume not available
        TRAY_AVAILABLE = False
    else:
        TRAY_AVAILABLE = False
except ImportError:
    logger.warning("System tray libraries not available")
    TRAY_AVAILABLE = False

class MicrophoneMonitor:
    """Monitors microphone input levels and status."""

    def __init__(self, update_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
                device_index: Optional[int] = None,
                sample_rate: int = 44100,
                chunk_size: int = 1024,
                channels: int = 1):
        """Initialize the microphone monitor.

        Args:
            update_callback: Optional callback function that will be called with level updates.
            device_index: PyAudio device index for the microphone to monitor.
            sample_rate: Audio sample rate to use.
            chunk_size: Size of audio chunks to process.
            channels: Number of audio channels to record.
        """
        self.update_callback = update_callback
        self.device_index = device_index
        self.sample_rate = sample_rate
        self.chunk_size = chunk_size
        self.channels = channels

        self.is_monitoring = False
        self.monitor_thread = None
        self.start_time = None
        self.audio = None
        self.stream = None

        # Historical levels for smoothing
        self.level_history = []
        self.max_history_size = 10

        if PYAUDIO_AVAILABLE:
            try:
                # Initialize PyAudio
                self.audio = pyaudio.PyAudio()
                # If no device index specified, try to find a suitable input device
                if self.device_index is None:
                    self.device_index = self._find_input_device()
                logger.info(f"Initialized PyAudio with device index {self.device_index}")
            except Exception as e:
                logger.error(f"Error initializing PyAudio: {str(e)}")
                self.audio = None

    def _find_input_device(self) -> Optional[int]:
        """Find a suitable input device.

        Returns:
            The device index of the first valid input device, or None if none found.
        """
        if not self.audio:
            return None

        # List all available devices
        info = self.audio.get_host_api_info_by_index(0)
        num_devices = info.get('deviceCount')

        logger.info(f"Found {num_devices} audio devices")

        # Try to find a suitable input device
        for i in range(num_devices):
            device_info = self.audio.get_device_info_by_index(i)
            max_input_channels = device_info.get('maxInputChannels')
            name = device_info.get('name')

            logger.info(f"Device {i}: {name} (Max input channels: {max_input_channels})")

            if max_input_channels > 0:
                logger.info(f"Selected input device {i}: {name}")
                return i

        return None

    def start_monitoring(self) -> None:
        """Start monitoring the microphone levels."""
        if self.is_monitoring:
            logger.warning("Microphone monitoring already active")
            return

        self.is_monitoring = True
        self.start_time = time.time()

        # Start a thread for microphone monitoring
        if PYAUDIO_AVAILABLE and self.audio and self.device_index is not None:
            # Start with real PyAudio implementation
            try:
                # Open audio stream
                self.stream = self.audio.open(
                    format=pyaudio.paInt16,
                    channels=self.channels,
                    rate=self.sample_rate,
                    input=True,
                    input_device_index=self.device_index,
                    frames_per_buffer=self.chunk_size
                )

                logger.info("Opened PyAudio stream for microphone monitoring")

                # Start monitoring thread
                self.monitor_thread = threading.Thread(target=self._pyaudio_monitor_loop)
                self.monitor_thread.daemon = True
                self.monitor_thread.start()

                logger.info("Started real microphone monitoring")

            except Exception as e:
                logger.error(f"Error starting PyAudio monitoring: {str(e)}")
                # Fall back to mock implementation
                self._start_mock_monitoring()
        else:
            # Fall back to mock implementation
            self._start_mock_monitoring()

    def _start_mock_monitoring(self) -> None:
        """Start mock microphone monitoring when PyAudio is not available."""
        logger.warning("Using mock microphone monitoring")
        self.monitor_thread = threading.Thread(target=self._mock_monitor_loop)
        self.monitor_thread.daemon = True
        self.monitor_thread.start()

    def stop_monitoring(self) -> None:
        """Stop monitoring the microphone levels."""
        self.is_monitoring = False

        if self.monitor_thread:
            self.monitor_thread.join(timeout=1.0)

        # Clean up PyAudio resources
        if self.stream:
            try:
                self.stream.stop_stream()
                self.stream.close()
            except Exception as e:
                logger.error(f"Error closing audio stream: {str(e)}")

        logger.info("Stopped microphone monitoring")

    def get_current_level(self) -> float:
        """Get the current microphone level.

        Returns:
            A float between 0.0 and 1.0 representing the current level.
        """
        if not self.level_history:
            return 0.0

        # Return the most recent level
        return self.level_history[-1]

    def get_average_level(self) -> float:
        """Get a smoothed average of recent microphone levels.

        Returns:
            A float between 0.0 and 1.0 representing the smoothed level.
        """
        if not self.level_history:
            return 0.0

        # Calculate a weighted average with more recent levels having higher weight
        if len(self.level_history) > 1:
            weights = np.linspace(0.5, 1.0, len(self.level_history))
            weighted_sum = sum(w * l for w, l in zip(weights, self.level_history))
            return weighted_sum / sum(weights)
        else:
            return self.level_history[0]

    def get_elapsed_time(self) -> float:
        """Get the elapsed monitoring time in seconds.

        Returns:
            Elapsed time in seconds, or 0 if not monitoring.
        """
        if not self.start_time:
            return 0.0

        return time.time() - self.start_time

    def get_elapsed_time_str(self) -> str:
        """Get the elapsed monitoring time as a formatted string.

        Returns:
            Elapsed time as a string in the format "HH:MM:SS".
        """
        elapsed_seconds = int(self.get_elapsed_time())
        hours, remainder = divmod(elapsed_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)

        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        else:
            return f"{minutes:02d}:{seconds:02d}"

    def get_status(self) -> str:
        """Get the current microphone status.

        Returns:
            One of "active", "idle", or "clipping".
        """
        level = self.get_average_level()

        if level < 0.1:
            return "idle"
        elif level > 0.9:
            return "clipping"
        else:
            return "active"

    def get_status_color(self) -> str:
        """Get the color associated with the current status.

        Returns:
            A hex color code.
        """
        status = self.get_status()

        if status == "idle":
            return "#FFFF00"  # Yellow
        elif status == "clipping":
            return "#FF0000"  # Red
        else:
            return "#00FF00"  # Green

    def _pyaudio_monitor_loop(self) -> None:
        """Internal monitoring loop that runs in a separate thread, using real PyAudio data."""
        try:
            while self.is_monitoring and self.stream:
                # Read audio data from the stream
                try:
                    data = self.stream.read(self.chunk_size, exception_on_overflow=False)

                    # Calculate audio level (RMS)
                    rms = audioop.rms(data, 2)  # width=2 for paInt16

                    # Convert to a value between 0 and 1
                    # Typical mic levels might go up to 32767 (16-bit) but we rarely
                    # see values that high, so scale against a practical maximum
                    practical_max = 10000  # This value might need tuning for your mics
                    level = min(1.0, rms / practical_max)

                    # Add to history and maintain max size
                    self.level_history.append(level)
                    if len(self.level_history) > self.max_history_size:
                        self.level_history.pop(0)

                    # Determine status
                    status = self.get_status()
                    elapsed = self.get_elapsed_time_str()

                    # Provide data through callback
                    if self.update_callback:
                        self.update_callback({
                            "level": level,
                            "avg_level": self.get_average_level(),
                            "status": status,
                            "color": self.get_status_color(),
                            "elapsed": elapsed
                        })

                except Exception as e:
                    logger.error(f"Error reading from audio stream: {str(e)}")
                    # Add a zero level on error
                    self.level_history.append(0.0)
                    if len(self.level_history) > self.max_history_size:
                        self.level_history.pop(0)

                # Regulate the update rate
                time.sleep(0.05)  # 20 updates per second

        except Exception as e:
            logger.error(f"Error in PyAudio monitor loop: {str(e)}")
            # Fall back to mock implementation if real monitoring fails
            self._mock_monitor_loop()

    def _mock_monitor_loop(self) -> None:
        """Internal monitoring loop that runs in a separate thread, using simulated data."""
        logger.info("Running mock microphone monitoring loop")
        import random

        while self.is_monitoring:
            # Generate simulated level - make it somewhat realistic with trends
            if not self.level_history or random.random() < 0.3:
                # Occasionally generate a new random base level
                base_level = random.uniform(0.0, 0.7)
            else:
                # Usually adjust the previous level slightly
                prev_level = self.level_history[-1]
                base_level = max(0.0, min(1.0, prev_level + random.uniform(-0.1, 0.1)))

            # Add minor variations
            level = max(0.0, min(1.0, base_level + random.uniform(-0.05, 0.05)))

            # Add to history
            self.level_history.append(level)
            if len(self.level_history) > self.max_history_size:
                self.level_history.pop(0)

            # Determine status
            status = self.get_status()
            elapsed = self.get_elapsed_time_str()

            # Provide data through callback
            if self.update_callback:
                self.update_callback({
                    "level": level,
                    "avg_level": self.get_average_level(),
                    "status": status,
                    "color": self.get_status_color(),
                    "elapsed": elapsed
                })

            # Sleep for a short time
            time.sleep(0.1)  # 10 updates per second for mock data

class TrayIconMonitor:
    """System tray icon for microphone monitoring."""

    def __init__(self):
        """Initialize the tray icon monitor."""
        self.mic_monitor = MicrophoneMonitor(update_callback=self._update_icon)
        self.tray_icon = None
        self.last_update_time = 0
        self.update_interval = 0.5  # Update the tray icon every 0.5 seconds at most

    def start(self) -> None:
        """Start the tray icon and microphone monitoring."""
        # Start microphone monitoring
        self.mic_monitor.start_monitoring()

        # Create and start system tray icon if available
        if TRAY_AVAILABLE and os.name == 'nt':  # Windows
            try:
                self._create_windows_tray_icon()
            except Exception as e:
                logger.error(f"Error creating system tray icon: {str(e)}")
                logger.info("Using console-based monitoring instead")
        else:
            logger.info("System tray not available, using console-based monitoring")

    def _create_windows_tray_icon(self) -> None:
        """Create a Windows system tray icon using pystray."""
        # Create an icon
        icon_size = (48, 48)
        icon_image = self._create_icon_image("idle", icon_size)

        # Define menu items
        def show_overlay_callback(icon, item):
            self.show_overlay()

        def exit_callback(icon, item):
            icon.stop()
            self.stop()

        # Create the icon
        self.tray_icon = pystray.Icon(
            "AudioLife",
            icon_image,
            "AudioLife Mic Monitor (Idle)",
            menu=pystray.Menu(
                pystray.MenuItem("Show Level Details", show_overlay_callback),
                pystray.MenuItem("Exit", exit_callback)
            )
        )

        # Run the icon in a separate thread
        threading.Thread(target=self.tray_icon.run, daemon=True).start()
        logger.info("Started Windows system tray icon")

    def _create_icon_image(self, status: str, size: Tuple[int, int]) -> Image.Image:
        """Create an icon image for the tray icon based on status.

        Args:
            status: The current mic status ("idle", "active", "clipping").
            size: Tuple of (width, height) for the icon size.

        Returns:
            A PIL Image object for the icon.
        """
        # Choose color based on status
        if status == "idle":
            color = (255, 255, 0)  # Yellow
        elif status == "clipping":
            color = (255, 0, 0)    # Red
        else:
            color = (0, 255, 0)    # Green

        # Create a simple colored circle icon
        image = Image.new('RGB', size, (0, 0, 0))
        dc = ImageDraw.Draw(image)

        # Draw a colored circle
        padding = 4
        dc.ellipse(
            (padding, padding, size[0] - padding, size[1] - padding),
            fill=color
        )

        return image

    def stop(self) -> None:
        """Stop the tray icon and microphone monitoring."""
        self.mic_monitor.stop_monitoring()

        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception as e:
                logger.error(f"Error stopping tray icon: {str(e)}")

        logger.info("Stopped tray icon monitoring")

    def show_overlay(self) -> None:
        """Show the overlay window with detailed monitoring information."""
        level = self.mic_monitor.get_average_level()
        status = self.mic_monitor.get_status()
        elapsed = self.mic_monitor.get_elapsed_time_str()

        # In a real-world implementation, this would create a small floating window
        # For now, we'll just log the information
        logger.info(f"Mic Level: {level:.2f}, Status: {status}, Time: {elapsed}")

    def _update_icon(self, data: Dict[str, Any]) -> None:
        """Update the tray icon with new monitoring data.

        Args:
            data: Dictionary with monitoring data.
        """
        # Limit the update rate to avoid excessive icon updates
        current_time = time.time()
        if current_time - self.last_update_time < self.update_interval:
            return

        self.last_update_time = current_time

        # Update the tray icon if it exists
        if self.tray_icon:
            try:
                # Update the icon color based on status
                icon_image = self._create_icon_image(data["status"], (48, 48))
                self.tray_icon.icon = icon_image

                # Update the tooltip text
                tooltip = f"AudioLife Mic Monitor ({data['status'].title()}) - Level: {data['level']:.2f}"
                self.tray_icon.title = tooltip
            except Exception as e:
                logger.error(f"Error updating tray icon: {str(e)}")
        else:
            # Print status to console occasionally
            if int(current_time) % 5 == 0:  # Every 5 seconds
                logger.info(f"Mic Status: {data['status']}, Level: {data['level']:.2f}, Time: {data['elapsed']}")

"""Export services for the AudioLife application."""

import os
import json
import datetime
import logging
import io
from typing import Dict, Any, List, Optional, Tuple, Union, BinaryIO
import tempfile
import csv
import uuid
from pathlib import Path

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Try importing required export libraries
try:
    import docx
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    DOCX_AVAILABLE = True
except ImportError:
    logger.warning("python-docx not available, using simplified DOCX export")
    DOCX_AVAILABLE = False

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    PDF_AVAILABLE = True
except ImportError:
    logger.warning("ReportLab not available, using simplified PDF export")
    PDF_AVAILABLE = False

try:
    import markdown
    import html2text
    MARKDOWN_AVAILABLE = True
except ImportError:
    logger.warning("Markdown conversion libraries not available")
    MARKDOWN_AVAILABLE = False

class ExportService:
    """Service for exporting transcripts and summaries in various formats."""

    def __init__(self, output_dir: Optional[str] = None):
        """Initialize the export service.

        Args:
            output_dir: Directory to save exported files. If None, uses a temporary directory.
        """
        if output_dir is None:
            output_dir = os.path.join(str(Path.home()), ".audiolife", "exports")
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        logger.info(f"Export service initialized with output directory: {output_dir}")

    def export_to_text(self, recording: Dict[str, Any], transcript: Dict[str, Any],
                      include_summary: bool = True) -> str:
        """Export a transcript to a text file.

        Args:
            recording: Recording metadata.
            transcript: Transcript data with segments.
            include_summary: Whether to include the AI summary.

        Returns:
            Path to the exported file.
        """
        output_file = os.path.join(self.output_dir, f"{recording['id']}.txt")

        try:
            with open(output_file, "w", encoding="utf-8") as f:
                # Write header
                f.write(f"Transcript: {recording['title']}\n")
                f.write(f"Date: {recording.get('date', datetime.datetime.now().isoformat())}\n")
                f.write(f"Duration: {self._format_duration(recording.get('duration', 0))}\n\n")

                # Write summary if requested
                summary_text = transcript.get("summary", {}).get("summary", "") if isinstance(transcript.get("summary"), dict) else transcript.get("summary", "")
                if include_summary and summary_text:
                    f.write("Summary:\n")
                    f.write(summary_text)
                    f.write("\n\n")

                    action_items = transcript.get("summary", {}).get("action_items", []) if isinstance(transcript.get("summary"), dict) else transcript.get("action_items", [])
                    if action_items:
                        f.write("Action Items:\n")
                        for item in action_items:
                            f.write(f"- {item}\n")
                        f.write("\n\n")

                # Write transcript
                f.write("Transcript:\n")
                if "segments" in transcript:
                    for segment in transcript["segments"]:
                        speaker = segment.get("speaker_name", "Speaker")
                        start_time = self._format_timestamp(segment.get("start", 0))
                        text = segment.get("text", "")
                        f.write(f"[{start_time}] {speaker}: {text}\n")
                elif "text" in transcript:
                    # Handle case where transcript is just a single string
                    f.write(transcript["text"])

            logger.info(f"Exported text transcript to {output_file}")
            return output_file

        except Exception as e:
            logger.error(f"Error exporting to text: {str(e)}")
            raise

    def export_to_csv(self, recording: Dict[str, Any], transcript: Dict[str, Any]) -> str:
        """Export a transcript to a CSV file.

        Args:
            recording: Recording metadata.
            transcript: Transcript data with segments.

        Returns:
            Path to the exported file.
        """
        output_file = os.path.join(self.output_dir, f"{recording['id']}.csv")

        try:
            with open(output_file, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)

                # Write header row
                writer.writerow(["Start Time", "End Time", "Speaker", "Text", "Sentiment"])

                # Write segments
                if "segments" in transcript:
                    for segment in transcript["segments"]:
                        # Get sentiment if available
                        sentiment = ""
                        if "speaker_sentiment" in segment:
                            sentiment = segment["speaker_sentiment"]

                        writer.writerow([
                            self._format_timestamp(segment.get("start", 0)),
                            self._format_timestamp(segment.get("end", 0)),
                            segment.get("speaker_name", "Speaker"),
                            segment.get("text", ""),
                            sentiment
                        ])

            logger.info(f"Exported CSV transcript to {output_file}")
            return output_file

        except Exception as e:
            logger.error(f"Error exporting to CSV: {str(e)}")
            raise

    def export_to_pdf(self, recording: Dict[str, Any], transcript: Dict[str, Any],
                     include_summary: bool = True) -> str:
        """Export a transcript to a PDF file.

        Args:
            recording: Recording metadata.
            transcript: Transcript data with segments.
            include_summary: Whether to include the AI summary.

        Returns:
            Path to the exported file.
        """
        output_file = os.path.join(self.output_dir, f"{recording['id']}.pdf")

        if PDF_AVAILABLE:
            try:
                # Create a real PDF using ReportLab
                return self._create_reportlab_pdf(output_file, recording, transcript, include_summary)
            except Exception as e:
                logger.error(f"Error creating PDF with ReportLab: {str(e)}")
                # Fall back to simplified version
                return self._create_simple_pdf(output_file, recording, transcript, include_summary)
        else:
            # Create a simplified PDF
            return self._create_simple_pdf(output_file, recording, transcript, include_summary)

    def _create_reportlab_pdf(self, output_file: str, recording: Dict[str, Any],
                             transcript: Dict[str, Any], include_summary: bool) -> str:
        """Create a PDF using ReportLab.

        Args:
            output_file: Path to save the PDF.
            recording: Recording metadata.
            transcript: Transcript data with segments.
            include_summary: Whether to include the AI summary.

        Returns:
            Path to the exported file.
        """
        # Create a PDF document
        doc = SimpleDocTemplate(output_file, pagesize=letter)
        elements = []

        # Get styles
        styles = getSampleStyleSheet()

        # Define custom styles
        title_style = styles["Title"]
        heading1_style = styles["Heading1"]
        heading2_style = styles["Heading2"]
        normal_style = styles["Normal"]

        # Add title
        elements.append(Paragraph(f"Transcript: {recording['title']}", title_style))
        elements.append(Spacer(1, 12))

        # Add metadata
        date_str = recording.get('date', datetime.datetime.now().isoformat())
        duration_str = self._format_duration(recording.get('duration', 0))

        metadata_text = f"Date: {date_str}<br/>Duration: {duration_str}"
        elements.append(Paragraph(metadata_text, normal_style))
        elements.append(Spacer(1, 12))

        # Add summary if requested
        summary_text = transcript.get("summary", {}).get("summary", "") if isinstance(transcript.get("summary"), dict) else transcript.get("summary", "")

        if include_summary and summary_text:
            elements.append(Paragraph("Summary", heading1_style))
            elements.append(Paragraph(summary_text, normal_style))
            elements.append(Spacer(1, 12))

            action_items = transcript.get("summary", {}).get("action_items", []) if isinstance(transcript.get("summary"), dict) else transcript.get("action_items", [])
            if action_items:
                elements.append(Paragraph("Action Items", heading2_style))
                for item in action_items:
                    bullet_text = f"• {item}"
                    elements.append(Paragraph(bullet_text, normal_style))
                elements.append(Spacer(1, 12))

        # Add transcript
        elements.append(Paragraph("Transcript", heading1_style))

        # Create a table for the transcript segments
        if "segments" in transcript:
            table_data = [["Time", "Speaker", "Text"]]

            for segment in transcript["segments"]:
                time_str = self._format_timestamp(segment.get("start", 0))
                speaker = segment.get("speaker_name", "Speaker")
                text = segment.get("text", "")

                # Add segment to table
                table_data.append([time_str, speaker, text])

            # Create table
            table = Table(table_data, colWidths=[0.7*Inches, 1*Inches, 4*Inches])

            # Style the table
            table_style = TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('WORDWRAP', (2, 1), (2, -1), True)
            ])

            # Apply alternating row colors
            for i in range(1, len(table_data)):
                if i % 2 == 0:
                    table_style.add('BACKGROUND', (0, i), (-1, i), colors.white)

            table.setStyle(table_style)
            elements.append(table)
        elif "text" in transcript:
            # Handle case where transcript is just a single string
            elements.append(Paragraph(transcript["text"], normal_style))

        # Build the PDF
        doc.build(elements)
        logger.info(f"Created PDF with ReportLab: {output_file}")

        return output_file

    def _create_simple_pdf(self, output_file: str, recording: Dict[str, Any],
                          transcript: Dict[str, Any], include_summary: bool) -> str:
        """Create a simplified PDF (text file with .pdf extension) when ReportLab is not available.

        Args:
            output_file: Path to save the PDF.
            recording: Recording metadata.
            transcript: Transcript data with segments.
            include_summary: Whether to include the AI summary.

        Returns:
            Path to the exported file.
        """
        # Create a text file with .pdf extension
        with open(output_file, "w", encoding="utf-8") as f:
            # Write header
            f.write(f"Transcript: {recording['title']}\n")
            f.write(f"Date: {recording.get('date', datetime.datetime.now().isoformat())}\n")
            f.write(f"Duration: {self._format_duration(recording.get('duration', 0))}\n\n")

            # Write summary if requested
            summary_text = transcript.get("summary", {}).get("summary", "") if isinstance(transcript.get("summary"), dict) else transcript.get("summary", "")

            if include_summary and summary_text:
                f.write("Summary:\n")
                f.write(summary_text)
                f.write("\n\n")

                action_items = transcript.get("summary", {}).get("action_items", []) if isinstance(transcript.get("summary"), dict) else transcript.get("action_items", [])
                if action_items:
                    f.write("Action Items:\n")
                    for item in action_items:
                        f.write(f"- {item}\n")
                    f.write("\n\n")

            # Write transcript
            f.write("Transcript:\n")
            if "segments" in transcript:
                for segment in transcript["segments"]:
                    speaker = segment.get("speaker_name", "Speaker")
                    start_time = self._format_timestamp(segment.get("start", 0))
                    text = segment.get("text", "")
                    f.write(f"[{start_time}] {speaker}: {text}\n")
            elif "text" in transcript:
                # Handle case where transcript is just a single string
                f.write(transcript["text"])

        logger.info(f"Created simplified PDF: {output_file}")
        return output_file

    def export_to_docx(self, recording: Dict[str, Any], transcript: Dict[str, Any],
                      include_summary: bool = True) -> str:
        """Export a transcript to a Word document.

        Args:
            recording: Recording metadata.
            transcript: Transcript data with segments.
            include_summary: Whether to include the AI summary.

        Returns:
            Path to the exported file.
        """
        output_file = os.path.join(self.output_dir, f"{recording['id']}.docx")

        if DOCX_AVAILABLE:
            try:
                # Create a real DOCX using python-docx
                return self._create_python_docx(output_file, recording, transcript, include_summary)
            except Exception as e:
                logger.error(f"Error creating DOCX with python-docx: {str(e)}")
                # Fall back to simplified version
                return self._create_simple_docx(output_file, recording, transcript, include_summary)
        else:
            # Create a simplified DOCX
            return self._create_simple_docx(output_file, recording, transcript, include_summary)

    def _create_python_docx(self, output_file: str, recording: Dict[str, Any],
                           transcript: Dict[str, Any], include_summary: bool) -> str:
        """Create a DOCX using python-docx.

        Args:
            output_file: Path to save the DOCX.
            recording: Recording metadata.
            transcript: Transcript data with segments.
            include_summary: Whether to include the AI summary.

        Returns:
            Path to the exported file.
        """
        # Create a new Word document
        doc = docx.Document()

        # Add title
        doc.add_heading(f"Transcript: {recording['title']}", level=1)

        # Add metadata
        doc.add_paragraph(f"Date: {recording.get('date', datetime.datetime.now().isoformat())}")
        doc.add_paragraph(f"Duration: {self._format_duration(recording.get('duration', 0))}")

        # Add a line separator
        doc.add_paragraph().add_run().add_break()

        # Add summary if requested
        summary_text = transcript.get("summary", {}).get("summary", "") if isinstance(transcript.get("summary"), dict) else transcript.get("summary", "")

        if include_summary and summary_text:
            doc.add_heading("Summary", level=2)
            doc.add_paragraph(summary_text)

            action_items = transcript.get("summary", {}).get("action_items", []) if isinstance(transcript.get("summary"), dict) else transcript.get("action_items", [])
            if action_items:
                doc.add_heading("Action Items", level=2)
                for item in action_items:
                    p = doc.add_paragraph()
                    p.style = 'List Bullet'
                    p.add_run(item)

            # Add a line separator
            doc.add_paragraph().add_run().add_break()

        # Add transcript
        doc.add_heading("Transcript", level=2)

        # Create a table for the transcript
        if "segments" in transcript:
            # Add a table with headers
            table = doc.add_table(rows=1, cols=3)
            table.style = 'Table Grid'

            # Set the header row
            header_cells = table.rows[0].cells
            header_cells[0].text = "Time"
            header_cells[1].text = "Speaker"
            header_cells[2].text = "Text"

            # Make the header row bold
            for cell in header_cells:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.bold = True

            # Add transcript segments to the table
            for segment in transcript["segments"]:
                time_str = self._format_timestamp(segment.get("start", 0))
                speaker = segment.get("speaker_name", "Speaker")
                text = segment.get("text", "")

                # Add a row to the table
                row_cells = table.add_row().cells
                row_cells[0].text = time_str
                row_cells[1].text = speaker
                row_cells[2].text = text

                # Add formatting if this speaker is the current speaker
                if segment.get("speaker_known", False):
                    for paragraph in row_cells[1].paragraphs:
                        for run in paragraph.runs:
                            run.italic = True
        elif "text" in transcript:
            # Handle case where transcript is just a single string
            doc.add_paragraph(transcript["text"])

        # Save the document
        doc.save(output_file)
        logger.info(f"Created DOCX with python-docx: {output_file}")

        return output_file

    def _create_simple_docx(self, output_file: str, recording: Dict[str, Any],
                           transcript: Dict[str, Any], include_summary: bool) -> str:
        """Create a simplified DOCX (text file with .docx extension) when python-docx is not available.

        Args:
            output_file: Path to save the DOCX.
            recording: Recording metadata.
            transcript: Transcript data with segments.
            include_summary: Whether to include the AI summary.

        Returns:
            Path to the exported file.
        """
        # Create a text file with .docx extension
        with open(output_file, "w", encoding="utf-8") as f:
            # Write header
            f.write(f"Transcript: {recording['title']}\n")
            f.write(f"Date: {recording.get('date', datetime.datetime.now().isoformat())}\n")
            f.write(f"Duration: {self._format_duration(recording.get('duration', 0))}\n\n")

            # Write summary if requested
            summary_text = transcript.get("summary", {}).get("summary", "") if isinstance(transcript.get("summary"), dict) else transcript.get("summary", "")

            if include_summary and summary_text:
                f.write("Summary:\n")
                f.write(summary_text)
                f.write("\n\n")

                action_items = transcript.get("summary", {}).get("action_items", []) if isinstance(transcript.get("summary"), dict) else transcript.get("action_items", [])
                if action_items:
                    f.write("Action Items:\n")
                    for item in action_items:
                        f.write(f"- {item}\n")
                    f.write("\n\n")

            # Write transcript
            f.write("Transcript:\n")
            if "segments" in transcript:
                for segment in transcript["segments"]:
                    speaker = segment.get("speaker_name", "Speaker")
                    start_time = self._format_timestamp(segment.get("start", 0))
                    text = segment.get("text", "")
                    f.write(f"[{start_time}] {speaker}: {text}\n")
            elif "text" in transcript:
                # Handle case where transcript is just a single string
                f.write(transcript["text"])

        logger.info(f"Created simplified DOCX: {output_file}")
        return output_file

    def export_to_markdown(self, recording: Dict[str, Any], transcript: Dict[str, Any],
                          include_summary: bool = True) -> str:
        """Export a transcript to a Markdown file.

        Args:
            recording: Recording metadata.
            transcript: Transcript data with segments.
            include_summary: Whether to include the AI summary.

        Returns:
            Path to the exported file.
        """
        output_file = os.path.join(self.output_dir, f"{recording['id']}.md")

        try:
            with open(output_file, "w", encoding="utf-8") as f:
                # Write header
                f.write(f"# Transcript: {recording['title']}\n\n")
                f.write(f"**Date:** {recording.get('date', datetime.datetime.now().isoformat())}\n\n")
                f.write(f"**Duration:** {self._format_duration(recording.get('duration', 0))}\n\n")

                # Write summary if requested
                summary_text = transcript.get("summary", {}).get("summary", "") if isinstance(transcript.get("summary"), dict) else transcript.get("summary", "")

                if include_summary and summary_text:
                    f.write("## Summary\n\n")
                    f.write(f"{summary_text}\n\n")

                    action_items = transcript.get("summary", {}).get("action_items", []) if isinstance(transcript.get("summary"), dict) else transcript.get("action_items", [])
                    if action_items:
                        f.write("### Action Items\n\n")
                        for item in action_items:
                            f.write(f"- {item}\n")
                        f.write("\n")

                # Write transcript
                f.write("## Transcript\n\n")
                if "segments" in transcript:
                    # Create a table
                    f.write("| Time | Speaker | Text |\n")
                    f.write("|------|---------|------|\n")

                    for segment in transcript["segments"]:
                        time_str = self._format_timestamp(segment.get("start", 0))
                        speaker = segment.get("speaker_name", "Speaker")
                        text = segment.get("text", "").replace("|", "\\|")  # Escape pipe characters for Markdown tables

                        f.write(f"| {time_str} | {speaker} | {text} |\n")

                elif "text" in transcript:
                    # Handle case where transcript is just a single string
                    f.write(transcript["text"])

            logger.info(f"Exported Markdown transcript to {output_file}")
            return output_file

        except Exception as e:
            logger.error(f"Error exporting to Markdown: {str(e)}")
            raise

    def export_to_json(self, recording: Dict[str, Any], transcript: Dict[str, Any]) -> str:
        """Export a transcript to a JSON file.

        Args:
            recording: Recording metadata.
            transcript: Transcript data with segments.

        Returns:
            Path to the exported file.
        """
        output_file = os.path.join(self.output_dir, f"{recording['id']}.json")

        try:
            # Combine recording metadata and transcript data
            export_data = {
                "metadata": recording,
                "transcript": transcript
            }

            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(export_data, f, indent=2)

            logger.info(f"Exported JSON transcript to {output_file}")
            return output_file

        except Exception as e:
            logger.error(f"Error exporting to JSON: {str(e)}")
            raise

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

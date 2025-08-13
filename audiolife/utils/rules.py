"""Conditional action rules for the AudioLife application."""

import re
import json
import os
import logging
import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Callable, Union, Pattern
import dataclasses
from dataclasses import dataclass, field

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class RuleCondition:
    """Represents a single condition for a rule."""

    field_path: str  # Dot notation path to the field (e.g., "summary.text")
    operator: str    # Operator like "contains", "equals", "gt", "regex", etc.
    value: Any       # Value to compare against

    # For regex patterns
    _compiled_regex: Optional[Pattern] = None

    def __post_init__(self):
        """Initialize after the dataclass constructor."""
        if self.operator == "regex" and isinstance(self.value, str):
            try:
                self._compiled_regex = re.compile(self.value, re.IGNORECASE)
            except re.error as e:
                logger.error(f"Invalid regex pattern '{self.value}': {str(e)}")
                self._compiled_regex = None

    def evaluate(self, context: Dict[str, Any]) -> bool:
        """Evaluate this condition against the context.

        Args:
            context: The context to evaluate against.

        Returns:
            True if the condition matches, False otherwise.
        """
        # Get the value from the context using dot notation
        try:
            value = self._get_field_value(context, self.field_path)
        except (KeyError, TypeError, AttributeError):
            # Field doesn't exist or can't be accessed
            return False

        # Check if the field is None
        if value is None:
            return self.operator == "is_none"

        # Evaluate based on the operator
        try:
            if self.operator == "contains":
                if isinstance(value, str) and isinstance(self.value, str):
                    return self.value.lower() in value.lower()
                elif isinstance(value, list):
                    return self.value in value
                return False

            elif self.operator == "not_contains":
                if isinstance(value, str) and isinstance(self.value, str):
                    return self.value.lower() not in value.lower()
                elif isinstance(value, list):
                    return self.value not in value
                return True

            elif self.operator == "equals":
                return value == self.value

            elif self.operator == "not_equals":
                return value != self.value

            elif self.operator == "gt" or self.operator == "greater_than":
                return value > self.value

            elif self.operator == "lt" or self.operator == "less_than":
                return value < self.value

            elif self.operator == "gte" or self.operator == "greater_than_or_equal":
                return value >= self.value

            elif self.operator == "lte" or self.operator == "less_than_or_equal":
                return value <= self.value

            elif self.operator == "regex":
                if not isinstance(value, str):
                    return False
                if self._compiled_regex is None:
                    return False
                return bool(self._compiled_regex.search(value))

            elif self.operator == "is_empty":
                if isinstance(value, str):
                    return value.strip() == ""
                elif isinstance(value, (list, dict)):
                    return len(value) == 0
                return False

            elif self.operator == "is_not_empty":
                if isinstance(value, str):
                    return value.strip() != ""
                elif isinstance(value, (list, dict)):
                    return len(value) > 0
                return True

            elif self.operator == "length_equals":
                if hasattr(value, "__len__"):
                    return len(value) == self.value
                return False

            elif self.operator == "length_gt":
                if hasattr(value, "__len__"):
                    return len(value) > self.value
                return False

            elif self.operator == "in":
                if isinstance(self.value, list):
                    return value in self.value
                return False

            elif self.operator == "not_in":
                if isinstance(self.value, list):
                    return value not in self.value
                return True

            elif self.operator == "is_none":
                return value is None

            elif self.operator == "is_not_none":
                return value is not None

            else:
                logger.warning(f"Unknown operator: {self.operator}")
                return False

        except Exception as e:
            logger.error(f"Error evaluating condition: {str(e)}")
            return False

    def _get_field_value(self, obj: Any, path: str) -> Any:
        """Get a value from an object using dot notation path.

        Args:
            obj: The object to get the value from.
            path: The dot notation path to the field.

        Returns:
            The value at the path.

        Raises:
            KeyError, AttributeError, TypeError: If the path doesn't exist.
        """
        if not path:
            return obj

        parts = path.split(".", 1)
        key = parts[0]

        if isinstance(obj, dict):
            value = obj[key]
        elif isinstance(obj, list) and key.isdigit():
            value = obj[int(key)]
        else:
            value = getattr(obj, key)

        if len(parts) > 1:
            return self._get_field_value(value, parts[1])
        return value


@dataclass
class Rule:
    """Represents a conditional action rule with multiple conditions."""

    name: str
    description: str
    action: str
    conditions: List[RuleCondition]
    match_all: bool = True  # If True, all conditions must match; if False, any condition can match
    created_at: datetime.datetime = field(default_factory=datetime.datetime.now)
    updated_at: datetime.datetime = field(default_factory=datetime.datetime.now)
    enabled: bool = True
    priority: int = 0  # Higher priority rules are evaluated first

    def evaluate(self, context: Dict[str, Any]) -> bool:
        """Evaluate whether the rule matches for the given context.

        Args:
            context: The context to evaluate the rule against.

        Returns:
            True if the rule matches, False otherwise.
        """
        if not self.enabled or not self.conditions:
            return False

        # Evaluate all conditions
        if self.match_all:
            # All conditions must match
            return all(condition.evaluate(context) for condition in self.conditions)
        else:
            # Any condition can match
            return any(condition.evaluate(context) for condition in self.conditions)

    def to_dict(self) -> Dict[str, Any]:
        """Convert the rule to a dictionary for serialization.

        Returns:
            Dictionary representation of the rule.
        """
        return {
            "name": self.name,
            "description": self.description,
            "action": self.action,
            "conditions": [
                {
                    "field_path": c.field_path,
                    "operator": c.operator,
                    "value": c.value
                }
                for c in self.conditions
            ],
            "match_all": self.match_all,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "enabled": self.enabled,
            "priority": self.priority
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Rule':
        """Create a rule from a dictionary.

        Args:
            data: Dictionary representation of a rule.

        Returns:
            A new Rule instance.
        """
        conditions = [
            RuleCondition(
                field_path=c["field_path"],
                operator=c["operator"],
                value=c["value"]
            )
            for c in data.get("conditions", [])
        ]

        try:
            created_at = datetime.datetime.fromisoformat(data.get("created_at", datetime.datetime.now().isoformat()))
        except (ValueError, TypeError):
            created_at = datetime.datetime.now()

        try:
            updated_at = datetime.datetime.fromisoformat(data.get("updated_at", datetime.datetime.now().isoformat()))
        except (ValueError, TypeError):
            updated_at = datetime.datetime.now()

        return cls(
            name=data["name"],
            description=data["description"],
            action=data["action"],
            conditions=conditions,
            match_all=data.get("match_all", True),
            created_at=created_at,
            updated_at=updated_at,
            enabled=data.get("enabled", True),
            priority=data.get("priority", 0)
        )

class RuleEngine:
    """Engine for evaluating conditional action rules with persistence."""

    def __init__(self, rules_dir: Optional[str] = None):
        """Initialize the rule engine.

        Args:
            rules_dir: Optional directory to store rule files. If None, uses a temporary directory.
        """
        if rules_dir is None:
            # Use default location in user's home directory
            self.rules_dir = os.path.join(str(Path.home()), ".audiolife", "rules")
        else:
            self.rules_dir = rules_dir

        # Create rules directory if it doesn't exist
        os.makedirs(self.rules_dir, exist_ok=True)

        # Initialize rules
        self.rules: List[Rule] = []
        self.load_rules()

        # Add default rules if no rules exist
        if not self.rules:
            self._initialize_default_rules()
            self.save_rules()

    def _initialize_default_rules(self) -> None:
        """Initialize the default set of rules."""
        # Rule 1: If action items contain "schedule", suggest Calendar
        self.rules.append(Rule(
            name="schedule_calendar",
            description="If action items contain 'schedule', suggest Calendar",
            action="calendar",
            conditions=[
                RuleCondition(
                    field_path="action_items",
                    operator="is_not_empty",
                    value=None
                ),
                RuleCondition(
                    field_path="action_items",
                    operator="contains",
                    value="schedule"
                )
            ],
            match_all=True,
            priority=10
        ))

        # Rule 2: If summary mentions "coaching", suggest Evernote
        self.rules.append(Rule(
            name="coaching_evernote",
            description="If summary mentions 'coaching', suggest Evernote",
            action="evernote",
            conditions=[
                RuleCondition(
                    field_path="summary",
                    operator="contains",
                    value="coaching"
                )
            ],
            match_all=True,
            priority=20
        ))

        # Rule 3: If bullets mention "task" or "follow up", suggest CSV
        self.rules.append(Rule(
            name="task_csv",
            description="If bullets mention 'task' or 'follow up', suggest CSV export",
            action="csv",
            conditions=[
                RuleCondition(
                    field_path="key_points",
                    operator="is_not_empty",
                    value=None
                ),
                RuleCondition(
                    field_path="key_points",
                    operator="contains",
                    value="task"
                )
            ],
            match_all=False  # Any condition can match
        ))

        # Add a second rule for "follow up" to make it more flexible
        self.rules.append(Rule(
            name="followup_csv",
            description="If bullets mention 'follow up', suggest CSV export",
            action="csv",
            conditions=[
                RuleCondition(
                    field_path="key_points",
                    operator="is_not_empty",
                    value=None
                ),
                RuleCondition(
                    field_path="key_points",
                    operator="contains",
                    value="follow up"
                )
            ],
            match_all=True
        ))

        # Rule 4: If coaching + 2+ speakers, suggest Speaker Analytics
        self.rules.append(Rule(
            name="coaching_speaker_analytics",
            description="If coaching discussion with 2+ speakers, suggest Speaker Analytics",
            action="speaker_analytics",
            conditions=[
                RuleCondition(
                    field_path="summary",
                    operator="contains",
                    value="coaching"
                ),
                RuleCondition(
                    field_path="speakers",
                    operator="length_gt",
                    value=1
                )
            ],
            match_all=True,
            priority=30
        ))

        # Rule 5: If 2+ red sentiment blocks, suggest review transcript
        self.rules.append(Rule(
            name="negative_sentiment_review",
            description="If multiple negative sentiment blocks detected, suggest transcript review",
            action="review_transcript",
            conditions=[
                RuleCondition(
                    field_path="sentiment.timeline",
                    operator="is_not_empty",
                    value=None
                ),
                RuleCondition(
                    field_path="sentiment.negative_count",
                    operator="gt",
                    value=1
                )
            ],
            match_all=True
        ))

        # Rule 6: Calendar integration for meetings
        self.rules.append(Rule(
            name="meeting_calendar",
            description="If transcript mentions meeting dates/times, suggest Calendar integration",
            action="calendar",
            conditions=[
                RuleCondition(
                    field_path="transcript.text",
                    operator="regex",
                    value=r"(meet|meeting|schedule|calendar|appointment)\s+on\s+\w+day"
                )
            ],
            priority=25
        ))

        # Rule 7: Project mentions - suggest project management integration
        self.rules.append(Rule(
            name="project_management",
            description="If transcript mentions project work with tasks, suggest PM integration",
            action="project_tool",
            conditions=[
                RuleCondition(
                    field_path="transcript.text",
                    operator="contains",
                    value="project"
                ),
                RuleCondition(
                    field_path="action_items",
                    operator="length_gt",
                    value=2
                )
            ],
            match_all=True,
            priority=15
        ))

    def add_rule(self, rule: Rule) -> None:
        """Add a new rule to the engine and save it.

        Args:
            rule: The rule to add.
        """
        # Update timestamp
        rule.updated_at = datetime.datetime.now()

        # Check if rule with this name already exists
        for i, existing_rule in enumerate(self.rules):
            if existing_rule.name == rule.name:
                # Replace the existing rule
                self.rules[i] = rule
                self.save_rules()
                logger.info(f"Updated existing rule: {rule.name}")
                return

        # Add new rule
        self.rules.append(rule)
        # Sort rules by priority (highest first)
        self.rules.sort(key=lambda r: r.priority, reverse=True)
        self.save_rules()
        logger.info(f"Added new rule: {rule.name}")

    def delete_rule(self, rule_name: str) -> bool:
        """Delete a rule by name.

        Args:
            rule_name: The name of the rule to delete.

        Returns:
            True if the rule was deleted, False if not found.
        """
        for i, rule in enumerate(self.rules):
            if rule.name == rule_name:
                del self.rules[i]
                self.save_rules()
                logger.info(f"Deleted rule: {rule_name}")
                return True

        logger.warning(f"Rule not found for deletion: {rule_name}")
        return False

    def get_rule(self, rule_name: str) -> Optional[Rule]:
        """Get a rule by name.

        Args:
            rule_name: The name of the rule to get.

        Returns:
            The rule if found, None otherwise.
        """
        for rule in self.rules:
            if rule.name == rule_name:
                return rule

        return None

    def get_all_rules(self) -> List[Rule]:
        """Get all rules.

        Returns:
            A list of all rules.
        """
        return self.rules.copy()

    def evaluate_rules(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Evaluate all rules for the given context.

        Args:
            context: The context to evaluate rules against.

        Returns:
            A list of matching rule actions and descriptions.
        """
        # Pre-process the context for more advanced evaluations
        processed_context = self._preprocess_context(context)

        matching_rules = []

        for rule in self.rules:
            if not rule.enabled:
                continue

            if rule.evaluate(processed_context):
                matching_rules.append({
                    "name": rule.name,
                    "action": rule.action,
                    "description": rule.description,
                    "priority": rule.priority
                })

        # Sort by priority
        matching_rules.sort(key=lambda r: r.get("priority", 0), reverse=True)

        return matching_rules

    def _preprocess_context(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Preprocess the context to make it easier to evaluate rules.

        Args:
            context: The raw context.

        Returns:
            Processed context with additional derived fields.
        """
        processed = context.copy()

        # Calculate number of negative sentiment blocks
        if "sentiment" in processed and "timeline" in processed["sentiment"]:
            negative_count = sum(1 for block in processed["sentiment"]["timeline"]
                            if "sentiment" in block and block["sentiment"] < -0.5)
            processed.setdefault("sentiment", {})["negative_count"] = negative_count

            positive_count = sum(1 for block in processed["sentiment"]["timeline"]
                            if "sentiment" in block and block["sentiment"] > 0.5)
            processed.setdefault("sentiment", {})["positive_count"] = positive_count

        # Flatten key_points if it's a list of dictionaries
        if "key_points" in processed and isinstance(processed["key_points"], list):
            if processed["key_points"] and isinstance(processed["key_points"][0], dict):
                processed["key_points"] = [point.get("text", "") if isinstance(point, dict) else point
                                         for point in processed["key_points"]]

        # Ensure action_items is a list
        if "action_items" in processed and not isinstance(processed["action_items"], list):
            if isinstance(processed["action_items"], str):
                processed["action_items"] = [processed["action_items"]]

        # If transcript is a string, convert it to a dictionary with a text field
        if "transcript" in processed and isinstance(processed["transcript"], str):
            processed["transcript"] = {"text": processed["transcript"]}

        return processed

    def save_rules(self, file_path: Optional[str] = None) -> None:
        """Save all rules to a JSON file.

        Args:
            file_path: Optional path to the file. If None, uses the default path.
        """
        if file_path is None:
            file_path = os.path.join(self.rules_dir, "rules.json")

        rules_data = [rule.to_dict() for rule in self.rules]

        try:
            with open(file_path, "w") as f:
                json.dump(rules_data, f, indent=2)

            logger.info(f"Saved {len(rules_data)} rules to {file_path}")
        except Exception as e:
            logger.error(f"Error saving rules: {str(e)}")

    def load_rules(self, file_path: Optional[str] = None) -> None:
        """Load rules from a JSON file.

        Args:
            file_path: Optional path to the file. If None, uses the default path.
        """
        if file_path is None:
            file_path = os.path.join(self.rules_dir, "rules.json")

        if not os.path.exists(file_path):
            logger.info(f"Rules file not found: {file_path}")
            return

        try:
            with open(file_path, "r") as f:
                rules_data = json.load(f)

            self.rules = [Rule.from_dict(rule_data) for rule_data in rules_data]

            # Sort rules by priority
            self.rules.sort(key=lambda r: r.priority, reverse=True)

            logger.info(f"Loaded {len(self.rules)} rules from {file_path}")
        except Exception as e:
            logger.error(f"Error loading rules: {str(e)}")
            # Initialize empty rules list
            self.rules = []

    def import_rules(self, file_path: str) -> int:
        """Import rules from a JSON file.

        Args:
            file_path: Path to the file to import.

        Returns:
            Number of rules imported.
        """
        try:
            with open(file_path, "r") as f:
                rules_data = json.load(f)

            # Create temporary rules to validate
            temp_rules = []
            for rule_data in rules_data:
                try:
                    rule = Rule.from_dict(rule_data)
                    temp_rules.append(rule)
                except Exception as e:
                    logger.error(f"Error importing rule: {str(e)}")

            # If all rules are valid, add them to the engine
            for rule in temp_rules:
                self.add_rule(rule)

            return len(temp_rules)
        except Exception as e:
            logger.error(f"Error importing rules: {str(e)}")
            return 0

    def export_rules(self, file_path: str) -> bool:
        """Export rules to a JSON file.

        Args:
            file_path: Path to the file to export to.

        Returns:
            True if the export was successful, False otherwise.
        """
        try:
            rules_data = [rule.to_dict() for rule in self.rules]

            with open(file_path, "w") as f:
                json.dump(rules_data, f, indent=2)

            logger.info(f"Exported {len(rules_data)} rules to {file_path}")
            return True
        except Exception as e:
            logger.error(f"Error exporting rules: {str(e)}")
            return False

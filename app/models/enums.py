"""Business enums: mission statuses, destinations, logbook levels and roles."""

from enum import Enum


class MissionStatus(str, Enum):
    DRAFT = "DRAFT"
    PLANNED = "PLANNED"
    LAUNCHED = "LAUNCHED"
    COMPLETED = "COMPLETED"
    ABORTED = "ABORTED"

    @property
    def label(self) -> str:
        return status_labels[self]

    @property
    def tone(self) -> str:
        return status_tones[self]

    @property
    def is_terminal(self) -> bool:
        return self in (MissionStatus.COMPLETED, MissionStatus.ABORTED)

    def can_transition_to(self, target: "MissionStatus") -> bool:
        return target in status_transitions[self]


# French labels, also written into logbook entries (stored in French).
status_labels = {
    MissionStatus.DRAFT: "Brouillon",
    MissionStatus.PLANNED: "Planifiée",
    MissionStatus.LAUNCHED: "En vol",
    MissionStatus.COMPLETED: "Terminée",
    MissionStatus.ABORTED: "Avortée",
}

status_tones = {
    MissionStatus.DRAFT: "neutral",
    MissionStatus.PLANNED: "info",
    MissionStatus.LAUNCHED: "accent",
    MissionStatus.COMPLETED: "success",
    MissionStatus.ABORTED: "danger",
}

status_progress = {
    MissionStatus.DRAFT: 5,
    MissionStatus.PLANNED: 30,
    MissionStatus.LAUNCHED: 70,
    MissionStatus.COMPLETED: 100,
    MissionStatus.ABORTED: 100,
}

# Allowed transitions from one status to another.
status_transitions = {
    MissionStatus.DRAFT: {MissionStatus.PLANNED, MissionStatus.ABORTED},
    MissionStatus.PLANNED: {MissionStatus.LAUNCHED, MissionStatus.ABORTED},
    MissionStatus.LAUNCHED: {MissionStatus.COMPLETED, MissionStatus.ABORTED},
    MissionStatus.COMPLETED: set(),
    MissionStatus.ABORTED: set(),
}


class Destination(str, Enum):
    LOW_EARTH_ORBIT = "LOW_EARTH_ORBIT"
    MOON = "MOON"
    MARS = "MARS"
    VENUS = "VENUS"
    JUPITER = "JUPITER"
    DEEP_SPACE = "DEEP_SPACE"


destination_labels = {
    Destination.LOW_EARTH_ORBIT: "Orbite basse",
    Destination.MOON: "Lune",
    Destination.MARS: "Mars",
    Destination.VENUS: "Vénus",
    Destination.JUPITER: "Jupiter",
    Destination.DEEP_SPACE: "Espace lointain",
}


class LogLevel(str, Enum):
    INFO = "INFO"
    WARN = "WARN"
    CRITICAL = "CRITICAL"

    @property
    def tone(self) -> str:
        return log_tones[self]


log_tones = {
    LogLevel.INFO: "info",
    LogLevel.WARN: "warn",
    LogLevel.CRITICAL: "danger",
}


class Role(str, Enum):
    VIEWER = "VIEWER"
    OPERATOR = "OPERATOR"
    ADMIN = "ADMIN"

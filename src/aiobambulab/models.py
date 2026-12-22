"""Models for aiobambulab."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import timedelta
from enum import IntFlag, StrEnum, auto
import math
from string import ascii_uppercase
from typing import TYPE_CHECKING, Any, Final, Self

from .filaments import FILAMENT_PRESETS
from .stages import STAGES, PrintStage

if TYPE_CHECKING:
    from collections.abc import Mapping


class PrinterModel(StrEnum):
    """The printer models this library knows."""

    A1 = "A1"
    A1_MINI = "A1 mini"
    A2L = "A2L"
    H2C = "H2C"
    H2D = "H2D"
    H2D_PRO = "H2D Pro"
    H2S = "H2S"
    H3C = "H3C"
    P1P = "P1P"
    P1S = "P1S"
    P2S = "P2S"
    P3C = "P3C"
    X1C = "X1 Carbon"
    X1E = "X1E"
    X2D = "X2D"


class PrinterFeature(IntFlag):
    """What a printer has that only its model tells.

    A printer with a part can be read and controlled through it.
    """

    CHAMBER_TEMPERATURE = auto()
    CAMERA_IMAGES = auto()
    CAMERA_STREAM = auto()
    DOOR_SENSOR = auto()
    TOP_COVER_SENSOR = auto()
    TOOL_CHANGER = auto()


class PrintState(StrEnum):
    """What the printer is doing with its print job."""

    IDLE = "idle"
    INITIALIZING = "initializing"
    SLICING = "slicing"
    PREPARING = "preparing"
    PRINTING = "printing"
    PAUSED = "paused"
    FINISHED = "finished"
    FAILED = "failed"


class SpeedProfile(StrEnum):
    """The speed profile of the printer."""

    SILENT = "silent"
    STANDARD = "standard"
    SPORT = "sport"
    LUDICROUS = "ludicrous"


class Fan(StrEnum):
    """The fans of a printer that can be set to a speed.

    A printer has one auxiliary fan, or one on the left, on the right or both.
    """

    PART_COOLING = "part_cooling"
    AUXILIARY = "auxiliary"
    LEFT_AUXILIARY = "left_auxiliary"
    RIGHT_AUXILIARY = "right_auxiliary"
    CHAMBER = "chamber"


class ErrorSeverity(StrEnum):
    """How bad a problem is that the printer reports."""

    FATAL = "fatal"
    SERIOUS = "serious"
    COMMON = "common"
    INFO = "info"


class AmsModel(StrEnum):
    """The kinds of AMS this library knows."""

    AMS = "AMS"
    AMS_LITE = "AMS Lite"
    AMS_2_PRO = "AMS 2 Pro"
    AMS_HT = "AMS HT"
    AMS_3H = "AMS 3H"
    AMS_3P = "AMS 3P"


class AmsFeature(IntFlag):
    """What an AMS measures or does that only its kind tells."""

    HUMIDITY = auto()
    TEMPERATURE = auto()
    DRYING = auto()


class ExtruderPosition(StrEnum):
    """Where an extruder is on the toolhead.

    A printer with one extruder has the right one.
    """

    RIGHT = "right"
    LEFT = "left"


class TrayState(StrEnum):
    """What a tray of an AMS holds.

    The filament of a tray that is loaded is in an extruder.
    """

    EMPTY = "empty"
    READY = "ready"
    LOADED = "loaded"


class RackSlotState(StrEnum):
    """What a slot of the nozzle rack holds.

    The nozzle of a slot that is mounted is on an extruder.
    """

    DOCKED = "docked"
    MOUNTED = "mounted"
    EMPTY = "empty"


class ToolType(StrEnum):
    """What the part on an extruder, or in a slot of the rack, is made to do."""

    NOZZLE = "nozzle"
    CUTTER = "cutter"
    PEN = "pen"


class NozzleMaterial(StrEnum):
    """What a nozzle is made of."""

    STAINLESS_STEEL = "stainless_steel"
    HARDENED_STEEL = "hardened_steel"
    TUNGSTEN_CARBIDE = "tungsten_carbide"


class NozzleFlow(StrEnum):
    """How much filament a nozzle is made to let through."""

    STANDARD = "standard"
    HIGH = "high"
    TPU_HIGH = "tpu_high"
    TPU_285 = "tpu_285"
    E3D_HIGH = "e3d_high"


class NozzleModel(StrEnum):
    """A nozzle, by its flow and its diameter in mm.

    Only a standard and a high flow nozzle come in every diameter.
    """

    STANDARD_0_2 = "standard_0_2"
    STANDARD_0_4 = "standard_0_4"
    STANDARD_0_6 = "standard_0_6"
    STANDARD_0_8 = "standard_0_8"
    HIGH_0_2 = "high_0_2"
    HIGH_0_4 = "high_0_4"
    HIGH_0_6 = "high_0_6"
    HIGH_0_8 = "high_0_8"
    TPU_HIGH_0_4 = "tpu_high_0_4"
    TPU_HIGH_0_6 = "tpu_high_0_6"
    TPU_285_0_4 = "tpu_285_0_4"
    TPU_285_0_6 = "tpu_285_0_6"
    E3D_HIGH_0_4 = "e3d_high_0_4"
    E3D_HIGH_0_6 = "e3d_high_0_6"


_PRODUCT_NAME_PREFIX: Final = "Bambu Lab "

# Product names that differ from the name of the model.
_MODEL_ALIASES: Final = {"X1-Carbon": PrinterModel.X1C}

_CHAMBER: Final = PrinterFeature.CHAMBER_TEMPERATURE
_DOOR: Final = PrinterFeature.DOOR_SENSOR
_DOOR_AND_COVER: Final = _DOOR | PrinterFeature.TOP_COVER_SENSOR

_FEATURES: Final[dict[PrinterModel, PrinterFeature]] = {
    PrinterModel.A1: PrinterFeature.CAMERA_IMAGES,
    PrinterModel.A1_MINI: PrinterFeature.CAMERA_IMAGES,
    PrinterModel.A2L: PrinterFeature.CAMERA_IMAGES,
    PrinterModel.H2C: _CHAMBER | PrinterFeature.CAMERA_STREAM | _DOOR_AND_COVER,
    PrinterModel.H2D: _CHAMBER | PrinterFeature.CAMERA_STREAM | _DOOR_AND_COVER,
    PrinterModel.H2D_PRO: _CHAMBER | PrinterFeature.CAMERA_STREAM | _DOOR_AND_COVER,
    PrinterModel.H2S: _CHAMBER | PrinterFeature.CAMERA_STREAM | _DOOR_AND_COVER,
    PrinterModel.H3C: (
        _CHAMBER | PrinterFeature.CAMERA_STREAM | _DOOR | PrinterFeature.TOOL_CHANGER
    ),
    PrinterModel.P1P: PrinterFeature.CAMERA_IMAGES,
    PrinterModel.P1S: PrinterFeature.CAMERA_IMAGES,
    PrinterModel.P2S: _CHAMBER | PrinterFeature.CAMERA_STREAM | _DOOR,
    PrinterModel.P3C: (
        _CHAMBER | PrinterFeature.CAMERA_STREAM | _DOOR | PrinterFeature.TOOL_CHANGER
    ),
    PrinterModel.X1C: _CHAMBER | PrinterFeature.CAMERA_STREAM | _DOOR,
    PrinterModel.X1E: _CHAMBER | PrinterFeature.CAMERA_STREAM | _DOOR,
    PrinterModel.X2D: _CHAMBER | PrinterFeature.CAMERA_STREAM | _DOOR,
}

# The fans by what they do, as newer firmware tells it. The same part is on the
# left of one model and on the right of another.
_FAN_FUNCTIONS: Final[dict[int | None, Fan]] = {
    0: Fan.PART_COOLING,
    1: Fan.AUXILIARY,
    2: Fan.CHAMBER,
    5: Fan.LEFT_AUXILIARY,
    6: Fan.RIGHT_AUXILIARY,
}

# The number of each fan in G-code, and where older firmware reports its speed.
_FAN_FIELDS: Final = {
    Fan.PART_COOLING: (1, "cooling_fan_speed"),
    Fan.AUXILIARY: (2, "big_fan1_speed"),
    Fan.CHAMBER: (3, "big_fan2_speed"),
}

# These only have a part cooling fan, like a P1P without its upgrade kit.
_MODELS_WITH_ONE_FAN: Final = frozenset(
    {PrinterModel.A1, PrinterModel.A1_MINI, PrinterModel.A2L}
)

# The first firmware of a printer that reports these.
_FIRMWARE: Final[dict[PrinterModel, tuple[tuple[str, PrinterFeature], ...]]] = {
    PrinterModel.X1C: (("01.07.00.00", PrinterFeature.DOOR_SENSOR),),
    PrinterModel.X1E: (("01.01.02.00", PrinterFeature.DOOR_SENSOR),),
}

_AMS_SENSORS: Final = AmsFeature.HUMIDITY | AmsFeature.TEMPERATURE
_AMS_ALL: Final = _AMS_SENSORS | AmsFeature.DRYING

# The AMS 3H and the AMS 3P measure each of their zones apart, which this
# library does not read yet.
_AMS_FEATURES: Final[dict[AmsModel, AmsFeature]] = {
    AmsModel.AMS: _AMS_SENSORS,
    AmsModel.AMS_LITE: AmsFeature(0),
    AmsModel.AMS_2_PRO: _AMS_ALL,
    AmsModel.AMS_HT: _AMS_ALL,
    AmsModel.AMS_3H: AmsFeature.DRYING,
    AmsModel.AMS_3P: AmsFeature(0),
}

# The first firmware of a printer that reports these for its AMS units. None
# when no version is known to.
_AMS_FIRMWARE: Final[dict[PrinterModel, tuple[tuple[str | None, AmsFeature], ...]]] = {
    PrinterModel.A1: (("01.06.10.33", _AMS_ALL),),
    PrinterModel.A1_MINI: (("01.06.10.33", _AMS_ALL),),
    PrinterModel.P1P: (
        ("01.07.50.18", _AMS_SENSORS),
        ("01.08.00.00", AmsFeature.DRYING),
    ),
    PrinterModel.P1S: (
        ("01.07.50.18", _AMS_SENSORS),
        ("01.08.00.00", AmsFeature.DRYING),
    ),
    PrinterModel.X1C: (
        ("01.08.50.18", AmsFeature.HUMIDITY),
        ("01.09.00.00", AmsFeature.DRYING),
    ),
    PrinterModel.X1E: ((None, AmsFeature.HUMIDITY | AmsFeature.DRYING),),
}

# X1Plus, a firmware for the X1 that is not from Bambu Lab, numbers its
# versions from 99. It has what the version it is built on has.
_X1PLUS_FIRST_VERSION: Final = 99
_X1PLUS_BASE_VERSION: Final = (1, 8, 2, 0)


# The states of a print job, as a printer reports them.
_PRINT_STATES: Final = {
    "IDLE": PrintState.IDLE,
    "INIT": PrintState.INITIALIZING,
    "SLICING": PrintState.SLICING,
    "PREPARE": PrintState.PREPARING,
    "RUNNING": PrintState.PRINTING,
    "PAUSE": PrintState.PAUSED,
    "FINISH": PrintState.FINISHED,
    "FAILED": PrintState.FAILED,
}

SPEED_PROFILES: Final = {
    1: SpeedProfile.SILENT,
    2: SpeedProfile.STANDARD,
    3: SpeedProfile.SPORT,
    4: SpeedProfile.LUDICROUS,
}

_CHAMBER_LIGHT: Final = "chamber_light"

_ERROR_SEVERITIES: Final = {
    1: ErrorSeverity.FATAL,
    2: ErrorSeverity.SERIOUS,
    3: ErrorSeverity.COMMON,
    4: ErrorSeverity.INFO,
}

# A printer reports the speed of a fan as a level up to this one.
_MAX_FAN_LEVEL: Final = 15

# What a printer reports as the tray it prints from, when that is not a tray
# of an AMS.
_EXTERNAL_SPOOL: Final = 254
# An AMS with one tray has an id from this number on, and is the tray itself.
_FIRST_SINGLE_TRAY_AMS: Final = 128
_LAST_SINGLE_TRAY_AMS: Final = 135
_TRAYS_PER_AMS: Final = 4

# A printer with one external spool reports it with the first id. A printer
# with two extruders has one for each, and the second id is the left one.
_EXTERNAL_SPOOLS: Final = {
    255: ExtruderPosition.RIGHT,
    254: ExtruderPosition.LEFT,
}
# What an extruder reports as its tray when no filament is loaded.
_NO_TRAY: Final = 0xFF

_EXTRUDER_POSITIONS: Final = {0: ExtruderPosition.RIGHT, 1: ExtruderPosition.LEFT}

# A nozzle has the id of where it is: an extruder, or from this id on a slot
# of the nozzle rack.
_FIRST_RACK_SLOT: Final = 16
_LAST_RACK_SLOT: Final = 31
_RACK_SLOTS: Final = 6
# The printers that change whole tools have one slot for each tool.
_TOOLS: Final = {PrinterModel.H3C: 9, PrinterModel.P3C: 7}
_LAST_TOOL_SLOT: Final = _FIRST_RACK_SLOT + max(_TOOLS.values())

# A printer reports the type of a nozzle as a code like `HS01`: the letter of a
# nozzle, its flow, and two digits for its material.
_NOZZLE_CODE_LENGTH: Final = 4
_NOZZLE_FLOWS: Final = {
    "S": NozzleFlow.STANDARD,
    "A": NozzleFlow.STANDARD,
    "X": NozzleFlow.STANDARD,
    "H": NozzleFlow.HIGH,
    "E": NozzleFlow.HIGH,
    "U": NozzleFlow.TPU_HIGH,
    "T": NozzleFlow.TPU_285,
    "B": NozzleFlow.E3D_HIGH,
}
_NOZZLE_MATERIALS: Final = {
    "00": NozzleMaterial.STAINLESS_STEEL,
    "01": NozzleMaterial.HARDENED_STEEL,
    "05": NozzleMaterial.TUNGSTEN_CARBIDE,
}
_UNKNOWN_NOZZLE: Final = "N/A"

# What the second to last digit of what a zone of an AMS reports about itself
# is while the zone dries: it checks, or it heats.
_DRYING: Final = {1, 2}

# The kind of an AMS, as the last digit of what it reports about itself.
_AMS_MODELS: Final = {
    1: AmsModel.AMS,
    2: AmsModel.AMS_LITE,
    3: AmsModel.AMS_2_PRO,
    4: AmsModel.AMS_HT,
    5: AmsModel.AMS_LITE,
    6: AmsModel.AMS_3H,
    7: AmsModel.AMS_3P,
}

# Where the trays of an AMS start in the flags of the trays that hold a spool.
# Those of a unit with four trays follow those of the unit before it, and each
# AMS HT has one flag.
_AMS_WITH_FOUR_TRAYS: Final = {1, 2, 3}
_MAX_AMS_WITH_FOUR_TRAYS: Final = 4
_AMS_HT: Final = 4
_FIRST_SPOOL_FLAG_OF_AMS_HT: Final = 16
_FIRST_SPOOL_FLAG: Final = {5: 24, 6: 28, 7: 37}

# The kind of an AMS, as the start of the name of its module.
_AMS_MODULES: Final = {
    "ams": AmsModel.AMS,
    "ams_f1": AmsModel.AMS_LITE,
    "n3f": AmsModel.AMS_2_PRO,
    "n3s": AmsModel.AMS_HT,
    "n10a": AmsModel.AMS_3H,
    "n11a": AmsModel.AMS_3P,
}

# The AMS built into a printer that changes tools. Some firmware names its
# module without the id that the unit has in the status.
_BUILT_IN_AMS: Final = {AmsModel.AMS_3H: 32, AmsModel.AMS_3P: 36}

# How a printer tells that it only accepts commands that are signed.
_FUN_SIGNATURE_REQUIRED: Final = 0x20000000
_HOME_FLAG_UPGRADE_KIT: Final = 0x04000000
_FLAG3_AUTHORIZATION_CONTROL: Final = 0x10

# The X1 tells that its door is open in other flags than later printers.
_DOOR_IN_HOME_FLAG: Final = {PrinterModel.X1C, PrinterModel.X1E}
_DOOR_OPEN: Final = 1 << 23
_TOP_COVER_OPEN: Final = 1 << 24


def _as_float(value: Any) -> float | None:
    """Return the value as a float, or None if it is not a finite number."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _as_int(value: Any) -> int | None:
    """Return the value as an integer, or None if it is not a number."""
    number = _as_float(value)
    return None if number is None else int(number)


def _as_degrees(value: Any) -> int | None:
    """Return a temperature in whole degrees, like the printer shows it.

    Some printers report temperatures in steps of 1/32 degree. That is more
    than their sensors can tell, and it changes with every report.
    """
    number = _as_float(value)
    return None if number is None else round(number)


def _as_text(value: Any) -> str | None:
    """Return the value as text, or None if it is empty or not text."""
    if not isinstance(value, str):
        return None
    return value.strip() or None


def _serial(value: Any) -> str | None:
    """Return a serial number, or None for a part that has not told its own yet."""
    serial = _as_text(value)
    return None if serial == "N/A" else serial


def _model_from_hardware(
    hardware_version: str, project_name: str
) -> PrinterModel | None:
    """Return the model of a printer that does not report its product name."""
    if hardware_version == "AP02":
        return PrinterModel.X1E
    if project_name == "N1":
        return PrinterModel.A1_MINI
    return {
        ("AP04", "C11"): PrinterModel.P1P,
        ("AP04", "C12"): PrinterModel.P1S,
        ("AP05", "N2S"): PrinterModel.A1,
        ("AP05", ""): PrinterModel.X1C,
    }.get((hardware_version, project_name))


def _ams_label(ams_id: int, model: AmsModel | None) -> str | None:
    """Return the name that the apps of Bambu Lab show for an AMS, if any."""
    if model is not AmsModel.AMS_LITE:
        if _FIRST_SINGLE_TRAY_AMS <= ams_id <= _LAST_SINGLE_TRAY_AMS:
            return f"HT-{ascii_uppercase[ams_id - _FIRST_SINGLE_TRAY_AMS]}"
        if 0 <= ams_id < _MAX_AMS_WITH_FOUR_TRAYS:
            return f"AMS-{ascii_uppercase[ams_id]}"
    return model.value if model else None


@dataclass(frozen=True, slots=True, kw_only=True)
class AmsInfo:
    """What an AMS is: its kind, its serial number and its versions.

    The id is the one of the `Ams` in the state of the printer.
    """

    id: int
    model: AmsModel | None = None
    serial: str | None = None
    firmware_version: str | None = None
    hardware_version: str | None = None

    @property
    def label(self) -> str | None:
        """Return the name that the apps of Bambu Lab show for the unit.

        That is `AMS-A` for the first unit and `HT-A` for the first one with
        one tray. An AMS that a printer can only have one of, like an AMS
        Lite or one that is built in, goes by the name of its kind.
        """
        return _ams_label(self.id, self.model)


def _ams_module_id(module: dict[str, Any], model: AmsModel, number: str) -> int | None:
    """Return the id of the AMS that a module is of."""
    if number.isdecimal():
        return int(number)
    if model not in _BUILT_IN_AMS:
        return None
    module_id = _as_int(module.get("id"))
    return _BUILT_IN_AMS[model] if module_id is None else module_id


def _ams_info(modules: list[dict[str, Any]]) -> dict[int, AmsInfo]:
    """Return the AMS units among the modules a printer reports, by their id."""
    units = []
    for module in modules:
        kind, _, number = str(module.get("name", "")).partition("/")
        if (model := _AMS_MODULES.get(kind)) is None:
            continue
        if (ams_id := _ams_module_id(module, model, number)) is None:
            continue
        units.append(
            AmsInfo(
                id=ams_id,
                model=model,
                serial=_serial(module.get("sn")),
                firmware_version=_as_text(module.get("sw_ver")),
                hardware_version=_as_text(module.get("hw_ver")),
            )
        )
    return {unit.id: unit for unit in sorted(units, key=lambda unit: unit.id)}


@dataclass(frozen=True, slots=True, kw_only=True)
class PrinterInfo:
    """What a printer is: its model and its versions, and the same of each AMS.

    The AMS units are by their id.
    """

    serial: str
    model: PrinterModel | None = None
    model_name: str | None = None
    firmware_version: str | None = None
    hardware_version: str | None = None
    ams: dict[int, AmsInfo] = field(default_factory=dict)

    @classmethod
    def from_modules(cls, serial: str, modules: Any) -> Self:
        """Create the info from the modules a printer reports for its version."""
        if not isinstance(modules, list):
            modules = []
        modules = [module for module in modules if isinstance(module, dict)]
        ota: dict[str, Any] = next(
            (mod for mod in modules if mod.get("name") == "ota"), {}
        )
        # The mainboard is the module with an "AP" hardware version.
        board: dict[str, Any] = next(
            (mod for mod in modules if str(mod.get("hw_ver", "")).startswith("AP")),
            {},
        )
        hardware_version = _as_text(board.get("hw_ver"))

        model: PrinterModel | None = None
        model_name = _as_text(ota.get("product_name"))
        if model_name is not None:
            model_name = model_name.removeprefix(_PRODUCT_NAME_PREFIX)
            try:
                model = PrinterModel(model_name)
            except ValueError:
                model = _MODEL_ALIASES.get(model_name)
        elif hardware_version is not None:
            # Older firmware does not report a product name.
            model = _model_from_hardware(
                hardware_version, str(board.get("project_name", ""))
            )
        if model is not None:
            model_name = model.value

        return cls(
            serial=serial,
            model=model,
            model_name=model_name,
            firmware_version=_as_text(ota.get("sw_ver")),
            hardware_version=hardware_version,
            ams=_ams_info(modules),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class PrinterError:
    """A problem the printer reports, which Bambu Lab calls an HMS code.

    The code is the one to look up at Bambu Lab, like `0300_0100_0001_0007`.
    """

    code: str
    severity: ErrorSeverity | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Filament:
    """The filament on a spool.

    The preset is the filament profile set for the spool, like `GFA01`: from
    the tag of a spool of Bambu Lab, or picked by hand for any other. The
    colors are `RRGGBBAA`, more than one for a spool of several colors. The
    weight is that of a full spool, in grams. The weight and what remains, as
    a percentage, are only known for a spool with a tag of Bambu Lab.
    """

    type: str | None = None
    name: str | None = None
    preset_id: str | None = None
    color: str | None = None
    colors: tuple[str, ...] = ()
    weight: int | None = None
    remaining: int | None = None
    nozzle_temperature_min: int | None = None
    nozzle_temperature_max: int | None = None

    @property
    def label(self) -> str | None:
        """Return the name to show for the filament: its name, or else its type."""
        return self.name or self.type


@dataclass(frozen=True, slots=True, kw_only=True)
class AmsTray:
    """A tray of an AMS. The filament is None when the tray is empty.

    The filament of a spool that the printer knows nothing of has no type.

    The tray is active when the extruder that prints takes its filament from it.
    The extruder is the one the filament of the tray is loaded in, if any.

    A printer that changes tools has one tray and one external spool for each
    tool. The tray has the filament of that spool when it is empty itself, or
    when the tool is fed from the spool.
    """

    id: int
    filament: Filament | None = None
    active: bool = False
    state: TrayState = TrayState.EMPTY
    extruder: ExtruderPosition | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Ams:
    """An AMS: the unit that feeds filament to the printer.

    The humidity index is the level from 1 to 5 that the printer shows. Newer
    units also report the humidity as a percentage. A unit that dries its
    filament reports the minutes that takes from now, and 0 when it does not.
    What a unit of a known kind does not measure is None.

    The extruder is the one that the unit feeds. It is None when the printer
    does not tell, or when the unit can feed both. The trays are by their id.
    """

    id: int
    model: AmsModel | None = None
    extruder: ExtruderPosition | None = None
    humidity_index: int | None = None
    humidity: int | None = None
    temperature: float | None = None
    drying_remaining_minutes: int | None = None
    trays: dict[int, AmsTray] = field(default_factory=dict)

    @property
    def label(self) -> str | None:
        """Return the name that the apps of Bambu Lab show for the unit.

        That is `AMS-A` for the first unit and `HT-A` for the first one with
        one tray. An AMS that a printer can only have one of, like an AMS
        Lite or one that is built in, goes by the name of its kind.
        """
        return _ams_label(self.id, self.model)

    @property
    def drying(self) -> bool | None:
        """Return whether the unit dries its filament, None when it does not tell."""
        if self.drying_remaining_minutes is None:
            return None
        return self.drying_remaining_minutes > 0


@dataclass(frozen=True, slots=True, kw_only=True)
class ExternalSpool:
    """A spool next to the printer, that feeds one extruder without an AMS.

    The filament is None when the printer does not know of a spool. What
    remains of it is only known for a spool with a tag that the printer read.
    The spool is active when its extruder prints from it, and loaded when its
    filament is in its extruder.

    A printer that changes tools has none: its spools are in the trays of its
    built-in AMS.
    """

    extruder: ExtruderPosition
    filament: Filament | None = None
    active: bool = False
    state: TrayState = TrayState.EMPTY


@dataclass(frozen=True, slots=True, kw_only=True)
class FilamentSource:
    """Where the filament in an extruder comes from.

    That is a tray of an AMS, by the id of both, or an external spool, by the
    extruder it belongs to.
    """

    ams_id: int | None = None
    tray_id: int | None = None
    external_spool: ExtruderPosition | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Nozzle:
    """A nozzle: the part that can be taken off an extruder.

    Only a nozzle that the printer can tell apart has a serial number, and a
    time that it printed for. The type is the one the printer reports, which
    tells the tool, the material and the flow.

    The filament is the one that was last in the nozzle. It only has a name
    and a type when its preset is a known one.

    A printer reports any other tool that goes in the place of a nozzle as one,
    without a material and a flow.
    """

    diameter: float | None = None
    type: str | None = None
    serial: str | None = None
    print_time: timedelta | None = None
    filament: Filament | None = None

    @property
    def _code(self) -> str | None:
        """Return the type if it is a code, and not the name of a material."""
        kind = self.type
        if kind is None or len(kind) < _NOZZLE_CODE_LENGTH or not kind[0].isupper():
            return None
        return kind

    @property
    def tool(self) -> ToolType | None:
        """Return what the part is made to do, or None if that is not known."""
        if self.material is not None or self.type == _UNKNOWN_NOZZLE:
            return ToolType.NOZZLE
        if (code := self._code) is None:
            return None
        if code[0] == "C":
            return ToolType.PEN if code[1] == "E" else ToolType.CUTTER
        return ToolType.NOZZLE if code[0] == "H" else None

    @property
    def material(self) -> NozzleMaterial | None:
        """Return what the nozzle is made of."""
        if (code := self._code) is not None:
            return _NOZZLE_MATERIALS.get(code[2:4]) if code[0] == "H" else None
        # Printers with older firmware report the name of the material.
        return next((item for item in NozzleMaterial if item == self.type), None)

    @property
    def flow(self) -> NozzleFlow | None:
        """Return how much filament the nozzle is made to let through."""
        if (code := self._code) is None or code[0] != "H":
            return None
        return _NOZZLE_FLOWS.get(code[1])

    @property
    def model(self) -> NozzleModel | None:
        """Return the nozzle by its flow and its diameter, if it is a known one."""
        if (flow := self.flow) is None or self.diameter is None:
            return None
        key = f"{flow}_{self.diameter}".replace(".", "_")
        return NozzleModel(key) if key in NozzleModel else None


@dataclass(frozen=True, slots=True, kw_only=True)
class Extruder:
    """An extruder: a fixed place on the toolhead that melts filament.

    The active extruder is the one that prints. The nozzle is None when there
    is none on the extruder, or the printer does not tell which. The filament
    source is None when no filament is loaded.
    """

    position: ExtruderPosition
    temperature: int | None = None
    target_temperature: int | None = None
    active: bool = False
    nozzle: Nozzle | None = None
    filament_source: FilamentSource | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class RackSlot:
    """A slot of the nozzle rack, numbered from 1.

    A slot keeps its nozzle while that one is mounted on an extruder.
    """

    number: int
    state: RackSlotState = RackSlotState.EMPTY
    nozzle: Nozzle | None = None


def _fan_speed(value: Any) -> int | None:
    """Return the speed of a fan as a percentage, in steps of ten.

    The level a printer reports wavers between two neighbors for one speed.
    Rounding up to the step the speed is set in keeps it steady.
    """
    level = _as_int(value)
    if level is None or not 0 <= level <= _MAX_FAN_LEVEL:
        return None
    return -(-level * 10 // _MAX_FAN_LEVEL) * 10  # pylint: disable=invalid-unary-operand-type


def _airduct_fans(report: dict[str, Any]) -> dict[Fan, tuple[int, int]]:
    """Return the number and the speed of each fan that newer firmware lists."""
    fans = {}
    for part in _entries(_device(report, "airduct").get("parts")):
        fan = _FAN_FUNCTIONS.get(_as_int(part.get("func")))
        part_id = _as_int(part.get("id"))
        state = _as_int(part.get("state"))
        if fan is None or part_id is None or state is None:
            continue
        # The low 8 bits hold the speed. The low 4 bits of the id hold the kind
        # of the part, the next ones hold its number.
        if (speed := _in_range(state & 0xFF, 0, 100)) is not None:
            fans[fan] = (part_id >> 4, speed)
    return fans


def fan_numbers(report: dict[str, Any]) -> dict[Fan, int]:
    """Return the number of each fan in the G-code that sets its speed."""
    if fans := _airduct_fans(report):
        return {fan: number for fan, (number, _) in fans.items()}
    return {fan: number for fan, (number, _) in _FAN_FIELDS.items()}


def _fans(
    report: dict[str, Any], model: PrinterModel | None, *, upgrade_kit: bool | None
) -> dict[Fan, int]:
    """Return the speed of each fan the printer has."""
    if fans := _airduct_fans(report):
        return {fan: speed for fan, (_, speed) in fans.items()}
    # Every printer reports a speed for these, also for a fan it does not have.
    only_part_cooling = model in _MODELS_WITH_ONE_FAN or (
        model is PrinterModel.P1P and not upgrade_kit
    )
    return {
        fan: speed
        for fan, (_, key) in _FAN_FIELDS.items()
        if (fan is Fan.PART_COOLING or not only_part_cooling)
        and (speed := _fan_speed(report.get(key))) is not None
    }


def _print_error(report: dict[str, Any]) -> str | None:
    """Return the code of the error of the print job, like `0700_8006`."""
    if not (code := _as_int(report.get("print_error"))) or code < 0:
        return None
    text = f"{code:08X}"
    return f"{text[:4]}_{text[4:]}"


def _errors(report: dict[str, Any]) -> tuple[PrinterError, ...]:
    """Return the problems the printer reports."""
    entries = report.get("hms")
    if not isinstance(entries, list):
        return ()
    errors = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        attr = _as_int(entry.get("attr"))
        code = _as_int(entry.get("code"))
        if not attr or not code or attr < 0 or code < 0:
            continue
        errors.append(
            PrinterError(
                code=(
                    f"{attr >> 16:04X}_{attr & 0xFFFF:04X}"
                    f"_{code >> 16:04X}_{code & 0xFFFF:04X}"
                ),
                severity=_ERROR_SEVERITIES.get(code >> 16),
            )
        )
    return tuple(errors)


def _color(value: Any) -> str | None:
    """Return a color as `RRGGBBAA`, or None if it is not one."""
    color = _as_text(value)
    if color is None or len(color) != 8:
        return None
    try:
        int(color, 16)
    except ValueError:
        return None
    return color.upper()


def _colors(value: Any) -> tuple[str, ...]:
    """Return the colors of a list as `RRGGBBAA`, without what is not one."""
    if not isinstance(value, list):
        return ()
    return tuple(color for item in value if (color := _color(item)) is not None)


def _preset(preset: str | None) -> tuple[str | None, str | None]:
    """Return the name and the type of the filament of a preset, if it is known."""
    return FILAMENT_PRESETS.get(preset or "", (None, None))


def _filament(tray: dict[str, Any]) -> Filament | None:
    """Return the filament of a tray, or None if the tray is empty."""
    kind = _as_text(tray.get("tray_type"))
    if kind is None and _as_text(tray.get("tray_info_idx")) is None:
        # An empty tray only has an id.
        return None
    # Without a tag of Bambu Lab, the printer does not know what remains, and
    # reports a number all the same.
    tags = (_as_text(tray.get(key)) for key in ("tag_uid", "tray_uuid"))
    tagged = any(tag and tag.strip("0") for tag in tags)
    remaining = _as_int(tray.get("remain")) if tagged else None
    color = _color(tray.get("tray_color"))
    preset = _as_text(tray.get("tray_info_idx"))
    # A spool that is set by hand only has the name and the type of its preset.
    name, preset_kind = _preset(preset)
    return Filament(
        type=kind or preset_kind,
        name=_as_text(tray.get("tray_sub_brands")) or name,
        preset_id=preset,
        color=color,
        colors=_colors(tray.get("cols")) or ((color,) if color else ()),
        weight=_as_int(tray.get("tray_weight")) or None,
        remaining=(
            remaining if remaining is not None and 0 <= remaining <= 100 else None
        ),
        nozzle_temperature_min=_as_int(tray.get("nozzle_temp_min")) or None,
        nozzle_temperature_max=_as_int(tray.get("nozzle_temp_max")) or None,
    )


def _entries(value: Any) -> list[dict[str, Any]]:
    """Return the objects of a list a printer reports, and nothing else."""
    if not isinstance(value, list):
        return []
    return [entry for entry in value if isinstance(entry, dict)]


def _device(report: dict[str, Any], part: str) -> dict[str, Any]:
    """Return what the printer reports about one of its parts."""
    device = report.get("device")
    block = device.get(part) if isinstance(device, dict) else None
    return block if isinstance(block, dict) else {}


def _in_range(value: int | None, low: int, high: int) -> int | None:
    """Return the value if it is in the range, and None if not."""
    return value if value is not None and low <= value <= high else None


def _legacy_filament_source(report: dict[str, Any]) -> FilamentSource | None:
    """Return where the filament comes from, for a printer with one number for it."""
    ams = report.get("ams")
    tray = _as_int(ams.get("tray_now")) if isinstance(ams, dict) else None
    if tray is None or tray < 0 or tray > _EXTERNAL_SPOOL:
        return None
    if tray == _EXTERNAL_SPOOL:
        return FilamentSource(external_spool=ExtruderPosition.RIGHT)
    if tray > _LAST_SINGLE_TRAY_AMS:
        return None
    if tray >= _FIRST_SINGLE_TRAY_AMS:
        return FilamentSource(ams_id=tray, tray_id=0)
    ams_id, tray_id = divmod(tray, _TRAYS_PER_AMS)
    return FilamentSource(ams_id=ams_id, tray_id=tray_id)


def _built_in_ams(report: dict[str, Any]) -> int | None:
    """Return the id of the AMS built into a printer that changes tools."""
    ams = report.get("ams")
    for unit in _entries(ams.get("ams") if isinstance(ams, dict) else None):
        info = _ams_flags(unit)
        if info is not None and _AMS_MODELS.get(info & 0xF) in _BUILT_IN_AMS:
            return _as_int(unit.get("id"))
    return None


def _tool_spool_tray(spool_id: int | None) -> int | None:
    """Return the tray of the tool that an external spool feeds.

    The spool of the first tool has the last id, that of the next tool the id
    before it, and so on.
    """
    if spool_id is None or not 0 <= _NO_TRAY - spool_id < max(_TOOLS.values()):
        return None
    return _NO_TRAY - spool_id


def _filament_source(value: Any, built_in: int | None = None) -> FilamentSource | None:
    """Return where the filament in an extruder comes from.

    The low 8 bits hold the tray, the next 8 bits hold the AMS. An external
    spool has the id of an AMS.
    """
    packed = _as_int(value)
    if packed is None or packed < 0 or packed & 0xFF == _NO_TRAY:
        return None
    ams_id, tray_id = packed >> 8 & 0xFF, packed & 0xFF
    if built_in is not None and (tray := _tool_spool_tray(ams_id)) is not None:
        return FilamentSource(ams_id=built_in, tray_id=tray)
    if ams_id in _EXTERNAL_SPOOLS:
        return FilamentSource(external_spool=_EXTERNAL_SPOOLS[ams_id])
    return FilamentSource(ams_id=ams_id, tray_id=tray_id)


def _print_time(value: Any) -> timedelta | None:
    """Return the time a nozzle printed for, which a printer reports in seconds."""
    seconds = _as_int(value)
    if seconds is None or seconds < 0:
        return None
    try:
        return timedelta(seconds=seconds)
    except OverflowError:
        return None


def _nozzle_filament(entry: dict[str, Any]) -> Filament | None:
    """Return the filament that was last in a nozzle, or None if there was none."""
    preset = _as_text(entry.get("fila_id"))
    color = _color(entry.get("color_m"))
    if preset is None:
        # A nozzle without filament reports a color that cannot be seen.
        return None
    name, kind = _preset(preset)
    return Filament(
        type=kind,
        name=name,
        preset_id=preset,
        color=color,
        colors=(color,) if color else (),
    )


def _nozzle(entry: dict[str, Any]) -> Nozzle:
    """Return a nozzle the printer reports."""
    serial = _serial(entry.get("sn"))
    return Nozzle(
        diameter=_as_float(entry.get("diameter")) or None,
        type=_as_text(entry.get("type")),
        serial=serial,
        print_time=None if serial is None else _print_time(entry.get("p_t")),
        filament=_nozzle_filament(entry),
    )


def _nozzle_entries(report: dict[str, Any]) -> dict[int, dict[str, Any]]:
    """Return what the printer reports about each nozzle, by the id of where it is."""
    block = _device(report, "nozzle")
    # Each bit tells whether there is a nozzle at the place with that id.
    present = _as_int(block.get("exist"))
    entries = {}
    for entry in _entries(block.get("info")):
        place = _as_int(entry.get("id"))
        if place is None or not 0 <= place <= _LAST_RACK_SLOT:
            continue
        if present is not None and not present >> place & 1:
            continue
        entries[place] = entry
    return entries


def _nozzles(report: dict[str, Any]) -> dict[int, Nozzle]:
    """Return the nozzles of the printer, by the id of where each one is."""
    return {place: _nozzle(entry) for place, entry in _nozzle_entries(report).items()}


def _legacy_extruder(report: dict[str, Any]) -> Extruder | None:
    """Return the extruder of a printer that only reports about its nozzle."""
    temperature = _as_degrees(report.get("nozzle_temper"))
    target_temperature = _as_degrees(report.get("nozzle_target_temper"))
    diameter = _as_float(report.get("nozzle_diameter")) or None
    kind = _as_text(report.get("nozzle_type"))
    if all(
        value is None for value in (temperature, target_temperature, diameter, kind)
    ):
        return None
    return Extruder(
        position=ExtruderPosition.RIGHT,
        temperature=temperature,
        target_temperature=target_temperature,
        active=True,
        nozzle=(
            None
            if diameter is None and kind is None
            else Nozzle(diameter=diameter, type=kind)
        ),
        filament_source=_legacy_filament_source(report),
    )


def _changes_tools(report: dict[str, Any], model: PrinterModel | None) -> bool:
    """Return whether the printer changes whole tools."""
    return model in _TOOLS or _built_in_ams(report) is not None


def _extruders(
    report: dict[str, Any], nozzles: dict[int, Nozzle], model: PrinterModel | None
) -> dict[ExtruderPosition, Extruder]:
    """Return the extruders of the printer by their position, the right one first."""
    block = _device(report, "extruder")
    entries = {
        extruder_id: entry
        for entry in _entries(block.get("info"))
        if (extruder_id := _as_int(entry.get("id"))) in _EXTRUDER_POSITIONS
    }
    legacy = _legacy_extruder(report)
    if not entries:
        return {legacy.position: legacy} if legacy else {}
    # The low 4 bits hold the number of extruders, the next 4 bits hold the
    # one that prints. That is none of them while the printer switches.
    active = (_as_int(block.get("state")) or 0) >> 4 & 0xF
    # The extruder of a printer that changes tools keeps reporting the filament
    # and the nozzle of the last tool. Each tool tells its own.
    tool = _mounted_tool(report)
    parked = _changes_tools(report, model) and tool is None
    extruders = {}
    for extruder_id, entry in sorted(entries.items()):
        # The low 16 bits hold the current temperature, the high 16 bits hold
        # the target.
        temperature = _as_int(entry.get("temp"))
        if temperature is not None and temperature < 0:
            temperature = None
        # The tool on the toolhead is the nozzle, whichever the extruder names.
        nozzle_id = 0 if tool is not None else _as_int(entry.get("hnow"))
        extruder = Extruder(
            position=_EXTRUDER_POSITIONS[extruder_id],
            temperature=None if temperature is None else temperature & 0xFFFF,
            target_temperature=(
                None if temperature is None else temperature >> 16 & 0xFFFF
            ),
            active=extruder_id == active,
            nozzle=(
                None
                if parked
                else nozzles.get(extruder_id if nozzle_id is None else nozzle_id)
            ),
            filament_source=_extruder_filament_source(report, model, entry, tool),
        )
        if extruder.active and legacy:
            # What the printer also reports about the extruder that prints,
            # for what it leaves out here.
            if temperature is None:
                extruder = replace(
                    extruder,
                    temperature=legacy.temperature,
                    target_temperature=legacy.target_temperature,
                )
            if extruder.nozzle is None and not parked:
                extruder = replace(extruder, nozzle=legacy.nozzle)
        extruders[extruder.position] = extruder
    return extruders


def _extruder_filament_source(
    report: dict[str, Any],
    model: PrinterModel | None,
    entry: dict[str, Any],
    tool: dict[str, Any] | None,
) -> FilamentSource | None:
    """Return where the filament in an extruder comes from."""
    if not _changes_tools(report, model):
        return _filament_source((tool or entry).get("snow"))
    built_in = _built_in_ams(report)
    # The spools of a printer that changes tools are in its built-in AMS.
    if tool is None or built_in is None:
        return None
    return _filament_source(tool.get("snow"), built_in)


def _mounted_tool(report: dict[str, Any]) -> dict[str, Any] | None:
    """Return what a printer that changes tools reports about the tool it holds.

    A tool keeps its address while it is on the toolhead.
    """
    tool = _nozzle_entries(report).get(0)
    return tool if tool is not None and "addr_id" in tool else None


def _mounted_from(
    report: dict[str, Any], nozzles: dict[int, Nozzle], places: range
) -> int | None:
    """Return the slot that the nozzle on the right extruder goes back to."""
    if (mounted := nozzles.get(0)) is None:
        return None
    if (tool := _mounted_tool(report)) is not None:
        address = _as_int(tool.get("addr_id"))
        return None if address is None else _FIRST_RACK_SLOT + address
    if mounted.serial is None:
        # A nozzle that is fixed on the extruder does not come from the rack.
        return None
    home = _as_int(_device(report, "nozzle").get("tar_id"))
    free = [place for place in places if place not in nozzles]
    if home not in free and len(free) == 1:
        # The printer names a slot that holds another nozzle. The one on the
        # extruder then comes from the only slot without one.
        return free[0]
    return home


def _nozzle_rack(
    report: dict[str, Any], nozzles: dict[int, Nozzle], model: PrinterModel | None
) -> dict[int, RackSlot]:
    """Return the slots of the nozzle rack by number, or nothing without a rack."""
    device = report.get("device")
    # A printer that changes tools always has its rack.
    changes_tools = _changes_tools(report, model)
    has_rack = changes_tools or (
        isinstance(device, dict) and isinstance(device.get("holder"), dict)
    )
    last = max(nozzles, default=0)
    if not has_rack and last < _FIRST_RACK_SLOT:
        return {}
    count = _RACK_SLOTS if model is None else _TOOLS.get(model, _RACK_SLOTS)
    places = range(_FIRST_RACK_SLOT, max(last + 1, _FIRST_RACK_SLOT + count))
    home = _mounted_from(report, nozzles, places)
    if changes_tools and home is not None and places.stop <= home < _LAST_TOOL_SLOT:
        # The tool on the toolhead may belong after the last one that is docked.
        places = range(_FIRST_RACK_SLOT, home + 1)
    slots = {}
    for place in places:
        number = place - _FIRST_RACK_SLOT + 1
        if place in nozzles:
            slot = RackSlot(
                number=number, state=RackSlotState.DOCKED, nozzle=nozzles[place]
            )
        elif place == home:
            slot = RackSlot(
                number=number, state=RackSlotState.MOUNTED, nozzle=nozzles[0]
            )
        else:
            slot = RackSlot(number=number)
        slots[number] = slot
    return slots


def _as_flags(value: Any) -> int | None:
    """Return the flags a printer reports as a number in text."""
    try:
        return int(value, 16) if isinstance(value, str) else None
    except ValueError:
        return None


def _ams_flags(unit: dict[str, Any]) -> int | None:
    """Return what an AMS reports about itself."""
    return _as_flags(unit.get("info"))


def _first_spool_flag(ams_id: int, info: int | None) -> int | None:
    """Return where the trays of an AMS start in the flags of the trays with a spool."""
    if info is None:
        # Only a unit with four trays comes without its kind.
        return ams_id * _TRAYS_PER_AMS if ams_id < _MAX_AMS_WITH_FOUR_TRAYS else None
    kind = info & 0xF
    if kind in _AMS_WITH_FOUR_TRAYS:
        return ams_id * _TRAYS_PER_AMS
    if kind == _AMS_HT:
        return _FIRST_SPOOL_FLAG_OF_AMS_HT + ams_id - _FIRST_SINGLE_TRAY_AMS
    return _FIRST_SPOOL_FLAG.get(kind)


def _held_spools(report: dict[str, Any], ams_id: int, info: int | None) -> int | None:
    """Return the trays of an AMS that hold a spool, as one flag for each.

    None for a printer that does not tell, and for a unit of an unknown kind.
    """
    ams = report.get("ams")
    flags = _as_flags(ams.get("tray_exist_bits")) if isinstance(ams, dict) else None
    first = _first_spool_flag(ams_id, info)
    if flags is None or first is None or first < 0:
        return None
    return flags >> first


def _tray_filaments(
    unit: dict[str, Any], held: int | None
) -> dict[int, Filament | None]:
    """Return the filament of each tray of an AMS, None for a tray without a spool.

    The filament of a spool that the printer knows nothing of has no type.
    """
    filaments = {}
    for tray in _entries(unit.get("tray")):
        if (tray_id := _as_int(tray.get("id"))) is None:
            continue
        filament = _filament(tray)
        if held is not None and tray_id >= 0:
            filament = (filament or Filament()) if held >> tray_id & 1 else None
        filaments[tray_id] = filament
    return filaments


def _tool_spools(report: dict[str, Any]) -> dict[int, Filament]:
    """Return the filament of the external spools, by the tray of their tool."""
    return {
        tray_id: filament
        for slot in _entries(report.get("vir_slot"))
        if (tray_id := _tool_spool_tray(_as_int(slot.get("id")))) is not None
        and (filament := _filament(slot)) is not None
    }


def _trays_fed_by_spool(report: dict[str, Any]) -> set[int]:
    """Return the trays of the tools that have the filament of their external spool.

    Each tool tells where its own filament comes from. The extruder keeps
    reporting the source of the last tool.
    """
    sources = (_as_int(tool.get("snow")) for tool in _nozzle_entries(report).values())
    return {
        tray_id
        for source in sources
        if source is not None
        and source & 0xFF != _NO_TRAY
        and (tray_id := _tool_spool_tray(source >> 8 & 0xFF)) is not None
    }


def _ams_filaments(
    report: dict[str, Any],
    unit: dict[str, Any],
    model: AmsModel | None,
    held: int | None,
) -> dict[int, Filament | None]:
    """Return the filament of each tray of an AMS.

    A tray of a built-in AMS has the filament of the external spool of its tool
    when it is empty itself, or when the tool is fed from that spool.
    """
    filaments = _tray_filaments(unit, held)
    if model not in _BUILT_IN_AMS:
        return filaments
    spools = _tool_spools(report)
    fed_by_spool = _trays_fed_by_spool(report)
    return {
        tray_id: (
            spools.get(tray_id, filament)
            if filament is None or tray_id in fed_by_spool
            else filament
        )
        for tray_id, filament in filaments.items()
    }


def _dries(zone: dict[str, Any]) -> bool:
    """Return whether a zone of an AMS dries its filament."""
    info = _ams_flags(zone)
    return info is not None and info >> 4 & 0xF in _DRYING


def _drying_minutes(unit: dict[str, Any]) -> int | None:
    """Return the minutes an AMS still dries for.

    A unit with zones reports a time for each of them, also for one that does
    not dry.
    """
    time = _as_int(unit.get("dry_time"))
    if time is not None and time >= 0:
        return time
    times = [
        time if _dries(zone) else 0
        for zone in _entries(unit.get("zone_info"))
        if (time := _as_int(zone.get("dry_time"))) is not None and time >= 0
    ]
    return max(times, default=None)


def _ams_tray(
    ams_id: int,
    tray_id: int,
    filament: Filament | None,
    active: FilamentSource | None,
    loaded: dict[FilamentSource, ExtruderPosition],
) -> AmsTray:
    """Return a tray of an AMS."""
    source = FilamentSource(ams_id=ams_id, tray_id=tray_id)
    extruder = loaded.get(source)
    return AmsTray(
        id=tray_id,
        filament=filament,
        active=active == source,
        state=_holder_state(filament, loaded=extruder is not None),
        extruder=extruder,
    )


def _holder_state(filament: Filament | None, *, loaded: bool) -> TrayState:
    """Return whether a tray or a spool holds filament, and whether it is loaded."""
    if loaded:
        return TrayState.LOADED
    return TrayState.EMPTY if filament is None else TrayState.READY


def _ams(
    report: dict[str, Any],
    active: FilamentSource | None,
    loaded: dict[FilamentSource, ExtruderPosition],
    models: Mapping[int, AmsModel],
) -> dict[int, Ams]:
    """Return the AMS units of the printer, by their id."""
    ams = report.get("ams")
    result = {}
    for unit in _entries(ams.get("ams") if isinstance(ams, dict) else None):
        if (ams_id := _as_int(unit.get("id"))) is None:
            continue
        # The last digit holds the kind of the unit, the third to last holds
        # the extruder that it feeds.
        info = _ams_flags(unit)
        # Older firmware only tells the kind of a unit with its version.
        model = (None if info is None else _AMS_MODELS.get(info & 0xF)) or models.get(
            ams_id
        )
        # A unit reports values it does not measure, like 0 for its humidity.
        # Those of a unit of an unknown kind are kept.
        features = ~AmsFeature(0) if model is None else _AMS_FEATURES[model]
        humidity = AmsFeature.HUMIDITY in features
        filaments = _ams_filaments(
            report, unit, model, _held_spools(report, ams_id, info)
        )
        result[ams_id] = Ams(
            id=ams_id,
            model=model,
            extruder=(
                None if info is None else _EXTRUDER_POSITIONS.get(info >> 8 & 0xF)
            ),
            humidity_index=(
                _in_range(_as_int(unit.get("humidity")), 1, 5) if humidity else None
            ),
            humidity=(
                _in_range(_as_int(unit.get("humidity_raw")), 0, 100)
                if humidity
                else None
            ),
            temperature=(
                _as_float(unit.get("temp"))
                if AmsFeature.TEMPERATURE in features
                else None
            ),
            drying_remaining_minutes=(
                _drying_minutes(unit) if AmsFeature.DRYING in features else None
            ),
            trays={
                tray_id: _ams_tray(ams_id, tray_id, filament, active, loaded)
                for tray_id, filament in filaments.items()
            },
        )
    return result


def _external_spools(
    report: dict[str, Any],
    active: FilamentSource | None,
    loaded: dict[FilamentSource, ExtruderPosition],
    extruders: int,
) -> dict[ExtruderPosition, ExternalSpool]:
    """Return the external spools by their extruder, the right one first."""
    filaments = {
        _EXTERNAL_SPOOLS[spool_id]: _filament(slot)
        for slot in _entries(report.get("vir_slot"))
        if (spool_id := _as_int(slot.get("id"))) in _EXTERNAL_SPOOLS
    }
    if not filaments and isinstance(tray := report.get("vt_tray"), dict):
        # Older firmware only knows of one external spool.
        filaments[ExtruderPosition.RIGHT] = _filament(tray)
    if extruders < 2 and len(filaments) == 1:
        # Whatever its id, the spool of a printer with one extruder is of that one.
        filaments = {ExtruderPosition.RIGHT: next(iter(filaments.values()))}
    return {
        position: ExternalSpool(
            extruder=position,
            filament=filaments[position],
            active=active == FilamentSource(external_spool=position),
            state=_holder_state(
                filaments[position],
                loaded=FilamentSource(external_spool=position) in loaded,
            ),
        )
        for position in ExtruderPosition
        if position in filaments
    }


def _enabled(value: Any) -> bool | None:
    """Return whether something is enabled, the way a printer reports that."""
    return {"enable": True, "disable": False}.get(value) if value else None


def _camera_setting(report: dict[str, Any], setting: str) -> bool | None:
    """Return whether a setting of the camera is enabled."""
    ipcam = report.get("ipcam")
    return _enabled(ipcam.get(setting)) if isinstance(ipcam, dict) else None


def _available_firmware_version(report: dict[str, Any]) -> str | None:
    """Return the version of the firmware that the printer can update to."""
    upgrade = report.get("upgrade_state")
    if not isinstance(upgrade, dict):
        return None
    if (version := _as_text(upgrade.get("ota_new_version_number"))) is not None:
        return version
    # Some printers list the new versions of all their parts.
    versions = upgrade.get("new_ver_list")
    for part in versions if isinstance(versions, list) else []:
        if isinstance(part, dict) and part.get("name") == "ota":
            return _as_text(part.get("new_ver"))
    return None


def _stage(report: dict[str, Any], print_state: PrintState | None) -> PrintStage | None:
    """Return what the printer is doing right now."""
    stage = _as_int(report.get("stg_cur"))
    # A printer keeps the stage of a print job that failed, and reports
    # printing when it starts up. Neither is what it is doing.
    if print_state is PrintState.FAILED or (
        stage == 0 and report.get("print_type") == "idle"
    ):
        return PrintStage.IDLE
    return None if stage is None else STAGES.get(stage)


def _chamber_temperature(
    report: dict[str, Any], model: PrinterModel | None
) -> int | None:
    """Return the temperature of the chamber, if the printer measures it."""
    if model is not None and PrinterFeature.CHAMBER_TEMPERATURE not in _FEATURES[model]:
        # The printer reports a temperature, but has no sensor to measure it.
        return None
    if (temperature := _as_degrees(report.get("chamber_temper"))) is not None:
        return temperature
    # Newer firmware reports the chamber as a device. The low 16 bits hold
    # the current temperature, the high 16 bits hold the target.
    try:
        packed = report["device"]["ctc"]["info"]["temp"]
    except (KeyError, TypeError):
        return None
    if (value := _as_int(packed)) is None:
        return None
    return value & 0xFFFF


def _chamber_light_on(report: dict[str, Any]) -> bool | None:
    """Return whether the light in the chamber is on."""
    lights = report.get("lights_report")
    if not isinstance(lights, list):
        return None
    for light in lights:
        if isinstance(light, dict) and light.get("node") == _CHAMBER_LIGHT:
            return bool(light.get("mode") != "off")
    return None


def _accepts_commands(report: dict[str, Any]) -> bool:
    """Return whether the printer accepts commands that control it."""
    fun = report.get("fun")
    if isinstance(fun, str) and fun:
        try:
            return not int(fun, 16) & _FUN_SIGNATURE_REQUIRED
        except ValueError:
            return True
    # Some firmware reports this elsewhere.
    flag3 = _as_int(report.get("flag3"))
    return flag3 is None or not flag3 & _FLAG3_AUTHORIZATION_CONTROL


def _upgrade_kit_installed(
    report: dict[str, Any], model: PrinterModel | None
) -> bool | None:
    """Return whether a P1P has the kit that makes it a P1S."""
    if model is not PrinterModel.P1P:
        return None
    flags = _as_int(report.get("home_flag"))
    return None if flags is None else bool(flags & _HOME_FLAG_UPGRADE_KIT)


def _is_open(
    report: dict[str, Any],
    model: PrinterModel | None,
    firmware_version: str | None,
    sensor: PrinterFeature,
    flag: int,
) -> bool | None:
    """Return whether the door or the top cover is open."""
    if sensor not in _model_features(model, firmware_version):
        return None
    if model in _DOOR_IN_HOME_FLAG:
        flags = _as_int(report.get("home_flag"))
    else:
        stat = report.get("stat")
        try:
            flags = int(stat, 16) if isinstance(stat, str) else None
        except ValueError:
            flags = None
    return None if flags is None else bool(flags & flag)


def _camera_stream_enabled(report: dict[str, Any]) -> bool | None:
    """Return whether the printer serves its video stream on the network."""
    ipcam = report.get("ipcam")
    if not isinstance(ipcam, dict) or "rtsp_url" not in ipcam:
        return None
    # The printer reports where the stream is, or that it is disabled.
    return str(ipcam["rtsp_url"]).startswith(("rtsp://", "rtsps://"))


def _print_state(report: dict[str, Any]) -> PrintState | None:
    """Return the state of the print job."""
    return _PRINT_STATES.get(str(report.get("gcode_state")).upper())


def _wifi_signal(report: dict[str, Any]) -> int | None:
    """Return the Wi-Fi signal strength in dBm."""
    signal = report.get("wifi_signal")
    if isinstance(signal, str):
        signal = signal.removesuffix("dBm")
    return _as_int(signal)


@dataclass(frozen=True, slots=True, kw_only=True)
class PrinterState:
    """What a printer is doing right now.

    A value is None when the printer does not report it. Temperatures are in
    whole degrees Celsius.

    Newer firmware only accepts commands when the printer is in developer
    mode. `accepts_commands` tells whether it does. The chamber light is the
    exception: a printer always accepts the command for it.

    `camera_stream_enabled` is None for a printer without a video stream. A
    printer that has one only serves it on the network when that is turned on
    on the printer.

    `fans` has the speed of each fan that the printer has, as a percentage.
    `print_error` is the code of what went wrong with the print job, and
    `errors` are the problems the printer has.

    A printer has one or two extruders, each with its temperature and its
    nozzle. The nozzle rack has no slots on a printer without one.

    The extruders and the external spools are by their position, the slots of
    the nozzle rack by their number, and the AMS units by their id.

    `upgrade_kit_installed` tells whether a P1P has the kit that makes it a
    P1S, with its fans. It is None for other models.

    `door_open` and `top_cover_open` are None for a printer without a sensor
    for them, and with firmware that does not report it.
    """

    print_state: PrintState | None = None
    job_name: str | None = None
    progress: int | None = None
    remaining_minutes: int | None = None
    current_layer: int | None = None
    total_layers: int | None = None
    bed_temperature: int | None = None
    bed_target_temperature: int | None = None
    chamber_temperature: int | None = None
    speed_profile: SpeedProfile | None = None
    chamber_light_on: bool | None = None
    wifi_signal: int | None = None
    accepts_commands: bool = True
    upgrade_kit_installed: bool | None = None
    camera_stream_enabled: bool | None = None
    stage: PrintStage | None = None
    speed_percentage: int | None = None
    fans: dict[Fan, int] = field(default_factory=dict)
    heatbreak_fan_speed: int | None = None
    print_error: str | None = None
    errors: tuple[PrinterError, ...] = ()
    extruders: dict[ExtruderPosition, Extruder] = field(default_factory=dict)
    nozzle_rack: dict[int, RackSlot] = field(default_factory=dict)
    ams: dict[int, Ams] = field(default_factory=dict)
    external_spools: dict[ExtruderPosition, ExternalSpool] = field(default_factory=dict)
    sd_card_present: bool | None = None
    timelapse_enabled: bool | None = None
    recording_enabled: bool | None = None
    available_firmware_version: str | None = None
    door_open: bool | None = None
    top_cover_open: bool | None = None

    def loaded_filament(self, position: ExtruderPosition) -> Filament | None:
        """Return the filament that is loaded in an extruder.

        None when no filament is loaded, or when the printer does not tell
        what is in the tray or on the spool that it comes from.
        """
        extruder = self.extruders.get(position)
        source = extruder.filament_source if extruder else None
        if source is None:
            return None
        holder: ExternalSpool | AmsTray | None = None
        if source.external_spool is not None:
            holder = self.external_spools.get(source.external_spool)
        elif source.ams_id is not None and source.tray_id is not None:
            ams = self.ams.get(source.ams_id)
            holder = ams.trays.get(source.tray_id) if ams else None
        return holder.filament if holder else None

    @classmethod
    def from_report(
        cls,
        report: dict[str, Any],
        model: PrinterModel | None = None,
        firmware_version: str | None = None,
        ams_models: Mapping[int, AmsModel] | None = None,
    ) -> Self:
        """Create the state from the status a printer reports.

        An unknown firmware version is taken to be recent. The kinds of the AMS
        units, by their id, are for the units whose kind the status does not
        tell.
        """
        speed_level = _as_int(report.get("spd_lvl"))
        print_state = _print_state(report)
        sd_card = report.get("sdcard")
        upgrade_kit = _upgrade_kit_installed(report, model)
        nozzles = _nozzles(report)
        extruders = _extruders(report, nozzles, model)
        active_source = next(
            (
                extruder.filament_source
                for extruder in extruders.values()
                if extruder.active
            ),
            _legacy_filament_source(report) if not extruders else None,
        )
        loaded = {
            extruder.filament_source: extruder.position
            for extruder in extruders.values()
            if extruder.filament_source is not None
        }
        if not extruders and active_source is not None:
            # A printer that only reports about its nozzle has one extruder.
            loaded[active_source] = ExtruderPosition.RIGHT
        return cls(
            print_state=print_state,
            job_name=_as_text(report.get("subtask_name")),
            progress=_as_int(report.get("mc_percent")),
            remaining_minutes=_as_int(report.get("mc_remaining_time")),
            current_layer=_as_int(report.get("layer_num")),
            total_layers=_as_int(report.get("total_layer_num")),
            bed_temperature=_as_degrees(report.get("bed_temper")),
            bed_target_temperature=_as_degrees(report.get("bed_target_temper")),
            chamber_temperature=_chamber_temperature(report, model),
            speed_profile=(
                None if speed_level is None else SPEED_PROFILES.get(speed_level)
            ),
            chamber_light_on=_chamber_light_on(report),
            wifi_signal=_wifi_signal(report),
            accepts_commands=_accepts_commands(report),
            upgrade_kit_installed=upgrade_kit,
            camera_stream_enabled=_camera_stream_enabled(report),
            stage=_stage(report, print_state),
            speed_percentage=_as_int(report.get("spd_mag")),
            fans=_fans(report, model, upgrade_kit=upgrade_kit),
            heatbreak_fan_speed=_fan_speed(report.get("heatbreak_fan_speed")),
            print_error=_print_error(report),
            errors=_errors(report),
            extruders=extruders,
            nozzle_rack=_nozzle_rack(report, nozzles, model),
            ams=_ams(report, active_source, loaded, ams_models or {}),
            # The spools of a printer that changes tools are in its built-in AMS.
            external_spools=(
                {}
                if _changes_tools(report, model)
                else _external_spools(report, active_source, loaded, len(extruders))
            ),
            sd_card_present=sd_card if isinstance(sd_card, bool) else None,
            timelapse_enabled=_camera_setting(report, "timelapse"),
            recording_enabled=_camera_setting(report, "ipcam_record"),
            available_firmware_version=_available_firmware_version(report),
            door_open=_is_open(
                report,
                model,
                firmware_version,
                PrinterFeature.DOOR_SENSOR,
                _DOOR_OPEN,
            ),
            top_cover_open=_is_open(
                report,
                model,
                firmware_version,
                PrinterFeature.TOP_COVER_SENSOR,
                _TOP_COVER_OPEN,
            ),
        )


def _model_features(
    model: PrinterModel | None, firmware_version: str | None
) -> PrinterFeature:
    """Return what a model has with a firmware, which is nothing when unknown."""
    if model is None:
        return PrinterFeature(0)
    features = _FEATURES[model]
    for first, added in _FIRMWARE.get(model, ()):
        if not _at_least(firmware_version, first):
            features &= ~added
    return features


def printer_features(info: PrinterInfo) -> PrinterFeature:
    """Return what a printer has.

    It comes from its model and its firmware.
    """
    return _model_features(info.model, info.firmware_version)


def ams_features(info: PrinterInfo, unit: Ams) -> AmsFeature:
    """Return what an AMS has: from its kind, and from the firmware of the printer."""
    # Older firmware only tells the kind of a unit with its version.
    module = info.ams.get(unit.id)
    model = unit.model or (module.model if module else None)
    if model is None:
        return AmsFeature(0)
    features = _AMS_FEATURES[model]
    thresholds = () if info.model is None else _AMS_FIRMWARE.get(info.model, ())
    for first, added in thresholds:
        if first is None or not _at_least(info.firmware_version, first):
            features &= ~added
    return features


def _at_least(version: str | None, first: str) -> bool:
    """Return whether a firmware version is the first one or a later one.

    An unknown version is taken to be recent.
    """
    try:
        numbers = tuple(int(part) for part in (version or "").split("."))
    except ValueError:
        return True
    if numbers[0] >= _X1PLUS_FIRST_VERSION:
        numbers = _X1PLUS_BASE_VERSION
    return numbers >= tuple(int(part) for part in first.split("."))

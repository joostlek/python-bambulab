"""Tests for the models of aiobambulab."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest

from aiobambulab import (
    Ams,
    AmsFeature,
    AmsInfo,
    AmsModel,
    AmsTray,
    ErrorSeverity,
    ExternalSpool,
    Extruder,
    ExtruderPosition,
    Fan,
    Filament,
    FilamentSource,
    Nozzle,
    NozzleFlow,
    NozzleMaterial,
    NozzleModel,
    PrinterError,
    PrinterFeature,
    PrinterInfo,
    PrinterModel,
    PrinterState,
    PrintStage,
    PrintState,
    RackSlot,
    RackSlotState,
    SpeedProfile,
    ToolType,
    TrayState,
)
from aiobambulab.models import ams_features, printer_features

from .conftest import SERIAL, load_fixture

if TYPE_CHECKING:
    from collections.abc import Callable

STATE = PrinterState()


def _report(name: str) -> dict[str, Any]:
    report: dict[str, Any] = load_fixture(name)["print"]
    return report


def _info(name: str) -> PrinterInfo:
    return PrinterInfo.from_modules(SERIAL, load_fixture(name)["info"]["module"])


def test_state_of_an_idle_printer() -> None:
    """A printer with a chamber sensor reports everything."""
    assert PrinterState.from_report(
        _report("x1c_status.json"), PrinterModel.X1C
    ) == PrinterState(
        print_state=PrintState.IDLE,
        job_name=None,
        progress=0,
        remaining_minutes=0,
        current_layer=0,
        total_layers=0,
        bed_temperature=24,
        bed_target_temperature=0,
        chamber_temperature=26,
        speed_profile=SpeedProfile.STANDARD,
        chamber_light_on=True,
        wifi_signal=-45,
        stage=PrintStage.IDLE,
        speed_percentage=100,
        extruders={
            ExtruderPosition.RIGHT: Extruder(
                position=ExtruderPosition.RIGHT,
                temperature=25,
                target_temperature=0,
                active=True,
                nozzle=Nozzle(diameter=0.4),
            ),
        },
    )


def test_state_of_a_printer_without_chamber_sensor() -> None:
    """A P1S reports a chamber temperature that it does not measure."""
    assert PrinterState.from_report(
        _report("p1s_status.json"), PrinterModel.P1S
    ) == PrinterState(
        print_state=PrintState.PRINTING,
        job_name="Benchy",
        progress=42,
        remaining_minutes=73,
        current_layer=96,
        total_layers=240,
        # The printer reports 59.6875.
        bed_temperature=60,
        bed_target_temperature=60,
        chamber_temperature=None,
        speed_profile=SpeedProfile.SPORT,
        chamber_light_on=False,
        wifi_signal=-58,
        stage=PrintStage.PRINTING,
        speed_percentage=124,
        extruders={
            ExtruderPosition.RIGHT: Extruder(
                position=ExtruderPosition.RIGHT,
                # The printer reports 219.90625.
                temperature=220,
                target_temperature=220,
                active=True,
                nozzle=Nozzle(diameter=0.4, type="stainless_steel"),
            ),
        },
    )


def test_state_of_a_printer_that_reports_the_chamber_as_a_device() -> None:
    """Newer firmware packs the chamber temperature and its target together."""
    state = PrinterState.from_report(_report("h2d_status.json"), PrinterModel.H2D)

    assert state.print_state is PrintState.PAUSED
    assert state.chamber_temperature == 35
    assert state.chamber_light_on is True


def test_state_without_a_known_model_keeps_the_chamber_temperature() -> None:
    """Only a known model is known to have no chamber sensor."""
    state = PrinterState.from_report(_report("p1s_status.json"))

    assert state.chamber_temperature == 5


def test_state_of_an_empty_report() -> None:
    """Nothing is known when the printer reports nothing."""
    assert PrinterState.from_report({}) == PrinterState()


@pytest.mark.parametrize(
    "report",
    [
        {"gcode_state": "DANCING"},
        {"gcode_state": "OFFLINE"},
        {"gcode_state": None},
        {"subtask_name": 5},
        {"subtask_name": "   "},
        {"mc_percent": "many"},
        {"mc_percent": True},
        {"mc_percent": float("nan")},
        {"mc_percent": "nan"},
        {"mc_remaining_time": float("inf")},
        {"nozzle_temper": float("-inf")},
        {"mc_remaining_time": None},
        {"nozzle_temper": [1]},
        {"spd_lvl": 9},
        {"spd_lvl": "fast"},
        {"wifi_signal": "strong"},
        {"wifi_signal": None},
        {"lights_report": "on"},
        {"lights_report": ["on", {"node": "work_light", "mode": "on"}]},
        {"device": None},
        {"device": {"ctc": None}},
        {"device": {"ctc": {"info": {}}}},
        {"device": {"ctc": {"info": {"temp": "warm"}}}},
    ],
)
def test_state_ignores_values_it_does_not_understand(report: dict[str, Any]) -> None:
    """A value of an unexpected type or meaning is not known."""
    assert PrinterState.from_report(report) == PrinterState()


@pytest.mark.parametrize(
    ("report", "expected"),
    [
        ({"mc_percent": "37"}, PrinterState(progress=37)),
        ({"mc_percent": 37.9}, PrinterState(progress=37)),
        ({"wifi_signal": -61}, PrinterState(wifi_signal=-61)),
        ({"bed_temper": "60.6"}, PrinterState(bed_temperature=61)),
        ({"bed_temper": 59.4}, PrinterState(bed_temperature=59)),
        ({"gcode_state": "finish"}, PrinterState(print_state=PrintState.FINISHED)),
        (
            {"lights_report": [{"node": "chamber_light", "mode": "flashing"}]},
            PrinterState(chamber_light_on=True),
        ),
    ],
)
def test_state_accepts_values_in_other_notations(
    report: dict[str, Any], expected: PrinterState
) -> None:
    """Printers do not agree on numbers as text, or on capitals."""
    assert PrinterState.from_report(report) == expected


def test_info_of_a_printer_that_reports_its_product_name() -> None:
    """Newer firmware reports the name of the product."""
    assert _info("p1s_version.json") == PrinterInfo(
        serial=SERIAL,
        model=PrinterModel.P1S,
        model_name="P1S",
        firmware_version="01.08.02.00",
        hardware_version="AP04",
    )


def test_info_of_a_printer_without_a_mainboard_module() -> None:
    """Not every printer reports a mainboard."""
    assert _info("h2d_version.json") == PrinterInfo(
        serial=SERIAL,
        model=PrinterModel.H2D,
        model_name="H2D",
        firmware_version="01.01.01.00",
        hardware_version=None,
        ams={
            0: AmsInfo(
                id=0,
                model=AmsModel.AMS_2_PRO,
                serial="19C00A000000001",
                firmware_version="02.00.19.47",
                hardware_version="N3F05",
            ),
        },
    )


def test_info_of_a_printer_with_older_firmware() -> None:
    """Older firmware only reports its hardware, which tells the model."""
    assert _info("x1c_version.json") == PrinterInfo(
        serial=SERIAL,
        model=PrinterModel.X1C,
        model_name="X1 Carbon",
        firmware_version="01.07.00.00",
        hardware_version="AP05",
    )


@pytest.mark.parametrize(
    ("hardware_version", "project_name", "model"),
    [
        ("AP02", "", PrinterModel.X1E),
        ("AP04", "C11", PrinterModel.P1P),
        ("AP04", "C12", PrinterModel.P1S),
        ("AP04", "N1", PrinterModel.A1_MINI),
        ("AP05", "N1", PrinterModel.A1_MINI),
        ("AP05", "N2S", PrinterModel.A1),
        ("AP05", "", PrinterModel.X1C),
        ("AP09", "", None),
    ],
)
def test_info_tells_the_model_from_the_hardware(
    hardware_version: str, project_name: str, model: PrinterModel | None
) -> None:
    """The mainboard and the project name tell which printer it is."""
    info = PrinterInfo.from_modules(
        SERIAL,
        [
            {"name": "ota", "sw_ver": "01.04.00.00", "hw_ver": "OTA"},
            {
                "name": "esp32",
                "project_name": project_name,
                "sw_ver": "01.07.23.47",
                "hw_ver": hardware_version,
            },
        ],
    )

    assert info.model is model
    assert info.model_name == (model.value if model else None)
    assert info.hardware_version == hardware_version


@pytest.mark.parametrize(
    ("product_name", "model", "model_name"),
    [
        ("Bambu Lab A1 mini", PrinterModel.A1_MINI, "A1 mini"),
        ("Bambu Lab H2D Pro", PrinterModel.H2D_PRO, "H2D Pro"),
        ("Bambu Lab P3C", PrinterModel.P3C, "P3C"),
        ("Bambu Lab X1-Carbon", PrinterModel.X1C, "X1 Carbon"),
        ("Bambu Lab Z9", None, "Z9"),
        ("Something else", None, "Something else"),
    ],
)
def test_info_tells_the_model_from_the_product_name(
    product_name: str, model: PrinterModel | None, model_name: str
) -> None:
    """A printer this library does not know yet keeps the name it reports."""
    info = PrinterInfo.from_modules(
        SERIAL, [{"name": "ota", "sw_ver": "01.00.00.00", "product_name": product_name}]
    )

    assert info.model is model
    assert info.model_name == model_name


@pytest.mark.parametrize("modules", [None, "ota", [], ["ota", 5], [{"name": "mc"}]])
def test_info_without_usable_modules(modules: Any) -> None:
    """Nothing is known about a printer that reports no usable modules."""
    assert PrinterInfo.from_modules(SERIAL, modules) == PrinterInfo(serial=SERIAL)


@pytest.mark.parametrize(
    ("reported", "state"),
    [
        ("IDLE", PrintState.IDLE),
        ("INIT", PrintState.INITIALIZING),
        ("SLICING", PrintState.SLICING),
        ("PREPARE", PrintState.PREPARING),
        ("RUNNING", PrintState.PRINTING),
        ("PAUSE", PrintState.PAUSED),
        ("FINISH", PrintState.FINISHED),
        ("FAILED", PrintState.FAILED),
    ],
)
def test_print_states(reported: str, state: PrintState) -> None:
    """Every state of a print job has a name that says what it is."""
    assert PrinterState.from_report({"gcode_state": reported}).print_state is state


@pytest.mark.parametrize(
    ("report", "accepts_commands"),
    [
        ({}, True),
        # Developer mode is on, and off.
        ({"fun": "3EC18FFF9CFF"}, True),
        ({"fun": "3EC1AFFF9CFF"}, False),
        # What "fun" tells counts, when the printer reports it.
        ({"fun": "3EC18FFF9CFF", "flag3": 671}, True),
        ({"fun": "", "flag3": 671}, False),
        ({"fun": "", "flag3": 15}, True),
        ({"flag3": 31}, False),
        ({"fun": "no number", "flag3": 31}, True),
        ({"fun": 5, "flag3": "no number"}, True),
    ],
)
def test_accepts_commands(report: dict[str, Any], accepts_commands: bool) -> None:  # noqa: FBT001
    """Newer firmware tells when it only accepts commands in developer mode."""
    assert PrinterState.from_report(report).accepts_commands is accepts_commands


@pytest.mark.parametrize(
    ("report", "stage"),
    [
        ({"gcode_state": "RUNNING", "stg_cur": 0}, PrintStage.PRINTING),
        ({"gcode_state": "RUNNING", "stg_cur": 1}, PrintStage.AUTO_BED_LEVELING),
        ({"gcode_state": "PAUSE", "stg_cur": 6}, PrintStage.PAUSED_FILAMENT_RUNOUT),
        ({"gcode_state": "RUNNING", "stg_cur": "14"}, PrintStage.CLEANING_NOZZLE_TIP),
        ({"gcode_state": "IDLE", "stg_cur": -1}, PrintStage.IDLE),
        ({"gcode_state": "FINISH", "stg_cur": 255}, PrintStage.IDLE),
        # A printer that starts up reports that it prints.
        ({"gcode_state": "IDLE", "stg_cur": 0, "print_type": "idle"}, PrintStage.IDLE),
        # A printer keeps the stage of a print job that failed.
        ({"gcode_state": "FAILED", "stg_cur": 4}, PrintStage.IDLE),
        ({"gcode_state": "RUNNING", "stg_cur": 9999}, None),
        ({"gcode_state": "RUNNING"}, None),
        ({"gcode_state": "RUNNING", "stg_cur": "soon"}, None),
    ],
)
def test_stage(report: dict[str, Any], stage: PrintStage | None) -> None:
    """The stage tells what the printer is doing right now."""
    assert PrinterState.from_report(report).stage is stage


@pytest.mark.parametrize(
    ("level", "percentage"),
    [
        ("0", 0),
        ("1", 10),
        ("2", 20),
        ("3", 20),
        ("7", 50),
        ("8", 60),
        (14, 100),
        ("15", 100),
        ("16", None),
        ("-1", None),
        ("fast", None),
        (None, None),
    ],
)
def test_fan_speed(level: Any, percentage: int | None) -> None:
    """The speed of a fan is a percentage, in the steps it is set in."""
    state = PrinterState.from_report(
        {
            "cooling_fan_speed": level,
            "big_fan1_speed": level,
            "big_fan2_speed": level,
            "heatbreak_fan_speed": level,
        }
    )

    assert state.fans == (
        {}
        if percentage is None
        else dict.fromkeys((Fan.PART_COOLING, Fan.AUXILIARY, Fan.CHAMBER), percentage)
    )
    assert state.heatbreak_fan_speed == percentage


@pytest.mark.parametrize(
    ("model", "report", "fans"),
    [
        (PrinterModel.A1, {}, [Fan.PART_COOLING]),
        (PrinterModel.A1_MINI, {}, [Fan.PART_COOLING]),
        (PrinterModel.A2L, {}, [Fan.PART_COOLING]),
        (PrinterModel.P1P, {"home_flag": 0}, [Fan.PART_COOLING]),
        (
            PrinterModel.P1P,
            {"home_flag": 0x0C000000},
            [Fan.PART_COOLING, Fan.AUXILIARY, Fan.CHAMBER],
        ),
        (PrinterModel.P1S, {}, [Fan.PART_COOLING, Fan.AUXILIARY, Fan.CHAMBER]),
        (None, {}, [Fan.PART_COOLING, Fan.AUXILIARY, Fan.CHAMBER]),
    ],
)
def test_fans_of_a_model(
    model: PrinterModel | None, report: dict[str, Any], fans: list[Fan]
) -> None:
    """A printer reports a speed for each fan, also for those it does not have."""
    speeds = {"cooling_fan_speed": "0", "big_fan1_speed": "0", "big_fan2_speed": "0"}

    state = PrinterState.from_report(speeds | report, model)

    assert state.fans == dict.fromkeys(fans, 0)


def _airduct(*parts: tuple[Any, Any, Any]) -> dict[str, Any]:
    """Return a report with the id, the function and the state of each part."""
    return {
        # Newer firmware still reports these next to the parts.
        "cooling_fan_speed": "15",
        "big_fan1_speed": "15",
        "big_fan2_speed": "15",
        "device": {
            "airduct": {
                "parts": [
                    {"id": part_id, "func": function, "state": state}
                    for part_id, function, state in parts
                ]
            }
        },
    }


@pytest.mark.parametrize(
    ("report", "fans"),
    [
        pytest.param(
            _airduct((16, 0, 35), (32, 1, 50), (48, 2, 100), (96, 4, 70)),
            {Fan.PART_COOLING: 35, Fan.AUXILIARY: 50, Fan.CHAMBER: 100},
            id="one_auxiliary_fan",
        ),
        pytest.param(
            _airduct((16, 0, 0), (32, 6, 40), (160, 5, 60)),
            {Fan.PART_COOLING: 0, Fan.RIGHT_AUXILIARY: 40, Fan.LEFT_AUXILIARY: 60},
            id="two_auxiliary_fans",
        ),
        pytest.param(
            _airduct((16, 0, 0x6400 | 20), (32, 1, 101), (48, None, 5), (240, 10, 5)),
            {Fan.PART_COOLING: 20},
            id="parts_that_are_not_understood",
        ),
        pytest.param(
            _airduct(),
            {Fan.PART_COOLING: 100, Fan.AUXILIARY: 100, Fan.CHAMBER: 100},
            id="no_parts",
        ),
    ],
)
def test_fans_of_newer_firmware(report: dict[str, Any], fans: dict[Fan, int]) -> None:
    """Newer firmware lists the fans that the printer has, by what they do."""
    assert PrinterState.from_report(report).fans == fans


@pytest.mark.parametrize(
    ("fixture", "model", "fans"),
    [
        (
            "h2c_status.json",
            PrinterModel.H2C,
            {Fan.PART_COOLING: 0, Fan.AUXILIARY: 0, Fan.CHAMBER: 0},
        ),
        (
            "p2s_status.json",
            PrinterModel.P2S,
            {Fan.PART_COOLING: 0, Fan.RIGHT_AUXILIARY: 0},
        ),
    ],
)
def test_fans_of_a_printer(
    fixture: str, model: PrinterModel, fans: dict[Fan, int]
) -> None:
    """The fans of a real printer that lists them."""
    assert PrinterState.from_report(_report(fixture), model).fans == fans


@pytest.mark.parametrize(
    ("report", "print_error"),
    [
        ({"print_error": 117473286}, "0700_8006"),
        ({"print_error": "83886107"}, "0500_001B"),
        ({"print_error": 0}, None),
        ({"print_error": -5}, None),
        ({"print_error": "broken"}, None),
        ({}, None),
    ],
)
def test_print_error(report: dict[str, Any], print_error: str | None) -> None:
    """The error of a print job is the code to look up at Bambu Lab."""
    assert PrinterState.from_report(report).print_error == print_error


def test_errors() -> None:
    """The problems of a printer have a code to look up, and a severity."""
    state = PrinterState.from_report(
        {
            "hms": [
                {"attr": 50331904, "code": 65543},
                {"attr": 117440768, "code": 131078},
                {"attr": 201327360, "code": 196609},
                {"attr": 83886336, "code": 262146},
                {"attr": 83886336, "code": 589825},
                # Not a problem, or not one that can be read.
                {"attr": 0, "code": 0},
                {"attr": -1, "code": 5},
                {"attr": "many", "code": 5},
                {"code": 5},
                "broken",
            ]
        }
    )

    assert state.errors == (
        PrinterError(code="0300_0100_0001_0007", severity=ErrorSeverity.FATAL),
        PrinterError(code="0700_0100_0002_0006", severity=ErrorSeverity.SERIOUS),
        PrinterError(code="0C00_0300_0003_0001", severity=ErrorSeverity.COMMON),
        PrinterError(code="0500_0100_0004_0002", severity=ErrorSeverity.INFO),
        PrinterError(code="0500_0100_0009_0001", severity=None),
    )


@pytest.mark.parametrize("hms", [None, "none", {"attr": 1, "code": 1}, []])
def test_no_errors(hms: Any) -> None:
    """A printer without problems has no errors."""
    assert PrinterState.from_report({"hms": hms}).errors == ()  # pylint: disable=use-implicit-booleaness-not-comparison


AMS_REPORT: dict[str, Any] = {
    "ams": {
        "ams": [
            {
                "id": "0",
                "humidity": "4",
                "humidity_raw": "23",
                "temp": "24.5",
                "tray": [
                    {"id": "0"},
                    {
                        "id": "1",
                        "tray_type": "PLA",
                        "tray_sub_brands": "PLA Basic",
                        "tray_color": "f95959ff",
                        "tray_info_idx": "GFA00",
                        "cols": ["f95959ff", "00FF0080"],
                        "tray_weight": "1000",
                        "tag_uid": "A1B2C3D400000100",
                        "remain": 80,
                        "nozzle_temp_min": "190",
                        "nozzle_temp_max": "240",
                    },
                    {
                        "id": "2",
                        "tray_type": "PETG",
                        "tray_sub_brands": "",
                        "tray_color": "not a color",
                        "tray_info_idx": "GFG99",
                        "cols": ["not a color", 7],
                        "tray_weight": "0",
                        "remain": -1,
                        "nozzle_temp_min": "0",
                        "nozzle_temp_max": "0",
                    },
                    {"id": "3", "tray_type": "", "tray_info_idx": "GFL99"},
                    {"tray_type": "PLA"},
                    "broken",
                ],
            },
            {"id": "1", "humidity": "9", "humidity_raw": "150", "temp": "warm"},
            {"humidity": "3"},
            "broken",
        ],
        "tray_now": "1",
    },
    "vt_tray": {
        "id": "254",
        "tray_type": "TPU",
        "tray_color": "00112233",
        "remain": 0,
    },
}


def test_ams() -> None:
    """The printer tells about its AMS units, and the filament in their trays."""
    state = PrinterState.from_report(AMS_REPORT)

    assert state.ams == {
        0: Ams(
            id=0,
            humidity_index=4,
            humidity=23,
            temperature=24.5,
            trays={
                0: AmsTray(id=0),
                1: AmsTray(
                    id=1,
                    filament=Filament(
                        type="PLA",
                        name="PLA Basic",
                        preset_id="GFA00",
                        color="F95959FF",
                        colors=("F95959FF", "00FF0080"),
                        weight=1000,
                        remaining=80,
                        nozzle_temperature_min=190,
                        nozzle_temperature_max=240,
                    ),
                    active=True,
                    state=TrayState.LOADED,
                    extruder=ExtruderPosition.RIGHT,
                ),
                2: AmsTray(
                    id=2,
                    filament=Filament(
                        type="PETG", name="Generic PETG", preset_id="GFG99"
                    ),
                    state=TrayState.READY,
                ),
                3: AmsTray(
                    id=3,
                    filament=Filament(
                        type="PLA", name="Generic PLA", preset_id="GFL99"
                    ),
                    state=TrayState.READY,
                ),
            },
        ),
        1: Ams(id=1),
    }
    assert tuple(state.external_spools.values()) == (
        ExternalSpool(
            extruder=ExtruderPosition.RIGHT,
            # Nothing tells what remains of a spool without a tag.
            filament=Filament(type="TPU", color="00112233", colors=("00112233",)),
            state=TrayState.READY,
        ),
    )


# The trays of an AMS that only holds a spool in its first tray, of which the
# printer knows nothing, and reports a filament for its second tray.
TOLD_TRAYS = (AmsTray(id=0, filament=Filament(), state=TrayState.READY), AmsTray(id=1))
GUESSED_TRAYS = (
    AmsTray(id=0),
    AmsTray(id=1, filament=Filament(type="PLA"), state=TrayState.READY),
)


@pytest.mark.parametrize(
    ("unit", "spools", "trays"),
    [
        pytest.param({"id": "1", "info": "1001"}, "10", TOLD_TRAYS, id="ams"),
        pytest.param({"id": "1", "info": "1002"}, "10", TOLD_TRAYS, id="ams_lite"),
        pytest.param({"id": "1", "info": "1003"}, "10", TOLD_TRAYS, id="ams_2_pro"),
        pytest.param({"id": "129", "info": "2004"}, "20000", TOLD_TRAYS, id="ams_ht"),
        pytest.param(
            {"id": "16", "info": "1005"}, "1000000", TOLD_TRAYS, id="ams_lite_at_24"
        ),
        pytest.param({"id": "32", "info": "6"}, "10000000", TOLD_TRAYS, id="ams_3h"),
        pytest.param({"id": "36", "info": "7"}, "2000000000", TOLD_TRAYS, id="ams_3p"),
        pytest.param({"id": "1"}, "10", TOLD_TRAYS, id="four_trays_without_a_kind"),
        pytest.param(
            {"id": "128"}, "10000", GUESSED_TRAYS, id="one_tray_without_a_kind"
        ),
        pytest.param(
            {"id": "1", "info": "1009"}, "10", GUESSED_TRAYS, id="unknown_kind"
        ),
        pytest.param({"id": "-1"}, "10", GUESSED_TRAYS, id="unit_before_the_first"),
        pytest.param({"id": "1", "info": "1001"}, "broken", GUESSED_TRAYS, id="broken"),
        pytest.param({"id": "1", "info": "1001"}, 16, GUESSED_TRAYS, id="not_text"),
        pytest.param({"id": "1", "info": "1001"}, None, GUESSED_TRAYS, id="not_told"),
    ],
)
def test_trays_that_hold_a_spool(
    unit: dict[str, Any], spools: Any, trays: tuple[AmsTray, ...]
) -> None:
    """The printer tells which trays hold a spool, whatever it knows of the spool.

    Without that, a tray holds a spool when the printer reports a filament for it.
    """
    report = {
        "ams": {
            "ams": [{**unit, "tray": [{"id": "0"}, {"id": "1", "tray_type": "PLA"}]}],
            "tray_exist_bits": spools,
        }
    }

    ams = next(iter(PrinterState.from_report(report).ams.values()))

    assert tuple(ams.trays.values()) == trays


def test_tray_before_the_first_one() -> None:
    """A tray with an id that no flag is for holds what the printer reports for it."""
    report = {
        "ams": {
            "ams": [{"id": "0", "tray": [{"id": "-1", "tray_type": "PLA"}]}],
            "tray_exist_bits": "0",
        }
    }

    ams = PrinterState.from_report(report).ams[0]

    assert tuple(ams.trays.values()) == (
        AmsTray(id=-1, filament=Filament(type="PLA"), state=TrayState.READY),
    )


@pytest.mark.parametrize(
    ("tray_now", "active", "external_spool_active"),
    [
        ("0", {(0, 0)}, False),
        ("3", {(0, 3)}, False),
        ("4", {(1, 0)}, False),
        ("6", {(1, 2)}, False),
        ("128", {(128, 0)}, False),
        ("135", set(), False),
        ("136", set(), False),
        ("254", set(), True),
        ("255", set(), False),
        ("none", set(), False),
        (None, set(), False),
    ],
)
def test_active_tray(
    tray_now: Any,
    active: set[tuple[int, int]],
    external_spool_active: bool,  # noqa: FBT001
) -> None:
    """The printer tells which tray it prints from."""
    trays = [{"id": str(tray), "tray_type": "PLA"} for tray in range(4)]
    state = PrinterState.from_report(
        {
            "ams": {
                "ams": [
                    {"id": "0", "tray": trays},
                    {"id": "1", "tray": trays},
                    {"id": "128", "tray": trays[:1]},
                ],
                "tray_now": tray_now,
            },
            "vt_tray": {"id": "254", "tray_type": "PLA"},
        }
    )

    assert {
        (unit.id, tray.id)
        for unit in state.ams.values()
        for tray in unit.trays.values()
        if tray.active
    } == active
    assert [spool.active for spool in state.external_spools.values()] == [
        external_spool_active
    ]


@pytest.mark.parametrize(
    "report",
    [{}, {"ams": None}, {"ams": {}}, {"ams": {"ams": "none"}}, {"vt_tray": "none"}],
)
def test_no_ams(report: dict[str, Any]) -> None:
    """A printer without an AMS has none."""
    state = PrinterState.from_report(report)

    assert state.ams == {}  # pylint: disable=use-implicit-booleaness-not-comparison
    assert state.external_spools == {}  # pylint: disable=use-implicit-booleaness-not-comparison


@pytest.mark.parametrize(
    ("report", "expected"),
    [
        (
            {"ipcam": {"timelapse": "enable", "ipcam_record": "disable"}},
            PrinterState(timelapse_enabled=True, recording_enabled=False),
        ),
        ({"ipcam": {"timelapse": "sometimes", "ipcam_record": ""}}, PrinterState()),
        ({"ipcam": "none"}, PrinterState()),
        ({"sdcard": True}, PrinterState(sd_card_present=True)),
        ({"sdcard": False}, PrinterState(sd_card_present=False)),
        ({"sdcard": "yes"}, PrinterState()),
        ({"spd_mag": 124}, PrinterState(speed_percentage=124)),
        ({"nozzle_diameter": "0"}, PrinterState()),
        (
            {"upgrade_state": {"ota_new_version_number": "01.09.00.00"}},
            PrinterState(available_firmware_version="01.09.00.00"),
        ),
        (
            {
                "upgrade_state": {
                    "ota_new_version_number": "",
                    "new_ver_list": [
                        "broken",
                        {"name": "ams/0", "new_ver": "00.00.06.49"},
                        {
                            "name": "ota",
                            "cur_ver": "01.06.01.02",
                            "new_ver": "01.07.00.00",
                        },
                    ],
                }
            },
            PrinterState(available_firmware_version="01.07.00.00"),
        ),
        (
            {"upgrade_state": {"new_ver_list": [{"name": "ams/0", "new_ver": "1"}]}},
            PrinterState(),
        ),
        ({"upgrade_state": {"new_ver_list": "none"}}, PrinterState()),
        ({"upgrade_state": "idle"}, PrinterState()),
    ],
)
def test_other_values(report: dict[str, Any], expected: PrinterState) -> None:
    """The printer tells about its camera, its storage, its nozzle, and updates."""
    assert PrinterState.from_report(report) == expected


@pytest.mark.parametrize(
    ("color", "expected"),
    [
        ("f95959ff", "F95959FF"),
        ("nothexxx", None),
        ("FFF", None),
        (12345678, None),
        (None, None),
    ],
)
def test_filament_color(color: Any, expected: str | None) -> None:
    """The color of a filament is one, or it is not known."""
    state = PrinterState.from_report(
        {"vt_tray": {"tray_type": "PLA", "tray_color": color}}
    )

    assert state.external_spools[ExtruderPosition.RIGHT].filament == Filament(
        type="PLA", color=expected, colors=(expected,) if expected else ()
    )


def _pla(name: str, preset: str, color: str) -> Filament:
    return Filament(
        type="PLA", name=name, preset_id=preset, color=color, colors=(color,)
    )


H2C_NOZZLE = Nozzle(
    diameter=0.4,
    type="HS01",
    serial="20D00A000000001",
    print_time=timedelta(seconds=257323),
    filament=_pla("PLA Matte", "GFA01", "FFFFFFFF"),
)


def _rack_nozzle(number: int, seconds: int, filament: Filament) -> Nozzle:
    return Nozzle(
        diameter=0.4,
        type="HS01",
        serial=f"20D00A00000000{number}",
        print_time=timedelta(seconds=seconds),
        filament=filament,
    )


def test_extruders_of_a_printer_with_a_nozzle_rack() -> None:
    """An H2C has two extruders, and a rack with the nozzles of the right one."""
    state = PrinterState.from_report(_report("h2c_status.json"), PrinterModel.H2C)

    assert tuple(state.extruders.values()) == (
        Extruder(
            position=ExtruderPosition.RIGHT,
            temperature=27,
            target_temperature=0,
            active=True,
            nozzle=H2C_NOZZLE,
        ),
        Extruder(
            position=ExtruderPosition.LEFT,
            temperature=23,
            target_temperature=0,
            # The nozzle of the left extruder stays where it is.
            nozzle=Nozzle(diameter=0.4, type="HS01"),
        ),
    )
    assert tuple(state.nozzle_rack.values()) == (
        RackSlot(
            number=1,
            state=RackSlotState.DOCKED,
            nozzle=_rack_nozzle(
                3,
                499837,
                Filament(
                    type="ASA",
                    name="Generic ASA",
                    preset_id="GFB98",
                    color="161616FF",
                    colors=("161616FF",),
                ),
            ),
        ),
        RackSlot(
            number=2,
            state=RackSlotState.DOCKED,
            nozzle=_rack_nozzle(6, 77918, _pla("PLA Matte", "GFA01", "E8DBB7FF")),
        ),
        RackSlot(
            number=3,
            state=RackSlotState.DOCKED,
            nozzle=_rack_nozzle(2, 249280, _pla("PLA Basic", "GFA00", "FFFFFFFF")),
        ),
        RackSlot(
            number=4,
            state=RackSlotState.DOCKED,
            nozzle=_rack_nozzle(5, 149157, _pla("PLA Basic", "GFA00", "00AE42FF")),
        ),
        RackSlot(
            number=5,
            state=RackSlotState.DOCKED,
            nozzle=_rack_nozzle(4, 40696, _pla("PLA Matte", "GFA01", "61C680FF")),
        ),
        RackSlot(number=6, state=RackSlotState.MOUNTED, nozzle=H2C_NOZZLE),
    )
    assert tuple(state.external_spools.values()) == (
        ExternalSpool(extruder=ExtruderPosition.RIGHT),
        ExternalSpool(extruder=ExtruderPosition.LEFT),
    )
    # Each unit can feed both extruders, through the filament switch.
    assert [
        (unit.id, unit.model, unit.extruder, len(unit.trays))
        for unit in state.ams.values()
    ] == [
        (0, AmsModel.AMS_2_PRO, None, 4),
        (1, AmsModel.AMS_2_PRO, None, 4),
        (128, AmsModel.AMS_HT, None, 1),
    ]


def test_extruder_of_a_printer_without_a_nozzle_rack() -> None:
    """A P2S reports its one extruder the way a printer with two does."""
    state = PrinterState.from_report(_report("p2s_status.json"), PrinterModel.P2S)
    # The preset of a spool without a tag is picked by hand.
    filament = Filament(
        type="PLA",
        name="PLA Basic",
        preset_id="GFA00",
        color="FFFFFFFF",
        colors=("FFFFFFFF",),
        nozzle_temperature_min=190,
        nozzle_temperature_max=240,
    )

    assert tuple(state.extruders.values()) == (
        Extruder(
            position=ExtruderPosition.RIGHT,
            temperature=15,
            target_temperature=0,
            active=True,
            nozzle=Nozzle(diameter=0.4, type="HS01"),
        ),
    )
    assert state.nozzle_rack == {}  # pylint: disable=use-implicit-booleaness-not-comparison
    assert tuple(state.external_spools.values()) == (
        ExternalSpool(
            extruder=ExtruderPosition.RIGHT, filament=filament, state=TrayState.READY
        ),
    )
    assert [(unit.model, unit.extruder) for unit in state.ams.values()] == [
        (AmsModel.AMS_2_PRO, ExtruderPosition.RIGHT)
    ]


def test_extruders_that_only_report_their_temperature() -> None:
    """The temperature of an extruder and its target come as one number."""
    state = PrinterState.from_report(_report("h2d_status.json"), PrinterModel.H2D)

    assert tuple(state.extruders.values()) == (
        Extruder(
            position=ExtruderPosition.RIGHT,
            temperature=245,
            target_temperature=245,
            active=True,
        ),
        Extruder(position=ExtruderPosition.LEFT, temperature=47, target_temperature=0),
    )
    assert state.nozzle_rack == {}  # pylint: disable=use-implicit-booleaness-not-comparison


@pytest.mark.parametrize(
    ("report", "extruders"),
    [
        (
            {"nozzle_temper": 219.9, "nozzle_target_temper": 220},
            (
                Extruder(
                    position=ExtruderPosition.RIGHT,
                    temperature=220,
                    target_temperature=220,
                    active=True,
                ),
            ),
        ),
        (
            {"nozzle_diameter": "0.6", "nozzle_type": "hardened_steel"},
            (
                Extruder(
                    position=ExtruderPosition.RIGHT,
                    active=True,
                    nozzle=Nozzle(diameter=0.6, type="hardened_steel"),
                ),
            ),
        ),
        (
            {"nozzle_temper": 30, "ams": {"tray_now": "6"}},
            (
                Extruder(
                    position=ExtruderPosition.RIGHT,
                    temperature=30,
                    active=True,
                    filament_source=FilamentSource(ams_id=1, tray_id=2),
                ),
            ),
        ),
        (
            {"nozzle_temper": 30, "ams": {"tray_now": "254"}},
            (
                Extruder(
                    position=ExtruderPosition.RIGHT,
                    temperature=30,
                    active=True,
                    filament_source=FilamentSource(
                        external_spool=ExtruderPosition.RIGHT
                    ),
                ),
            ),
        ),
        (
            # What is left out of the extruder that prints is told elsewhere.
            {
                "nozzle_temper": 210,
                "nozzle_target_temper": 220,
                "nozzle_diameter": "0.4",
                "nozzle_type": "HS01",
                "device": {"extruder": {"info": [{"id": 1}, {"id": 0}], "state": 2}},
            },
            (
                Extruder(
                    position=ExtruderPosition.RIGHT,
                    temperature=210,
                    target_temperature=220,
                    active=True,
                    nozzle=Nozzle(diameter=0.4, type="HS01"),
                ),
                Extruder(position=ExtruderPosition.LEFT),
            ),
        ),
        (
            {
                "nozzle_temper": 210,
                "nozzle_diameter": "0.4",
                "device": {
                    "extruder": {"info": [{"id": 0, "temp": 25}], "state": 1},
                    "nozzle": {"info": [{"id": 0, "diameter": 0.6}]},
                },
            },
            (
                Extruder(
                    position=ExtruderPosition.RIGHT,
                    temperature=25,
                    target_temperature=0,
                    active=True,
                    nozzle=Nozzle(diameter=0.6),
                ),
            ),
        ),
        ({"nozzle_temper": "hot", "device": {"extruder": {"info": "none"}}}, ()),
        ({"device": {"extruder": {"info": [{"id": 7, "temp": 20}, "broken"]}}}, ()),
        (
            {"device": {"extruder": {"info": [{"id": 0, "temp": -1}], "state": "?"}}},
            (Extruder(position=ExtruderPosition.RIGHT, active=True),),
        ),
    ],
)
def test_extruder_of_a_printer_that_only_reports_its_nozzle(
    report: dict[str, Any], extruders: tuple[Extruder, ...]
) -> None:
    """A printer that does not report its extruders has one."""
    assert tuple(PrinterState.from_report(report).extruders.values()) == extruders


@pytest.mark.parametrize(
    ("state", "active"),
    [
        (0x02, [True, False]),
        (0x12, [False, True]),
        # The printer switches from one extruder to the other.
        (0xF2, [False, False]),
    ],
)
def test_active_extruder(state: int, active: list[bool]) -> None:
    """The printer tells which extruder prints."""
    report = {"device": {"extruder": {"info": [{"id": 1}, {"id": 0}], "state": state}}}

    extruders = PrinterState.from_report(report).extruders.values()

    assert [extruder.position for extruder in extruders] == list(ExtruderPosition)
    assert [extruder.active for extruder in extruders] == active


@pytest.mark.parametrize(
    ("snow", "source"),
    [
        (0x0103, FilamentSource(ams_id=1, tray_id=3)),
        (0x8000, FilamentSource(ams_id=128, tray_id=0)),
        (0xFF00, FilamentSource(external_spool=ExtruderPosition.RIGHT)),
        (0xFE00, FilamentSource(external_spool=ExtruderPosition.LEFT)),
        (0xFFFF, None),
        (0xFEFF, None),
        (-1, None),
        ("loaded", None),
    ],
)
def test_filament_source(snow: Any, source: FilamentSource | None) -> None:
    """An extruder tells where its filament comes from."""
    state = PrinterState.from_report(
        {"device": {"extruder": {"info": [{"id": 0, "snow": snow}], "state": 1}}}
    )

    assert state.extruders[ExtruderPosition.RIGHT].filament_source == source


PLA = Filament(type="PLA")
PETG = Filament(type="PETG")


@pytest.mark.parametrize(
    ("tray", "filament"),
    [
        pytest.param(
            {"tray_type": "PLA", "tray_sub_brands": "", "tray_info_idx": "GFL01"},
            Filament(type="PLA", name="PolyTerra PLA", preset_id="GFL01"),
            id="name_of_the_preset",
        ),
        pytest.param(
            {"tray_type": "", "tray_info_idx": "GFG99"},
            Filament(type="PETG", name="Generic PETG", preset_id="GFG99"),
            id="type_of_the_preset",
        ),
        pytest.param(
            {
                "tray_type": "PLA-S",
                "tray_sub_brands": "Support for PLA",
                "tray_info_idx": "GFS02",
            },
            Filament(type="PLA-S", name="Support for PLA", preset_id="GFS02"),
            id="what_the_printer_reports_comes_first",
        ),
        pytest.param(
            {"tray_type": "PLA", "tray_info_idx": "P1234567"},
            Filament(type="PLA", preset_id="P1234567"),
            id="preset_that_is_not_known",
        ),
    ],
)
def test_filament_of_a_preset(tray: dict[str, Any], filament: Filament) -> None:
    """A spool that is set by hand has the name and the type of its preset."""
    report = {"ams": {"ams": [{"id": "0", "tray": [{"id": "0", **tray}]}]}}

    assert PrinterState.from_report(report).ams[0].trays[0].filament == filament


@pytest.mark.parametrize(
    ("filament", "label"),
    [
        (Filament(type="PLA", name="PLA Matte"), "PLA Matte"),
        (Filament(type="PLA"), "PLA"),
        (Filament(preset_id="P1234567"), None),
    ],
    ids=["name", "type", "nothing_known"],
)
def test_label_of_a_filament(filament: Filament, label: str | None) -> None:
    """A filament goes by its name, or by its type when it has no name."""
    assert filament.label == label


@pytest.mark.parametrize(
    ("source", "filament"),
    [
        pytest.param(FilamentSource(ams_id=1, tray_id=2), PLA, id="tray"),
        pytest.param(
            FilamentSource(external_spool=ExtruderPosition.RIGHT),
            PETG,
            id="external_spool",
        ),
        pytest.param(
            FilamentSource(ams_id=0, tray_id=2), None, id="tray_that_is_not_reported"
        ),
        pytest.param(
            FilamentSource(external_spool=ExtruderPosition.LEFT),
            None,
            id="external_spool_that_is_not_reported",
        ),
        pytest.param(None, None, id="nothing_loaded"),
        pytest.param(FilamentSource(), None, id="source_that_is_not_known"),
    ],
)
def test_loaded_filament(
    source: FilamentSource | None, filament: Filament | None
) -> None:
    """The state tells which filament is loaded in an extruder."""
    state = PrinterState(
        extruders={
            ExtruderPosition.RIGHT: Extruder(
                position=ExtruderPosition.RIGHT, filament_source=source
            )
        },
        ams={1: Ams(id=1, trays={2: AmsTray(id=2, filament=PLA)})},
        external_spools={
            ExtruderPosition.RIGHT: ExternalSpool(
                extruder=ExtruderPosition.RIGHT, filament=PETG
            )
        },
    )

    assert state.loaded_filament(ExtruderPosition.RIGHT) == filament
    assert state.loaded_filament(ExtruderPosition.LEFT) is None


def test_active_tray_of_a_printer_with_two_extruders() -> None:
    """The active tray is the one of the extruder that prints."""
    trays = [{"id": str(tray), "tray_type": "PLA"} for tray in range(4)]
    state = PrinterState.from_report(
        {
            "ams": {
                "ams": [{"id": "0", "tray": trays}, {"id": "1", "tray": trays}],
                # Not what a printer that reports its extruders prints from.
                "tray_now": "0",
            },
            "device": {
                "extruder": {
                    "info": [{"id": 0, "snow": 0x0002}, {"id": 1, "snow": 0x0103}],
                    "state": 0x12,
                }
            },
        }
    )

    assert {
        (unit.id, tray.id)
        for unit in state.ams.values()
        for tray in unit.trays.values()
        if tray.active
    } == {(1, 3)}


def test_active_external_spool() -> None:
    """An external spool is active when its extruder prints from it."""
    state = PrinterState.from_report(
        {
            "vir_slot": [
                {"id": "254", "tray_type": "PETG"},
                {"id": "255", "tray_type": "PLA"},
                {"id": "7", "tray_type": "ABS"},
                "broken",
            ],
            "device": {
                "extruder": {
                    "info": [{"id": 0, "snow": 0x0002}, {"id": 1, "snow": 0xFE00}],
                    "state": 0x12,
                }
            },
        }
    )

    assert tuple(state.external_spools.values()) == (
        ExternalSpool(
            extruder=ExtruderPosition.RIGHT,
            filament=Filament(type="PLA"),
            state=TrayState.READY,
        ),
        ExternalSpool(
            extruder=ExtruderPosition.LEFT,
            filament=Filament(type="PETG"),
            active=True,
            state=TrayState.LOADED,
        ),
    )


def _rack_report(nozzle: Any, holder: Any = None) -> dict[str, Any]:
    return {"device": {"holder": holder, "nozzle": nozzle}}


@pytest.mark.parametrize(
    ("report", "states"),
    [
        (
            # The nozzle of slot 2 is on the extruder, slot 3 lost its nozzle.
            _rack_report(
                {
                    "exist": 0b1_0001_0000_0000_0000_0001,
                    "info": [
                        {"id": 0, "sn": "A"},
                        {"id": 16, "sn": "B"},
                        {"id": 18, "sn": "C"},
                        {"id": 20, "sn": "D"},
                        {"id": -1},
                        {"id": "x"},
                        "broken",
                    ],
                    "tar_id": 17,
                }
            ),
            ["docked", "mounted", "empty", "empty", "docked", "empty"],
        ),
        (
            # The slot the nozzle goes back to is only known with that nozzle.
            _rack_report({"exist": 0, "info": [], "tar_id": 17}, {"pos": 3}),
            ["empty"] * 6,
        ),
        (
            # A fixed nozzle does not come from the rack.
            _rack_report({"info": [{"id": 0, "sn": "N/A"}], "tar_id": 16}, {}),
            ["empty"] * 6,
        ),
        (
            # The printer names a slot that holds another nozzle.
            _rack_report(
                {
                    "info": [
                        {"id": 0, "sn": "A"},
                        *({"id": 16 + slot, "sn": "B"} for slot in (0, 1, 2, 4, 5)),
                    ],
                    "tar_id": 16,
                }
            ),
            ["docked"] * 3 + ["mounted"] + ["docked"] * 2,
        ),
        (
            _rack_report({"info": [{"id": 24, "sn": "B"}]}),
            ["empty"] * 8 + ["docked"],
        ),
        (
            # A tool that did not tell its serial number yet tells where it belongs.
            _rack_report({"info": [{"id": 0, "addr_id": 2, "sn": "N/A"}]}, {}),
            ["empty"] * 2 + ["mounted"] + ["empty"] * 3,
        ),
        (
            # A printer with nine tools tells where each one belongs.
            _rack_report(
                {
                    "exist": 0b1_1111_0111_0000_0000_0000_0001,
                    "info": [
                        {"id": 0, "addr_id": 3, "sn": "D"},
                        *(
                            {"id": 16 + slot, "addr_id": slot, "sn": "T"}
                            for slot in (0, 1, 2, 4, 5, 6, 7, 8)
                        ),
                    ],
                }
            ),
            ["docked"] * 3 + ["mounted"] + ["docked"] * 5,
        ),
        (
            # A rack does not have more slots than there are ids for them.
            _rack_report({"info": [{"id": 32, "sn": "B"}, {"id": 200000, "sn": "C"}]}),
            [],
        ),
        (_rack_report({"exist": 1, "info": [{"id": 0}], "tar_id": 0}), []),
        (_rack_report("none"), []),
        ({"device": {"nozzle": {"info": "none"}}}, []),
    ],
)
def test_nozzle_rack(report: dict[str, Any], states: list[str]) -> None:
    """A slot of the rack holds its nozzle, lent it to the extruder, or is empty."""
    rack = PrinterState.from_report(report).nozzle_rack.values()

    assert [slot.number for slot in rack] == list(range(1, len(states) + 1))
    assert [slot.state for slot in rack] == states
    assert all((slot.nozzle is None) == (slot.state == "empty") for slot in rack)


@pytest.mark.parametrize(
    ("model", "slots"),
    [
        (PrinterModel.H2C, 6),
        (PrinterModel.H3C, 9),
        (PrinterModel.P3C, 7),
        (None, 6),
    ],
)
def test_size_of_the_nozzle_rack(model: PrinterModel | None, slots: int) -> None:
    """The rack has all its slots, also when the last ones are empty."""
    report = _rack_report({"info": []}, {"pos": 3})

    assert len(PrinterState.from_report(report, model).nozzle_rack) == slots


@pytest.mark.parametrize(
    ("kind", "tool", "material", "flow"),
    [
        (
            "HS00",
            ToolType.NOZZLE,
            NozzleMaterial.STAINLESS_STEEL,
            NozzleFlow.STANDARD,
        ),
        ("HA00", ToolType.NOZZLE, NozzleMaterial.STAINLESS_STEEL, NozzleFlow.STANDARD),
        ("HX05", ToolType.NOZZLE, NozzleMaterial.TUNGSTEN_CARBIDE, NozzleFlow.STANDARD),
        ("HH01", ToolType.NOZZLE, NozzleMaterial.HARDENED_STEEL, NozzleFlow.HIGH),
        ("HU01", ToolType.NOZZLE, NozzleMaterial.HARDENED_STEEL, NozzleFlow.TPU_HIGH),
        (
            "HS01-0.4",
            ToolType.NOZZLE,
            NozzleMaterial.HARDENED_STEEL,
            NozzleFlow.STANDARD,
        ),
        ("HT01", ToolType.NOZZLE, NozzleMaterial.HARDENED_STEEL, NozzleFlow.TPU_285),
        ("HB01", ToolType.NOZZLE, NozzleMaterial.HARDENED_STEEL, NozzleFlow.E3D_HIGH),
        # What this flow is for is not known.
        ("HZ01", ToolType.NOZZLE, NozzleMaterial.HARDENED_STEEL, None),
        ("HS99", ToolType.NOZZLE, None, NozzleFlow.STANDARD),
        ("stainless_steel", ToolType.NOZZLE, NozzleMaterial.STAINLESS_STEEL, None),
        ("N/A", ToolType.NOZZLE, None, None),
        ("CP00", ToolType.CUTTER, None, None),
        ("CE00", ToolType.PEN, None, None),
        ("LB00", None, None, None),
        ("F000", None, None, None),
        ("undefine", None, None, None),
        (None, None, None, None),
    ],
)
def test_type_of_a_nozzle(
    kind: str | None,
    tool: ToolType | None,
    material: NozzleMaterial | None,
    flow: NozzleFlow | None,
) -> None:
    """The type tells which tool it is, and what a nozzle is made of and for."""
    nozzle = Nozzle(type=kind)

    assert nozzle.tool is tool
    assert nozzle.material is material
    assert nozzle.flow is flow


@pytest.mark.parametrize(
    ("diameter", "kind", "model"),
    [
        (0.4, "HS01", NozzleModel.STANDARD_0_4),
        (0.6, "HH01", NozzleModel.HIGH_0_6),
        (0.4, "HT01", NozzleModel.TPU_285_0_4),
        (0.2, "HS00", NozzleModel.STANDARD_0_2),
        pytest.param(1.0, "HS01", None, id="diameter_that_is_not_known"),
        pytest.param(0.2, "HU01", None, id="flow_that_does_not_come_in_this_diameter"),
        pytest.param(0.4, "HZ01", None, id="flow_that_is_not_known"),
        pytest.param(0.4, "hardened_steel", None, id="flow_that_is_not_told"),
        pytest.param(None, "HS01", None, id="diameter_that_is_not_told"),
        pytest.param(0.4, "CP00", None, id="cutter"),
    ],
)
def test_model_of_a_nozzle(
    diameter: float | None, kind: str, model: NozzleModel | None
) -> None:
    """A nozzle of a known flow and diameter is one of the known models."""
    assert Nozzle(diameter=diameter, type=kind).model is model


def test_models_of_a_nozzle() -> None:
    """Only a standard and a high flow nozzle come in every diameter."""
    every = {NozzleFlow.STANDARD, NozzleFlow.HIGH}

    assert {model.value for model in NozzleModel} == {
        f"{flow}_{diameter}"
        for flow in NozzleFlow
        for diameter in ("0_2", "0_4", "0_6", "0_8")
        if flow in every or diameter in ("0_4", "0_6")
    }


@pytest.mark.parametrize(
    ("entry", "nozzle"),
    [
        (
            {"diameter": 0.6, "type": "HH01", "sn": "20D00A000000009", "p_t": 90},
            Nozzle(
                diameter=0.6,
                type="HH01",
                serial="20D00A000000009",
                print_time=timedelta(seconds=90),
            ),
        ),
        (
            {"sn": "20D00A000000009", "p_t": 0},
            Nozzle(serial="20D00A000000009", print_time=timedelta()),
        ),
        ({"sn": "20D00A000000009", "p_t": -1}, Nozzle(serial="20D00A000000009")),
        ({"sn": "20D00A000000009", "p_t": 1e19}, Nozzle(serial="20D00A000000009")),
        ({"diameter": 0, "type": "", "sn": "N/A", "p_t": 0}, Nozzle()),
        ({"sn": "N/A", "p_t": 500}, Nozzle()),
        pytest.param(
            {"fila_id": "GFG02", "color_m": "00ae42ff"},
            Nozzle(
                filament=Filament(
                    type="PETG",
                    name="PETG HF",
                    preset_id="GFG02",
                    color="00AE42FF",
                    colors=("00AE42FF",),
                )
            ),
            id="filament",
        ),
        pytest.param(
            {"fila_id": "P1234567", "color_m": "00AE42FF"},
            Nozzle(
                filament=Filament(
                    preset_id="P1234567", color="00AE42FF", colors=("00AE42FF",)
                )
            ),
            id="filament_of_a_preset_that_is_not_known",
        ),
        pytest.param(
            {"fila_id": "GFA00"},
            Nozzle(filament=Filament(type="PLA", name="PLA Basic", preset_id="GFA00")),
            id="filament_without_color",
        ),
        pytest.param(
            {"fila_id": "", "color_m": "00000000"}, Nozzle(), id="no_filament"
        ),
    ],
)
def test_nozzle(entry: dict[str, Any], nozzle: Nozzle) -> None:
    """Only a nozzle with a serial number has a time that it printed for."""
    state = PrinterState.from_report(
        {
            "device": {
                "extruder": {"info": [{"id": 0, "hnow": 0}], "state": 1},
                "nozzle": {"exist": 1, "info": [{"id": 0, **entry}]},
            }
        }
    )

    assert state.extruders[ExtruderPosition.RIGHT].nozzle == nozzle


@pytest.mark.parametrize(
    ("unit", "expected"),
    [
        ({"info": "10001E03"}, Ams(id=0, model=AmsModel.AMS_2_PRO)),
        ({"info": "11002E04"}, Ams(id=0, model=AmsModel.AMS_HT)),
        (
            {"info": "1001"},
            Ams(id=0, model=AmsModel.AMS, extruder=ExtruderPosition.RIGHT),
        ),
        (
            {"info": "2102"},
            Ams(id=0, model=AmsModel.AMS_LITE, extruder=ExtruderPosition.LEFT),
        ),
        ({"info": "1E09"}, Ams(id=0)),
        ({"info": "none"}, Ams(id=0)),
        ({"info": 3}, Ams(id=0)),
        ({"dry_time": 90}, Ams(id=0, drying_remaining_minutes=90)),
        ({"dry_time": 0}, Ams(id=0, drying_remaining_minutes=0)),
        ({"dry_time": -1}, Ams(id=0)),
    ],
)
def test_ams_kind_and_drying(unit: dict[str, Any], expected: Ams) -> None:
    """An AMS tells its kind, its extruder, and how long it still dries filament."""
    state = PrinterState.from_report({"ams": {"ams": [{"id": "0", **unit}]}})

    assert state.ams == {0: expected}


@pytest.mark.parametrize(
    ("minutes", "drying"),
    [(90, True), (0, False), (None, None)],
)
def test_ams_drying(
    minutes: int | None,
    drying: bool | None,  # noqa: FBT001
) -> None:
    """An AMS dries its filament while it has minutes of drying left."""
    assert Ams(id=0, drying_remaining_minutes=minutes).drying is drying


def test_info_of_the_ams_units() -> None:
    """The printer reports each AMS as a module, with a name that tells its kind."""
    info = PrinterInfo.from_modules(
        SERIAL,
        [
            {"name": "n3s/128", "sw_ver": "03.00.00.10", "hw_ver": "N3S05", "sn": "B"},
            {"name": "ams_f1/1", "sw_ver": "", "hw_ver": "AMS_F102", "sn": ""},
            {"name": "ams/0", "sw_ver": "00.00.06.49", "hw_ver": "AMS08", "sn": "A"},
            {"name": "ams/first"},
            {"name": "mc", "sn": "C"},
            {"sn": "D"},
        ],
    )

    assert info.ams == {
        0: AmsInfo(
            id=0,
            model=AmsModel.AMS,
            serial="A",
            firmware_version="00.00.06.49",
            hardware_version="AMS08",
        ),
        1: AmsInfo(id=1, model=AmsModel.AMS_LITE, hardware_version="AMS_F102"),
        128: AmsInfo(
            id=128,
            model=AmsModel.AMS_HT,
            serial="B",
            firmware_version="03.00.00.10",
            hardware_version="N3S05",
        ),
    }


@pytest.mark.parametrize(
    ("tray", "remaining"),
    [
        ({"remain": 0}, None),
        # A spool without a tag in an AMS Lite.
        ({"remain": 100, "tag_uid": "0000000000000000", "tray_uuid": "00"}, None),
        ({"remain": 40, "tag_uid": "A1B2C3D400000100"}, 40),
        ({"remain": 40, "tray_uuid": "00000000000000000000000000000001"}, 40),
        ({"remain": 101, "tag_uid": "A1B2C3D400000100"}, None),
    ],
)
@pytest.mark.parametrize(
    ("report", "filament"),
    [
        pytest.param(
            lambda spool: {"ams": {"ams": [{"id": "0", "tray": [spool]}]}},
            lambda state: state.ams[0].trays[255].filament,
            id="ams",
        ),
        pytest.param(
            lambda spool: {"vt_tray": spool},
            lambda state: state.external_spools[ExtruderPosition.RIGHT].filament,
            id="vt_tray",
        ),
        pytest.param(
            lambda spool: {"vir_slot": [spool]},
            lambda state: state.external_spools[ExtruderPosition.RIGHT].filament,
            id="vir_slot",
        ),
    ],
)
def test_remaining_of_a_spool(
    report: Callable[[dict[str, Any]], dict[str, Any]],
    filament: Callable[[PrinterState], Filament | None],
    tray: dict[str, Any],
    remaining: int | None,
) -> None:
    """Only a tag tells what remains of a spool."""
    state = PrinterState.from_report(report({"id": "255", "tray_type": "PLA", **tray}))

    assert filament(state) == Filament(type="PLA", remaining=remaining)


@pytest.mark.parametrize(
    ("report", "spools"),
    [
        (
            # Newer firmware reports the spools in a list, which can be empty.
            {"vir_slot": [], "vt_tray": {"id": "254", "tray_type": "PLA"}},
            (
                ExternalSpool(
                    extruder=ExtruderPosition.RIGHT,
                    filament=Filament(type="PLA"),
                    state=TrayState.READY,
                ),
            ),
        ),
        (
            {
                "vir_slot": [{"id": "255", "tray_type": "PETG"}],
                "vt_tray": {"id": "254", "tray_type": "PLA"},
            },
            (
                ExternalSpool(
                    extruder=ExtruderPosition.RIGHT,
                    filament=Filament(type="PETG"),
                    state=TrayState.READY,
                ),
            ),
        ),
        (
            # The only spool of a printer with one extruder, whatever its id.
            {
                "nozzle_temper": 210,
                "ams": {"tray_now": "254"},
                "vir_slot": [{"id": "254", "tray_type": "PLA"}],
            },
            (
                ExternalSpool(
                    extruder=ExtruderPosition.RIGHT,
                    filament=Filament(type="PLA"),
                    active=True,
                    state=TrayState.LOADED,
                ),
            ),
        ),
        (
            {
                "vir_slot": [{"id": "254", "tray_type": "PLA"}],
                "device": {"extruder": {"info": [{"id": 0}, {"id": 1}], "state": 2}},
            },
            (
                ExternalSpool(
                    extruder=ExtruderPosition.LEFT,
                    filament=Filament(type="PLA"),
                    state=TrayState.READY,
                ),
            ),
        ),
    ],
)
def test_external_spools(
    report: dict[str, Any], spools: tuple[ExternalSpool, ...]
) -> None:
    """A printer reports its external spools in one of two ways."""
    assert tuple(PrinterState.from_report(report).external_spools.values()) == spools


def test_trays_loaded_in_two_extruders() -> None:
    """Each extruder of a printer with two has the tray its filament comes from."""
    state = PrinterState.from_report(
        {
            "device": {
                "extruder": {
                    # Two extruders, the left one prints.
                    "state": 0x12,
                    "info": [
                        {"id": 0, "snow": 0x0001},
                        {"id": 1, "snow": 0x8000},
                    ],
                }
            },
            "ams": {
                "ams": [
                    {
                        "id": "0",
                        "tray": [
                            {"id": "0", "tray_type": "PLA"},
                            {"id": "1", "tray_type": "PLA"},
                            {"id": "2"},
                        ],
                    },
                    {"id": "128", "tray": [{"id": "0", "tray_type": "ASA"}]},
                ]
            },
        }
    )

    assert [
        (unit.id, tray.id, tray.state, tray.extruder, tray.active)
        for unit in state.ams.values()
        for tray in unit.trays.values()
    ] == [
        (0, 0, TrayState.READY, None, False),
        (0, 1, TrayState.LOADED, ExtruderPosition.RIGHT, False),
        (0, 2, TrayState.EMPTY, None, False),
        (128, 0, TrayState.LOADED, ExtruderPosition.LEFT, True),
    ]


def test_ams_of_printers_with_a_tool_changer() -> None:
    """The AMS built into an H3C or a P3C is an AMS 3H or an AMS 3P."""
    state = PrinterState.from_report(
        {
            "ams": {
                "ams": [
                    {"id": "32", "info": "240002006"},
                    {"id": "36", "info": "240002007"},
                ]
            }
        }
    )
    info = PrinterInfo.from_modules(
        SERIAL, [{"name": "n10a/32", "sn": "10A0000000001"}, {"name": "n11a/36"}]
    )

    assert [unit.model for unit in state.ams.values()] == [
        AmsModel.AMS_3H,
        AmsModel.AMS_3P,
    ]
    assert [(unit.id, unit.model) for unit in info.ams.values()] == [
        (32, AmsModel.AMS_3H),
        (36, AmsModel.AMS_3P),
    ]


@pytest.mark.parametrize(
    ("module", "expected"),
    [
        ({"name": "n10a", "id": 33}, [(33, AmsModel.AMS_3H)]),
        ({"name": "n10a"}, [(32, AmsModel.AMS_3H)]),
        ({"name": "n11a"}, [(36, AmsModel.AMS_3P)]),
        # Only a built-in unit is known without an id in its name.
        ({"name": "n3f", "id": 1}, []),
    ],
)
def test_info_of_a_built_in_ams(
    module: dict[str, Any], expected: list[tuple[int, AmsModel]]
) -> None:
    """The module of a built-in AMS does not always tell the id of the unit."""
    info = PrinterInfo.from_modules(SERIAL, [module])

    assert [(unit.id, unit.model) for unit in info.ams.values()] == expected


def _tool_changer_report(
    snow: int,
    *spools: dict[str, Any],
    parked: bool = False,
    extruder_snow: int = 0x2000,
) -> dict[str, Any]:
    """Return the report of an H3C with PLA in the first tray of its AMS."""
    tool = {"id": 16 if parked else 0, "addr_id": 0, "type": "HS01", "snow": snow}
    return {
        "ams": {
            "ams": [
                {
                    "id": "32",
                    "info": "240002006",
                    "zone_info": [
                        {"dry_time": 45, "info": "240002026"},
                        {"dry_time": 45, "info": "240002006"},
                    ],
                    "tray": [
                        {"id": "0", "tray_type": "PLA"},
                        *({"id": str(tray), "state": 160} for tray in range(1, 9)),
                        {"state": 160},
                    ],
                }
            ]
        },
        "device": {
            "extruder": {"info": [{"id": 0, "snow": extruder_snow}], "state": 1},
            "nozzle": {"info": [tool]},
        },
        "nozzle_diameter": "0.4",
        "nozzle_type": "HS01-0.4",
        "vir_slot": [
            *({"id": str(spool), "tray_type": "", "state": 1} for spool in (247, 254)),
            *spools,
        ],
    }


def test_tool_fed_from_another_source_than_the_last_one() -> None:
    """Each tool tells where its filament comes from, the extruder may be behind."""
    report = _tool_changer_report(
        0x2000, {"id": "255", "tray_type": "TPU"}, extruder_snow=0xFF00
    )

    state = PrinterState.from_report(report, PrinterModel.H3C)

    assert state.ams[32].trays[0].filament == Filament(type="PLA")


@pytest.mark.parametrize(
    ("model", "states"),
    [
        (PrinterModel.H3C, ["mounted"] + ["empty"] * 8),
        (PrinterModel.P3C, ["mounted"] + ["empty"] * 6),
        (PrinterModel.H2C, []),
        (None, []),
    ],
)
def test_nozzle_rack_that_is_not_reported(
    model: PrinterModel | None, states: list[str]
) -> None:
    """A printer that changes tools has its rack, also when it does not report it."""
    report = {"device": {"nozzle": {"info": [{"id": 0, "addr_id": 0}]}}}

    rack = PrinterState.from_report(report, model).nozzle_rack.values()

    assert [slot.state for slot in rack] == states


@pytest.mark.parametrize(
    ("snow", "spools", "filaments", "loaded"),
    [
        (0x2000, [], {0: "PLA"}, [0]),
        # The spools count down from 255, for the first tool.
        (
            0xF800,
            [{"id": "248", "tray_type": "TPU"}],
            {0: "PLA", 7: "TPU"},
            [7],
        ),
        (0xFE00, [{"id": "254", "tray_type": "TPU"}], {0: "PLA", 1: "TPU"}, [1]),
        # A spool in the AMS goes before one next to the printer, unless the
        # tool is fed from that one.
        (0xFFFF, [{"id": "255", "tray_type": "TPU"}], {0: "PLA"}, []),
        (0xFF00, [{"id": "255", "tray_type": "TPU"}], {0: "TPU"}, [0]),
        (0xFF00, [], {0: "PLA"}, [0]),
    ],
)
def test_external_spools_of_a_printer_with_a_tool_changer(
    snow: int,
    spools: list[dict[str, Any]],
    filaments: dict[int, str],
    loaded: list[int],
) -> None:
    """The external spool of a tool is in the tray of that tool."""
    state = PrinterState.from_report(
        _tool_changer_report(snow, *spools), PrinterModel.H3C
    )

    unit = state.ams[32]
    assert not state.external_spools
    assert len(unit.trays) == 9
    assert {
        tray.id: tray.filament.type for tray in unit.trays.values() if tray.filament
    } == filaments
    assert [tray.id for tray in unit.trays.values() if tray.state == "loaded"] == loaded
    assert unit.drying_remaining_minutes == 45


def test_parked_tool_that_the_extruder_still_names() -> None:
    """A tool in the rack is not on the extruder, whatever the extruder reports."""
    report = _tool_changer_report(0x2000, parked=True)
    report["device"]["extruder"]["info"][0]["hnow"] = 16

    state = PrinterState.from_report(report, PrinterModel.H3C)

    assert state.extruders[ExtruderPosition.RIGHT].nozzle is None
    assert state.nozzle_rack[1].state is RackSlotState.DOCKED


def test_nozzle_rack_of_a_tool_changer_of_an_unknown_model() -> None:
    """The built-in AMS tells that a printer has a rack, also without its model."""
    rack = PrinterState.from_report(_tool_changer_report(0x2000)).nozzle_rack.values()

    assert [slot.state for slot in rack] == ["mounted"] + ["empty"] * 5


@pytest.mark.parametrize(
    ("address", "slots"),
    [(8, 9), (9, 8)],
    ids=["last_tool", "address_past_the_last_tool"],
)
def test_last_tool_mounted_on_a_tool_changer_of_an_unknown_model(
    address: int, slots: int
) -> None:
    """The rack keeps the slot of the tool on the toolhead, also without its model."""
    report = _tool_changer_report(0x2000)
    report["device"]["nozzle"]["info"] = [
        {"id": 0, "addr_id": address, "type": "HS01", "snow": 0x2000},
        *({"id": 16 + tool, "type": "HS01"} for tool in range(8)),
    ]

    rack = tuple(PrinterState.from_report(report).nozzle_rack.values())

    assert len(rack) == slots
    assert [slot.state for slot in rack[:8]] == ["docked"] * 8
    assert [slot.state for slot in rack[8:]] == ["mounted"] * (slots - 8)


def test_mounted_tool_while_the_extruder_names_a_parked_one() -> None:
    """The nozzle of the extruder is the tool it holds, like its filament."""
    report = _tool_changer_report(0x2000)
    report["device"]["extruder"]["info"][0]["hnow"] = 17
    report["device"]["nozzle"]["info"].append(
        {"id": 17, "addr_id": 1, "type": "HH01", "diameter": 0.8}
    )

    state = PrinterState.from_report(report, PrinterModel.H3C)

    extruder = state.extruders[ExtruderPosition.RIGHT]
    assert extruder.nozzle is not None
    assert extruder.nozzle.type == "HS01"
    assert extruder.nozzle == state.nozzle_rack[1].nozzle
    assert extruder.filament_source == FilamentSource(ams_id=32, tray_id=0)


def test_tool_changer_that_does_not_report_its_ams() -> None:
    """The model tells that a printer changes tools, also without its AMS."""
    report = _tool_changer_report(
        0x2000, {"id": "255", "tray_type": "TPU"}, parked=True
    )
    del report["ams"]

    state = PrinterState.from_report(report, PrinterModel.H3C)

    extruder = state.extruders[ExtruderPosition.RIGHT]
    assert extruder.nozzle is None
    assert extruder.filament_source is None
    assert not state.external_spools


@pytest.mark.parametrize("snow", [0x2000, 0xFF00], ids=["tray", "spool"])
def test_mounted_tool_of_a_tool_changer_that_does_not_report_its_ams(
    snow: int,
) -> None:
    """A tool has no filament source while the AMS it is in is not reported."""
    report = _tool_changer_report(snow, {"id": "255", "tray_type": "TPU"})
    del report["ams"]

    state = PrinterState.from_report(report, PrinterModel.H3C)

    extruder = state.extruders[ExtruderPosition.RIGHT]
    assert extruder.nozzle is not None
    assert extruder.filament_source is None
    assert not state.ams
    assert not state.external_spools


@pytest.mark.parametrize(
    "nozzle",
    [
        pytest.param({}, id="parked"),
        pytest.param(
            # What the tool reported while it was on the toolhead is kept.
            {"exist": 1 << 16, "info": [{"id": 0, "addr_id": 0, "snow": 0x2000}]},
            id="parked_after_printing",
        ),
    ],
)
def test_tool_changer_without_a_tool_on_the_toolhead(nozzle: dict[str, Any]) -> None:
    """A printer that parked its tools has no nozzle and no filament loaded."""
    report = _tool_changer_report(0x2000, parked=True)
    report["ams"]["ams"][0]["zone_info"][0]["info"] = "240002006"
    parked = report["device"]["nozzle"]
    report["device"]["nozzle"] = {
        **nozzle,
        "info": [*nozzle.get("info", []), *parked["info"]],
    }
    state = PrinterState.from_report(report, PrinterModel.H3C)

    extruder = state.extruders[ExtruderPosition.RIGHT]
    assert extruder.nozzle is None
    assert extruder.filament_source is None
    unit = state.ams[32]
    assert unit.trays[0] == AmsTray(
        id=0, filament=Filament(type="PLA"), state=TrayState.READY
    )
    assert state.nozzle_rack[1].state is RackSlotState.DOCKED
    # A zone keeps the time of the last time it dried.
    assert unit.drying_remaining_minutes == 0


def test_info_of_an_ams_without_a_serial() -> None:
    """An AMS that the printer did not identify yet has no serial number."""
    info = PrinterInfo.from_modules(SERIAL, [{"name": "n3f/0", "sn": "N/A"}])

    assert info.ams == {0: AmsInfo(id=0, model=AmsModel.AMS_2_PRO)}


def test_ams_lite_of_an_a2l() -> None:
    """The AMS Lite of an A2L has a kind of its own."""
    state = PrinterState.from_report(
        {"ams": {"ams": [{"id": "16", "info": "30001005", "humidity": "5"}]}}
    )

    assert state.ams == {
        16: Ams(id=16, model=AmsModel.AMS_LITE, extruder=ExtruderPosition.RIGHT),
    }


def test_ams_without_a_kind_in_the_status() -> None:
    """Older firmware only tells the kind of an AMS with its version."""
    report = {
        "ams": {
            "ams": [
                {"id": "0", "humidity": "4", "temp": "24.5"},
                {"id": "1", "info": "1003", "temp": "24.5"},
                {"id": "2", "temp": "24.5"},
            ]
        }
    }

    state = PrinterState.from_report(
        report, ams_models={0: AmsModel.AMS_LITE, 1: AmsModel.AMS}
    )

    assert state.ams == {
        0: Ams(id=0, model=AmsModel.AMS_LITE),
        1: Ams(
            id=1,
            model=AmsModel.AMS_2_PRO,
            extruder=ExtruderPosition.RIGHT,
            temperature=24.5,
        ),
        2: Ams(id=2, temperature=24.5),
    }
    assert state.ams[0].label == "AMS Lite"


def test_ams_features_without_a_kind_in_the_status() -> None:
    """Older firmware only tells the kind of an AMS with its version."""
    info = PrinterInfo(
        serial=SERIAL,
        model=PrinterModel.X1C,
        firmware_version="01.08.02.00",
        ams={0: AmsInfo(id=0, model=AmsModel.AMS)},
    )

    assert ams_features(info, Ams(id=0)) == AmsFeature.TEMPERATURE
    assert ams_features(info, Ams(id=1)) == AmsFeature(0)


def test_features_of_every_model() -> None:
    """Each model tells what it has, and has one kind of access to its camera."""
    for model in PrinterModel:
        features = printer_features(PrinterInfo(serial=SERIAL, model=model))
        assert (PrinterFeature.CAMERA_IMAGES in features) != (
            PrinterFeature.CAMERA_STREAM in features
        )


CLOSED = (
    PrinterFeature.CHAMBER_TEMPERATURE
    | PrinterFeature.CAMERA_STREAM
    | PrinterFeature.DOOR_SENSOR
)


@pytest.mark.parametrize(
    ("model", "features"),
    [
        (PrinterModel.A1, PrinterFeature.CAMERA_IMAGES),
        (PrinterModel.P1P, PrinterFeature.CAMERA_IMAGES),
        (PrinterModel.P1S, PrinterFeature.CAMERA_IMAGES),
        (
            PrinterModel.H2D,
            CLOSED | PrinterFeature.TOP_COVER_SENSOR,
        ),
        (PrinterModel.P2S, CLOSED),
        (
            PrinterModel.H3C,
            CLOSED | PrinterFeature.TOOL_CHANGER,
        ),
        (PrinterModel.P3C, CLOSED | PrinterFeature.TOOL_CHANGER),
        (None, PrinterFeature(0)),
    ],
)
def test_features(model: PrinterModel | None, features: PrinterFeature) -> None:
    """What a printer has comes from its model."""
    assert printer_features(PrinterInfo(serial=SERIAL, model=model)) == features


@pytest.mark.parametrize(
    ("model", "firmware_version", "has_sensor"),
    [
        (PrinterModel.X1C, "01.06.99.99", False),
        (PrinterModel.X1C, "01.07.00.00", True),
        (PrinterModel.X1C, "99.00.00.00", True),
        (PrinterModel.X1C, None, True),
        (PrinterModel.X1E, "01.01.01.00", False),
        (PrinterModel.X1E, "01.01.02.00", True),
        (PrinterModel.H2D, "01.00.00.00", True),
    ],
)
def test_door_sensor_of_older_firmware(
    model: PrinterModel,
    firmware_version: str | None,
    has_sensor: bool,  # noqa: FBT001
) -> None:
    """An X1 only tells about its door from some firmware on."""
    info = PrinterInfo(serial=SERIAL, model=model, firmware_version=firmware_version)

    assert (PrinterFeature.DOOR_SENSOR in printer_features(info)) is has_sensor


@pytest.mark.parametrize(
    ("model", "firmware_version", "door_open"),
    [
        (PrinterModel.X1C, "01.06.99.99", None),
        (PrinterModel.X1C, "01.07.00.00", True),
        (PrinterModel.X1E, "01.01.01.00", None),
        (PrinterModel.X1E, "01.01.02.00", True),
    ],
)
def test_door_of_older_firmware(
    model: PrinterModel,
    firmware_version: str,
    door_open: bool | None,  # noqa: FBT001
) -> None:
    """The door is not known with firmware that does not report it."""
    state = PrinterState.from_report(
        {"home_flag": -1058546177}, model, firmware_version
    )

    assert state.door_open is door_open


@pytest.mark.parametrize(
    ("model", "report", "door_open", "top_cover_open"),
    [
        (PrinterModel.H2D, {"stat": "46258008"}, False, False),
        (PrinterModel.H2D, {"stat": "46A58008"}, True, False),
        (PrinterModel.H2C, {"stat": "640258000"}, False, False),
        (PrinterModel.H2C, {"stat": "641258000"}, False, True),
        (PrinterModel.P2S, {"stat": "10002080F0"}, False, None),
        (PrinterModel.P2S, {"stat": "1000A080F0"}, True, None),
        (PrinterModel.X1C, {"home_flag": -1066934785}, False, None),
        (PrinterModel.X1C, {"home_flag": -1058546177}, True, None),
        # An X1 does not tell about its door where later printers do.
        (
            PrinterModel.X1C,
            {"home_flag": -1066934785, "stat": "7A58000"},
            False,
            None,
        ),
        (PrinterModel.H2D, {}, None, None),
        (PrinterModel.H2D, {"stat": ""}, None, None),
        (PrinterModel.H2D, {"stat": 0x00800000}, None, None),
        (PrinterModel.X1C, {}, None, None),
        (PrinterModel.A1, {"home_flag": 0x00800000, "stat": "1800000"}, None, None),
        (None, {"home_flag": 0x00800000, "stat": "1800000"}, None, None),
    ],
)
def test_door_and_top_cover(
    model: PrinterModel | None,
    report: dict[str, Any],
    door_open: bool | None,  # noqa: FBT001
    top_cover_open: bool | None,  # noqa: FBT001
) -> None:
    """Only a printer with a sensor tells whether its door or top cover is open."""
    state = PrinterState.from_report(report, model)

    assert state.door_open is door_open
    assert state.top_cover_open is top_cover_open


@pytest.mark.parametrize(
    ("model", "report", "installed"),
    [
        (PrinterModel.P1P, {"home_flag": 0x04000000}, True),
        (PrinterModel.P1P, {"home_flag": -0x7BFFFFFF}, True),
        (PrinterModel.P1P, {"home_flag": 0x08000000}, False),
        (PrinterModel.P1P, {}, None),
        (PrinterModel.P1S, {"home_flag": 0x04000000}, None),
    ],
)
def test_upgrade_kit_installed(
    model: PrinterModel,
    report: dict[str, Any],
    installed: bool | None,  # noqa: FBT001
) -> None:
    """Only a P1P tells whether it has the kit that makes it a P1S."""
    assert PrinterState.from_report(report, model).upgrade_kit_installed is installed


def test_values_an_ams_does_not_measure() -> None:
    """An AMS Lite reports a humidity and a temperature it does not measure."""
    unit = {"humidity": "5", "humidity_raw": "0", "temp": "0.0", "dry_time": 0}
    state = PrinterState.from_report(
        {
            "ams": {
                "ams": [
                    {"id": "0", "info": "1002", **unit},
                    {"id": "1", "info": "1003", **unit},
                ]
            }
        }
    )

    assert state.ams == {
        0: Ams(id=0, model=AmsModel.AMS_LITE, extruder=ExtruderPosition.RIGHT),
        1: Ams(
            id=1,
            model=AmsModel.AMS_2_PRO,
            extruder=ExtruderPosition.RIGHT,
            humidity_index=5,
            humidity=0,
            temperature=0.0,
            drying_remaining_minutes=0,
        ),
    }


AMS_SENSORS = AmsFeature.HUMIDITY | AmsFeature.TEMPERATURE
AMS_ALL = AMS_SENSORS | AmsFeature.DRYING


@pytest.mark.parametrize(
    ("model", "features"),
    [
        (AmsModel.AMS, AMS_SENSORS),
        (AmsModel.AMS_LITE, AmsFeature(0)),
        (AmsModel.AMS_2_PRO, AMS_ALL),
        (AmsModel.AMS_HT, AMS_ALL),
        (AmsModel.AMS_3H, AmsFeature.DRYING),
        (AmsModel.AMS_3P, AmsFeature(0)),
        (None, AmsFeature(0)),
    ],
)
def test_ams_features(model: AmsModel | None, features: AmsFeature) -> None:
    """What an AMS has comes from its kind, and is nothing without one."""
    info = PrinterInfo(serial=SERIAL, model=PrinterModel.H2D)

    assert ams_features(info, Ams(id=0, model=model)) == features


@pytest.mark.parametrize(
    ("model", "firmware_version", "features"),
    [
        (PrinterModel.P1S, "01.07.50.17", AmsFeature(0)),
        (PrinterModel.P1S, "01.07.50.18", AMS_SENSORS),
        (PrinterModel.P1S, "01.08.00.00", AMS_ALL),
        (PrinterModel.A1, "01.06.10.32", AmsFeature(0)),
        (PrinterModel.A1, "01.06.10.33", AMS_ALL),
        (PrinterModel.X1C, "01.08.50.17", AmsFeature.TEMPERATURE),
        (PrinterModel.X1C, "01.08.50.18", AMS_SENSORS),
        (PrinterModel.X1C, "01.09.00.00", AMS_ALL),
        # X1Plus has what the version 01.08.02.00 has.
        (PrinterModel.X1C, "99.00.00.10", AmsFeature.TEMPERATURE),
        (PrinterModel.X1E, "01.09.00.00", AmsFeature.TEMPERATURE),
        (PrinterModel.P1S, None, AMS_ALL),
        (PrinterModel.P1S, "", AMS_ALL),
        (PrinterModel.P1S, "beta", AMS_ALL),
        (PrinterModel.H2D, "00.00.00.01", AMS_ALL),
    ],
)
def test_ams_features_of_older_firmware(
    model: PrinterModel, firmware_version: str | None, features: AmsFeature
) -> None:
    """Older firmware does not report the humidity, the temperature or the drying."""
    info = PrinterInfo(serial=SERIAL, model=model, firmware_version=firmware_version)

    assert ams_features(info, Ams(id=0, model=AmsModel.AMS_2_PRO)) == features


@pytest.mark.parametrize(
    ("ams_id", "model", "label"),
    [
        pytest.param(0, AmsModel.AMS, "AMS-A", id="first"),
        pytest.param(3, AmsModel.AMS_2_PRO, "AMS-D", id="fourth"),
        pytest.param(0, None, "AMS-A", id="unknown_kind"),
        pytest.param(128, AmsModel.AMS_HT, "HT-A", id="first_with_one_tray"),
        pytest.param(135, AmsModel.AMS_HT, "HT-H", id="last_with_one_tray"),
        pytest.param(0, AmsModel.AMS_LITE, "AMS Lite", id="ams_lite"),
        pytest.param(16, AmsModel.AMS_LITE, "AMS Lite", id="ams_lite_of_an_a2l"),
        pytest.param(32, AmsModel.AMS_3H, "AMS 3H", id="built_in"),
        pytest.param(36, AmsModel.AMS_3P, "AMS 3P", id="built_in_of_a_p3c"),
        pytest.param(32, None, None, id="unknown_kind_without_letter"),
    ],
)
def test_ams_label(ams_id: int, model: AmsModel | None, label: str | None) -> None:
    """Test the name that the apps of Bambu Lab show for an AMS."""
    assert Ams(id=ams_id, model=model).label == label
    assert AmsInfo(id=ams_id, model=model).label == label

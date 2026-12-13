"""Acquisition planning and conservative per-session budget accounting."""

from __future__ import annotations

from dataclasses import dataclass
import math
import threading

from .safety import SafetyGuard, SafetyViolation


@dataclass(frozen=True)
class AcquisitionPlan:
    frames: int
    exposure_ms_per_frame: float
    estimated_duration_s: float
    estimated_bytes: int
    # True only when the planner knows the whole time axis will be submitted as
    # one hardware sequence. Other zero-min-start-time shapes (such as a
    # z-stack) must not be inferred to have this property.
    hardware_sequenced_burst: bool = False
    # Runtime-only software overhead measured for a route. Zero/None on dose,
    # disk, reservation, and ordinary runtime plans.
    software_allowance_s_per_frame: float = 0.0
    software_allowance_evidence: str | None = None

    exposure_by_channel: dict[str, float] | None = None
    planned_illuminated_ms: float | None = None
    images_per_dataset: int | None = None
    channels_per_event_group: int = 1
    images_per_timepoint: int | None = None
    immediate_multichannel_timepoints: bool = False

    @property
    def illuminated_ms(self) -> float:
        if self.planned_illuminated_ms is not None:
            return self.planned_illuminated_ms
        return self.frames * self.exposure_ms_per_frame


class AcquisitionLedger:
    """Session ledger. Reservations prevent concurrent plans overcommitting."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.illuminated_ms = 0.0
        self.frames = 0
        self.bytes = 0
        self._reserved_illuminated_ms = 0.0
        self._active_reservations = 0

    @property
    def in_flight(self) -> bool:
        with self._lock:
            return self._active_reservations > 0

    def reserve(self, guard: SafetyGuard, plan: AcquisitionPlan) -> "Reservation":
        with self._lock:
            guard.check_acquisition(
                frames=plan.frames,
                duration_s=plan.estimated_duration_s,
                bytes_=plan.estimated_bytes,
                illuminated_ms=plan.illuminated_ms,
                session_illuminated_ms=(
                    self.illuminated_ms + self._reserved_illuminated_ms
                ),
            )
            self._reserved_illuminated_ms += plan.illuminated_ms
            self._active_reservations += 1
        return Reservation(self, plan)


class Reservation:
    def __init__(self, ledger: AcquisitionLedger, plan: AcquisitionPlan) -> None:
        self.ledger = ledger
        self.plan = plan
        self.completed_frames = 0
        self.overrun_frames = 0
        self.committed_illuminated_ms = 0.0
        self._closed = False
        self._unspent_ms = plan.illuminated_ms
        self._unknown_channel_exposure = (
            max(plan.exposure_by_channel.values()) if plan.exposure_by_channel
            else plan.exposure_ms_per_frame
        )

    def commit_frame(self, *, channel: str | None = None) -> bool:
        """Account for a returned frame without raising on an engine thread.

        False means the engine returned a frame outside the reservation.  The
        caller records that finding. Exceptions here would cross
        pycro-manager's image-saved callback thread during shutdown.
        """
        with self.ledger._lock:
            if self._closed or self.completed_frames >= self.plan.frames:
                self.overrun_frames += 1
                return False
            self.completed_frames += 1
            fraction = 1 / self.plan.frames
            self.ledger.frames += 1
            self.ledger.bytes += math.ceil(self.plan.estimated_bytes * fraction)
            exposures = self.plan.exposure_by_channel
            exposure = (exposures.get(channel, self._unknown_channel_exposure)
                        if exposures else self.plan.exposure_ms_per_frame)
            self.ledger.illuminated_ms += exposure
            self.committed_illuminated_ms += exposure
            if exposures:
                released = min(self._unspent_ms, exposure)
                self._unspent_ms -= released
                self.ledger._reserved_illuminated_ms -= released
            return True

    def reconcile_complete_channel_dose(self) -> None:
        """Replace conservative count-only charges after full channel coverage is proved."""
        with self.ledger._lock:
            if (self._closed or not self.plan.exposure_by_channel
                    or self.completed_frames != self.plan.frames or self.overrun_frames):
                raise ValueError("Dose reconciliation requires a complete channel reservation")
            planned = self.plan.illuminated_ms
            self.ledger.illuminated_ms -= self.committed_illuminated_ms - planned
            self.committed_illuminated_ms = planned

    @property
    def has_overrun(self) -> bool:
        with self.ledger._lock:
            return self.overrun_frames > 0

    def close(self) -> None:
        with self.ledger._lock:
            if not self._closed:
                self.ledger._reserved_illuminated_ms -= self._unspent_ms
                self.ledger._active_reservations -= 1
                self._closed = True

    def __enter__(self) -> "Reservation":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()


def plan_events(ctrl, events: list, exposure_ms: float | list[float] | None = None, *,
                hardware_sequenced_burst: bool = False,
                frame_count: int | None = None) -> AcquisitionPlan:
    frames = len(events) if frame_count is None else frame_count
    if frames <= 0:
        raise SafetyViolation("Acquisition plan must contain at least one frame.")
    fallback = None if isinstance(exposure_ms, list) else exposure_ms
    exposure_by_channel = {}
    timepoint_images = {}
    exposures = []
    duration_ms = 0.0
    last_start = 0.0
    has_deadlines = False
    for event in events:
        event = event if isinstance(event, dict) else {}
        exposure = event.get("exposure")
        if exposure is None:
            if fallback is None:
                fallback = float(ctrl.core.get_exposure())
            exposure = fallback
        exposure = float(exposure)
        exposures.append(exposure)
        has_deadlines = has_deadlines or "min_start_time" in event
        deadline = float(event.get("min_start_time", 0.0))
        last_start = max(last_start, deadline)
        duration_ms = max(duration_ms, deadline * 1000) + exposure
        axes = event.get("axes", {})
        channel = axes.get("channel")
        if channel is not None:
            exposure_by_channel[channel] = exposure
            if "time" in axes:
                time = axes["time"]
                timepoint_images[time] = timepoint_images.get(time, 0) + 1
    exposure = exposures[0] if exposures else float(
        ctrl.core.get_exposure() if fallback is None else fallback
    )
    mixed = any(value != exposure for value in exposures)
    remaining = max(0, frames - len(events))
    illuminated_ms = math.fsum(exposures) + remaining * exposure
    width = int(ctrl.core.get_image_width())
    height = int(ctrl.core.get_image_height())
    bpp = int(ctrl.core.get_bytes_per_pixel())
    if width <= 0 or height <= 0 or bpp <= 0:
        raise SafetyViolation("Camera geometry is unavailable; acquisition is unplannable.")
    # This is a deliberately known-low estimate: exposure and min_start_time
    # are knowable before dispatch, while camera readout, stage settling,
    # autofocus, and filter switching are rig-dependent and unmeasured.
    # Consequently max_duration_s bounds this estimate, not actual wall time.
    # Bounded adaptive callers provide a seed and an upper bound on the number
    # of repetitions. Their runtime clock is planned separately.
    duration = (duration_ms + remaining * exposure) / 1000
    if not mixed and len(exposure_by_channel) < 2:
        # Keep the existing single-stream estimate, including its rounding.
        duration = max(frames * exposure / 1000.0, last_start + exposure / 1000.0)
    return AcquisitionPlan(
        frames, exposure, duration, frames * width * height * bpp,
        hardware_sequenced_burst=hardware_sequenced_burst,
        exposure_by_channel=exposure_by_channel if mixed else None,
        planned_illuminated_ms=illuminated_ms if mixed else None,
        channels_per_event_group=max(1, len(exposure_by_channel)),
        images_per_timepoint=(max(timepoint_images.values(), default=None)
                              if len(exposure_by_channel) > 1 else None),
        immediate_multichannel_timepoints=(len(exposure_by_channel) > 1
                                           and bool(timepoint_images) and not has_deadlines),
    )

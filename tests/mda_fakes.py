"""Micro-Manager 2.0.3 interfaces, transcribed from javap-mm-2.0.3.txt.

Bridge shapes follow pyjavaz _JavaClassFactory.create/_get_java_class and
spike-88a.json A1–A4 measured on Micro-Manager 2.0.3. Static class shadows
expose static methods, not enum fields. Enum reads return fresh opaque
shadows, and Java arrays do not implement Python sequence protocols.
"""
import threading
import os
from types import SimpleNamespace


class JavaList:
    def __init__(self, values=()): self.values = values
    def size(self): return len(self.values)
    def get(self, i): return self.values[i]
    def __iter__(self): raise TypeError('Java collection is not iterable')


class ArrayList(JavaList):
    def __init__(self):
        super().__init__([])

    def add(self, value):
        self.values.append(value)
        return True


class ChannelSpec:
    # P2 read_spec, and the useChannel field observed by the design/32 probe.
    def __init__(self, group, preset, exposure, enabled):
        self.channelGroup = group
        self.useChannel = enabled
        self._preset = preset
        self._exposure = exposure

    def channel_group(self): return self.channelGroup
    def config(self): return self._preset
    def exposure(self): return self._exposure


class ChannelSpecBuilder:
    def __init__(self):
        self.group = self.preset = ""
        self.ms = 10.0
        self.enabled = True

    def channel_group(self, value):
        self.group = value
        return self

    def config(self, value):
        self.preset = value
        return self

    def exposure(self, value):
        self.ms = value
        return self

    def use_channel(self, value):
        self.enabled = value
        return self

    def build(self):
        return ChannelSpec(self.group, self.preset, self.ms, self.enabled)


def java_object(classpath, args=None, *, port):
    assert not args
    return {
        "java.util.ArrayList": ArrayList,
        "org.micromanager.acquisition.ChannelSpec$Builder": ChannelSpecBuilder,
    }[classpath]()


class PropertySetting:
    def __init__(self, device, property_name, value):
        self.device, self.property_name, self.value = device, property_name, value

    def get_device_label(self): return self.device
    def get_property_name(self): return self.property_name
    def get_property_value(self): return self.value


class Configuration(JavaList):
    def get_setting(self, i): return self.get(i)


class SaveMode:
    # Deliberately inherit object.__str__/__repr__, as pyjavaz does.
    def __init__(self, name): self._name = name
    def name(self): return self._name
    def to_string(self): return self._name


_SAVE_MODE_NAMES = ('SINGLEPLANE_TIFF_SERIES', 'MULTIPAGE_TIFF', 'ND_TIFF')


class _SaveModeArray:
    def __init__(self, items): self._items = tuple(items)
    def clone(self): return type(self)(self._items)
    def equals(self, other): return self is other
    def hash_code(self): return id(self)
    def to_string(self): return f'[Lorg.micromanager.data.Datastore$SaveMode;@{id(self):x}'
    def _unsupported(self, *args):
        raise AssertionError('Java Object method is outside this fake acquisition API')
    get_class = finalize = notify = notify_all = register_natives = wait = _unsupported


_SaveModeArray.__name__ = '[Lorg_micromanager_data_Datastore$SaveMode;'


class java_lang_Class:
    def value_of(self, name):
        if name not in _SAVE_MODE_NAMES:
            raise ValueError(f'No enum constant org.micromanager.data.Datastore.SaveMode.{name}')
        return SaveMode(name)
    def values(self):
        return _SaveModeArray(SaveMode(name) for name in _SAVE_MODE_NAMES)


class Settings:
    def __init__(self, values=None):
        self.values = dict(prefix='run', root='/data', save=True, save_mode=SaveMode('ND_TIFF'),
            use_frames=True, num_frames=2, interval_ms=0, use_position_list=False,
            use_slices=False, use_channels=False, use_autofocus=False,
            use_custom_intervals=False)
        self.values.update(values or {})
        # Retain reads so address reuse cannot accidentally hide an unstable
        # repr-based fingerprint in the repeated-preview regression.
        self._save_mode_reads = []
    def __getattr__(self, name):
        # All accessors here exist in the javap dump. Unknown names refuse.
        if name in {
            'prefix', 'root', 'save', 'save_mode', 'should_display_images',
            'use_frames', 'num_frames', 'interval_ms', 'use_position_list',
            'use_slices', 'slice_z_bottom_um', 'slice_z_top_um', 'slice_z_step_um',
            'relative_z_slice', 'use_channels', 'channel_group', 'use_autofocus',
            'skip_autofocus_count', 'keep_shutter_open_channels',
            'keep_shutter_open_slices', 'acq_order_mode', 'camera_timeout',
            'comment', 'use_custom_intervals',
        }: return lambda: self.values.get(name)
        raise AttributeError(name)
    def save_mode(self):
        stored = self.values.get('save_mode')
        mode = SaveMode(stored.name() if isinstance(stored, SaveMode) else stored)
        self._save_mode_reads.append(mode)
        return mode
    def slices(self): return JavaList([0., 1.])
    def channels(self): return self.values.get("channels", JavaList())
    def copy_builder(self):
        builder = Builder()
        builder.values.update(self.values)
        return builder


class Builder:
    def __init__(self): self.values = {}
    def __getattr__(self, name):
        if name in {'num_frames', 'interval_ms', 'use_frames', 'use_slices',
            'use_channels', 'channels', 'channel_group', 'acq_order_mode',
            'use_position_list', 'use_autofocus', 'save',
            'save_mode', 'root', 'prefix', 'use_custom_intervals', 'is_test_acquisition'}:
            def set_value(value):
                self.values[name] = value
                return self
            return set_value
        raise AttributeError(name)
    def build(self): return Settings(self.values)


class Store:
    def __init__(self, manager): self.manager = manager
    def get_num_images(self): return self.manager.observation[1]
    def get_save_path(self): return '/data/actual_suffix'
    def is_frozen(self):
        self.manager.frozen_reads += 1
        return self.manager.observation[2]
    def get_summary_metadata(self):
        def get_sequence_settings():
            self.manager.calls.append("run_settings")
            return self.manager.dispatched_settings
        return SimpleNamespace(get_sequence_settings=get_sequence_settings)


class Manager:
    def __init__(self, observations=None, block=None, restore_error=None):
        self.observations = list(observations or [(True, 1, False, False), (False, 2, True, True)])
        self.observation = self.observations[0]
        self.settings = Settings()
        self.dispatched_settings = None
        self.restore_error = restore_error
        self.restore_running = []
        self.store = Store(self)
        self.calls = []; self.frozen_reads = 0; self.index_reads = 0
        self.block = block
        self.entered = threading.Event(); self.release = threading.Event()
    def blocked(self, call):
        if self.entered.is_set() and not self.release.is_set():
            raise AssertionError('Second bridge call queued behind a hung call')
        if self.block == call:
            self.entered.set(); self.release.wait()
    def sequence_settings_builder(self):
        self.calls.append('builder'); return Builder()
    def get_acquisition_settings(self):
        self.calls.append('settings'); return self.settings
    def set_acquisition_settings(self, settings):
        self.calls.append("restore_settings")
        self.restore_running.append(self.observation[0])
        if self.restore_error is not None:
            raise self.restore_error
        self.settings = settings
    def run_acquisition_with_settings(self, settings, block):
        assert block is False
        if not os.path.isdir(settings.values['root']) or not os.access(settings.values['root'], os.W_OK):
            self.calls.append('modal_dialog')
            raise AssertionError('Micro-Manager would show a root-directory modal dialog')
        self.calls.append('start'); self.settings = self.dispatched_settings = settings
        self.blocked('start'); return self.store
    def is_acquisition_running(self):
        self.calls.append('poll'); self.blocked('poll')
        self.observation = self.observations.pop(0) if len(self.observations) > 1 else self.observations[0]
        return self.observation[0]
    def abort_acquisition(self):
        self.calls.append('abort'); self.blocked('abort')
    def index_complete(self, path, count):
        assert self.frozen_reads, 'index read before frozen'
        assert self.observation[2], 'index read before frozen'
        self.index_reads += 1
        return self.observation[3]


class Studio:
    def __init__(self, manager): self.manager = manager
    def acquisitions(self): return self.manager


class Core:
    def __init__(self): self.exposures = []; self.probes = 0
    def get_exposure(self): return 10.
    def set_exposure(self, value): self.exposures.append(value)
    def get_image_width(self): return 16
    def get_image_height(self): return 16
    def get_bytes_per_pixel(self): return 2
    def is_sequence_running(self):
        self.probes += 1
        raise AssertionError('Must not probe behind a live worker')


def static_class(port, classpath):
    assert classpath == 'org.micromanager.data.Datastore$SaveMode'
    return java_lang_Class()


class PresetCore(Core):
    def __init__(self):
        super().__init__()
        self.presets = {
            "DAPI": [("Wheel", "Label", "DAPI")],
            "Cy5": [("Wheel", "Label", "Cy5")],
        }
        self.final_preset = "DAPI"
        self.final_reads = 0

    def get_available_configs(self, group):
        assert group == "Channel"
        return JavaList(list(self.presets))

    def get_config_data(self, group, preset):
        assert group == "Channel"
        return Configuration([PropertySetting(*entry) for entry in self.presets[preset]])

    def get_current_config(self, group):
        assert group == "Channel"
        self.final_reads += 1
        return self.final_preset

    def get_camera_device(self): return "Camera"
    def get_focus_device(self): return "Z"
    def get_xy_stage_device(self): return "XY"

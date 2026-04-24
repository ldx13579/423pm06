import platform
import threading
import time
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from enum import Enum

from models import AlarmLevel


class HardwareBackendType(Enum):
    SIMULATION = "simulation"
    WINDOWS_BEEP = "windows_beep"
    SERIAL_PORT = "serial_port"
    GPIO = "gpio"
    NETWORK = "network"


class AlarmLightState(Enum):
    OFF = "off"
    ON = "on"
    FLASHING = "flashing"


class BaseHardwareBackend(ABC):
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self._initialized = False
        self._lock = threading.Lock()
    
    @abstractmethod
    def initialize(self) -> bool:
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        pass
    
    @abstractmethod
    def trigger_sound(self, level: AlarmLevel, duration_ms: int = 500) -> bool:
        pass
    
    @abstractmethod
    def trigger_light(self, level: AlarmLevel, state: AlarmLightState) -> bool:
        pass
    
    @abstractmethod
    def stop_all(self) -> bool:
        pass
    
    @property
    def name(self) -> str:
        return self.__class__.__name__


class SimulationBackend(BaseHardwareBackend):
    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self._light_states: Dict[str, AlarmLightState] = {}
        self._sound_playing = False
    
    def initialize(self) -> bool:
        print(f"[HARDWARE] 初始化模拟后端: {self.name}")
        print(f"[HARDWARE] 模拟后端仅用于开发测试，不会驱动真实硬件")
        print(f"[HARDWARE] 如需驱动真实硬件，请配置其他后端（如 serial_port、gpio 等）")
        self._initialized = True
        return True
    
    def is_available(self) -> bool:
        return True
    
    def trigger_sound(self, level: AlarmLevel, duration_ms: int = 500) -> bool:
        with self._lock:
            freq_map = {
                AlarmLevel.CRITICAL: 1000,
                AlarmLevel.HIGH: 800,
                AlarmLevel.MEDIUM: 600,
                AlarmLevel.LOW: 500
            }
            freq = freq_map.get(level, 500)
            print(f"[HARDWARE SOUND] 模拟播放警报音: 频率={freq}Hz, 持续={duration_ms}ms, 级别={level.value}")
            return True
    
    def trigger_light(self, level: AlarmLevel, state: AlarmLightState) -> bool:
        with self._lock:
            color_map = {
                AlarmLevel.CRITICAL: "红色",
                AlarmLevel.HIGH: "橙色",
                AlarmLevel.MEDIUM: "黄色",
                AlarmLevel.LOW: "白色"
            }
            color = color_map.get(level, "白色")
            
            state_desc = {
                AlarmLightState.OFF: "关闭",
                AlarmLightState.ON: "常亮",
                AlarmLightState.FLASHING: "闪烁"
            }
            
            self._light_states[level.value] = state
            print(f"[HARDWARE LIGHT] 模拟控制报警灯: 颜色={color}, 状态={state_desc[state]}, 级别={level.value}")
            return True
    
    def stop_all(self) -> bool:
        with self._lock:
            print("[HARDWARE] 模拟后端停止所有报警设备")
            self._light_states.clear()
            self._sound_playing = False
            return True


class WindowsBeepBackend(BaseHardwareBackend):
    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self._sound_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
    
    def initialize(self) -> bool:
        if platform.system() != 'Windows':
            print(f"[HARDWARE WARNING] WindowsBeepBackend 仅支持 Windows 系统")
            return False
        
        print(f"[HARDWARE] 初始化 Windows 蜂鸣器后端: {self.name}")
        print(f"[HARDWARE] 此后端将使用系统蜂鸣器播放警报音")
        self._initialized = True
        return True
    
    def is_available(self) -> bool:
        return platform.system() == 'Windows' and self._initialized
    
    def trigger_sound(self, level: AlarmLevel, duration_ms: int = 500) -> bool:
        if not self.is_available():
            return False
        
        with self._lock:
            freq_map = {
                AlarmLevel.CRITICAL: 1000,
                AlarmLevel.HIGH: 800,
                AlarmLevel.MEDIUM: 600,
                AlarmLevel.LOW: 500
            }
            freq = freq_map.get(level, 500)
            
            import winsound
            try:
                print(f"[HARDWARE SOUND] Windows 蜂鸣器: 频率={freq}Hz, 持续={duration_ms}ms, 级别={level.value}")
                winsound.Beep(freq, duration_ms)
                return True
            except Exception as e:
                print(f"[HARDWARE ERROR] 蜂鸣器播放失败: {e}")
                return False
    
    def trigger_light(self, level: AlarmLevel, state: AlarmLightState) -> bool:
        print(f"[HARDWARE LIGHT] WindowsBeepBackend 不支持灯光控制（仅支持蜂鸣器）")
        return False
    
    def stop_all(self) -> bool:
        self._stop_event.set()
        print("[HARDWARE] Windows 蜂鸣器后端停止")
        return True


class SerialPortBackend(BaseHardwareBackend):
    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self._serial_port = None
        self._port_name = config.get('port', 'COM3') if config else 'COM3'
        self._baud_rate = config.get('baud_rate', 9600) if config else 9600
    
    def initialize(self) -> bool:
        try:
            import serial
            print(f"[HARDWARE] 初始化串口后端: 端口={self._port_name}, 波特率={self._baud_rate}")
            
            self._serial_port = serial.Serial(
                port=self._port_name,
                baudrate=self._baud_rate,
                timeout=1
            )
            
            if self._serial_port.is_open:
                print(f"[HARDWARE] 串口 {self._port_name} 已打开")
                self._initialized = True
                return True
            else:
                print(f"[HARDWARE ERROR] 无法打开串口 {self._port_name}")
                return False
                
        except ImportError:
            print("[HARDWARE WARNING] pyserial 模块未安装，串口后端不可用")
            print("[HARDWARE] 如需使用串口后端，请运行: pip install pyserial")
            return False
        except Exception as e:
            print(f"[HARDWARE ERROR] 串口初始化失败: {e}")
            return False
    
    def is_available(self) -> bool:
        return self._serial_port is not None and self._serial_port.is_open
    
    def _send_command(self, command: bytes) -> bool:
        if not self.is_available():
            return False
        
        try:
            self._serial_port.write(command)
            self._serial_port.flush()
            return True
        except Exception as e:
            print(f"[HARDWARE ERROR] 串口发送失败: {e}")
            return False
    
    def trigger_sound(self, level: AlarmLevel, duration_ms: int = 500) -> bool:
        level_codes = {
            AlarmLevel.CRITICAL: b'\x01',
            AlarmLevel.HIGH: b'\x02',
            AlarmLevel.MEDIUM: b'\x03',
            AlarmLevel.LOW: b'\x04'
        }
        
        command = b'SND' + level_codes.get(level, b'\x04') + duration_ms.to_bytes(2, 'big')
        print(f"[HARDWARE SOUND] 串口发送声音命令: 级别={level.value}")
        return self._send_command(command)
    
    def trigger_light(self, level: AlarmLevel, state: AlarmLightState) -> bool:
        state_codes = {
            AlarmLightState.OFF: b'\x00',
            AlarmLightState.ON: b'\x01',
            AlarmLightState.FLASHING: b'\x02'
        }
        
        level_codes = {
            AlarmLevel.CRITICAL: b'\x01',
            AlarmLevel.HIGH: b'\x02',
            AlarmLevel.MEDIUM: b'\x03',
            AlarmLevel.LOW: b'\x04'
        }
        
        command = b'LGT' + level_codes.get(level, b'\x04') + state_codes.get(state, b'\x00')
        print(f"[HARDWARE LIGHT] 串口发送灯光命令: 级别={level.value}, 状态={state.value}")
        return self._send_command(command)
    
    def stop_all(self) -> bool:
        print("[HARDWARE] 串口后端停止所有设备")
        self._send_command(b'STOP')
        if self._serial_port and self._serial_port.is_open:
            self._serial_port.close()
        return True


class GPIOBackend(BaseHardwareBackend):
    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self._gpio = None
        self._sound_pin = config.get('sound_pin', 18) if config else 18
        self._light_pins = config.get('light_pins', {
            AlarmLevel.CRITICAL: 17,
            AlarmLevel.HIGH: 27,
            AlarmLevel.MEDIUM: 22,
            AlarmLevel.LOW: 23
        }) if config else {
            AlarmLevel.CRITICAL: 17,
            AlarmLevel.HIGH: 27,
            AlarmLevel.MEDIUM: 22,
            AlarmLevel.LOW: 23
        }
        self._flash_threads: Dict = {}
    
    def initialize(self) -> bool:
        if platform.system() not in ['Linux', 'Linux2']:
            print(f"[HARDWARE WARNING] GPIOBackend 仅支持 Linux（如树莓派）系统")
            return False
        
        try:
            import RPi.GPIO as GPIO
            self._gpio = GPIO
            
            print(f"[HARDWARE] 初始化 GPIO 后端（树莓派）")
            GPIO.setmode(GPIO.BCM)
            GPIO.setwarnings(False)
            
            GPIO.setup(self._sound_pin, GPIO.OUT)
            for pin in self._light_pins.values():
                GPIO.setup(pin, GPIO.OUT)
            
            print(f"[HARDWARE] GPIO 引脚配置完成")
            self._initialized = True
            return True
            
        except ImportError:
            print("[HARDWARE WARNING] RPi.GPIO 模块未安装，GPIO 后端不可用")
            print("[HARDWARE] 如需使用 GPIO 后端，请在树莓派上运行: pip install RPi.GPIO")
            return False
        except Exception as e:
            print(f"[HARDWARE ERROR] GPIO 初始化失败: {e}")
            return False
    
    def is_available(self) -> bool:
        return self._gpio is not None and self._initialized
    
    def trigger_sound(self, level: AlarmLevel, duration_ms: int = 500) -> bool:
        if not self.is_available():
            return False
        
        try:
            import RPi.GPIO as GPIO
            
            freq_map = {
                AlarmLevel.CRITICAL: 1000,
                AlarmLevel.HIGH: 800,
                AlarmLevel.MEDIUM: 600,
                AlarmLevel.LOW: 500
            }
            freq = freq_map.get(level, 500)
            
            print(f"[HARDWARE SOUND] GPIO 蜂鸣器: 频率={freq}Hz, 持续={duration_ms}ms")
            
            pwm = GPIO.PWM(self._sound_pin, freq)
            pwm.start(50)
            time.sleep(duration_ms / 1000)
            pwm.stop()
            
            return True
        except Exception as e:
            print(f"[HARDWARE ERROR] GPIO 声音触发失败: {e}")
            return False
    
    def trigger_light(self, level: AlarmLevel, state: AlarmLightState) -> bool:
        if not self.is_available():
            return False
        
        try:
            import RPi.GPIO as GPIO
            
            pin = self._light_pins.get(level)
            if pin is None:
                return False
            
            print(f"[HARDWARE LIGHT] GPIO 报警灯: 级别={level.value}, 状态={state.value}")
            
            if state == AlarmLightState.OFF:
                GPIO.output(pin, GPIO.LOW)
                if level.value in self._flash_threads:
                    self._flash_threads[level.value].set()
            elif state == AlarmLightState.ON:
                GPIO.output(pin, GPIO.HIGH)
                if level.value in self._flash_threads:
                    self._flash_threads[level.value].set()
            elif state == AlarmLightState.FLASHING:
                stop_event = threading.Event()
                self._flash_threads[level.value] = stop_event
                
                def flash_loop():
                    while not stop_event.is_set():
                        GPIO.output(pin, GPIO.HIGH)
                        time.sleep(0.5)
                        GPIO.output(pin, GPIO.LOW)
                        time.sleep(0.5)
                
                thread = threading.Thread(target=flash_loop, daemon=True)
                thread.start()
            
            return True
        except Exception as e:
            print(f"[HARDWARE ERROR] GPIO 灯光控制失败: {e}")
            return False
    
    def stop_all(self) -> bool:
        print("[HARDWARE] GPIO 后端停止所有设备")
        for stop_event in self._flash_threads.values():
            stop_event.set()
        
        if self._gpio:
            import RPi.GPIO as GPIO
            GPIO.cleanup()
        
        return True


class HardwareManager:
    def __init__(self, backend_type: HardwareBackendType = None, config: Dict[str, Any] = None):
        self._backend: Optional[BaseHardwareBackend] = None
        self._config = config or {}
        self._backend_type = backend_type or self._auto_detect_backend()
        self._initialize_backend()
    
    def _auto_detect_backend(self) -> HardwareBackendType:
        system = platform.system()
        
        if system == 'Windows':
            return HardwareBackendType.WINDOWS_BEEP
        elif system == 'Linux':
            try:
                import RPi.GPIO
                return HardwareBackendType.GPIO
            except ImportError:
                pass
        
        return HardwareBackendType.SIMULATION
    
    def _initialize_backend(self):
        print(f"[HARDWARE MANAGER] 正在初始化硬件后端: {self._backend_type.value}")
        
        backend_classes = {
            HardwareBackendType.SIMULATION: SimulationBackend,
            HardwareBackendType.WINDOWS_BEEP: WindowsBeepBackend,
            HardwareBackendType.SERIAL_PORT: SerialPortBackend,
            HardwareBackendType.GPIO: GPIOBackend
        }
        
        backend_class = backend_classes.get(self._backend_type, SimulationBackend)
        
        try:
            self._backend = backend_class(self._config)
            success = self._backend.initialize()
            
            if not success and self._backend_type != HardwareBackendType.SIMULATION:
                print(f"[HARDWARE MANAGER] 主后端初始化失败，回退到模拟后端")
                self._backend = SimulationBackend(self._config)
                self._backend.initialize()
                self._backend_type = HardwareBackendType.SIMULATION
                
        except Exception as e:
            print(f"[HARDWARE ERROR] 后端初始化异常: {e}，回退到模拟后端")
            self._backend = SimulationBackend(self._config)
            self._backend.initialize()
            self._backend_type = HardwareBackendType.SIMULATION
    
    @property
    def backend(self) -> Optional[BaseHardwareBackend]:
        return self._backend
    
    @property
    def backend_type(self) -> HardwareBackendType:
        return self._backend_type
    
    def is_available(self) -> bool:
        return self._backend is not None and self._backend.is_available()
    
    def trigger_sound(self, level: AlarmLevel, duration_ms: int = 500) -> bool:
        if self._backend:
            return self._backend.trigger_sound(level, duration_ms)
        return False
    
    def trigger_light(self, level: AlarmLevel, state: AlarmLightState) -> bool:
        if self._backend:
            return self._backend.trigger_light(level, state)
        return False
    
    def trigger_alarm(self, level: AlarmLevel, duration_ms: int = 500) -> Dict[str, bool]:
        results = {
            'sound': False,
            'light': False
        }
        
        if self._backend:
            results['sound'] = self._backend.trigger_sound(level, duration_ms)
            results['light'] = self._backend.trigger_light(level, AlarmLightState.FLASHING)
        
        return results
    
    def stop_alarm(self, level: AlarmLevel = None) -> bool:
        if self._backend:
            if level:
                return self._backend.trigger_light(level, AlarmLightState.OFF)
            else:
                return self._backend.stop_all()
        return False
    
    def stop_all(self) -> bool:
        if self._backend:
            return self._backend.stop_all()
        return False

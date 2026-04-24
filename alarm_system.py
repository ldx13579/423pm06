import uuid
import platform
from datetime import datetime
from typing import Dict, List, Optional, Callable, Any
from threading import Thread, Event, Lock
from queue import Queue

from models import VitalSigns, Patient, Alarm, AlarmType, AlarmLevel, PatientStatus
from config import VITAL_SIGN_THRESHOLDS, ALARM_CONFIG


class ConfigValidator:
    DEFAULT_VITAL_SIGN_THRESHOLDS = {
        'blood_pressure_systolic': {'min': 90, 'max': 140, 'unit': 'mmHg'},
        'blood_pressure_diastolic': {'min': 60, 'max': 90, 'unit': 'mmHg'},
        'heart_rate': {'min': 60, 'max': 100, 'unit': 'bpm'},
        'oxygen_saturation': {'min': 95, 'max': 100, 'unit': '%'},
        'temperature': {'min': 36.0, 'max': 37.5, 'unit': '°C'}
    }
    
    DEFAULT_ALARM_CONFIG = {
        'sound_volume': 80,
        'flash_duration': 5,
        'flash_interval': 500,
        'repeat_interval': 10,
        'max_repeats': 5
    }
    
    @classmethod
    def validate_thresholds(cls, thresholds: Dict) -> Dict:
        validated = {}
        for param_name, default_config in cls.DEFAULT_VITAL_SIGN_THRESHOLDS.items():
            if param_name not in thresholds:
                print(f"[CONFIG WARNING] 缺少阈值配置: {param_name}, 使用默认值")
                validated[param_name] = default_config.copy()
            else:
                param_config = thresholds[param_name].copy()
                for key in ['min', 'max', 'unit']:
                    if key not in param_config:
                        print(f"[CONFIG WARNING] {param_name} 缺少 '{key}' 配置, 使用默认值")
                        param_config[key] = default_config[key]
                
                try:
                    param_config['min'] = float(param_config['min'])
                    param_config['max'] = float(param_config['max'])
                    if param_config['min'] >= param_config['max']:
                        print(f"[CONFIG ERROR] {param_name} 最小值 >= 最大值, 使用默认值")
                        validated[param_name] = default_config.copy()
                    else:
                        validated[param_name] = param_config
                except (TypeError, ValueError):
                    print(f"[CONFIG ERROR] {param_name} 数值异常, 使用默认值")
                    validated[param_name] = default_config.copy()
        
        return validated
    
    @classmethod
    def validate_alarm_config(cls, config: Dict) -> Dict:
        validated = cls.DEFAULT_ALARM_CONFIG.copy()
        for key, default_value in cls.DEFAULT_ALARM_CONFIG.items():
            if key in config:
                try:
                    validated[key] = type(default_value)(config[key])
                    if validated[key] < 0:
                        print(f"[CONFIG WARNING] alarm_config['{key}'] 为负数, 使用默认值")
                        validated[key] = default_value
                except (TypeError, ValueError):
                    print(f"[CONFIG WARNING] alarm_config['{key}'] 类型异常, 使用默认值")
                    validated[key] = default_value
        
        return validated


class HardwareAlarmInterface:
    def __init__(self):
        self._sound_device = None
        self._light_device = None
        self._initialized = False
    
    def initialize(self):
        try:
            print("[HARDWARE] 正在初始化硬件报警接口...")
            self._initialized = True
            print("[HARDWARE] 硬件接口初始化完成（模拟模式）")
        except Exception as e:
            print(f"[HARDWARE ERROR] 硬件初始化失败: {e}")
            self._initialized = False
    
    def trigger_sound(self, level: AlarmLevel) -> bool:
        if not self._initialized:
            return False
        
        try:
            freq_map = {
                AlarmLevel.CRITICAL: 1000,
                AlarmLevel.HIGH: 800,
                AlarmLevel.MEDIUM: 600,
                AlarmLevel.LOW: 500
            }
            duration_map = {
                AlarmLevel.CRITICAL: 500,
                AlarmLevel.HIGH: 400,
                AlarmLevel.MEDIUM: 300,
                AlarmLevel.LOW: 200
            }
            
            freq = freq_map.get(level, 500)
            duration = duration_map.get(level, 200)
            
            print(f"[HARDWARE SOUND] 播放警报音: 频率={freq}Hz, 持续={duration}ms, 级别={level.value}")
            
            if platform.system() == 'Windows':
                import winsound
                winsound.Beep(freq, duration)
            
            return True
        except Exception as e:
            print(f"[HARDWARE ERROR] 声音触发失败: {e}")
            return False
    
    def trigger_flash(self, level: AlarmLevel, is_on: bool) -> bool:
        if not self._initialized:
            return False
        
        try:
            color_map = {
                AlarmLevel.CRITICAL: "红色",
                AlarmLevel.HIGH: "橙色",
                AlarmLevel.MEDIUM: "黄色",
                AlarmLevel.LOW: "白色"
            }
            color = color_map.get(level, "白色")
            state = "开启" if is_on else "关闭"
            
            print(f"[HARDWARE LIGHT] 警报灯{state}: 颜色={color}, 级别={level.value}")
            return True
        except Exception as e:
            print(f"[HARDWARE ERROR] 灯光触发失败: {e}")
            return False
    
    def stop_all(self):
        print("[HARDWARE] 停止所有硬件报警")
        self._initialized = False


class ThresholdChecker:
    def __init__(self, thresholds: Dict = None):
        self.thresholds = ConfigValidator.validate_thresholds(
            thresholds if thresholds is not None else VITAL_SIGN_THRESHOLDS
        )
    
    def _safe_get_threshold(self, param_name: str) -> Optional[Dict]:
        return self.thresholds.get(param_name)
    
    def check_vital_signs(self, vital_signs: VitalSigns) -> List[Dict]:
        violations = []
        
        if vital_signs.blood_pressure_systolic is not None:
            bp_sys = vital_signs.blood_pressure_systolic
            threshold = self._safe_get_threshold('blood_pressure_systolic')
            if threshold:
                if not isinstance(bp_sys, (int, float)):
                    print(f"[DATA WARNING] 收缩压数据类型异常: {type(bp_sys)}")
                elif bp_sys < threshold['min'] or bp_sys > threshold['max']:
                    violations.append({
                        'type': AlarmType.BLOOD_PRESSURE,
                        'parameter': 'blood_pressure_systolic',
                        'value': bp_sys,
                        'min': threshold['min'],
                        'max': threshold['max'],
                        'unit': threshold['unit'],
                        'message': f"收缩压异常: {bp_sys} {threshold['unit']} (正常范围: {threshold['min']}-{threshold['max']} {threshold['unit']})"
                    })
        
        if vital_signs.blood_pressure_diastolic is not None:
            bp_dia = vital_signs.blood_pressure_diastolic
            threshold = self._safe_get_threshold('blood_pressure_diastolic')
            if threshold:
                if not isinstance(bp_dia, (int, float)):
                    print(f"[DATA WARNING] 舒张压数据类型异常: {type(bp_dia)}")
                elif bp_dia < threshold['min'] or bp_dia > threshold['max']:
                    violations.append({
                        'type': AlarmType.BLOOD_PRESSURE,
                        'parameter': 'blood_pressure_diastolic',
                        'value': bp_dia,
                        'min': threshold['min'],
                        'max': threshold['max'],
                        'unit': threshold['unit'],
                        'message': f"舒张压异常: {bp_dia} {threshold['unit']} (正常范围: {threshold['min']}-{threshold['max']} {threshold['unit']})"
                    })
        
        if vital_signs.heart_rate is not None:
            hr = vital_signs.heart_rate
            threshold = self._safe_get_threshold('heart_rate')
            if threshold:
                if not isinstance(hr, (int, float)):
                    print(f"[DATA WARNING] 心率数据类型异常: {type(hr)}")
                elif hr < threshold['min'] or hr > threshold['max']:
                    violations.append({
                        'type': AlarmType.HEART_RATE,
                        'parameter': 'heart_rate',
                        'value': hr,
                        'min': threshold['min'],
                        'max': threshold['max'],
                        'unit': threshold['unit'],
                        'message': f"心率异常: {hr} {threshold['unit']} (正常范围: {threshold['min']}-{threshold['max']} {threshold['unit']})"
                    })
        
        if vital_signs.oxygen_saturation is not None:
            spo2 = vital_signs.oxygen_saturation
            threshold = self._safe_get_threshold('oxygen_saturation')
            if threshold:
                if not isinstance(spo2, (int, float)):
                    print(f"[DATA WARNING] 血氧饱和度数据类型异常: {type(spo2)}")
                elif spo2 < threshold['min'] or spo2 > threshold['max']:
                    if spo2 > threshold['max']:
                        message = f"血氧饱和度异常高值: {spo2} {threshold['unit']} (正常范围: <= {threshold['max']} {threshold['unit']})"
                    else:
                        message = f"血氧饱和度异常低值: {spo2} {threshold['unit']} (正常范围: >= {threshold['min']} {threshold['unit']})"
                    
                    violations.append({
                        'type': AlarmType.OXYGEN_SATURATION,
                        'parameter': 'oxygen_saturation',
                        'value': spo2,
                        'min': threshold['min'],
                        'max': threshold['max'],
                        'unit': threshold['unit'],
                        'message': message
                    })
        
        if vital_signs.temperature is not None:
            temp = vital_signs.temperature
            threshold = self._safe_get_threshold('temperature')
            if threshold:
                if not isinstance(temp, (int, float)):
                    print(f"[DATA WARNING] 体温数据类型异常: {type(temp)}")
                elif temp < threshold['min'] or temp > threshold['max']:
                    violations.append({
                        'type': AlarmType.TEMPERATURE,
                        'parameter': 'temperature',
                        'value': temp,
                        'min': threshold['min'],
                        'max': threshold['max'],
                        'unit': threshold['unit'],
                        'message': f"体温异常: {temp} {threshold['unit']} (正常范围: {threshold['min']}-{threshold['max']} {threshold['unit']})"
                    })
        
        return violations
    
    def determine_alarm_level(self, violation: Dict) -> AlarmLevel:
        param = violation.get('parameter', '')
        value = violation.get('value', 0)
        min_val = violation.get('min', 0)
        max_val = violation.get('max', 100)
        
        if not isinstance(value, (int, float)):
            return AlarmLevel.MEDIUM
        
        if param == 'blood_pressure_systolic':
            if value > 180 or value < 70:
                return AlarmLevel.CRITICAL
            elif value > 160 or value < 80:
                return AlarmLevel.HIGH
            elif value > 140 or value < 90:
                return AlarmLevel.MEDIUM
        
        elif param == 'blood_pressure_diastolic':
            if value > 110 or value < 40:
                return AlarmLevel.CRITICAL
            elif value > 100 or value < 50:
                return AlarmLevel.HIGH
            elif value > 90 or value < 60:
                return AlarmLevel.MEDIUM
        
        elif param == 'heart_rate':
            if value > 150 or value < 40:
                return AlarmLevel.CRITICAL
            elif value > 130 or value < 50:
                return AlarmLevel.HIGH
            elif value > 100 or value < 60:
                return AlarmLevel.MEDIUM
        
        elif param == 'oxygen_saturation':
            if value < 90 or value > 105:
                return AlarmLevel.CRITICAL
            elif value < 93 or value > 102:
                return AlarmLevel.HIGH
            elif value < 95 or value > 100:
                return AlarmLevel.MEDIUM
        
        elif param == 'temperature':
            if value > 39.5 or value < 35.0:
                return AlarmLevel.CRITICAL
            elif value > 38.5 or value < 35.5:
                return AlarmLevel.HIGH
            elif value > 37.5 or value < 36.0:
                return AlarmLevel.MEDIUM
        
        return AlarmLevel.LOW


class PerAlarmNotifier:
    def __init__(self, alarm_id: str, hardware_interface: HardwareAlarmInterface, config: Dict):
        self.alarm_id = alarm_id
        self.hardware_interface = hardware_interface
        self.config = config
        self._stop_event = Event()
        self._is_sounding = False
        self._is_flashing = False
        self._sound_thread: Optional[Thread] = None
        self._flash_thread: Optional[Thread] = None
        self._lock = Lock()
    
    def trigger_alarm(self, alarm: Alarm):
        with self._lock:
            print(f"[ALARM] 床位 {alarm.bed_number}: {alarm.message}")
            print(f"         级别: {alarm.alarm_level.value}")
            print(f"         参数: {alarm.parameter}")
            print(f"         时间: {alarm.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
            
            if not self._is_sounding:
                self._play_alarm_sound(alarm.alarm_level)
            
            if not self._is_flashing:
                self._trigger_flash(alarm.alarm_level)
            
            self._push_to_terminals(alarm)
    
    def _play_alarm_sound(self, level: AlarmLevel):
        self._is_sounding = True
        self._stop_event.clear()
        
        def sound_loop():
            try:
                repeat_count = 0
                max_repeats = self.config.get('max_repeats', 5)
                
                while not self._stop_event.is_set() and repeat_count < max_repeats:
                    self.hardware_interface.trigger_sound(level)
                    self._stop_event.wait(self.config.get('repeat_interval', 10))
                    repeat_count += 1
            finally:
                with self._lock:
                    self._is_sounding = False
        
        self._sound_thread = Thread(target=sound_loop, daemon=True)
        self._sound_thread.start()
    
    def _trigger_flash(self, level: AlarmLevel):
        self._is_flashing = True
        self._stop_event.clear()
        
        def flash_loop():
            try:
                flash_count = 0
                max_flashes = self.config.get('flash_duration', 5) * 2
                flash_interval = self.config.get('flash_interval', 500) / 1000
                
                while not self._stop_event.is_set() and flash_count < max_flashes:
                    is_on = flash_count % 2 == 0
                    self.hardware_interface.trigger_flash(level, is_on)
                    self._stop_event.wait(flash_interval)
                    flash_count += 1
            finally:
                with self._lock:
                    self._is_flashing = False
        
        self._flash_thread = Thread(target=flash_loop, daemon=True)
        self._flash_thread.start()
    
    def _push_to_terminals(self, alarm: Alarm):
        print(f"[PUSH] 推送警报至护士站大屏: 床位 {alarm.bed_number}, 参数: {alarm.parameter}")
        print(f"[PUSH] 推送警报至值班医生手机端: 床位 {alarm.bed_number}")
    
    def stop(self):
        with self._lock:
            self._stop_event.set()
            
            if self._sound_thread and self._sound_thread.is_alive():
                self._sound_thread.join(timeout=2.0)
            
            if self._flash_thread and self._flash_thread.is_alive():
                self._flash_thread.join(timeout=2.0)
            
            self._is_sounding = False
            self._is_flashing = False


class AlarmNotifier:
    def __init__(self):
        self.config = ConfigValidator.validate_alarm_config(ALARM_CONFIG)
        self.hardware_interface = HardwareAlarmInterface()
        self.hardware_interface.initialize()
        self._per_alarm_notifiers: Dict[str, PerAlarmNotifier] = {}
        self._lock = Lock()
    
    def trigger_alarm(self, alarm: Alarm):
        with self._lock:
            if alarm.alarm_id not in self._per_alarm_notifiers:
                notifier = PerAlarmNotifier(alarm.alarm_id, self.hardware_interface, self.config)
                self._per_alarm_notifiers[alarm.alarm_id] = notifier
                notifier.trigger_alarm(alarm)
    
    def acknowledge_alarm(self, alarm_id: str):
        with self._lock:
            if alarm_id in self._per_alarm_notifiers:
                print(f"[ACKNOWLEDGE] 停止警报 {alarm_id} 的声光通知")
                self._per_alarm_notifiers[alarm_id].stop()
    
    def resolve_alarm(self, alarm_id: str):
        with self._lock:
            if alarm_id in self._per_alarm_notifiers:
                print(f"[RESOLVE] 清理警报 {alarm_id} 的通知资源")
                self._per_alarm_notifiers[alarm_id].stop()
                del self._per_alarm_notifiers[alarm_id]
    
    def stop_all(self):
        with self._lock:
            for alarm_id, notifier in list(self._per_alarm_notifiers.items()):
                notifier.stop()
            self._per_alarm_notifiers.clear()
            self.hardware_interface.stop_all()


class AlarmManager:
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self.threshold_checker = ThresholdChecker()
        self.notifier = AlarmNotifier()
        self.active_alarms: Dict[str, Alarm] = {}
        self.alarm_history: List[Alarm] = []
        self._lock = Lock()
        self.on_alarm_triggered: Optional[Callable] = None
        self.on_alarm_acknowledged: Optional[Callable] = None
        self.on_alarm_resolved: Optional[Callable] = None
        
        self._load_active_alarms_from_db()
    
    def _load_active_alarms_from_db(self):
        print("[ALARM MANAGER] 正在从数据库加载活跃警报...")
        
        try:
            db_alarms = self.db_manager.get_active_alarms()
            
            with self._lock:
                for alarm in db_alarms:
                    if alarm.alarm_id not in self.active_alarms:
                        self.active_alarms[alarm.alarm_id] = alarm
                        print(f"[ALARM MANAGER] 加载活跃警报: 床位 {alarm.bed_number}, 参数: {alarm.parameter}")
            
            print(f"[ALARM MANAGER] 共加载 {len(self.active_alarms)} 个活跃警报")
        except Exception as e:
            print(f"[ALARM MANAGER ERROR] 加载活跃警报失败: {e}")
    
    def process_vital_signs(self, vital_signs: VitalSigns) -> List[Alarm]:
        violations = self.threshold_checker.check_vital_signs(vital_signs)
        
        new_alarms = []
        
        for violation in violations:
            alarm_level = self.threshold_checker.determine_alarm_level(violation)
            
            existing = self._find_existing_alarm(
                vital_signs.patient_id, 
                violation['type'], 
                violation['parameter']
            )
            
            if existing:
                if existing.alarm_level != alarm_level:
                    print(f"[ALARM UPDATE] 床位 {vital_signs.bed_number} 警报级别更新: {existing.alarm_level.value} -> {alarm_level.value}")
                    existing.alarm_level = alarm_level
            else:
                alarm = Alarm(
                    alarm_id=str(uuid.uuid4()),
                    patient_id=vital_signs.patient_id,
                    bed_number=vital_signs.bed_number,
                    alarm_type=violation['type'],
                    alarm_level=alarm_level,
                    parameter=violation['parameter'],
                    message=violation['message'],
                    timestamp=datetime.now()
                )
                
                with self._lock:
                    self.active_alarms[alarm.alarm_id] = alarm
                
                self.db_manager.add_alarm(alarm)
                
                self.notifier.trigger_alarm(alarm)
                
                if self.on_alarm_triggered:
                    self.on_alarm_triggered(alarm)
                
                new_alarms.append(alarm)
        
        return new_alarms
    
    def _find_existing_alarm(
        self, 
        patient_id: str, 
        alarm_type: AlarmType, 
        parameter: str
    ) -> Optional[Alarm]:
        with self._lock:
            for alarm in self.active_alarms.values():
                if (alarm.patient_id == patient_id and 
                    alarm.alarm_type == alarm_type and 
                    alarm.parameter == parameter and 
                    not alarm.resolved):
                    return alarm
        return None
    
    def acknowledge_alarm(self, alarm_id: str, staff_id: str, staff_name: str) -> bool:
        with self._lock:
            if alarm_id not in self.active_alarms:
                return False
            
            alarm = self.active_alarms[alarm_id]
            alarm.acknowledge(staff_id, staff_name)
            
            self.db_manager.acknowledge_alarm(alarm_id, staff_id, staff_name)
            self.notifier.acknowledge_alarm(alarm_id)
            
            if self.on_alarm_acknowledged:
                self.on_alarm_acknowledged(alarm)
            
            print(f"[ALARM ACKNOWLEDGED] 警报 {alarm_id} 已由 {staff_name} 确认")
            return True
    
    def resolve_alarm(self, alarm_id: str, staff_id: str, staff_name: str, notes: str = "") -> bool:
        with self._lock:
            if alarm_id not in self.active_alarms:
                return False
            
            alarm = self.active_alarms[alarm_id]
            alarm.resolve(staff_id, staff_name, notes)
            
            self.db_manager.resolve_alarm(alarm_id, staff_id, staff_name, notes)
            self.alarm_history.append(alarm)
            del self.active_alarms[alarm_id]
            
            self.notifier.resolve_alarm(alarm_id)
            
            if self.on_alarm_resolved:
                self.on_alarm_resolved(alarm)
            
            print(f"[ALARM RESOLVED] 警报 {alarm_id} 已由 {staff_name} 解除")
            return True
    
    def get_active_alarms(self) -> List[Alarm]:
        with self._lock:
            return list(self.active_alarms.values())
    
    def get_alarms_by_bed(self, bed_number: str) -> List[Alarm]:
        with self._lock:
            return [alarm for alarm in self.active_alarms.values() if alarm.bed_number == bed_number]
    
    def stop_all(self):
        self.notifier.stop_all()

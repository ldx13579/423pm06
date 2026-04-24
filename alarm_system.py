import uuid
import platform
from datetime import datetime
from typing import Dict, List, Optional, Callable, Any
from threading import Thread, Event, Lock
from queue import Queue

from models import VitalSigns, Patient, Alarm, AlarmType, AlarmLevel, PatientStatus
from config import VITAL_SIGN_THRESHOLDS, ALARM_CONFIG


class ThresholdChecker:
    def __init__(self):
        self.thresholds = VITAL_SIGN_THRESHOLDS
    
    def check_vital_signs(self, vital_signs: VitalSigns) -> List[Dict]:
        violations = []
        
        if vital_signs.blood_pressure_systolic is not None:
            bp_sys = vital_signs.blood_pressure_systolic
            threshold = self.thresholds['blood_pressure_systolic']
            if bp_sys < threshold['min'] or bp_sys > threshold['max']:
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
            threshold = self.thresholds['blood_pressure_diastolic']
            if bp_dia < threshold['min'] or bp_dia > threshold['max']:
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
            threshold = self.thresholds['heart_rate']
            if hr < threshold['min'] or hr > threshold['max']:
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
            threshold = self.thresholds['oxygen_saturation']
            if spo2 < threshold['min']:
                violations.append({
                    'type': AlarmType.OXYGEN_SATURATION,
                    'parameter': 'oxygen_saturation',
                    'value': spo2,
                    'min': threshold['min'],
                    'max': threshold['max'],
                    'unit': threshold['unit'],
                    'message': f"血氧饱和度异常: {spo2} {threshold['unit']} (正常范围: >= {threshold['min']} {threshold['unit']})"
                })
        
        if vital_signs.temperature is not None:
            temp = vital_signs.temperature
            threshold = self.thresholds['temperature']
            if temp < threshold['min'] or temp > threshold['max']:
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
        param = violation['parameter']
        value = violation['value']
        min_val = violation['min']
        max_val = violation['max']
        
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
            if value < 90:
                return AlarmLevel.CRITICAL
            elif value < 93:
                return AlarmLevel.HIGH
            elif value < 95:
                return AlarmLevel.MEDIUM
        
        elif param == 'temperature':
            if value > 39.5 or value < 35.0:
                return AlarmLevel.CRITICAL
            elif value > 38.5 or value < 35.5:
                return AlarmLevel.HIGH
            elif value > 37.5 or value < 36.0:
                return AlarmLevel.MEDIUM
        
        return AlarmLevel.LOW


class AlarmNotifier:
    def __init__(self):
        self.config = ALARM_CONFIG
        self.sound_enabled = True
        self.flash_enabled = True
        self._is_sounding = False
        self._is_flashing = False
        self._sound_thread: Optional[Thread] = None
        self._flash_thread: Optional[Thread] = None
        self._stop_event = Event()
    
    def trigger_alarm(self, alarm: Alarm):
        print(f"[ALARM] 床位 {alarm.bed_number}: {alarm.message}")
        print(f"         级别: {alarm.alarm_level.value}")
        print(f"         时间: {alarm.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
        
        if self.sound_enabled:
            self._play_alarm_sound(alarm.alarm_level)
        
        if self.flash_enabled:
            self._trigger_flash(alarm.alarm_level)
        
        self._push_to_terminals(alarm)
    
    def _play_alarm_sound(self, level: AlarmLevel):
        if self._is_sounding:
            return
        
        self._is_sounding = True
        
        def sound_loop():
            try:
                system = platform.system()
                repeat_count = 0
                max_repeats = self.config['max_repeats']
                
                while not self._stop_event.is_set() and repeat_count < max_repeats:
                    if system == 'Windows':
                        import winsound
                        if level == AlarmLevel.CRITICAL:
                            winsound.Beep(1000, 500)
                        elif level == AlarmLevel.HIGH:
                            winsound.Beep(800, 400)
                        elif level == AlarmLevel.MEDIUM:
                            winsound.Beep(600, 300)
                        else:
                            winsound.Beep(500, 200)
                    else:
                        print('\a')
                    
                    self._stop_event.wait(self.config['repeat_interval'])
                    repeat_count += 1
            finally:
                self._is_sounding = False
        
        self._sound_thread = Thread(target=sound_loop, daemon=True)
        self._sound_thread.start()
    
    def _trigger_flash(self, level: AlarmLevel):
        if self._is_flashing:
            return
        
        self._is_flashing = True
        
        def flash_loop():
            try:
                flash_count = 0
                max_flashes = self.config['flash_duration'] * 2
                
                while not self._stop_event.is_set() and flash_count < max_flashes:
                    if flash_count % 2 == 0:
                        print(f"[FLASH] 警报闪烁 ON (级别: {level.value})")
                    else:
                        print(f"[FLASH] 警报闪烁 OFF (级别: {level.value})")
                    
                    self._stop_event.wait(self.config['flash_interval'] / 1000)
                    flash_count += 1
            finally:
                self._is_flashing = False
        
        self._flash_thread = Thread(target=flash_loop, daemon=True)
        self._flash_thread.start()
    
    def _push_to_terminals(self, alarm: Alarm):
        print(f"[PUSH] 推送警报至护士站大屏: 床位 {alarm.bed_number}")
        print(f"[PUSH] 推送警报至值班医生手机端: 床位 {alarm.bed_number}")
    
    def acknowledge_alarm(self, alarm_id: str):
        print(f"[ACKNOWLEDGE] 警报 {alarm_id} 已确认")
        self._stop_event.set()
        self._stop_event = Event()
    
    def stop_all(self):
        self._stop_event.set()
        if self._sound_thread and self._sound_thread.is_alive():
            self._sound_thread.join(timeout=2.0)
        if self._flash_thread and self._flash_thread.is_alive():
            self._flash_thread.join(timeout=2.0)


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
    
    def process_vital_signs(self, vital_signs: VitalSigns) -> List[Alarm]:
        violations = self.threshold_checker.check_vital_signs(vital_signs)
        
        new_alarms = []
        
        for violation in violations:
            alarm_level = self.threshold_checker.determine_alarm_level(violation)
            
            existing = self._find_existing_alarm(vital_signs.patient_id, violation['type'])
            
            if existing:
                if existing.alarm_level != alarm_level:
                    print(f"[ALARM UPDATE] 床位 {vital_signs.bed_number} 警报级别更新: {existing.alarm_level.value} -> {alarm_level.value}")
            else:
                alarm = Alarm(
                    alarm_id=str(uuid.uuid4()),
                    patient_id=vital_signs.patient_id,
                    bed_number=vital_signs.bed_number,
                    alarm_type=violation['type'],
                    alarm_level=alarm_level,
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
    
    def _find_existing_alarm(self, patient_id: str, alarm_type: AlarmType) -> Optional[Alarm]:
        with self._lock:
            for alarm in self.active_alarms.values():
                if alarm.patient_id == patient_id and alarm.alarm_type == alarm_type and not alarm.resolved:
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

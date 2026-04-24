import uuid
from datetime import datetime
from typing import List, Optional, Dict, Callable
from threading import Lock

from models import CallRecord, Patient
from alarm_system import AlarmNotifier


class CallSystem:
    def __init__(self, db_manager, alarm_notifier: AlarmNotifier):
        self.db_manager = db_manager
        self.alarm_notifier = alarm_notifier
        self.active_calls: Dict[str, CallRecord] = {}
        self.call_history: List[CallRecord] = []
        self._lock = Lock()
        self.on_call_received: Optional[Callable] = None
        self.on_call_acknowledged: Optional[Callable] = None
        self.on_call_resolved: Optional[Callable] = None
    
    def trigger_call(
        self,
        patient_id: str,
        call_type: str = "normal"
    ) -> Optional[CallRecord]:
        patient = self.db_manager.get_patient(patient_id)
        if not patient:
            print(f"[ERROR] 患者不存在: {patient_id}")
            return None
        
        existing_call = self._find_active_call(patient_id)
        if existing_call:
            print(f"[CALL] 患者 {patient.name} (床位 {patient.bed_number}) 已有未处理的呼叫")
            return existing_call
        
        call = CallRecord(
            call_id=str(uuid.uuid4()),
            patient_id=patient_id,
            bed_number=patient.bed_number,
            call_type=call_type,
            timestamp=datetime.now()
        )
        
        with self._lock:
            self.active_calls[call.call_id] = call
        
        self.db_manager.add_call_record(call)
        
        self._notify_call(call, patient)
        
        if self.on_call_received:
            self.on_call_received(call)
        
        print(f"[CALL] 患者 {patient.name} (床位 {patient.bed_number}) 触发呼叫")
        return call
    
    def _find_active_call(self, patient_id: str) -> Optional[CallRecord]:
        with self._lock:
            for call in self.active_calls.values():
                if call.patient_id == patient_id and not call.resolved:
                    return call
        return None
    
    def _notify_call(self, call: CallRecord, patient: Patient):
        print(f"[CALL PUSH] 推送呼叫至责任护士终端:")
        print(f"         床位: {call.bed_number}")
        print(f"         患者: {patient.name}")
        print(f"         呼叫时间: {call.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"         责任护士: {patient.responsible_nurse}")
    
    def acknowledge_call(
        self,
        call_id: str,
        staff_id: str,
        staff_name: str
    ) -> bool:
        with self._lock:
            if call_id not in self.active_calls:
                return False
            
            call = self.active_calls[call_id]
            call.acknowledge(staff_id, staff_name)
            
            self.db_manager.acknowledge_call(call_id, staff_id, staff_name)
            
            if self.on_call_acknowledged:
                self.on_call_acknowledged(call)
            
            print(f"[CALL ACKNOWLEDGED] 呼叫 {call_id} 已由 {staff_name} 确认")
            return True
    
    def resolve_call(
        self,
        call_id: str,
        staff_id: str,
        staff_name: str,
        notes: str = ""
    ) -> bool:
        with self._lock:
            if call_id not in self.active_calls:
                return False
            
            call = self.active_calls[call_id]
            call.resolve(staff_id, staff_name, notes)
            
            self.db_manager.resolve_call(call_id, staff_id, staff_name, notes)
            self.call_history.append(call)
            del self.active_calls[call_id]
            
            if self.on_call_resolved:
                self.on_call_resolved(call)
            
            print(f"[CALL RESOLVED] 呼叫 {call_id} 已由 {staff_name} 处理完成")
            return True
    
    def get_active_calls(self) -> List[CallRecord]:
        with self._lock:
            return list(self.active_calls.values())
    
    def get_call_by_bed(self, bed_number: str) -> Optional[CallRecord]:
        with self._lock:
            for call in self.active_calls.values():
                if call.bed_number == bed_number and not call.resolved:
                    return call
        return None
    
    def get_pending_calls(self) -> List[CallRecord]:
        with self._lock:
            return [
                call for call in self.active_calls.values()
                if not call.acknowledged and not call.resolved
            ]
    
    def get_call_stats(self) -> Dict:
        with self._lock:
            total_active = len(self.active_calls)
            pending = len([c for c in self.active_calls.values() if not c.acknowledged])
            acknowledged = len([c for c in self.active_calls.values() if c.acknowledged and not c.resolved])
            
            return {
                'total_active': total_active,
                'pending': pending,
                'acknowledged': acknowledged,
                'total_history': len(self.call_history)
            }
    
    def simulate_bedside_button(self, bed_number: str) -> Optional[CallRecord]:
        patient = self.db_manager.get_patient_by_bed(bed_number)
        if not patient:
            print(f"[ERROR] 床位 {bed_number} 没有患者")
            return None
        
        print(f"[SIMULATION] 床位 {bed_number} 床旁按钮被按下")
        return self.trigger_call(patient.patient_id, call_type="normal")

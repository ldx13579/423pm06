import uuid
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Callable
from threading import Lock

from models import NursingRecord, Patient
from config import NURSING_OPERATIONS


class NursingManager:
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self._lock = Lock()
        self.on_record_added: Optional[Callable] = None
        self.scheduled_operations: Dict[str, List[Dict]] = {}
    
    def record_operation(
        self,
        patient_id: str,
        operation_type: str,
        operator_id: str,
        operator_name: str,
        details: Optional[str] = None,
        medications: Optional[List[str]] = None,
        next_schedule_hours: Optional[int] = None,
        notes: Optional[str] = None
    ) -> Optional[NursingRecord]:
        if operation_type not in NURSING_OPERATIONS:
            print(f"[WARNING] 未知的护理操作类型: {operation_type}")
            return None
        
        patient = self.db_manager.get_patient(patient_id)
        if not patient:
            print(f"[ERROR] 患者不存在: {patient_id}")
            return None
        
        next_scheduled_time = None
        if next_schedule_hours:
            next_scheduled_time = datetime.now() + timedelta(hours=next_schedule_hours)
        
        record = NursingRecord(
            record_id=str(uuid.uuid4()),
            patient_id=patient_id,
            bed_number=patient.bed_number,
            operation_type=operation_type,
            operator_id=operator_id,
            operator_name=operator_name,
            timestamp=datetime.now(),
            details=details,
            medications=medications,
            next_scheduled_time=next_scheduled_time,
            notes=notes
        )
        
        with self._lock:
            if self.db_manager.add_nursing_record(record):
                if next_scheduled_time:
                    self._add_scheduled_operation(patient_id, operation_type, next_scheduled_time)
                
                if self.on_record_added:
                    self.on_record_added(record)
                
                print(f"[NURSING] 记录操作: 床位 {patient.bed_number} - {operation_type} (由 {operator_name} 执行)")
                return record
        
        return None
    
    def _add_scheduled_operation(self, patient_id: str, operation_type: str, scheduled_time: datetime):
        if patient_id not in self.scheduled_operations:
            self.scheduled_operations[patient_id] = []
        
        self.scheduled_operations[patient_id].append({
            'operation_type': operation_type,
            'scheduled_time': scheduled_time,
            'created_at': datetime.now()
        })
        
        print(f"[SCHEDULE] 已安排下次操作: {operation_type} 于 {scheduled_time.strftime('%Y-%m-%d %H:%M')}")
    
    def get_patient_records(self, patient_id: str, limit: int = 50) -> List[NursingRecord]:
        return self.db_manager.get_nursing_records(patient_id, limit)
    
    def get_latest_record(self, patient_id: str, operation_type: Optional[str] = None) -> Optional[NursingRecord]:
        records = self.get_patient_records(patient_id, limit=100)
        
        if operation_type:
            records = [r for r in records if r.operation_type == operation_type]
        
        return records[0] if records else None
    
    def get_upcoming_operations(self, hours: int = 24) -> List[Dict]:
        upcoming = []
        now = datetime.now()
        cutoff = now + timedelta(hours=hours)
        
        for patient_id, operations in self.scheduled_operations.items():
            patient = self.db_manager.get_patient(patient_id)
            if not patient:
                continue
            
            for op in operations:
                scheduled_time = op['scheduled_time']
                if now <= scheduled_time <= cutoff:
                    upcoming.append({
                        'patient_id': patient_id,
                        'bed_number': patient.bed_number,
                        'patient_name': patient.name,
                        'operation_type': op['operation_type'],
                        'scheduled_time': scheduled_time,
                        'time_until': scheduled_time - now
                    })
        
        return sorted(upcoming, key=lambda x: x['scheduled_time'])
    
    def check_due_operations(self) -> List[Dict]:
        due = []
        now = datetime.now()
        
        for patient_id, operations in list(self.scheduled_operations.items()):
            patient = self.db_manager.get_patient(patient_id)
            if not patient:
                continue
            
            for i, op in enumerate(operations):
                scheduled_time = op['scheduled_time']
                if scheduled_time <= now:
                    due.append({
                        'patient_id': patient_id,
                        'bed_number': patient.bed_number,
                        'patient_name': patient.name,
                        'operation_type': op['operation_type'],
                        'scheduled_time': scheduled_time,
                        'overdue': now - scheduled_time
                    })
        
        return sorted(due, key=lambda x: x['overdue'], reverse=True)
    
    def get_operation_types(self) -> List[str]:
        return NURSING_OPERATIONS.copy()
    
    def generate_daily_summary(self, patient_id: str, date: Optional[datetime] = None) -> Dict:
        if date is None:
            date = datetime.now()
        
        start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = start_of_day + timedelta(days=1)
        
        records = self.get_patient_records(patient_id, limit=200)
        
        daily_records = [
            r for r in records 
            if start_of_day <= r.timestamp < end_of_day
        ]
        
        summary = {
            'patient_id': patient_id,
            'date': date.strftime('%Y-%m-%d'),
            'total_operations': len(daily_records),
            'operations_by_type': {},
            'operators': set(),
            'medications': []
        }
        
        for record in daily_records:
            if record.operation_type not in summary['operations_by_type']:
                summary['operations_by_type'][record.operation_type] = 0
            summary['operations_by_type'][record.operation_type] += 1
            
            summary['operators'].add(record.operator_name)
            
            if record.medications:
                summary['medications'].extend(record.medications)
        
        summary['operators'] = list(summary['operators'])
        summary['medications'] = list(set(summary['medications']))
        
        return summary

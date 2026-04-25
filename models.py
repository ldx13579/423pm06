from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from enum import Enum


class PatientStatus(Enum):
    STABLE = "稳定"
    MONITORING = "观察中"
    CRITICAL = "危重"
    ALARM = "警报"


class AlarmType(Enum):
    BLOOD_PRESSURE = "血压异常"
    HEART_RATE = "心率异常"
    OXYGEN_SATURATION = "血氧异常"
    TEMPERATURE = "体温异常"
    CALL = "呼叫"


class AlarmLevel(Enum):
    LOW = "低级"
    MEDIUM = "中级"
    HIGH = "高级"
    CRITICAL = "危急"


class OrderStatus(Enum):
    ACTIVE = "执行中"
    COMPLETED = "已完成"
    CANCELLED = "已取消"
    PAUSED = "暂停"


class MedicationType(Enum):
    ORAL = "口服"
    INJECTION = "注射"
    INFUSION = "输液"
    EXTERNAL = "外用"
    OTHER = "其他"


class TaskStatus(Enum):
    PENDING = "待执行"
    IN_PROGRESS = "执行中"
    COMPLETED = "已完成"
    CANCELLED = "已取消"
    OVERDUE = "已过期"


class TaskPriority(Enum):
    LOW = "低"
    MEDIUM = "中"
    HIGH = "高"
    CRITICAL = "紧急"


class AccessPermission(Enum):
    VITAL_SIGNS = "查看体征"
    NURSING_RECORDS = "查看护理记录"
    ALERTS = "接收警报"
    ALL = "全部权限"


@dataclass
class Patient:
    patient_id: str
    name: str
    age: int
    gender: str
    bed_number: str
    ward: str
    diagnosis: str
    admission_date: datetime
    attending_doctor: str
    responsible_nurse: str
    status: PatientStatus = PatientStatus.STABLE
    contact_phone: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def update_status(self, new_status: PatientStatus):
        self.status = new_status
        self.updated_at = datetime.now()


@dataclass
class VitalSigns:
    record_id: str
    patient_id: str
    bed_number: str
    timestamp: datetime = field(default_factory=datetime.now)
    
    blood_pressure_systolic: Optional[float] = None
    blood_pressure_diastolic: Optional[float] = None
    heart_rate: Optional[float] = None
    oxygen_saturation: Optional[float] = None
    temperature: Optional[float] = None
    
    source_device: str = "bedside_monitor"
    is_valid: bool = True
    
    def is_complete(self) -> bool:
        return all([
            self.blood_pressure_systolic is not None,
            self.blood_pressure_diastolic is not None,
            self.heart_rate is not None,
            self.oxygen_saturation is not None,
            self.temperature is not None
        ])


@dataclass
class Alarm:
    alarm_id: str
    patient_id: str
    bed_number: str
    alarm_type: AlarmType
    alarm_level: AlarmLevel
    parameter: str
    message: str
    timestamp: datetime = field(default_factory=datetime.now)
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    resolved: bool = False
    resolved_by: Optional[str] = None
    resolved_at: Optional[datetime] = None
    notes: Optional[str] = None
    
    def acknowledge_alarm(self, staff_id: str, staff_name: str):
        self.acknowledged = True
        self.acknowledged_by = f"{staff_id} ({staff_name})"
        self.acknowledged_at = datetime.now()
    
    def resolve_alarm(self, staff_id: str, staff_name: str, notes: str = ""):
        self.resolved = True
        self.resolved_by = f"{staff_id} ({staff_name})"
        self.resolved_at = datetime.now()
        self.notes = notes


@dataclass
class NursingRecord:
    record_id: str
    patient_id: str
    bed_number: str
    operation_type: str
    operator_id: str
    operator_name: str
    timestamp: datetime = field(default_factory=datetime.now)
    details: Optional[str] = None
    medications: Optional[List[str]] = None
    next_scheduled_time: Optional[datetime] = None
    notes: Optional[str] = None


@dataclass
class CallRecord:
    call_id: str
    patient_id: str
    bed_number: str
    call_type: str = "normal"
    timestamp: datetime = field(default_factory=datetime.now)
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    resolved: bool = False
    resolved_by: Optional[str] = None
    resolved_at: Optional[datetime] = None
    notes: Optional[str] = None
    
    def acknowledge_call(self, staff_id: str, staff_name: str):
        self.acknowledged = True
        self.acknowledged_by = f"{staff_id} ({staff_name})"
        self.acknowledged_at = datetime.now()
    
    def resolve_call(self, staff_id: str, staff_name: str, notes: str = ""):
        self.resolved = True
        self.resolved_by = f"{staff_id} ({staff_name})"
        self.resolved_at = datetime.now()
        self.notes = notes


@dataclass
class Medication:
    medication_id: str
    name: str
    barcode: str
    generic_name: str
    medication_type: MedicationType
    dosage_unit: str
    manufacturer: str
    contraindications: Optional[str] = None
    side_effects: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class MedicationOrder:
    order_id: str
    patient_id: str
    bed_number: str
    medication_id: str
    medication_name: str
    barcode: str
    dosage: str
    dosage_amount: float
    frequency: str
    route: str
    start_time: datetime
    end_time: Optional[datetime] = None
    doctor_id: str
    doctor_name: str
    status: OrderStatus = OrderStatus.ACTIVE
    notes: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class MedicationVerification:
    verification_id: str
    patient_id: str
    bed_number: str
    order_id: str
    medication_id: str
    scanned_barcode: str
    nurse_id: str
    nurse_name: str
    verification_time: datetime = field(default_factory=datetime.now)
    is_valid: bool = True
    error_message: Optional[str] = None
    notes: Optional[str] = None


@dataclass
class FamilyMember:
    family_id: str
    name: str
    relation: str
    phone: str
    patient_id: str
    wechat_openid: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class AccessAuthorization:
    auth_id: str
    patient_id: str
    family_id: str
    permissions: List[AccessPermission]
    start_time: datetime
    end_time: Optional[datetime] = None
    is_active: bool = True
    granted_by: str
    granted_at: datetime = field(default_factory=datetime.now)
    notes: Optional[str] = None


@dataclass
class AccessLog:
    log_id: str
    auth_id: str
    family_id: str
    patient_id: str
    access_time: datetime = field(default_factory=datetime.now)
    access_type: str
    details: Optional[str] = None
    ip_address: Optional[str] = None


@dataclass
class NursingTask:
    task_id: str
    patient_id: str
    bed_number: str
    task_type: str
    task_name: str
    priority: TaskPriority
    scheduled_time: datetime
    actual_time: Optional[datetime] = None
    assigned_nurse_id: Optional[str] = None
    assigned_nurse_name: Optional[str] = None
    executed_nurse_id: Optional[str] = None
    executed_nurse_name: Optional[str] = None
    status: TaskStatus = TaskStatus.PENDING
    order_id: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    
    def execute_task(self, nurse_id: str, nurse_name: str):
        self.executed_nurse_id = nurse_id
        self.executed_nurse_name = nurse_name
        self.actual_time = datetime.now()
        self.status = TaskStatus.COMPLETED


@dataclass
class TaskReminder:
    reminder_id: str
    task_id: str
    patient_id: str
    bed_number: str
    reminder_time: datetime
    reminder_type: str
    is_sent: bool = False
    sent_at: Optional[datetime] = None
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    notes: Optional[str] = None


@dataclass
class ShiftReport:
    report_id: str
    ward: str
    shift_type: str
    start_time: datetime
    end_time: datetime
    generated_at: datetime = field(default_factory=datetime.now)
    generated_by: str
    patient_summary: Dict[str, Any] = field(default_factory=dict)
    vital_signs_summary: Dict[str, Any] = field(default_factory=dict)
    nursing_operations: List[Dict] = field(default_factory=list)
    alarms: List[Dict] = field(default_factory=list)
    calls: List[Dict] = field(default_factory=list)
    medications_given: List[Dict] = field(default_factory=list)
    tasks_completed: List[Dict] = field(default_factory=list)
    tasks_pending: List[Dict] = field(default_factory=list)
    notes: Optional[str] = None


@dataclass
class TrendChartData:
    patient_id: str
    patient_name: str
    bed_number: str
    start_time: datetime
    end_time: datetime
    
    timestamps: List[datetime] = field(default_factory=list)
    blood_pressure_systolic: List[Optional[float]] = field(default_factory=list)
    blood_pressure_diastolic: List[Optional[float]] = field(default_factory=list)
    heart_rate: List[Optional[float]] = field(default_factory=list)
    oxygen_saturation: List[Optional[float]] = field(default_factory=list)
    temperature: List[Optional[float]] = field(default_factory=list)
    
    stats: Dict[str, Any] = field(default_factory=dict)
    
    def calculate_stats(self):
        self.stats = {}
        
        valid_systolic = [v for v in self.blood_pressure_systolic if v is not None]
        valid_diastolic = [v for v in self.blood_pressure_diastolic if v is not None]
        valid_hr = [v for v in self.heart_rate if v is not None]
        valid_spo2 = [v for v in self.oxygen_saturation if v is not None]
        valid_temp = [v for v in self.temperature if v is not None]
        
        def calc_stats(data: List[float]) -> Dict:
            if not data:
                return {'min': None, 'max': None, 'avg': None, 'count': 0}
            return {
                'min': min(data),
                'max': max(data),
                'avg': round(sum(data) / len(data), 1),
                'count': len(data)
            }
        
        self.stats['blood_pressure_systolic'] = calc_stats(valid_systolic)
        self.stats['blood_pressure_diastolic'] = calc_stats(valid_diastolic)
        self.stats['heart_rate'] = calc_stats(valid_hr)
        self.stats['oxygen_saturation'] = calc_stats(valid_spo2)
        self.stats['temperature'] = calc_stats(valid_temp)
        
        return self.stats

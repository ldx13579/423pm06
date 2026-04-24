from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List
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
    
    def acknowledge(self, staff_id: str, staff_name: str):
        self.acknowledged = True
        self.acknowledged_by = f"{staff_id} ({staff_name})"
        self.acknowledged_at = datetime.now()
    
    def resolve(self, staff_id: str, staff_name: str, notes: str = ""):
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
    
    def acknowledge(self, staff_id: str, staff_name: str):
        self.acknowledged = True
        self.acknowledged_by = f"{staff_id} ({staff_name})"
        self.acknowledged_at = datetime.now()
    
    def resolve(self, staff_id: str, staff_name: str, notes: str = ""):
        self.resolved = True
        self.resolved_by = f"{staff_id} ({staff_name})"
        self.resolved_at = datetime.now()
        self.notes = notes

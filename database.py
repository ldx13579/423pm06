import sqlite3
import json
from datetime import datetime
from typing import List, Optional, Dict, Any
from contextlib import contextmanager

from models import (
    Patient, VitalSigns, Alarm, NursingRecord, CallRecord,
    PatientStatus, AlarmType, AlarmLevel
)
from config import DATA_COLLECTION_CONFIG


class DatabaseManager:
    def __init__(self, db_path: str = None):
        self.db_path = db_path or DATA_COLLECTION_CONFIG['database_path']
        self._init_database()
        self._migrate_database()
    
    @contextmanager
    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()
    
    def _init_database(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS patients (
                    patient_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    age INTEGER NOT NULL,
                    gender TEXT NOT NULL,
                    bed_number TEXT NOT NULL,
                    ward TEXT NOT NULL,
                    diagnosis TEXT NOT NULL,
                    admission_date TEXT NOT NULL,
                    attending_doctor TEXT NOT NULL,
                    responsible_nurse TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'STABLE',
                    contact_phone TEXT,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS vital_signs (
                    record_id TEXT PRIMARY KEY,
                    patient_id TEXT NOT NULL,
                    bed_number TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    blood_pressure_systolic REAL,
                    blood_pressure_diastolic REAL,
                    heart_rate REAL,
                    oxygen_saturation REAL,
                    temperature REAL,
                    source_device TEXT NOT NULL DEFAULT 'bedside_monitor',
                    is_valid INTEGER NOT NULL DEFAULT 1,
                    FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS alarms (
                    alarm_id TEXT PRIMARY KEY,
                    patient_id TEXT NOT NULL,
                    bed_number TEXT NOT NULL,
                    alarm_type TEXT NOT NULL,
                    alarm_level TEXT NOT NULL,
                    parameter TEXT,
                    message TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    acknowledged INTEGER NOT NULL DEFAULT 0,
                    acknowledged_by TEXT,
                    acknowledged_at TEXT,
                    resolved INTEGER NOT NULL DEFAULT 0,
                    resolved_by TEXT,
                    resolved_at TEXT,
                    notes TEXT,
                    FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS nursing_records (
                    record_id TEXT PRIMARY KEY,
                    patient_id TEXT NOT NULL,
                    bed_number TEXT NOT NULL,
                    operation_type TEXT NOT NULL,
                    operator_id TEXT NOT NULL,
                    operator_name TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    details TEXT,
                    medications TEXT,
                    next_scheduled_time TEXT,
                    notes TEXT,
                    FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS call_records (
                    call_id TEXT PRIMARY KEY,
                    patient_id TEXT NOT NULL,
                    bed_number TEXT NOT NULL,
                    call_type TEXT NOT NULL DEFAULT 'normal',
                    timestamp TEXT NOT NULL,
                    acknowledged INTEGER NOT NULL DEFAULT 0,
                    acknowledged_by TEXT,
                    acknowledged_at TEXT,
                    resolved INTEGER NOT NULL DEFAULT 0,
                    resolved_by TEXT,
                    resolved_at TEXT,
                    notes TEXT,
                    FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
                )
            ''')
            
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_vital_signs_patient ON vital_signs(patient_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_vital_signs_timestamp ON vital_signs(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_alarms_patient ON alarms(patient_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_alarms_timestamp ON alarms(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_nursing_records_patient ON nursing_records(patient_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_call_records_patient ON call_records(patient_id)')
            
            conn.commit()
    
    def _migrate_database(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            try:
                cursor.execute('PRAGMA table_info(alarms)')
                columns = [row[1] for row in cursor.fetchall()]
                
                if 'parameter' not in columns:
                    print("[DATABASE MIGRATION] 正在添加 'parameter' 列到 alarms 表...")
                    cursor.execute('ALTER TABLE alarms ADD COLUMN parameter TEXT')
                    conn.commit()
                    print("[DATABASE MIGRATION] 数据库迁移完成")
            except sqlite3.OperationalError as e:
                print(f"[DATABASE MIGRATION WARNING] 迁移检查失败: {e}")
    
    def add_patient(self, patient: Patient) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO patients (
                        patient_id, name, age, gender, bed_number, ward, diagnosis,
                        admission_date, attending_doctor, responsible_nurse, status,
                        contact_phone, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    patient.patient_id, patient.name, patient.age, patient.gender,
                    patient.bed_number, patient.ward, patient.diagnosis,
                    patient.admission_date.isoformat(), patient.attending_doctor,
                    patient.responsible_nurse, patient.status.name,
                    patient.contact_phone, patient.notes,
                    patient.created_at.isoformat(), patient.updated_at.isoformat()
                ))
                conn.commit()
                return True
            except sqlite3.IntegrityError:
                return False
    
    def get_patient(self, patient_id: str) -> Optional[Patient]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM patients WHERE patient_id = ?', (patient_id,))
            row = cursor.fetchone()
            if row:
                return self._row_to_patient(row)
            return None
    
    def get_patient_by_bed(self, bed_number: str) -> Optional[Patient]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM patients WHERE bed_number = ?', (bed_number,))
            row = cursor.fetchone()
            if row:
                return self._row_to_patient(row)
            return None
    
    def get_all_patients(self) -> List[Patient]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM patients ORDER BY bed_number')
            return [self._row_to_patient(row) for row in cursor.fetchall()]
    
    def update_patient_status(self, patient_id: str, status: PatientStatus) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE patients 
                SET status = ?, updated_at = ?
                WHERE patient_id = ?
            ''', (status.name, datetime.now().isoformat(), patient_id))
            conn.commit()
            return cursor.rowcount > 0
    
    def add_vital_signs(self, vital_signs: VitalSigns) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO vital_signs (
                        record_id, patient_id, bed_number, timestamp,
                        blood_pressure_systolic, blood_pressure_diastolic,
                        heart_rate, oxygen_saturation, temperature,
                        source_device, is_valid
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    vital_signs.record_id, vital_signs.patient_id,
                    vital_signs.bed_number, vital_signs.timestamp.isoformat(),
                    vital_signs.blood_pressure_systolic, vital_signs.blood_pressure_diastolic,
                    vital_signs.heart_rate, vital_signs.oxygen_saturation,
                    vital_signs.temperature, vital_signs.source_device,
                    1 if vital_signs.is_valid else 0
                ))
                conn.commit()
                return True
            except sqlite3.IntegrityError:
                return False
    
    def get_latest_vital_signs(self, patient_id: str) -> Optional[VitalSigns]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM vital_signs 
                WHERE patient_id = ? 
                ORDER BY timestamp DESC 
                LIMIT 1
            ''', (patient_id,))
            row = cursor.fetchone()
            if row:
                return self._row_to_vital_signs(row)
            return None
    
    def get_vital_signs_history(self, patient_id: str, hours: int = 24) -> List[VitalSigns]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            since = datetime.now().isoformat()
            cursor.execute('''
                SELECT * FROM vital_signs 
                WHERE patient_id = ? 
                ORDER BY timestamp DESC
            ''', (patient_id,))
            return [self._row_to_vital_signs(row) for row in cursor.fetchall()]
    
    def add_alarm(self, alarm: Alarm) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO alarms (
                        alarm_id, patient_id, bed_number, alarm_type, alarm_level,
                        parameter, message, timestamp, acknowledged, acknowledged_by, 
                        acknowledged_at, resolved, resolved_by, resolved_at, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    alarm.alarm_id, alarm.patient_id, alarm.bed_number,
                    alarm.alarm_type.name, alarm.alarm_level.name,
                    alarm.parameter,
                    alarm.message, alarm.timestamp.isoformat(),
                    1 if alarm.acknowledged else 0, alarm.acknowledged_by,
                    alarm.acknowledged_at.isoformat() if alarm.acknowledged_at else None,
                    1 if alarm.resolved else 0, alarm.resolved_by,
                    alarm.resolved_at.isoformat() if alarm.resolved_at else None,
                    alarm.notes
                ))
                conn.commit()
                return True
            except sqlite3.IntegrityError:
                return False
            except sqlite3.OperationalError as e:
                if 'no such column' in str(e):
                    print(f"[DATABASE] 列不存在，尝试向后兼容模式: {e}")
                    try:
                        cursor.execute('''
                            INSERT INTO alarms (
                                alarm_id, patient_id, bed_number, alarm_type, alarm_level,
                                message, timestamp, acknowledged, acknowledged_by, 
                                acknowledged_at, resolved, resolved_by, resolved_at, notes
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ''', (
                            alarm.alarm_id, alarm.patient_id, alarm.bed_number,
                            alarm.alarm_type.name, alarm.alarm_level.name,
                            alarm.message, alarm.timestamp.isoformat(),
                            1 if alarm.acknowledged else 0, alarm.acknowledged_by,
                            alarm.acknowledged_at.isoformat() if alarm.acknowledged_at else None,
                            1 if alarm.resolved else 0, alarm.resolved_by,
                            alarm.resolved_at.isoformat() if alarm.resolved_at else None,
                            alarm.notes
                        ))
                        conn.commit()
                        return True
                    except Exception as e2:
                        print(f"[DATABASE ERROR] 向后兼容模式也失败: {e2}")
                        return False
                return False
    
    def get_active_alarms(self) -> List[Alarm]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM alarms 
                WHERE resolved = 0 
                ORDER BY timestamp DESC
            ''')
            return [self._row_to_alarm(row) for row in cursor.fetchall()]
    
    def acknowledge_alarm(self, alarm_id: str, staff_id: str, staff_name: str) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE alarms 
                SET acknowledged = 1, acknowledged_by = ?, acknowledged_at = ?
                WHERE alarm_id = ?
            ''', (f"{staff_id} ({staff_name})", datetime.now().isoformat(), alarm_id))
            conn.commit()
            return cursor.rowcount > 0
    
    def resolve_alarm(self, alarm_id: str, staff_id: str, staff_name: str, notes: str = "") -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE alarms 
                SET resolved = 1, resolved_by = ?, resolved_at = ?, notes = ?
                WHERE alarm_id = ?
            ''', (f"{staff_id} ({staff_name})", datetime.now().isoformat(), notes, alarm_id))
            conn.commit()
            return cursor.rowcount > 0
    
    def add_nursing_record(self, record: NursingRecord) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                medications_json = json.dumps(record.medications) if record.medications else None
                cursor.execute('''
                    INSERT INTO nursing_records (
                        record_id, patient_id, bed_number, operation_type,
                        operator_id, operator_name, timestamp, details,
                        medications, next_scheduled_time, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    record.record_id, record.patient_id, record.bed_number,
                    record.operation_type, record.operator_id, record.operator_name,
                    record.timestamp.isoformat(), record.details, medications_json,
                    record.next_scheduled_time.isoformat() if record.next_scheduled_time else None,
                    record.notes
                ))
                conn.commit()
                return True
            except sqlite3.IntegrityError:
                return False
    
    def get_nursing_records(self, patient_id: str, limit: int = 50) -> List[NursingRecord]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM nursing_records 
                WHERE patient_id = ? 
                ORDER BY timestamp DESC
                LIMIT ?
            ''', (patient_id, limit))
            return [self._row_to_nursing_record(row) for row in cursor.fetchall()]
    
    def add_call_record(self, call: CallRecord) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO call_records (
                        call_id, patient_id, bed_number, call_type, timestamp,
                        acknowledged, acknowledged_by, acknowledged_at,
                        resolved, resolved_by, resolved_at, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    call.call_id, call.patient_id, call.bed_number,
                    call.call_type, call.timestamp.isoformat(),
                    1 if call.acknowledged else 0, call.acknowledged_by,
                    call.acknowledged_at.isoformat() if call.acknowledged_at else None,
                    1 if call.resolved else 0, call.resolved_by,
                    call.resolved_at.isoformat() if call.resolved_at else None,
                    call.notes
                ))
                conn.commit()
                return True
            except sqlite3.IntegrityError:
                return False
    
    def get_active_calls(self) -> List[CallRecord]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM call_records 
                WHERE resolved = 0 
                ORDER BY timestamp DESC
            ''')
            return [self._row_to_call_record(row) for row in cursor.fetchall()]
    
    def acknowledge_call(self, call_id: str, staff_id: str, staff_name: str) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE call_records 
                SET acknowledged = 1, acknowledged_by = ?, acknowledged_at = ?
                WHERE call_id = ?
            ''', (f"{staff_id} ({staff_name})", datetime.now().isoformat(), call_id))
            conn.commit()
            return cursor.rowcount > 0
    
    def resolve_call(self, call_id: str, staff_id: str, staff_name: str, notes: str = "") -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE call_records 
                SET resolved = 1, resolved_by = ?, resolved_at = ?, notes = ?
                WHERE call_id = ?
            ''', (f"{staff_id} ({staff_name})", datetime.now().isoformat(), notes, call_id))
            conn.commit()
            return cursor.rowcount > 0
    
    def _row_to_patient(self, row) -> Patient:
        return Patient(
            patient_id=row['patient_id'],
            name=row['name'],
            age=row['age'],
            gender=row['gender'],
            bed_number=row['bed_number'],
            ward=row['ward'],
            diagnosis=row['diagnosis'],
            admission_date=datetime.fromisoformat(row['admission_date']),
            attending_doctor=row['attending_doctor'],
            responsible_nurse=row['responsible_nurse'],
            status=PatientStatus[row['status']],
            contact_phone=row['contact_phone'],
            notes=row['notes'],
            created_at=datetime.fromisoformat(row['created_at']),
            updated_at=datetime.fromisoformat(row['updated_at'])
        )
    
    def _row_to_vital_signs(self, row) -> VitalSigns:
        return VitalSigns(
            record_id=row['record_id'],
            patient_id=row['patient_id'],
            bed_number=row['bed_number'],
            timestamp=datetime.fromisoformat(row['timestamp']),
            blood_pressure_systolic=row['blood_pressure_systolic'],
            blood_pressure_diastolic=row['blood_pressure_diastolic'],
            heart_rate=row['heart_rate'],
            oxygen_saturation=row['oxygen_saturation'],
            temperature=row['temperature'],
            source_device=row['source_device'],
            is_valid=bool(row['is_valid'])
        )
    
    def _row_to_alarm(self, row) -> Alarm:
        parameter = self._safe_get_row_value(row, 'parameter', 'unknown')
        
        return Alarm(
            alarm_id=row['alarm_id'],
            patient_id=row['patient_id'],
            bed_number=row['bed_number'],
            alarm_type=AlarmType[row['alarm_type']],
            alarm_level=AlarmLevel[row['alarm_level']],
            parameter=parameter,
            message=row['message'],
            timestamp=datetime.fromisoformat(row['timestamp']),
            acknowledged=bool(row['acknowledged']),
            acknowledged_by=row['acknowledged_by'],
            acknowledged_at=datetime.fromisoformat(row['acknowledged_at']) if row['acknowledged_at'] else None,
            resolved=bool(row['resolved']),
            resolved_by=row['resolved_by'],
            resolved_at=datetime.fromisoformat(row['resolved_at']) if row['resolved_at'] else None,
            notes=row['notes']
        )
    
    def _safe_get_row_value(self, row, key: str, default_value):
        try:
            return row[key]
        except (KeyError, IndexError):
            return default_value
    
    def _row_to_nursing_record(self, row) -> NursingRecord:
        medications = json.loads(row['medications']) if row['medications'] else None
        return NursingRecord(
            record_id=row['record_id'],
            patient_id=row['patient_id'],
            bed_number=row['bed_number'],
            operation_type=row['operation_type'],
            operator_id=row['operator_id'],
            operator_name=row['operator_name'],
            timestamp=datetime.fromisoformat(row['timestamp']),
            details=row['details'],
            medications=medications,
            next_scheduled_time=datetime.fromisoformat(row['next_scheduled_time']) if row['next_scheduled_time'] else None,
            notes=row['notes']
        )
    
    def _row_to_call_record(self, row) -> CallRecord:
        return CallRecord(
            call_id=row['call_id'],
            patient_id=row['patient_id'],
            bed_number=row['bed_number'],
            call_type=row['call_type'],
            timestamp=datetime.fromisoformat(row['timestamp']),
            acknowledged=bool(row['acknowledged']),
            acknowledged_by=row['acknowledged_by'],
            acknowledged_at=datetime.fromisoformat(row['acknowledged_at']) if row['acknowledged_at'] else None,
            resolved=bool(row['resolved']),
            resolved_by=row['resolved_by'],
            resolved_at=datetime.fromisoformat(row['resolved_at']) if row['resolved_at'] else None,
            notes=row['notes']
        )

import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from threading import Lock

from models import (
    ShiftReport, VitalSigns, PatientStatus,
    Alarm, CallRecord, NursingRecord
)
from config import VITAL_SIGN_THRESHOLDS


class ShiftType:
    MORNING = "白班"
    AFTERNOON = "午班"
    NIGHT = "夜班"


class ShiftReportGenerator:
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self._lock = Lock()
        
        self._init_database_tables()
    
    def _init_database_tables(self):
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS shift_reports (
                    report_id TEXT PRIMARY KEY,
                    ward TEXT NOT NULL,
                    shift_type TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    generated_at TEXT NOT NULL,
                    generated_by TEXT NOT NULL,
                    patient_summary TEXT,
                    vital_signs_summary TEXT,
                    nursing_operations TEXT,
                    alarms TEXT,
                    calls TEXT,
                    medications_given TEXT,
                    tasks_completed TEXT,
                    tasks_pending TEXT,
                    notes TEXT
                )
            ''')
            
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_shift_reports_time ON shift_reports(start_time)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_shift_reports_ward ON shift_reports(ward)')
            
            conn.commit()
    
    def get_shift_time_range(
        self,
        shift_type: str,
        reference_time: Optional[datetime] = None
    ) -> tuple:
        if reference_time is None:
            reference_time = datetime.now()
        
        today = reference_time.replace(hour=0, minute=0, second=0, microsecond=0)
        
        if shift_type == ShiftType.MORNING:
            start_time = today.replace(hour=8, minute=0)
            end_time = today.replace(hour=16, minute=0)
        elif shift_type == ShiftType.AFTERNOON:
            start_time = today.replace(hour=16, minute=0)
            end_time = today.replace(hour=24, minute=0)
        elif shift_type == ShiftType.NIGHT:
            if reference_time.hour < 8:
                start_time = today.replace(hour=0, minute=0)
                end_time = today.replace(hour=8, minute=0)
            else:
                start_time = today.replace(hour=24, minute=0)
                end_time = (today + timedelta(days=1)).replace(hour=8, minute=0)
        else:
            start_time = today.replace(hour=8, minute=0)
            end_time = today.replace(hour=16, minute=0)
        
        return start_time, end_time
    
    def get_current_shift_type(self) -> str:
        now = datetime.now()
        hour = now.hour
        
        if 8 <= hour < 16:
            return ShiftType.MORNING
        elif 16 <= hour < 24:
            return ShiftType.AFTERNOON
        else:
            return ShiftType.NIGHT
    
    def generate_report(
        self,
        ward: str,
        shift_type: str,
        generated_by: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        notes: str = ""
    ) -> ShiftReport:
        with self._lock:
            if start_time is None or end_time is None:
                start_time, end_time = self.get_shift_time_range(shift_type)
            
            print(f"[SHIFT REPORT] 正在生成交接班报告...")
            print(f"  病区: {ward}")
            print(f"  班次: {shift_type}")
            print(f"  时间范围: {start_time.strftime('%Y-%m-%d %H:%M')} - {end_time.strftime('%Y-%m-%d %H:%M')}")
            print(f"  生成人: {generated_by}")
            
            report = ShiftReport(
                report_id=str(uuid.uuid4()),
                ward=ward,
                shift_type=shift_type,
                start_time=start_time,
                end_time=end_time,
                generated_at=datetime.now(),
                generated_by=generated_by,
                notes=notes
            )
            
            report.patient_summary = self._collect_patient_summary(ward, start_time, end_time)
            report.vital_signs_summary = self._collect_vital_signs_summary(ward, start_time, end_time)
            report.nursing_operations = self._collect_nursing_operations(ward, start_time, end_time)
            report.alarms = self._collect_alarms(ward, start_time, end_time)
            report.calls = self._collect_calls(ward, start_time, end_time)
            report.medications_given = self._collect_medications_given(ward, start_time, end_time)
            report.tasks_completed = self._collect_tasks_completed(ward, start_time, end_time)
            report.tasks_pending = self._collect_tasks_pending(ward)
            
            self._save_report(report)
            
            print(f"[SHIFT REPORT] 交接班报告已生成: {report.report_id}")
            
            return report
    
    def _collect_patient_summary(
        self,
        ward: str,
        start_time: datetime,
        end_time: datetime
    ) -> Dict[str, Any]:
        patients = self.db_manager.get_all_patients()
        
        ward_patients = [p for p in patients if p.ward == ward]
        
        summary = {
            'total_patients': len(ward_patients),
            'status_distribution': {},
            'admissions': [],
            'discharges': [],
            'transfers': []
        }
        
        for status in PatientStatus:
            count = len([p for p in ward_patients if p.status == status])
            if count > 0:
                summary['status_distribution'][status.value] = count
        
        return summary
    
    def _collect_vital_signs_summary(
        self,
        ward: str,
        start_time: datetime,
        end_time: datetime
    ) -> Dict[str, Any]:
        patients = self.db_manager.get_all_patients()
        ward_patients = [p for p in patients if p.ward == ward]
        
        summary = {
            'total_measurements': 0,
            'abnormal_count': 0,
            'abnormal_details': [],
            'patient_stats': {}
        }
        
        from alarm_system import ConfigValidator
        thresholds = ConfigValidator.validate_thresholds(VITAL_SIGN_THRESHOLDS)
        
        for patient in ward_patients:
            vital_signs_list = self._get_vital_signs_by_time(patient.patient_id, start_time, end_time)
            
            patient_stats = {
                'total': len(vital_signs_list),
                'abnormal': 0,
                'parameters': {}
            }
            
            for vs in vital_signs_list:
                summary['total_measurements'] += 1
                
                is_abnormal = False
                abnormal_params = []
                
                if vs.blood_pressure_systolic is not None:
                    t = thresholds.get('blood_pressure_systolic')
                    if t and (vs.blood_pressure_systolic < t['min'] or vs.blood_pressure_systolic > t['max']):
                        is_abnormal = True
                        abnormal_params.append(f"收缩压: {vs.blood_pressure_systolic}")
                
                if vs.blood_pressure_diastolic is not None:
                    t = thresholds.get('blood_pressure_diastolic')
                    if t and (vs.blood_pressure_diastolic < t['min'] or vs.blood_pressure_diastolic > t['max']):
                        is_abnormal = True
                        abnormal_params.append(f"舒张压: {vs.blood_pressure_diastolic}")
                
                if vs.heart_rate is not None:
                    t = thresholds.get('heart_rate')
                    if t and (vs.heart_rate < t['min'] or vs.heart_rate > t['max']):
                        is_abnormal = True
                        abnormal_params.append(f"心率: {vs.heart_rate}")
                
                if vs.oxygen_saturation is not None:
                    t = thresholds.get('oxygen_saturation')
                    if t and (vs.oxygen_saturation < t['min'] or vs.oxygen_saturation > t['max']):
                        is_abnormal = True
                        abnormal_params.append(f"血氧: {vs.oxygen_saturation}")
                
                if vs.temperature is not None:
                    t = thresholds.get('temperature')
                    if t and (vs.temperature < t['min'] or vs.temperature > t['max']):
                        is_abnormal = True
                        abnormal_params.append(f"体温: {vs.temperature}")
                
                if is_abnormal:
                    summary['abnormal_count'] += 1
                    patient_stats['abnormal'] += 1
                    
                    summary['abnormal_details'].append({
                        'patient_name': patient.name,
                        'bed_number': patient.bed_number,
                        'time': vs.timestamp,
                        'parameters': abnormal_params
                    })
            
            if patient_stats['total'] > 0:
                summary['patient_stats'][patient.patient_id] = {
                    'name': patient.name,
                    'bed_number': patient.bed_number,
                    'stats': patient_stats
                }
        
        return summary
    
    def _get_vital_signs_by_time(
        self,
        patient_id: str,
        start_time: datetime,
        end_time: datetime
    ) -> List:
        all_vitals = self.db_manager.get_vital_signs_history(patient_id)
        
        filtered = [
            vs for vs in all_vitals 
            if start_time <= vs.timestamp <= end_time
        ]
        
        return sorted(filtered, key=lambda x: x.timestamp)
    
    def _collect_nursing_operations(
        self,
        ward: str,
        start_time: datetime,
        end_time: datetime
    ) -> List[Dict]:
        patients = self.db_manager.get_all_patients()
        ward_patients = [p for p in patients if p.ward == ward]
        
        operations = []
        
        for patient in ward_patients:
            records = self.db_manager.get_nursing_records(patient.patient_id, limit=200)
            
            for record in records:
                if start_time <= record.timestamp <= end_time:
                    operations.append({
                        'patient_name': patient.name,
                        'bed_number': patient.bed_number,
                        'operation_type': record.operation_type,
                        'operator_name': record.operator_name,
                        'time': record.timestamp,
                        'details': record.details,
                        'medications': record.medications
                    })
        
        return sorted(operations, key=lambda x: x['time'])
    
    def _collect_alarms(
        self,
        ward: str,
        start_time: datetime,
        end_time: datetime
    ) -> List[Dict]:
        patients = self.db_manager.get_all_patients()
        ward_patients = {p.patient_id: p for p in patients if p.ward == ward}
        
        all_alarms = self.db_manager.get_active_alarms()
        
        alarms_in_range = []
        for alarm in all_alarms:
            if alarm.patient_id in ward_patients and start_time <= alarm.timestamp <= end_time:
                patient = ward_patients[alarm.patient_id]
                alarms_in_range.append({
                    'alarm_id': alarm.alarm_id,
                    'patient_name': patient.name,
                    'bed_number': patient.bed_number,
                    'alarm_type': alarm.alarm_type.value,
                    'parameter': alarm.parameter,
                    'alarm_level': alarm.alarm_level.value,
                    'message': alarm.message,
                    'time': alarm.timestamp,
                    'acknowledged': alarm.acknowledged,
                    'acknowledged_by': alarm.acknowledged_by,
                    'resolved': alarm.resolved,
                    'resolved_by': alarm.resolved_by
                })
        
        return sorted(alarms_in_range, key=lambda x: x['time'])
    
    def _collect_calls(
        self,
        ward: str,
        start_time: datetime,
        end_time: datetime
    ) -> List[Dict]:
        patients = self.db_manager.get_all_patients()
        ward_patients = {p.patient_id: p for p in patients if p.ward == ward}
        
        all_calls = self.db_manager.get_active_calls()
        
        calls_in_range = []
        for call in all_calls:
            if call.patient_id in ward_patients and start_time <= call.timestamp <= end_time:
                patient = ward_patients[call.patient_id]
                calls_in_range.append({
                    'call_id': call.call_id,
                    'patient_name': patient.name,
                    'bed_number': patient.bed_number,
                    'call_type': call.call_type,
                    'time': call.timestamp,
                    'acknowledged': call.acknowledged,
                    'acknowledged_by': call.acknowledged_by,
                    'resolved': call.resolved,
                    'resolved_by': call.resolved_by
                })
        
        return sorted(calls_in_range, key=lambda x: x['time'])
    
    def _collect_medications_given(
        self,
        ward: str,
        start_time: datetime,
        end_time: datetime
    ) -> List[Dict]:
        patients = self.db_manager.get_all_patients()
        ward_patients = {p.patient_id: p for p in patients if p.ward == ward}
        
        medications = []
        
        for patient_id, patient in ward_patients.items():
            records = self.db_manager.get_nursing_records(patient_id, limit=200)
            
            for record in records:
                if (start_time <= record.timestamp <= end_time and 
                    record.operation_type in ['给药', '输液']):
                    medications.append({
                        'patient_name': patient.name,
                        'bed_number': patient.bed_number,
                        'operation_type': record.operation_type,
                        'medications': record.medications,
                        'operator_name': record.operator_name,
                        'time': record.timestamp,
                        'details': record.details
                    })
        
        return sorted(medications, key=lambda x: x['time'])
    
    def _collect_tasks_completed(
        self,
        ward: str,
        start_time: datetime,
        end_time: datetime
    ) -> List[Dict]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM nursing_tasks 
                WHERE status = 'COMPLETED'
            ''')
            
            rows = cursor.fetchall()
        
        patients = self.db_manager.get_all_patients()
        ward_patients = {p.patient_id: p for p in patients if p.ward == ward}
        
        tasks = []
        for row in rows:
            patient_id = row['patient_id']
            if patient_id in ward_patients:
                actual_time = row['actual_time']
                if actual_time:
                    actual_dt = datetime.fromisoformat(actual_time)
                    if start_time <= actual_dt <= end_time:
                        patient = ward_patients[patient_id]
                        tasks.append({
                            'task_id': row['task_id'],
                            'patient_name': patient.name,
                            'bed_number': patient.bed_number,
                            'task_name': row['task_name'],
                            'task_type': row['task_type'],
                            'executed_by': row['executed_nurse_name'],
                            'scheduled_time': row['scheduled_time'],
                            'actual_time': actual_time
                        })
        
        return sorted(tasks, key=lambda x: x['actual_time'])
    
    def _collect_tasks_pending(
        self,
        ward: str
    ) -> List[Dict]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM nursing_tasks 
                WHERE status IN ('PENDING', 'IN_PROGRESS')
            ''')
            
            rows = cursor.fetchall()
        
        patients = self.db_manager.get_all_patients()
        ward_patients = {p.patient_id: p for p in patients if p.ward == ward}
        
        tasks = []
        for row in rows:
            patient_id = row['patient_id']
            if patient_id in ward_patients:
                patient = ward_patients[patient_id]
                tasks.append({
                    'task_id': row['task_id'],
                    'patient_name': patient.name,
                    'bed_number': patient.bed_number,
                    'task_name': row['task_name'],
                    'task_type': row['task_type'],
                    'priority': row['priority'],
                    'status': row['status'],
                    'scheduled_time': row['scheduled_time'],
                    'assigned_to': row['assigned_nurse_name']
                })
        
        return sorted(tasks, key=lambda x: x['scheduled_time'])
    
    def _save_report(self, report: ShiftReport):
        import json
        
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO shift_reports (
                    report_id, ward, shift_type, start_time, end_time,
                    generated_at, generated_by, patient_summary,
                    vital_signs_summary, nursing_operations, alarms, calls,
                    medications_given, tasks_completed, tasks_pending, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                report.report_id,
                report.ward,
                report.shift_type,
                report.start_time.isoformat(),
                report.end_time.isoformat(),
                report.generated_at.isoformat(),
                report.generated_by,
                json.dumps(report.patient_summary, ensure_ascii=False, default=str),
                json.dumps(report.vital_signs_summary, ensure_ascii=False, default=str),
                json.dumps(report.nursing_operations, ensure_ascii=False, default=str),
                json.dumps(report.alarms, ensure_ascii=False, default=str),
                json.dumps(report.calls, ensure_ascii=False, default=str),
                json.dumps(report.medications_given, ensure_ascii=False, default=str),
                json.dumps(report.tasks_completed, ensure_ascii=False, default=str),
                json.dumps(report.tasks_pending, ensure_ascii=False, default=str),
                report.notes
            ))
            conn.commit()
    
    def format_report_for_display(self, report: ShiftReport) -> str:
        lines = []
        
        lines.append("=" * 60)
        lines.append("🏥 医院患者监护系统 - 交接班报告")
        lines.append("=" * 60)
        lines.append(f"病区: {report.ward}")
        lines.append(f"班次: {report.shift_type}")
        lines.append(f"时间范围: {report.start_time.strftime('%Y-%m-%d %H:%M')} - {report.end_time.strftime('%Y-%m-%d %H:%M')}")
        lines.append(f"生成时间: {report.generated_at.strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"生成人: {report.generated_by}")
        lines.append("=" * 60)
        
        lines.append("\n【患者概况】")
        lines.append("-" * 40)
        if report.patient_summary:
            lines.append(f"  患者总数: {report.patient_summary.get('total_patients', 0)} 人")
            status_dist = report.patient_summary.get('status_distribution', {})
            if status_dist:
                lines.append("  状态分布:")
                for status, count in status_dist.items():
                    lines.append(f"    - {status}: {count} 人")
        
        lines.append("\n【体征数据统计】")
        lines.append("-" * 40)
        if report.vital_signs_summary:
            lines.append(f"  总测量次数: {report.vital_signs_summary.get('total_measurements', 0)}")
            lines.append(f"  异常次数: {report.vital_signs_summary.get('abnormal_count', 0)}")
            
            abnormal_details = report.vital_signs_summary.get('abnormal_details', [])
            if abnormal_details:
                lines.append("  异常记录:")
                for detail in abnormal_details[:10]:
                    lines.append(f"    - {detail['patient_name']} (床位 {detail['bed_number']}):")
                    lines.append(f"      时间: {detail['time'].strftime('%H:%M:%S')}")
                    lines.append(f"      异常参数: {', '.join(detail['parameters'])}")
        
        lines.append("\n【护理操作记录】")
        lines.append("-" * 40)
        if report.nursing_operations:
            for op in report.nursing_operations[:20]:
                lines.append(f"  [{op['time'].strftime('%H:%M')}] {op['patient_name']} (床位 {op['bed_number']}):")
                lines.append(f"    操作: {op['operation_type']}")
                lines.append(f"    执行人: {op['operator_name']}")
                if op['details']:
                    lines.append(f"    详情: {op['details']}")
        else:
            lines.append("  无护理操作记录")
        
        lines.append("\n【警报记录】")
        lines.append("-" * 40)
        if report.alarms:
            for alarm in report.alarms:
                lines.append(f"  [{alarm['time'].strftime('%H:%M')}] {alarm['patient_name']} (床位 {alarm['bed_number']}):")
                lines.append(f"    类型: {alarm['alarm_type']}")
                lines.append(f"    级别: {alarm['alarm_level']}")
                lines.append(f"    详情: {alarm['message']}")
                lines.append(f"    状态: {'已确认' if alarm['acknowledged'] else '未确认'} / {'已解除' if alarm['resolved'] else '未解除'}")
        else:
            lines.append("  无警报记录")
        
        lines.append("\n【呼叫记录】")
        lines.append("-" * 40)
        if report.calls:
            for call in report.calls:
                lines.append(f"  [{call['time'].strftime('%H:%M')}] {call['patient_name']} (床位 {call['bed_number']}):")
                lines.append(f"    类型: {call['call_type']}")
                lines.append(f"    状态: {'已确认' if call['acknowledged'] else '未确认'} / {'已处理' if call['resolved'] else '未处理'}")
        else:
            lines.append("  无呼叫记录")
        
        lines.append("\n【待办任务】")
        lines.append("-" * 40)
        if report.tasks_pending:
            for task in report.tasks_pending[:10]:
                lines.append(f"  - {task['task_name']}")
                lines.append(f"    患者: {task['patient_name']} (床位 {task['bed_number']})")
                lines.append(f"    计划时间: {task['scheduled_time']}")
                lines.append(f"    优先级: {task['priority']}")
        else:
            lines.append("  无待办任务")
        
        if report.notes:
            lines.append("\n【备注】")
            lines.append("-" * 40)
            lines.append(f"  {report.notes}")
        
        lines.append("\n" + "=" * 60)
        lines.append("报告结束")
        lines.append("=" * 60)
        
        return '\n'.join(lines)
    
    def get_recent_reports(self, ward: str, limit: int = 10) -> List[Dict]:
        import json
        
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM shift_reports 
                WHERE ward = ?
                ORDER BY generated_at DESC
                LIMIT ?
            ''', (ward, limit))
            
            rows = cursor.fetchall()
        
        reports = []
        for row in rows:
            reports.append({
                'report_id': row['report_id'],
                'ward': row['ward'],
                'shift_type': row['shift_type'],
                'start_time': datetime.fromisoformat(row['start_time']),
                'end_time': datetime.fromisoformat(row['end_time']),
                'generated_at': datetime.fromisoformat(row['generated_at']),
                'generated_by': row['generated_by']
            })
        
        return reports

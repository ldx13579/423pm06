import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from threading import Lock
from enum import Enum

from models import (
    Medication, MedicationOrder, MedicationVerification,
    MedicationType, OrderStatus
)


class VerificationResult(Enum):
    SUCCESS = "验证通过"
    PATIENT_MISMATCH = "患者不匹配"
    MEDICATION_NOT_FOUND = "药品未找到"
    ORDER_NOT_ACTIVE = "医嘱未在执行中"
    ALREADY_GIVEN = "已给药"
    WRONG_TIME = "给药时间错误"
    CONTRAINDICATION = "存在禁忌症"
    DOSAGE_ERROR = "剂量错误"
    UNKNOWN_ERROR = "未知错误"


class MedicationManager:
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self._lock = Lock()
        self._medications_cache: Dict[str, Medication] = {}
        self._orders_cache: Dict[str, MedicationOrder] = {}
        
        self._init_database_tables()
        self._load_sample_medications()
    
    def _init_database_tables(self):
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS medications (
                    medication_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    barcode TEXT UNIQUE NOT NULL,
                    generic_name TEXT NOT NULL,
                    medication_type TEXT NOT NULL,
                    dosage_unit TEXT NOT NULL,
                    manufacturer TEXT NOT NULL,
                    contraindications TEXT,
                    side_effects TEXT,
                    created_at TEXT NOT NULL
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS medication_orders (
                    order_id TEXT PRIMARY KEY,
                    patient_id TEXT NOT NULL,
                    bed_number TEXT NOT NULL,
                    medication_id TEXT NOT NULL,
                    medication_name TEXT NOT NULL,
                    barcode TEXT NOT NULL,
                    dosage TEXT NOT NULL,
                    dosage_amount REAL NOT NULL,
                    frequency TEXT NOT NULL,
                    route TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT,
                    doctor_id TEXT NOT NULL,
                    doctor_name TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (patient_id) REFERENCES patients(patient_id),
                    FOREIGN KEY (medication_id) REFERENCES medications(medication_id)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS medication_verifications (
                    verification_id TEXT PRIMARY KEY,
                    patient_id TEXT NOT NULL,
                    bed_number TEXT NOT NULL,
                    order_id TEXT NOT NULL,
                    medication_id TEXT NOT NULL,
                    scanned_barcode TEXT NOT NULL,
                    nurse_id TEXT NOT NULL,
                    nurse_name TEXT NOT NULL,
                    verification_time TEXT NOT NULL,
                    is_valid INTEGER NOT NULL DEFAULT 1,
                    error_message TEXT,
                    notes TEXT,
                    FOREIGN KEY (patient_id) REFERENCES patients(patient_id),
                    FOREIGN KEY (order_id) REFERENCES medication_orders(order_id),
                    FOREIGN KEY (medication_id) REFERENCES medications(medication_id)
                )
            ''')
            
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_medications_barcode ON medications(barcode)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_orders_patient ON medication_orders(patient_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_orders_status ON medication_orders(status)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_verifications_order ON medication_verifications(order_id)')
            
            conn.commit()
    
    def _load_sample_medications(self):
        sample_medications = [
            {
                'medication_id': 'MED001',
                'name': '阿司匹林肠溶片',
                'barcode': '6901234567890',
                'generic_name': '阿司匹林',
                'medication_type': MedicationType.ORAL,
                'dosage_unit': 'mg',
                'manufacturer': '某某制药厂',
                'contraindications': '对水杨酸过敏者禁用',
                'side_effects': '胃肠道不适、出血风险'
            },
            {
                'medication_id': 'MED002',
                'name': '硝苯地平缓释片',
                'barcode': '6901234567891',
                'generic_name': '硝苯地平',
                'medication_type': MedicationType.ORAL,
                'dosage_unit': 'mg',
                'manufacturer': '某某制药厂',
                'contraindications': '低血压患者禁用',
                'side_effects': '头痛、面部潮红、下肢水肿'
            },
            {
                'medication_id': 'MED003',
                'name': '胰岛素注射液',
                'barcode': '6901234567892',
                'generic_name': '胰岛素',
                'medication_type': MedicationType.INJECTION,
                'dosage_unit': 'U',
                'manufacturer': '某某生物制药',
                'contraindications': '低血糖患者禁用',
                'side_effects': '低血糖反应、过敏反应'
            },
            {
                'medication_id': 'MED004',
                'name': '头孢呋辛钠注射液',
                'barcode': '6901234567893',
                'generic_name': '头孢呋辛钠',
                'medication_type': MedicationType.INFUSION,
                'dosage_unit': 'g',
                'manufacturer': '某某制药厂',
                'contraindications': '头孢类过敏者禁用',
                'side_effects': '皮疹、瘙痒、胃肠道反应'
            },
            {
                'medication_id': 'MED005',
                'name': '布洛芬缓释胶囊',
                'barcode': '6901234567894',
                'generic_name': '布洛芬',
                'medication_type': MedicationType.ORAL,
                'dosage_unit': 'mg',
                'manufacturer': '某某制药厂',
                'contraindications': '消化性溃疡患者禁用',
                'side_effects': '胃肠道不适、头晕'
            }
        ]
        
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            
            for med_data in sample_medications:
                cursor.execute('SELECT medication_id FROM medications WHERE medication_id = ?', (med_data['medication_id'],))
                if not cursor.fetchone():
                    cursor.execute('''
                        INSERT INTO medications (
                            medication_id, name, barcode, generic_name, medication_type,
                            dosage_unit, manufacturer, contraindications, side_effects, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        med_data['medication_id'],
                        med_data['name'],
                        med_data['barcode'],
                        med_data['generic_name'],
                        med_data['medication_type'].value,
                        med_data['dosage_unit'],
                        med_data['manufacturer'],
                        med_data['contraindications'],
                        med_data['side_effects'],
                        datetime.now().isoformat()
                    ))
            
            conn.commit()
    
    def add_medication_order(
        self,
        patient_id: str,
        medication_id: str,
        dosage: str,
        dosage_amount: float,
        frequency: str,
        route: str,
        doctor_id: str,
        doctor_name: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        notes: str = ""
    ) -> Optional[MedicationOrder]:
        with self._lock:
            patient = self.db_manager.get_patient(patient_id)
            if not patient:
                print(f"[MEDICATION ERROR] 患者不存在: {patient_id}")
                return None
            
            medication = self.get_medication_by_id(medication_id)
            if not medication:
                print(f"[MEDICATION ERROR] 药品不存在: {medication_id}")
                return None
            
            order = MedicationOrder(
                order_id=str(uuid.uuid4()),
                patient_id=patient_id,
                bed_number=patient.bed_number,
                medication_id=medication_id,
                medication_name=medication.name,
                barcode=medication.barcode,
                dosage=dosage,
                dosage_amount=dosage_amount,
                frequency=frequency,
                route=route,
                start_time=start_time or datetime.now(),
                end_time=end_time,
                doctor_id=doctor_id,
                doctor_name=doctor_name,
                status=OrderStatus.ACTIVE,
                notes=notes
            )
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO medication_orders (
                        order_id, patient_id, bed_number, medication_id, medication_name,
                        barcode, dosage, dosage_amount, frequency, route,
                        start_time, end_time, doctor_id, doctor_name, status, notes, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    order.order_id, order.patient_id, order.bed_number,
                    order.medication_id, order.medication_name, order.barcode,
                    order.dosage, order.dosage_amount, order.frequency, order.route,
                    order.start_time.isoformat(),
                    order.end_time.isoformat() if order.end_time else None,
                    order.doctor_id, order.doctor_name, order.status.value,
                    order.notes, order.created_at.isoformat()
                ))
                conn.commit()
            
            print(f"[MEDICATION] 已创建医嘱: {order.order_id} - {medication.name}")
            return order
    
    def get_medication_by_barcode(self, barcode: str) -> Optional[Medication]:
        if barcode in self._medications_cache:
            return self._medications_cache[barcode]
        
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM medications WHERE barcode = ?', (barcode,))
            row = cursor.fetchone()
            
            if row:
                medication = self._row_to_medication(row)
                self._medications_cache[barcode] = medication
                return medication
        
        return None
    
    def get_medication_by_id(self, medication_id: str) -> Optional[Medication]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM medications WHERE medication_id = ?', (medication_id,))
            row = cursor.fetchone()
            
            if row:
                return self._row_to_medication(row)
        
        return None
    
    def get_active_orders_by_patient(self, patient_id: str) -> List[MedicationOrder]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM medication_orders 
                WHERE patient_id = ? AND status = ?
                ORDER BY created_at DESC
            ''', (patient_id, OrderStatus.ACTIVE.value))
            
            return [self._row_to_medication_order(row) for row in cursor.fetchall()]
    
    def get_order_by_id(self, order_id: str) -> Optional[MedicationOrder]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM medication_orders WHERE order_id = ?', (order_id,))
            row = cursor.fetchone()
            
            if row:
                return self._row_to_medication_order(row)
        
        return None
    
    def verify_medication(
        self,
        patient_id: str,
        scanned_barcode: str,
        nurse_id: str,
        nurse_name: str,
        patient_diagnosis: Optional[str] = None
    ) -> Tuple[VerificationResult, Optional[MedicationVerification]]:
        with self._lock:
            # 1. 扫描条码识别药品
            medication = self.get_medication_by_barcode(scanned_barcode)
            if not medication:
                error_msg = f"扫描条码 '{scanned_barcode}' 未找到对应药品"
                print(f"[VERIFICATION ERROR] {error_msg}")
                return VerificationResult.MEDICATION_NOT_FOUND, None
            
            # 2. 检查患者信息
            patient = self.db_manager.get_patient(patient_id)
            if not patient:
                error_msg = f"患者不存在: {patient_id}"
                print(f"[VERIFICATION ERROR] {error_msg}")
                return VerificationResult.PATIENT_MISMATCH, None
            
            # 3. 查找匹配的医嘱
            active_orders = self.get_active_orders_by_patient(patient_id)
            matching_order = None
            
            for order in active_orders:
                if order.barcode == scanned_barcode:
                    matching_order = order
                    break
            
            if not matching_order:
                error_msg = f"患者 {patient.name} (床位 {patient.bed_number}) 没有该药品的有效医嘱"
                print(f"[VERIFICATION ERROR] {error_msg}")
                return VerificationResult.PATIENT_MISMATCH, None
            
            # 4. 检查医嘱状态
            if matching_order.status != OrderStatus.ACTIVE:
                error_msg = f"医嘱状态异常: {matching_order.status.value}"
                print(f"[VERIFICATION ERROR] {error_msg}")
                return VerificationResult.ORDER_NOT_ACTIVE, None
            
            # 5. 检查给药时间
            now = datetime.now()
            if matching_order.start_time > now:
                error_msg = f"给药时间未到，应在 {matching_order.start_time.strftime('%Y-%m-%d %H:%M')} 之后给药"
                print(f"[VERIFICATION WARNING] {error_msg}")
            
            if matching_order.end_time and matching_order.end_time < now:
                error_msg = f"医嘱已过期，结束时间为 {matching_order.end_time.strftime('%Y-%m-%d %H:%M')}"
                print(f"[VERIFICATION ERROR] {error_msg}")
                return VerificationResult.ORDER_NOT_ACTIVE, None
            
            # 6. 检查是否在规定时间内重复给药
            if self._check_recent_verification(matching_order.order_id):
                error_msg = f"该药品在短时间内已经给药，请勿重复给药"
                print(f"[VERIFICATION ERROR] {error_msg}")
                return VerificationResult.ALREADY_GIVEN, None
            
            # 7. 检查禁忌症
            if patient_diagnosis and medication.contraindications:
                if self._check_contraindication(patient_diagnosis, medication.contraindications):
                    error_msg = f"患者诊断与该药品存在禁忌症: {medication.contraindications}"
                    print(f"[VERIFICATION ERROR] {error_msg}")
                    return VerificationResult.CONTRAINDICATION, None
            
            # 8. 验证成功，创建验证记录
            verification = MedicationVerification(
                verification_id=str(uuid.uuid4()),
                patient_id=patient_id,
                bed_number=matching_order.bed_number,
                order_id=matching_order.order_id,
                medication_id=medication.medication_id,
                scanned_barcode=scanned_barcode,
                nurse_id=nurse_id,
                nurse_name=nurse_name,
                verification_time=datetime.now(),
                is_valid=True,
                error_message=None
            )
            
            # 9. 保存验证记录到数据库
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO medication_verifications (
                        verification_id, patient_id, bed_number, order_id, medication_id,
                        scanned_barcode, nurse_id, nurse_name, verification_time,
                        is_valid, error_message, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    verification.verification_id, verification.patient_id,
                    verification.bed_number, verification.order_id,
                    verification.medication_id, verification.scanned_barcode,
                    verification.nurse_id, verification.nurse_name,
                    verification.verification_time.isoformat(),
                    1 if verification.is_valid else 0,
                    verification.error_message, verification.notes
                ))
                conn.commit()
            
            # 10. 输出验证结果
            print(f"[VERIFICATION SUCCESS] 验证通过:")
            print(f"  患者: {patient.name}")
            print(f"  床位: {matching_order.bed_number}")
            print(f"  药品: {medication.name}")
            print(f"  剂量: {matching_order.dosage}")
            print(f"  频次: {matching_order.frequency}")
            print(f"  途径: {matching_order.route}")
            print(f"  核对护士: {nurse_name}")
            print(f"  医嘱医生: {matching_order.doctor_name}")
            
            if medication.side_effects:
                print(f"  注意事项: {medication.side_effects}")
            
            return VerificationResult.SUCCESS, verification
    
    def _check_recent_verification(self, order_id: str, time_window_minutes: int = 120) -> bool:
        time_window = datetime.now() - timedelta(minutes=time_window_minutes)
        
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT COUNT(*) FROM medication_verifications 
                WHERE order_id = ? AND verification_time >= ? AND is_valid = 1
            ''', (order_id, time_window.isoformat()))
            
            count = cursor.fetchone()[0]
            return count > 0
    
    def _check_contraindication(self, diagnosis: str, contraindications: str) -> bool:
        diagnosis_lower = diagnosis.lower()
        contraindications_lower = contraindications.lower()
        
        keywords = [
            '过敏', '禁用', '禁忌', '不宜', '慎用',
            '高血压', '低血压', '糖尿病', '心脏病', '肝', '肾'
        ]
        
        for keyword in keywords:
            if keyword in contraindications_lower and keyword in diagnosis_lower:
                return True
        
        return False
    
    def cancel_order(self, order_id: str, cancelled_by: str, reason: str = "") -> bool:
        with self._lock:
            order = self.get_order_by_id(order_id)
            if not order:
                return False
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE medication_orders 
                    SET status = ?, notes = COALESCE(notes, '') || ?
                    WHERE order_id = ?
                ''', (
                    OrderStatus.CANCELLED.value,
                    f"\n[已取消] 原因: {reason}, 取消人: {cancelled_by}, 时间: {datetime.now().isoformat()}",
                    order_id
                ))
                conn.commit()
            
            print(f"[MEDICATION] 医嘱已取消: {order_id}")
            return True
    
    def get_verification_history(self, patient_id: str, limit: int = 50) -> List[MedicationVerification]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM medication_verifications 
                WHERE patient_id = ? 
                ORDER BY verification_time DESC
                LIMIT ?
            ''', (patient_id, limit))
            
            return [self._row_to_verification(row) for row in cursor.fetchall()]
    
    def get_medication_by_scan(self, barcode: str) -> Optional[Dict[str, Any]]:
        medication = self.get_medication_by_barcode(barcode)
        if not medication:
            return None
        
        return {
            'medication_id': medication.medication_id,
            'name': medication.name,
            'generic_name': medication.generic_name,
            'barcode': medication.barcode,
            'medication_type': medication.medication_type.value,
            'dosage_unit': medication.dosage_unit,
            'manufacturer': medication.manufacturer,
            'contraindications': medication.contraindications,
            'side_effects': medication.side_effects
        }
    
    def _row_to_medication(self, row) -> Medication:
        return Medication(
            medication_id=row['medication_id'],
            name=row['name'],
            barcode=row['barcode'],
            generic_name=row['generic_name'],
            medication_type=MedicationType(row['medication_type']),
            dosage_unit=row['dosage_unit'],
            manufacturer=row['manufacturer'],
            contraindications=row['contraindications'],
            side_effects=row['side_effects'],
            created_at=datetime.fromisoformat(row['created_at'])
        )
    
    def _row_to_medication_order(self, row) -> MedicationOrder:
        return MedicationOrder(
            order_id=row['order_id'],
            patient_id=row['patient_id'],
            bed_number=row['bed_number'],
            medication_id=row['medication_id'],
            medication_name=row['medication_name'],
            barcode=row['barcode'],
            dosage=row['dosage'],
            dosage_amount=row['dosage_amount'],
            frequency=row['frequency'],
            route=row['route'],
            start_time=datetime.fromisoformat(row['start_time']),
            end_time=datetime.fromisoformat(row['end_time']) if row['end_time'] else None,
            doctor_id=row['doctor_id'],
            doctor_name=row['doctor_name'],
            status=OrderStatus(row['status']),
            notes=row['notes'],
            created_at=datetime.fromisoformat(row['created_at'])
        )
    
    def _row_to_verification(self, row) -> MedicationVerification:
        return MedicationVerification(
            verification_id=row['verification_id'],
            patient_id=row['patient_id'],
            bed_number=row['bed_number'],
            order_id=row['order_id'],
            medication_id=row['medication_id'],
            scanned_barcode=row['scanned_barcode'],
            nurse_id=row['nurse_id'],
            nurse_name=row['nurse_name'],
            verification_time=datetime.fromisoformat(row['verification_time']),
            is_valid=bool(row['is_valid']),
            error_message=row['error_message'],
            notes=row['notes']
        )

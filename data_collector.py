import random
import uuid
from datetime import datetime
from threading import Thread, Event
from typing import Dict, Optional, List, Callable
from queue import Queue

from models import VitalSigns, Patient
from config import VITAL_SIGN_THRESHOLDS


class VitalSignsGenerator:
    def __init__(self, patient: Patient):
        self.patient = patient
        self.baseline_values = self._generate_baseline()
    
    def _generate_baseline(self) -> Dict:
        age_factor = 1 - (self.patient.age - 30) * 0.005 if self.patient.age > 30 else 1.0
        
        return {
            'blood_pressure_systolic': random.uniform(110, 130) * age_factor,
            'blood_pressure_diastolic': random.uniform(70, 85) * age_factor,
            'heart_rate': random.uniform(65, 85),
            'oxygen_saturation': random.uniform(97, 99),
            'temperature': random.uniform(36.5, 37.2)
        }
    
    def generate_vital_signs(self, include_anomaly: bool = False) -> VitalSigns:
        record_id = str(uuid.uuid4())
        
        if include_anomaly and random.random() < 0.3:
            return self._generate_anomalous_vital_signs(record_id)
        
        return self._generate_normal_vital_signs(record_id)
    
    def _generate_normal_vital_signs(self, record_id: str) -> VitalSigns:
        variation = 0.02
        
        return VitalSigns(
            record_id=record_id,
            patient_id=self.patient.patient_id,
            bed_number=self.patient.bed_number,
            timestamp=datetime.now(),
            blood_pressure_systolic=round(self.baseline_values['blood_pressure_systolic'] * 
                                          (1 + random.uniform(-variation, variation)), 1),
            blood_pressure_diastolic=round(self.baseline_values['blood_pressure_diastolic'] * 
                                           (1 + random.uniform(-variation, variation)), 1),
            heart_rate=round(self.baseline_values['heart_rate'] * 
                            (1 + random.uniform(-variation, variation)), 1),
            oxygen_saturation=round(min(100, max(90, 
                self.baseline_values['oxygen_saturation'] + 
                random.uniform(-1, 1))), 1),
            temperature=round(self.baseline_values['temperature'] + 
                             random.uniform(-0.2, 0.2), 1),
            source_device='bedside_monitor'
        )
    
    def _generate_anomalous_vital_signs(self, record_id: str) -> VitalSigns:
        anomaly_type = random.choice(['blood_pressure', 'heart_rate', 'oxygen_saturation', 'temperature'])
        
        vital_signs = self._generate_normal_vital_signs(record_id)
        
        if anomaly_type == 'blood_pressure':
            if random.random() < 0.5:
                vital_signs.blood_pressure_systolic = random.uniform(150, 180)
                vital_signs.blood_pressure_diastolic = random.uniform(95, 110)
            else:
                vital_signs.blood_pressure_systolic = random.uniform(70, 85)
                vital_signs.blood_pressure_diastolic = random.uniform(40, 55)
        
        elif anomaly_type == 'heart_rate':
            if random.random() < 0.5:
                vital_signs.heart_rate = random.uniform(120, 160)
            else:
                vital_signs.heart_rate = random.uniform(40, 55)
        
        elif anomaly_type == 'oxygen_saturation':
            vital_signs.oxygen_saturation = random.uniform(85, 93)
        
        elif anomaly_type == 'temperature':
            if random.random() < 0.5:
                vital_signs.temperature = random.uniform(38.5, 39.5)
            else:
                vital_signs.temperature = random.uniform(35.0, 35.8)
        
        return vital_signs


class DataCollector:
    def __init__(self, db_manager, sample_interval: int = 5):
        self.db_manager = db_manager
        self.sample_interval = sample_interval
        self.patients: Dict[str, Patient] = {}
        self.generators: Dict[str, VitalSignsGenerator] = {}
        self.data_queue: Queue = Queue()
        self.running = False
        self.threads: List[Thread] = []
        self.stop_events: Dict[str, Event] = {}
        self.on_data_received: Optional[Callable] = None
    
    def register_patient(self, patient: Patient) -> bool:
        if patient.patient_id in self.patients:
            return False
        
        self.patients[patient.patient_id] = patient
        self.generators[patient.patient_id] = VitalSignsGenerator(patient)
        self.stop_events[patient.patient_id] = Event()
        
        if self.running:
            self._start_patient_monitor(patient.patient_id)
        
        return True
    
    def unregister_patient(self, patient_id: str) -> bool:
        if patient_id not in self.patients:
            return False
        
        if patient_id in self.stop_events:
            self.stop_events[patient_id].set()
        
        self.patients.pop(patient_id, None)
        self.generators.pop(patient_id, None)
        self.stop_events.pop(patient_id, None)
        
        return True
    
    def start(self):
        if self.running:
            return
        
        self.running = True
        
        patients = self.db_manager.get_all_patients()
        for patient in patients:
            if patient.patient_id not in self.patients:
                self.register_patient(patient)
        
        for patient_id in self.patients:
            self._start_patient_monitor(patient_id)
    
    def stop(self):
        self.running = False
        
        for patient_id, stop_event in self.stop_events.items():
            stop_event.set()
        
        for thread in self.threads:
            thread.join(timeout=2.0)
        
        self.threads = []
    
    def _start_patient_monitor(self, patient_id: str):
        if patient_id not in self.generators or patient_id not in self.stop_events:
            return
        
        stop_event = self.stop_events[patient_id]
        generator = self.generators[patient_id]
        
        def monitor_loop():
            while not stop_event.is_set() and self.running:
                try:
                    include_anomaly = random.random() < 0.05
                    vital_signs = generator.generate_vital_signs(include_anomaly=include_anomaly)
                    
                    self.data_queue.put(vital_signs)
                    
                    if self.on_data_received:
                        self.on_data_received(vital_signs)
                    
                    self.db_manager.add_vital_signs(vital_signs)
                    
                except Exception as e:
                    print(f"Error monitoring patient {patient_id}: {e}")
                
                stop_event.wait(self.sample_interval)
        
        thread = Thread(target=monitor_loop, daemon=True)
        thread.start()
        self.threads.append(thread)
    
    def get_latest_vital_signs(self, patient_id: str) -> Optional[VitalSigns]:
        return self.db_manager.get_latest_vital_signs(patient_id)
    
    def get_all_latest_vital_signs(self) -> Dict[str, VitalSigns]:
        result = {}
        for patient_id in self.patients:
            vital_signs = self.get_latest_vital_signs(patient_id)
            if vital_signs:
                result[patient_id] = vital_signs
        return result

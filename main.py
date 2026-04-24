#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
医院患者监护系统 - 主程序入口
"""

from datetime import datetime
import sys

from database import DatabaseManager
from data_collector import DataCollector
from alarm_system import AlarmManager, AlarmNotifier
from call_system import CallSystem
from nursing_manager import NursingManager
from nurse_station_display import NurseStationDisplay
from models import Patient, PatientStatus


def create_sample_patients(db_manager: DatabaseManager):
    sample_patients = [
        Patient(
            patient_id="P001",
            name="张三",
            age=65,
            gender="男",
            bed_number="01-01",
            ward="内科一病区",
            diagnosis="高血压、冠心病",
            admission_date=datetime(2024, 4, 20),
            attending_doctor="王医生",
            responsible_nurse="张护士",
            contact_phone="13800138001"
        ),
        Patient(
            patient_id="P002",
            name="李四",
            age=58,
            gender="女",
            bed_number="01-02",
            ward="内科一病区",
            diagnosis="糖尿病",
            admission_date=datetime(2024, 4, 22),
            attending_doctor="李医生",
            responsible_nurse="李护士",
            contact_phone="13800138002"
        ),
        Patient(
            patient_id="P003",
            name="王五",
            age=72,
            gender="男",
            bed_number="01-03",
            ward="内科一病区",
            diagnosis="慢性支气管炎",
            admission_date=datetime(2024, 4, 18),
            attending_doctor="赵医生",
            responsible_nurse="王护士",
            contact_phone="13800138003"
        ),
        Patient(
            patient_id="P004",
            name="赵六",
            age=45,
            gender="女",
            bed_number="01-04",
            ward="内科一病区",
            diagnosis="术后观察",
            admission_date=datetime(2024, 4, 24),
            attending_doctor="钱医生",
            responsible_nurse="张护士",
            contact_phone="13800138004"
        ),
        Patient(
            patient_id="P005",
            name="孙七",
            age=60,
            gender="男",
            bed_number="02-01",
            ward="内科二病区",
            diagnosis="心脏病",
            admission_date=datetime(2024, 4, 15),
            attending_doctor="王医生",
            responsible_nurse="李护士",
            contact_phone="13800138005"
        ),
        Patient(
            patient_id="P006",
            name="周八",
            age=55,
            gender="女",
            bed_number="02-02",
            ward="内科二病区",
            diagnosis="肾脏病",
            admission_date=datetime(2024, 4, 21),
            attending_doctor="李医生",
            responsible_nurse="王护士",
            contact_phone="13800138006"
        ),
        Patient(
            patient_id="P007",
            name="吴九",
            age=78,
            gender="男",
            bed_number="02-03",
            ward="内科二病区",
            diagnosis="老年痴呆",
            admission_date=datetime(2024, 3, 30),
            attending_doctor="赵医生",
            responsible_nurse="张护士",
            contact_phone="13800138007"
        ),
        Patient(
            patient_id="P008",
            name="郑十",
            age=50,
            gender="女",
            bed_number="02-04",
            ward="内科二病区",
            diagnosis="肝病",
            admission_date=datetime(2024, 4, 19),
            attending_doctor="钱医生",
            responsible_nurse="李护士",
            contact_phone="13800138008"
        )
    ]
    
    for patient in sample_patients:
        if not db_manager.get_patient(patient.patient_id):
            db_manager.add_patient(patient)
            print(f"已添加患者: {patient.name} (床位 {patient.bed_number})")


def main():
    print("=" * 60)
    print("🏥 医院患者监护系统启动")
    print("=" * 60)
    
    print("\n[初始化] 正在初始化系统组件...")
    
    db_manager = DatabaseManager()
    print("[初始化] 数据库管理器已就绪")
    
    create_sample_patients(db_manager)
    
    data_collector = DataCollector(db_manager, sample_interval=5)
    print("[初始化] 数据采集器已就绪")
    
    alarm_manager = AlarmManager(db_manager)
    print("[初始化] 警报管理器已就绪")
    
    call_system = CallSystem(db_manager, alarm_manager.notifier)
    print("[初始化] 呼叫系统已就绪")
    
    nursing_manager = NursingManager(db_manager)
    print("[初始化] 护理管理已就绪")
    
    def on_vital_signs_received(vital_signs):
        alarm_manager.process_vital_signs(vital_signs)
    
    data_collector.on_data_received = on_vital_signs_received
    
    print("\n[启动] 正在启动数据采集...")
    data_collector.start()
    print("[启动] 数据采集已启动，每5秒采集一次")
    
    print("\n[启动] 正在启动护士站显示界面...")
    app = NurseStationDisplay(
        db_manager=db_manager,
        data_collector=data_collector,
        alarm_manager=alarm_manager,
        call_system=call_system,
        nursing_manager=nursing_manager
    )
    
    print("\n" + "=" * 60)
    print("✅ 系统启动完成！")
    print("=" * 60)
    print("\n系统功能说明:")
    print("  📊 实时体征数据采集 - 每5秒自动更新患者数据")
    print("  ⚠️  智能阈值警报 - 超出安全范围自动触发警报")
    print("  🔔 床旁呼叫系统 - 患者按钮触发护士终端推送")
    print("  📋 护理操作记录 - 记录给药、输液、翻身等操作")
    print("\n测试功能:")
    print("  - 点击菜单栏「系统」->「测试警报」测试警报功能")
    print("  - 点击菜单栏「系统」->「测试呼叫」测试呼叫功能")
    print("\n按 Ctrl+C 或关闭窗口退出系统")
    print("=" * 60)
    
    app.run()


if __name__ == "__main__":
    main()

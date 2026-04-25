#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
医院患者监护系统 - 主程序入口
"""

from datetime import datetime, timedelta
import sys

from database import DatabaseManager
from data_collector import DataCollector
from alarm_system import AlarmManager
from call_system import CallSystem
from nursing_manager import NursingManager
from nurse_station_display import NurseStationDisplay
from models import Patient, PatientStatus, TaskPriority, AccessPermission
from hardware_interface import (
    HardwareManager, HardwareBackendType, 
    BaseHardwareBackend, SimulationBackend, WindowsBeepBackend
)
from trend_chart import TrendChartManager
from medication_manager import MedicationManager, VerificationResult
from family_access_manager import FamilyAccessManager
from task_scheduler import TaskScheduler
from shift_report_generator import ShiftReportGenerator, ShiftType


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


def verify_database_persistence(db_manager: DatabaseManager):
    print("\n" + "=" * 60)
    print("[DATABASE VERIFICATION] 验证数据库持久化...")
    print("=" * 60)
    
    patients = db_manager.get_all_patients()
    print(f"[DATABASE] 数据库中共有 {len(patients)} 名患者")
    
    active_alarms = db_manager.get_active_alarms()
    print(f"[DATABASE] 数据库中共有 {len(active_alarms)} 个活跃警报")
    
    if active_alarms:
        for alarm in active_alarms:
            print(f"  - 警报ID: {alarm.alarm_id}")
            print(f"    床位: {alarm.bed_number}")
            print(f"    参数: {alarm.parameter}")
            print(f"    级别: {alarm.alarm_level.value}")
            print(f"    状态: {'已确认' if alarm.acknowledged else '未确认'}")
            print(f"    时间: {alarm.timestamp}")
    
    print("[DATABASE VERIFICATION] 数据库持久化验证完成")
    print("=" * 60)


def create_sample_medication_orders(medication_manager: MedicationManager):
    print("\n" + "=" * 60)
    print("[SAMPLE DATA] 创建示例用药医嘱...")
    print("=" * 60)
    
    sample_orders = [
        {
            'patient_id': 'P001',
            'medication_id': 'MED001',
            'dosage': '100mg',
            'dosage_amount': 100.0,
            'frequency': '每日一次',
            'route': '口服',
            'doctor_id': 'D001',
            'doctor_name': '王医生'
        },
        {
            'patient_id': 'P002',
            'medication_id': 'MED003',
            'dosage': '10U',
            'dosage_amount': 10.0,
            'frequency': '每日三次',
            'route': '皮下注射',
            'doctor_id': 'D002',
            'doctor_name': '李医生'
        },
        {
            'patient_id': 'P003',
            'medication_id': 'MED004',
            'dosage': '1.5g',
            'dosage_amount': 1.5,
            'frequency': '每日两次',
            'route': '静脉滴注',
            'doctor_id': 'D003',
            'doctor_name': '赵医生'
        }
    ]
    
    for order_data in sample_orders:
        order = medication_manager.add_medication_order(
            patient_id=order_data['patient_id'],
            medication_id=order_data['medication_id'],
            dosage=order_data['dosage'],
            dosage_amount=order_data['dosage_amount'],
            frequency=order_data['frequency'],
            route=order_data['route'],
            doctor_id=order_data['doctor_id'],
            doctor_name=order_data['doctor_name']
        )
        if order:
            patient = medication_manager.db_manager.get_patient(order_data['patient_id'])
            medication = medication_manager.get_medication_by_id(order_data['medication_id'])
            if patient and medication:
                print(f"  - 已创建医嘱: {patient.name} - {medication.name} ({order_data['dosage']})")
    
    print("[SAMPLE DATA] 示例用药医嘱创建完成")
    print("=" * 60)


def create_sample_nursing_tasks(task_scheduler: TaskScheduler, db_manager: DatabaseManager):
    print("\n" + "=" * 60)
    print("[SAMPLE DATA] 创建示例护理任务...")
    print("=" * 60)
    
    now = datetime.now()
    
    sample_tasks = [
        {
            'patient_id': 'P001',
            'task_type': '翻身',
            'task_name': '定时翻身',
            'scheduled_time': now + timedelta(minutes=30),
            'priority': TaskPriority.MEDIUM,
            'assigned_nurse_id': 'N001',
            'assigned_nurse_name': '张护士'
        },
        {
            'patient_id': 'P002',
            'task_type': '测血糖',
            'task_name': '餐前血糖检测',
            'scheduled_time': now + timedelta(minutes=60),
            'priority': TaskPriority.HIGH,
            'assigned_nurse_id': 'N002',
            'assigned_nurse_name': '李护士'
        },
        {
            'patient_id': 'P003',
            'task_type': '伤口护理',
            'task_name': '术后伤口换药',
            'scheduled_time': now + timedelta(hours=2),
            'priority': TaskPriority.MEDIUM,
            'assigned_nurse_id': 'N003',
            'assigned_nurse_name': '王护士'
        },
        {
            'patient_id': 'P005',
            'task_type': '病情观察',
            'task_name': '心脏功能监测',
            'scheduled_time': now + timedelta(minutes=15),
            'priority': TaskPriority.HIGH,
            'assigned_nurse_id': 'N002',
            'assigned_nurse_name': '李护士'
        },
        {
            'patient_id': 'P007',
            'task_type': '生活护理',
            'task_name': '口腔护理',
            'scheduled_time': now + timedelta(hours=1),
            'priority': TaskPriority.LOW,
            'assigned_nurse_id': 'N001',
            'assigned_nurse_name': '张护士'
        }
    ]
    
    for task_data in sample_tasks:
        task = task_scheduler.add_task(
            patient_id=task_data['patient_id'],
            task_type=task_data['task_type'],
            task_name=task_data['task_name'],
            scheduled_time=task_data['scheduled_time'],
            priority=task_data['priority'],
            assigned_nurse_id=task_data['assigned_nurse_id'],
            assigned_nurse_name=task_data['assigned_nurse_name']
        )
        if task:
            patient = db_manager.get_patient(task_data['patient_id'])
            if patient:
                print(f"  - 已创建任务: {patient.name} - {task_data['task_name']}")
                print(f"    计划时间: {task_data['scheduled_time'].strftime('%Y-%m-%d %H:%M')}")
                print(f"    优先级: {task_data['priority'].value}")
    
    print("[SAMPLE DATA] 示例护理任务创建完成")
    print("=" * 60)


def main():
    print("=" * 60)
    print("🏥 医院患者监护系统启动")
    print("=" * 60)
    
    print("\n[初始化] 正在初始化系统组件...")
    
    db_manager = DatabaseManager()
    print("[初始化] 数据库管理器已就绪")
    print(f"[初始化] 数据库路径: {db_manager.db_path}")
    
    verify_database_persistence(db_manager)
    
    create_sample_patients(db_manager)
    
    print("\n[初始化] 正在初始化硬件接口...")
    hardware_manager = HardwareManager()
    print(f"[初始化] 硬件后端类型: {hardware_manager.backend_type.value}")
    print(f"[初始化] 硬件可用状态: {'是' if hardware_manager.is_available() else '否'}")
    
    if hardware_manager.backend_type == HardwareBackendType.WINDOWS_BEEP:
        print("[初始化] Windows 蜂鸣器已启用，警报时会发出真实蜂鸣声")
    elif hardware_manager.backend_type == HardwareBackendType.SIMULATION:
        print("[初始化] 使用模拟后端，警报仅通过日志显示")
        print("[初始化] 如需使用真实硬件，请安装相应驱动并配置硬件后端")
    
    print("\n[初始化] 正在初始化新功能模块...")
    
    trend_chart_manager = TrendChartManager(db_manager)
    print("[初始化] 趋势图表管理器已就绪")
    
    medication_manager = MedicationManager(db_manager)
    print("[初始化] 用药核对管理器已就绪")
    
    family_access_manager = FamilyAccessManager(db_manager)
    print("[初始化] 家属访问管理器已就绪")
    
    task_scheduler = TaskScheduler(db_manager)
    print("[初始化] 任务调度器已就绪")
    
    shift_report_generator = ShiftReportGenerator(db_manager)
    print("[初始化] 交接班报告生成器已就绪")
    
    create_sample_medication_orders(medication_manager)
    
    create_sample_nursing_tasks(task_scheduler, db_manager)
    
    data_collector = DataCollector(db_manager, sample_interval=5)
    print("[初始化] 数据采集器已就绪")
    
    alarm_manager = AlarmManager(db_manager, hardware_manager)
    print("[初始化] 警报管理器已就绪")
    
    call_system = CallSystem(db_manager, alarm_manager.notifier)
    print("[初始化] 呼叫系统已就绪")
    
    nursing_manager = NursingManager(db_manager)
    print("[初始化] 护理管理已就绪")
    
    def on_vital_signs_received(vital_signs):
        alarm_manager.process_vital_signs(vital_signs)
    
    data_collector.on_data_received = on_vital_signs_received
    
    def on_task_reminder(task, reminder):
        print(f"\n[TASK REMINDER CALLBACK] 任务提醒回调触发:")
        print(f"  任务: {task.task_name}")
        print(f"  提醒类型: {reminder.reminder_type}")
        print(f"  推送至: 责任护士终端")
    
    task_scheduler.add_reminder_callback(on_task_reminder)
    
    print("\n[启动] 正在启动数据采集...")
    data_collector.start()
    print("[启动] 数据采集已启动，每5秒采集一次")
    
    print("\n[启动] 正在启动任务调度器...")
    task_scheduler.start()
    print("[启动] 任务调度器已启动，每30秒检查一次待执行任务")
    
    print("\n[启动] 正在启动护士站显示界面...")
    app = NurseStationDisplay(
        db_manager=db_manager,
        data_collector=data_collector,
        alarm_manager=alarm_manager,
        call_system=call_system,
        nursing_manager=nursing_manager
    )
    
    app.trend_chart_manager = trend_chart_manager
    app.medication_manager = medication_manager
    app.family_access_manager = family_access_manager
    app.task_scheduler = task_scheduler
    app.shift_report_generator = shift_report_generator
    
    print("\n" + "=" * 60)
    print("✅ 系统启动完成！")
    print("=" * 60)
    print("\n核心功能:")
    print("  📊 实时体征数据采集 - 每5秒自动更新患者数据")
    print("  ⚠️  智能阈值警报 - 超出安全范围自动触发警报")
    print("  🔔 床旁呼叫系统 - 患者按钮触发护士终端推送")
    print("  📋 护理操作记录 - 记录给药、输液、翻身等操作")
    
    print("\n新增功能:")
    print("  📈 历史体征趋势图表 - 查看过去24小时血压、心率变化曲线")
    print("  💊 用药核对扫码 - 扫描药品条码，自动匹配医嘱并拦截错误用药")
    print("  👨‍👩‍👧‍👦 家属远程查看权限 - 患者授权后家属可实时查看体征和护理记录")
    print("  ⏰ 护理任务定时提醒 - 自动推送翻身、测血糖等任务给责任护士")
    print("  📄 交接班报告自动生成 - 汇总患者病情变化和已执行护理操作")
    
    print("\n硬件后端信息:")
    print(f"  - 当前后端: {hardware_manager.backend_type.value}")
    if hardware_manager.backend_type == HardwareBackendType.WINDOWS_BEEP:
        print("  - 状态: Windows 蜂鸣器已启用（真实硬件）")
    elif hardware_manager.backend_type == HardwareBackendType.SIMULATION:
        print("  - 状态: 模拟模式（仅日志输出）")
    
    print("\n数据库持久化:")
    print("  - 类型: SQLite 数据库")
    print(f"  - 路径: {db_manager.db_path}")
    print("  - 功能: 所有患者、警报、护理记录都会持久化保存")
    print("  - 特性: 系统重启后自动加载未解除的警报")
    
    print("\n测试功能:")
    print("  - 点击菜单栏「系统」->「测试警报」测试警报功能")
    print("  - 点击菜单栏「系统」->「测试呼叫」测试呼叫功能")
    
    print("\n按 Ctrl+C 或关闭窗口退出系统")
    print("=" * 60)
    
    try:
        app.run()
    except KeyboardInterrupt:
        print("\n\n[系统] 收到中断信号，正在关闭...")
        task_scheduler.stop()
        data_collector.stop()
        alarm_manager.stop_all()
        print("[系统] 系统已安全关闭")


if __name__ == "__main__":
    main()

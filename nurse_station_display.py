import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from datetime import datetime
from typing import Dict, Optional, List
from threading import Thread, Event

from models import Patient, VitalSigns, Alarm, CallRecord, AlarmLevel, PatientStatus
from database import DatabaseManager
from data_collector import DataCollector
from alarm_system import AlarmManager
from call_system import CallSystem
from nursing_manager import NursingManager


class ColorScheme:
    BG_DARK = "#1a1a2e"
    BG_CARD = "#16213e"
    BG_HEADER = "#0f3460"
    TEXT_PRIMARY = "#ffffff"
    TEXT_SECONDARY = "#a0a0a0"
    ACCENT_BLUE = "#00d9ff"
    ACCENT_GREEN = "#00ff88"
    ACCENT_YELLOW = "#ffdd00"
    ACCENT_ORANGE = "#ff8800"
    ACCENT_RED = "#ff3366"
    ALARM_CRITICAL = "#ff0040"
    ALARM_HIGH = "#ff4400"
    ALARM_MEDIUM = "#ffaa00"
    ALARM_LOW = "#ffff00"
    
    STATUS_COLORS = {
        PatientStatus.STABLE: ACCENT_GREEN,
        PatientStatus.MONITORING: ACCENT_BLUE,
        PatientStatus.CRITICAL: ACCENT_ORANGE,
        PatientStatus.ALARM: ACCENT_RED
    }
    
    ALARM_LEVEL_COLORS = {
        AlarmLevel.CRITICAL: ALARM_CRITICAL,
        AlarmLevel.HIGH: ALARM_HIGH,
        AlarmLevel.MEDIUM: ALARM_MEDIUM,
        AlarmLevel.LOW: ALARM_LOW
    }


class PatientCard:
    def __init__(self, parent, patient: Patient, db_manager: DatabaseManager):
        self.patient = patient
        self.db_manager = db_manager
        self.frame = tk.Frame(parent, bg=ColorScheme.BG_CARD, relief="raised", bd=2)
        self.alarm_flash_state = False
        self.has_alarm = False
        self.has_call = False
        self._create_widgets()
    
    def _create_widgets(self):
        header_frame = tk.Frame(self.frame, bg=ColorScheme.BG_HEADER)
        header_frame.pack(fill="x", padx=5, pady=5)
        
        bed_label = tk.Label(
            header_frame,
            text=f"床位 {self.patient.bed_number}",
            font=("Arial", 14, "bold"),
            fg=ColorScheme.TEXT_PRIMARY,
            bg=ColorScheme.BG_HEADER
        )
        bed_label.pack(side="left", padx=5)
        
        self.status_label = tk.Label(
            header_frame,
            text=self.patient.status.value,
            font=("Arial", 10, "bold"),
            fg=ColorScheme.STATUS_COLORS.get(self.patient.status, ColorScheme.TEXT_PRIMARY),
            bg=ColorScheme.BG_HEADER
        )
        self.status_label.pack(side="right", padx=5)
        
        info_frame = tk.Frame(self.frame, bg=ColorScheme.BG_CARD)
        info_frame.pack(fill="x", padx=5, pady=2)
        
        name_label = tk.Label(
            info_frame,
            text=f"姓名: {self.patient.name}",
            font=("Arial", 11),
            fg=ColorScheme.TEXT_PRIMARY,
            bg=ColorScheme.BG_CARD
        )
        name_label.pack(anchor="w")
        
        age_label = tk.Label(
            info_frame,
            text=f"年龄: {self.patient.age}岁 性别: {self.patient.gender}",
            font=("Arial", 10),
            fg=ColorScheme.TEXT_SECONDARY,
            bg=ColorScheme.BG_CARD
        )
        age_label.pack(anchor="w")
        
        nurse_label = tk.Label(
            info_frame,
            text=f"责任护士: {self.patient.responsible_nurse}",
            font=("Arial", 10),
            fg=ColorScheme.TEXT_SECONDARY,
            bg=ColorScheme.BG_CARD
        )
        nurse_label.pack(anchor="w")
        
        self.vitals_frame = tk.Frame(self.frame, bg=ColorScheme.BG_CARD)
        self.vitals_frame.pack(fill="x", padx=5, pady=5)
        
        self.bp_label = self._create_vital_label("血压", "--/-- mmHg")
        self.hr_label = self._create_vital_label("心率", "-- bpm")
        self.spo2_label = self._create_vital_label("血氧", "-- %")
        self.temp_label = self._create_vital_label("体温", "-- °C")
        
        self.update_time_label = tk.Label(
            self.frame,
            text="最后更新: --:--:--",
            font=("Arial", 8),
            fg=ColorScheme.TEXT_SECONDARY,
            bg=ColorScheme.BG_CARD
        )
        self.update_time_label.pack(side="bottom", pady=2)
    
    def _create_vital_label(self, title: str, value: str) -> tk.Label:
        frame = tk.Frame(self.vitals_frame, bg=ColorScheme.BG_CARD)
        frame.pack(anchor="w", pady=1)
        
        title_label = tk.Label(
            frame,
            text=f"{title}:",
            font=("Arial", 10),
            fg=ColorScheme.TEXT_SECONDARY,
            bg=ColorScheme.BG_CARD
        )
        title_label.pack(side="left")
        
        value_label = tk.Label(
            frame,
            text=value,
            font=("Arial", 10, "bold"),
            fg=ColorScheme.TEXT_PRIMARY,
            bg=ColorScheme.BG_CARD
        )
        value_label.pack(side="left", padx=5)
        
        return value_label
    
    def update_vitals(self, vital_signs: Optional[VitalSigns]):
        if vital_signs:
            bp = f"{vital_signs.blood_pressure_systolic or '--'}/{vital_signs.blood_pressure_diastolic or '--'} mmHg"
            self.bp_label.config(text=bp)
            
            hr = f"{vital_signs.heart_rate or '--'} bpm"
            self.hr_label.config(text=hr)
            
            spo2 = f"{vital_signs.oxygen_saturation or '--'} %"
            self.spo2_label.config(text=spo2)
            
            temp = f"{vital_signs.temperature or '--'} °C"
            self.temp_label.config(text=temp)
            
            update_time = vital_signs.timestamp.strftime('%H:%M:%S')
            self.update_time_label.config(text=f"最后更新: {update_time}")
    
    def set_alarm(self, has_alarm: bool, alarms: List[Alarm] = None):
        self.has_alarm = has_alarm
        if has_alarm and alarms:
            highest_level = max(alarms, key=lambda a: list(AlarmLevel).index(a.alarm_level))
            color = ColorScheme.ALARM_LEVEL_COLORS.get(highest_level.alarm_level, ColorScheme.ACCENT_RED)
            self.frame.config(bg=color)
            self.status_label.config(text="警报", fg=ColorScheme.TEXT_PRIMARY)
        else:
            self.frame.config(bg=ColorScheme.BG_CARD)
            self.status_label.config(
                text=self.patient.status.value,
                fg=ColorScheme.STATUS_COLORS.get(self.patient.status, ColorScheme.TEXT_PRIMARY)
            )
    
    def set_call(self, has_call: bool):
        self.has_call = has_call
        if has_call:
            self.frame.config(relief="sunken", bd=4)
        else:
            self.frame.config(relief="raised", bd=2)


class NurseStationDisplay:
    def __init__(
        self,
        db_manager: DatabaseManager,
        data_collector: DataCollector,
        alarm_manager: AlarmManager,
        call_system: CallSystem,
        nursing_manager: NursingManager
    ):
        self.db_manager = db_manager
        self.data_collector = data_collector
        self.alarm_manager = alarm_manager
        self.call_system = call_system
        self.nursing_manager = nursing_manager
        
        self.root = tk.Tk()
        self.root.title("医院患者监护系统 - 护士站大屏")
        self.root.geometry("1400x900")
        self.root.configure(bg=ColorScheme.BG_DARK)
        
        self.patient_cards: Dict[str, PatientCard] = {}
        self.stop_event = Event()
        self.refresh_thread: Optional[Thread] = None
        
        self._create_menu_bar()
        self._create_main_layout()
        self._load_patients()
        
        self._start_refresh_loop()
        
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
    
    def _create_menu_bar(self):
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="刷新数据", command=self._manual_refresh)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self._on_close)
        
        system_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="系统", menu=system_menu)
        system_menu.add_command(label="测试警报", command=self._test_alarm)
        system_menu.add_command(label="测试呼叫", command=self._test_call)
        
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="关于", command=self._show_about)
    
    def _create_main_layout(self):
        header_frame = tk.Frame(self.root, bg=ColorScheme.BG_HEADER, height=60)
        header_frame.pack(fill="x")
        header_frame.pack_propagate(False)
        
        title_label = tk.Label(
            header_frame,
            text="🏥 医院患者监护系统",
            font=("Arial", 24, "bold"),
            fg=ColorScheme.TEXT_PRIMARY,
            bg=ColorScheme.BG_HEADER
        )
        title_label.pack(side="left", padx=20, pady=10)
        
        self.time_label = tk.Label(
            header_frame,
            text=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            font=("Arial", 16),
            fg=ColorScheme.ACCENT_BLUE,
            bg=ColorScheme.BG_HEADER
        )
        self.time_label.pack(side="right", padx=20, pady=10)
        
        self.status_bar = tk.Frame(self.root, bg=ColorScheme.BG_CARD, height=40)
        self.status_bar.pack(fill="x", side="bottom")
        self.status_bar.pack_propagate(False)
        
        self.alarm_status_label = tk.Label(
            self.status_bar,
            text="⚠ 活跃警报: 0",
            font=("Arial", 12, "bold"),
            fg=ColorScheme.TEXT_PRIMARY,
            bg=ColorScheme.BG_CARD
        )
        self.alarm_status_label.pack(side="left", padx=20, pady=5)
        
        self.call_status_label = tk.Label(
            self.status_bar,
            text="🔔 待处理呼叫: 0",
            font=("Arial", 12, "bold"),
            fg=ColorScheme.TEXT_PRIMARY,
            bg=ColorScheme.BG_CARD
        )
        self.call_status_label.pack(side="left", padx=20, pady=5)
        
        self.system_status_label = tk.Label(
            self.status_bar,
            text="🟢 系统运行正常",
            font=("Arial", 12),
            fg=ColorScheme.ACCENT_GREEN,
            bg=ColorScheme.BG_CARD
        )
        self.system_status_label.pack(side="right", padx=20, pady=5)
        
        main_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_paned.pack(fill="both", expand=True, padx=10, pady=10)
        
        left_frame = tk.Frame(main_paned, bg=ColorScheme.BG_DARK)
        main_paned.add(left_frame, weight=3)
        
        right_frame = tk.Frame(main_paned, bg=ColorScheme.BG_DARK)
        main_paned.add(right_frame, weight=1)
        
        self.canvas = tk.Canvas(left_frame, bg=ColorScheme.BG_DARK, highlightthickness=0)
        scrollbar = ttk.Scrollbar(left_frame, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg=ColorScheme.BG_DARK)
        
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        
        self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        self._create_right_panel(right_frame)
    
    def _create_right_panel(self, parent):
        notebook = ttk.Notebook(parent)
        notebook.pack(fill="both", expand=True)
        
        alarm_frame = tk.Frame(notebook, bg=ColorScheme.BG_CARD)
        notebook.add(alarm_frame, text="⚠ 警报管理")
        
        alarm_label = tk.Label(
            alarm_frame,
            text="活跃警报列表",
            font=("Arial", 14, "bold"),
            fg=ColorScheme.TEXT_PRIMARY,
            bg=ColorScheme.BG_CARD
        )
        alarm_label.pack(pady=10)
        
        alarm_columns = ("床位", "类型", "级别", "时间", "状态")
        self.alarm_tree = ttk.Treeview(alarm_frame, columns=alarm_columns, show="headings", height=10)
        
        for col in alarm_columns:
            self.alarm_tree.heading(col, text=col)
            self.alarm_tree.column(col, width=80)
        
        self.alarm_tree.pack(fill="both", expand=True, padx=5, pady=5)
        
        alarm_btn_frame = tk.Frame(alarm_frame, bg=ColorScheme.BG_CARD)
        alarm_btn_frame.pack(fill="x", pady=10)
        
        ack_alarm_btn = tk.Button(
            alarm_btn_frame,
            text="确认警报",
            command=self._acknowledge_selected_alarm,
            bg=ColorScheme.ACCENT_BLUE,
            fg=ColorScheme.TEXT_PRIMARY,
            font=("Arial", 10, "bold")
        )
        ack_alarm_btn.pack(side="left", padx=10)
        
        resolve_alarm_btn = tk.Button(
            alarm_btn_frame,
            text="解除警报",
            command=self._resolve_selected_alarm,
            bg=ColorScheme.ACCENT_GREEN,
            fg=ColorScheme.TEXT_PRIMARY,
            font=("Arial", 10, "bold")
        )
        resolve_alarm_btn.pack(side="left", padx=10)
        
        call_frame = tk.Frame(notebook, bg=ColorScheme.BG_CARD)
        notebook.add(call_frame, text="🔔 呼叫管理")
        
        call_label = tk.Label(
            call_frame,
            text="活跃呼叫列表",
            font=("Arial", 14, "bold"),
            fg=ColorScheme.TEXT_PRIMARY,
            bg=ColorScheme.BG_CARD
        )
        call_label.pack(pady=10)
        
        call_columns = ("床位", "患者", "时间", "状态")
        self.call_tree = ttk.Treeview(call_frame, columns=call_columns, show="headings", height=10)
        
        for col in call_columns:
            self.call_tree.heading(col, text=col)
            self.call_tree.column(col, width=100)
        
        self.call_tree.pack(fill="both", expand=True, padx=5, pady=5)
        
        call_btn_frame = tk.Frame(call_frame, bg=ColorScheme.BG_CARD)
        call_btn_frame.pack(fill="x", pady=10)
        
        ack_call_btn = tk.Button(
            call_btn_frame,
            text="确认呼叫",
            command=self._acknowledge_selected_call,
            bg=ColorScheme.ACCENT_BLUE,
            fg=ColorScheme.TEXT_PRIMARY,
            font=("Arial", 10, "bold")
        )
        ack_call_btn.pack(side="left", padx=10)
        
        resolve_call_btn = tk.Button(
            call_btn_frame,
            text="处理完成",
            command=self._resolve_selected_call,
            bg=ColorScheme.ACCENT_GREEN,
            fg=ColorScheme.TEXT_PRIMARY,
            font=("Arial", 10, "bold")
        )
        resolve_call_btn.pack(side="left", padx=10)
        
        log_frame = tk.Frame(notebook, bg=ColorScheme.BG_CARD)
        notebook.add(log_frame, text="📋 系统日志")
        
        log_label = tk.Label(
            log_frame,
            text="系统日志",
            font=("Arial", 14, "bold"),
            fg=ColorScheme.TEXT_PRIMARY,
            bg=ColorScheme.BG_CARD
        )
        log_label.pack(pady=10)
        
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            bg="#0d1117",
            fg="#c9d1d9",
            font=("Consolas", 10),
            wrap=tk.WORD
        )
        self.log_text.pack(fill="both", expand=True, padx=5, pady=5)
    
    def _load_patients(self):
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        
        self.patient_cards.clear()
        
        patients = self.db_manager.get_all_patients()
        
        for i, patient in enumerate(patients):
            row = i // 4
            col = i % 4
            
            card = PatientCard(self.scrollable_frame, patient, self.db_manager)
            card.frame.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
            
            self.patient_cards[patient.patient_id] = card
        
        for i in range(4):
            self.scrollable_frame.grid_columnconfigure(i, weight=1)
        
        self._log_message("已加载患者列表")
    
    def _start_refresh_loop(self):
        def refresh_loop():
            while not self.stop_event.is_set():
                try:
                    self.root.after(0, self._refresh_display)
                except Exception as e:
                    self._log_message(f"刷新错误: {e}")
                
                self.stop_event.wait(2.0)
        
        self.refresh_thread = Thread(target=refresh_loop, daemon=True)
        self.refresh_thread.start()
    
    def _refresh_display(self):
        self.time_label.config(text=datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        
        latest_vitals = self.data_collector.get_all_latest_vital_signs()
        
        for patient_id, card in self.patient_cards.items():
            if patient_id in latest_vitals:
                card.update_vitals(latest_vitals[patient_id])
        
        active_alarms = self.alarm_manager.get_active_alarms()
        
        for patient_id, card in self.patient_cards.items():
            patient_alarms = [a for a in active_alarms if a.patient_id == patient_id]
            card.set_alarm(len(patient_alarms) > 0, patient_alarms)
        
        active_calls = self.call_system.get_active_calls()
        
        for patient_id, card in self.patient_cards.items():
            patient_calls = [c for c in active_calls if c.patient_id == patient_id]
            card.set_call(len(patient_calls) > 0)
        
        self._update_alarm_list(active_alarms)
        self._update_call_list(active_calls)
        
        self.alarm_status_label.config(text=f"⚠ 活跃警报: {len(active_alarms)}")
        self.call_status_label.config(text=f"🔔 待处理呼叫: {len([c for c in active_calls if not c.acknowledged])}")
    
    def _update_alarm_list(self, alarms: List[Alarm]):
        for item in self.alarm_tree.get_children():
            self.alarm_tree.delete(item)
        
        for alarm in alarms:
            status = "已确认" if alarm.acknowledged else "未确认"
            self.alarm_tree.insert("", "end", values=(
                alarm.bed_number,
                alarm.alarm_type.value,
                alarm.alarm_level.value,
                alarm.timestamp.strftime('%H:%M:%S'),
                status
            ), iid=alarm.alarm_id)
    
    def _update_call_list(self, calls: List[CallRecord]):
        for item in self.call_tree.get_children():
            self.call_tree.delete(item)
        
        for call in calls:
            patient = self.db_manager.get_patient(call.patient_id)
            patient_name = patient.name if patient else "未知"
            status = "已确认" if call.acknowledged else "未确认"
            self.call_tree.insert("", "end", values=(
                call.bed_number,
                patient_name,
                call.timestamp.strftime('%H:%M:%S'),
                status
            ), iid=call.call_id)
    
    def _acknowledge_selected_alarm(self):
        selected = self.alarm_tree.selection()
        if not selected:
            messagebox.showwarning("警告", "请先选择一个警报")
            return
        
        alarm_id = selected[0]
        self.alarm_manager.acknowledge_alarm(alarm_id, "N001", "张护士")
        self._log_message(f"确认警报: {alarm_id}")
    
    def _resolve_selected_alarm(self):
        selected = self.alarm_tree.selection()
        if not selected:
            messagebox.showwarning("警告", "请先选择一个警报")
            return
        
        alarm_id = selected[0]
        self.alarm_manager.resolve_alarm(alarm_id, "N001", "张护士", "体征已恢复正常")
        self._log_message(f"解除警报: {alarm_id}")
    
    def _acknowledge_selected_call(self):
        selected = self.call_tree.selection()
        if not selected:
            messagebox.showwarning("警告", "请先选择一个呼叫")
            return
        
        call_id = selected[0]
        self.call_system.acknowledge_call(call_id, "N001", "张护士")
        self._log_message(f"确认呼叫: {call_id}")
    
    def _resolve_selected_call(self):
        selected = self.call_tree.selection()
        if not selected:
            messagebox.showwarning("警告", "请先选择一个呼叫")
            return
        
        call_id = selected[0]
        self.call_system.resolve_call(call_id, "N001", "张护士", "患者需求已处理")
        self._log_message(f"处理呼叫完成: {call_id}")
    
    def _manual_refresh(self):
        self._load_patients()
        self._log_message("手动刷新完成")
    
    def _test_alarm(self):
        patients = self.db_manager.get_all_patients()
        if patients:
            from models import VitalSigns
            import uuid
            
            patient = patients[0]
            abnormal_vitals = VitalSigns(
                record_id=str(uuid.uuid4()),
                patient_id=patient.patient_id,
                bed_number=patient.bed_number,
                timestamp=datetime.now(),
                blood_pressure_systolic=160.0,
                blood_pressure_diastolic=100.0,
                heart_rate=120.0,
                oxygen_saturation=92.0,
                temperature=38.8,
                source_device="test"
            )
            
            self.alarm_manager.process_vital_signs(abnormal_vitals)
            self._log_message(f"测试警报已触发: 床位 {patient.bed_number}")
    
    def _test_call(self):
        patients = self.db_manager.get_all_patients()
        if patients:
            patient = patients[0]
            self.call_system.trigger_call(patient.patient_id)
            self._log_message(f"测试呼叫已触发: 床位 {patient.bed_number}")
    
    def _show_about(self):
        messagebox.showinfo(
            "关于",
            "医院患者监护系统 v1.0\n\n"
            "功能特性:\n"
            "- 实时体征数据采集\n"
            "- 智能阈值警报\n"
            "- 床旁呼叫系统\n"
            "- 护理操作记录\n\n"
            "© 2024 医院信息系统"
        )
    
    def _log_message(self, message: str):
        timestamp = datetime.now().strftime('%H:%M:%S')
        log_entry = f"[{timestamp}] {message}\n"
        
        self.log_text.insert(tk.END, log_entry)
        self.log_text.see(tk.END)
    
    def _on_close(self):
        self.stop_event.set()
        
        if self.refresh_thread and self.refresh_thread.is_alive():
            self.refresh_thread.join(timeout=3.0)
        
        self.data_collector.stop()
        self.alarm_manager.stop_all()
        
        self.root.destroy()
    
    def run(self):
        self._log_message("系统启动")
        self.root.mainloop()

import uuid
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from queue import Queue
from threading import Thread, Event, Lock
from enum import Enum

from models import (
    NursingTask, TaskReminder,
    TaskStatus, TaskPriority
)


class NotificationType(Enum):
    LOCAL = "本地通知"
    EMAIL = "邮件通知"
    SMS = "短信通知"
    APP = "应用推送"


class TaskScheduler:
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self._lock = Lock()
        self._tasks: Dict[str, NursingTask] = {}
        self._reminders: Dict[str, TaskReminder] = {}
        self._stop_event = Event()
        self._scheduler_thread: Optional[Thread] = None
        self._reminder_callbacks: List[Callable] = []
        self._notification_queue = Queue()
        self._notification_thread: Optional[Thread] = None
        
        self._init_database_tables()
        self._start_notification_processor()
    
    def _init_database_tables(self):
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS nursing_tasks (
                    task_id TEXT PRIMARY KEY,
                    patient_id TEXT NOT NULL,
                    bed_number TEXT NOT NULL,
                    task_type TEXT NOT NULL,
                    task_name TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    scheduled_time TEXT NOT NULL,
                    actual_time TEXT,
                    assigned_nurse_id TEXT,
                    assigned_nurse_name TEXT,
                    executed_nurse_id TEXT,
                    executed_nurse_name TEXT,
                    status TEXT NOT NULL DEFAULT 'PENDING',
                    order_id TEXT,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS task_reminders (
                    reminder_id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    patient_id TEXT NOT NULL,
                    bed_number TEXT NOT NULL,
                    reminder_time TEXT NOT NULL,
                    reminder_type TEXT NOT NULL,
                    is_sent INTEGER NOT NULL DEFAULT 0,
                    sent_at TEXT,
                    acknowledged INTEGER NOT NULL DEFAULT 0,
                    acknowledged_by TEXT,
                    acknowledged_at TEXT,
                    notes TEXT,
                    FOREIGN KEY (task_id) REFERENCES nursing_tasks(task_id)
                )
            ''')
            
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_tasks_patient ON nursing_tasks(patient_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_tasks_status ON nursing_tasks(status)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_tasks_scheduled ON nursing_tasks(scheduled_time)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_reminders_task ON task_reminders(task_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_reminders_time ON task_reminders(reminder_time)')
            
            conn.commit()
    
    def _start_notification_processor(self):
        def process_notifications():
            while not self._stop_event.is_set():
                try:
                    notification = self._notification_queue.get(timeout=1)
                    self._process_notification(notification)
                    self._notification_queue.task_done()
                except Exception:
                    pass
        
        self._notification_thread = Thread(target=process_notifications, daemon=True)
        self._notification_thread.start()
    
    def _process_notification(self, notification: Dict[str, Any]):
        try:
            notif_type = notification.get('type')
            task = notification.get('task')
            reminder = notification.get('reminder')
            recipient = notification.get('recipient')
            
            if notif_type == NotificationType.LOCAL:
                self._send_local_notification(task, reminder)
            elif notif_type == NotificationType.EMAIL:
                self._send_email_notification(task, reminder, recipient)
            elif notif_type == NotificationType.SMS:
                self._send_sms_notification(task, reminder, recipient)
            elif notif_type == NotificationType.APP:
                self._send_app_notification(task, reminder, recipient)
        except Exception as e:
            print(f"[NOTIFICATION ERROR] 处理通知失败: {e}")
    
    def _send_local_notification(self, task: NursingTask, reminder: TaskReminder):
        patient = self.db_manager.get_patient(task.patient_id)
        patient_name = patient.name if patient else "未知"
        
        print(f"\n[LOCAL NOTIFICATION] 📢 任务提醒")
        print(f"  类型: {reminder.reminder_type}")
        print(f"  患者: {patient_name} (床位 {task.bed_number})")
        print(f"  任务: {task.task_name}")
        print(f"  计划时间: {task.scheduled_time.strftime('%Y-%m-%d %H:%M')}")
        print(f"  优先级: {task.priority.value}")
        print(f"  责任护士: {task.assigned_nurse_name or '未分配'}")
        
        try:
            if threading.current_thread() == threading.main_thread():
                import platform
                if platform.system() == 'Windows':
                    from win10toast import ToastNotifier
                    toaster = ToastNotifier()
                    toaster.show_toast(
                        "🏥 护理任务提醒",
                        f"{reminder.reminder_type}\n{patient_name} - {task.task_name}\n{task.scheduled_time.strftime('%H:%M')}",
                        duration=10,
                        icon_path=None
                    )
        except ImportError:
            print("[NOTIFICATION] win10toast 未安装，无法显示Windows通知")
        except Exception as e:
            print(f"[NOTIFICATION ERROR] 发送本地通知失败: {e}")
    
    def _send_email_notification(self, task: NursingTask, reminder: TaskReminder, recipient: str):
        print(f"[EMAIL NOTIFICATION] 📧 发送邮件提醒到: {recipient}")
        print(f"  任务: {task.task_name}")
        print(f"  患者: {task.bed_number}")
        print(f"  时间: {task.scheduled_time}")
        
    def _send_sms_notification(self, task: NursingTask, reminder: TaskReminder, recipient: str):
        print(f"[SMS NOTIFICATION] 📱 发送短信提醒到: {recipient}")
        print(f"  任务: {task.task_name}")
        print(f"  患者: {task.bed_number}")
        print(f"  时间: {task.scheduled_time}")
    
    def _send_app_notification(self, task: NursingTask, reminder: TaskReminder, recipient: str):
        print(f"[APP NOTIFICATION] 📲 发送应用推送提醒到: {recipient}")
        print(f"  任务: {task.task_name}")
        print(f"  患者: {task.bed_number}")
        print(f"  时间: {task.scheduled_time}")
    
    def add_task(
        self,
        patient_id: str,
        task_type: str,
        task_name: str,
        scheduled_time: datetime,
        priority: TaskPriority = TaskPriority.MEDIUM,
        assigned_nurse_id: Optional[str] = None,
        assigned_nurse_name: Optional[str] = None,
        order_id: Optional[str] = None,
        notes: str = ""
    ) -> Optional[NursingTask]:
        with self._lock:
            patient = self.db_manager.get_patient(patient_id)
            if not patient:
                print(f"[TASK SCHEDULER ERROR] 患者不存在: {patient_id}")
                return None
            
            task = NursingTask(
                task_id=str(uuid.uuid4()),
                patient_id=patient_id,
                bed_number=patient.bed_number,
                task_type=task_type,
                task_name=task_name,
                priority=priority,
                scheduled_time=scheduled_time,
                assigned_nurse_id=assigned_nurse_id,
                assigned_nurse_name=assigned_nurse_name,
                status=TaskStatus.PENDING,
                order_id=order_id,
                notes=notes
            )
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO nursing_tasks (
                        task_id, patient_id, bed_number, task_type, task_name, priority,
                        scheduled_time, actual_time, assigned_nurse_id, assigned_nurse_name,
                        executed_nurse_id, executed_nurse_name, status, order_id, notes, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    task.task_id, task.patient_id, task.bed_number,
                    task.task_type, task.task_name, task.priority.value,
                    task.scheduled_time.isoformat(),
                    task.actual_time.isoformat() if task.actual_time else None,
                    task.assigned_nurse_id, task.assigned_nurse_name,
                    task.executed_nurse_id, task.executed_nurse_name,
                    task.status.value, task.order_id, task.notes,
                    task.created_at.isoformat()
                ))
                conn.commit()
            
            self._tasks[task.task_id] = task
            
            self._create_reminders(task)
            
            print(f"[TASK SCHEDULER] 已创建任务:")
            print(f"  任务ID: {task.task_id}")
            print(f"  患者: {patient.name} (床位 {patient.bed_number})")
            print(f"  任务: {task_name}")
            print(f"  计划时间: {scheduled_time.strftime('%Y-%m-%d %H:%M')}")
            print(f"  优先级: {priority.value}")
            if assigned_nurse_name:
                print(f"  分配护士: {assigned_nurse_name}")
            
            return task
    
    def _create_reminders(self, task: NursingTask):
        reminder_configs = [
            ('提前24小时', timedelta(hours=24)),
            ('提前1小时', timedelta(hours=1)),
            ('提前30分钟', timedelta(minutes=30)),
            ('任务时间', timedelta(seconds=0)),
            ('超时15分钟', timedelta(minutes=-15))
        ]
        
        for reminder_type, delta in reminder_configs:
            reminder_time = task.scheduled_time - delta
            
            if reminder_time < datetime.now():
                continue
            
            reminder = TaskReminder(
                reminder_id=str(uuid.uuid4()),
                task_id=task.task_id,
                patient_id=task.patient_id,
                bed_number=task.bed_number,
                reminder_time=reminder_time,
                reminder_type=reminder_type
            )
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO task_reminders (
                        reminder_id, task_id, patient_id, bed_number, reminder_time,
                        reminder_type, is_sent, sent_at, acknowledged, acknowledged_by,
                        acknowledged_at, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    reminder.reminder_id, reminder.task_id, reminder.patient_id,
                    reminder.bed_number, reminder.reminder_time.isoformat(),
                    reminder.reminder_type,
                    1 if reminder.is_sent else 0,
                    reminder.sent_at.isoformat() if reminder.sent_at else None,
                    1 if reminder.acknowledged else 0,
                    reminder.acknowledged_by,
                    reminder.acknowledged_at.isoformat() if reminder.acknowledged_at else None,
                    reminder.notes
                ))
                conn.commit()
            
            self._reminders[reminder.reminder_id] = reminder
    
    def get_pending_tasks(self, nurse_id: Optional[str] = None) -> List[NursingTask]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            
            if nurse_id:
                cursor.execute('''
                    SELECT * FROM nursing_tasks 
                    WHERE status = ? AND assigned_nurse_id = ?
                    ORDER BY scheduled_time ASC
                ''', (TaskStatus.PENDING.value, nurse_id))
            else:
                cursor.execute('''
                    SELECT * FROM nursing_tasks 
                    WHERE status = ?
                    ORDER BY scheduled_time ASC
                ''', (TaskStatus.PENDING.value,))
            
            return [self._row_to_task(row) for row in cursor.fetchall()]
    
    def get_tasks_by_patient(self, patient_id: str) -> List[NursingTask]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM nursing_tasks 
                WHERE patient_id = ?
                ORDER BY scheduled_time DESC
            ''', (patient_id,))
            
            return [self._row_to_task(row) for row in cursor.fetchall()]
    
    def execute_task(
        self,
        task_id: str,
        nurse_id: str,
        nurse_name: str,
        notes: str = ""
    ) -> bool:
        with self._lock:
            task = self._get_task_by_id(task_id)
            if not task:
                print(f"[TASK SCHEDULER ERROR] 任务不存在: {task_id}")
                return False
            
            if task.status != TaskStatus.PENDING:
                print(f"[TASK SCHEDULER ERROR] 任务状态不正确: {task.status.value}")
                return False
            
            task.execute_task(nurse_id, nurse_name)
            
            if notes:
                task.notes = (task.notes or "") + f"\n{notes}"
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE nursing_tasks 
                    SET status = ?, actual_time = ?, executed_nurse_id = ?, executed_nurse_name = ?, notes = ?
                    WHERE task_id = ?
                ''', (
                    TaskStatus.COMPLETED.value,
                    task.actual_time.isoformat() if task.actual_time else None,
                    task.executed_nurse_id,
                    task.executed_nurse_name,
                    task.notes,
                    task_id
                ))
                conn.commit()
            
            print(f"[TASK SCHEDULER] 任务已执行:")
            print(f"  任务ID: {task_id}")
            print(f"  执行护士: {nurse_name}")
            print(f"  执行时间: {task.actual_time}")
            
            return True
    
    def cancel_task(self, task_id: str, cancelled_by: str, reason: str = "") -> bool:
        with self._lock:
            task = self._get_task_by_id(task_id)
            if not task:
                return False
            
            task.status = TaskStatus.CANCELLED
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE nursing_tasks 
                    SET status = ?, notes = COALESCE(notes, '') || ?
                    WHERE task_id = ?
                ''', (
                    TaskStatus.CANCELLED.value,
                    f"\n[已取消] 原因: {reason}, 取消人: {cancelled_by}, 时间: {datetime.now().isoformat()}",
                    task_id
                ))
                conn.commit()
            
            print(f"[TASK SCHEDULER] 任务已取消: {task_id}")
            return True
    
    def add_reminder_callback(self, callback: Callable):
        self._reminder_callbacks.append(callback)
    
    def start(self):
        if self._scheduler_thread and self._scheduler_thread.is_alive():
            return
        
        self._stop_event.clear()
        self._scheduler_thread = Thread(target=self._scheduler_loop, daemon=True)
        self._scheduler_thread.start()
        print("[TASK SCHEDULER] 任务调度器已启动")
    
    def stop(self):
        self._stop_event.set()
        if self._scheduler_thread and self._scheduler_thread.is_alive():
            self._scheduler_thread.join(timeout=2.0)
        print("[TASK SCHEDULER] 任务调度器已停止")
    
    def _scheduler_loop(self):
        while not self._stop_event.is_set():
            try:
                self._check_due_reminders()
                self._check_overdue_tasks()
            except Exception as e:
                print(f"[TASK SCHEDULER ERROR] 调度循环错误: {e}")
            
            self._stop_event.wait(30)
    
    def _check_due_reminders(self):
        now = datetime.now()
        
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM task_reminders 
                WHERE is_sent = 0 AND reminder_time <= ?
                ORDER BY reminder_time ASC
            ''', (now.isoformat(),))
            
            rows = cursor.fetchall()
        
        for row in rows:
            reminder = self._row_to_reminder(row)
            self._send_reminder(reminder)
    
    def _send_reminder(self, reminder: TaskReminder):
        with self._lock:
            task = self._get_task_by_id(reminder.task_id)
            if not task:
                return
            
            if task.status in [TaskStatus.COMPLETED, TaskStatus.CANCELLED]:
                return
            
            reminder.is_sent = True
            reminder.sent_at = datetime.now()
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE task_reminders 
                    SET is_sent = 1, sent_at = ?
                    WHERE reminder_id = ?
                ''', (reminder.sent_at.isoformat(), reminder.reminder_id))
                conn.commit()
            
            patient = self.db_manager.get_patient(reminder.patient_id)
            patient_name = patient.name if patient else "未知"
            
            print(f"[TASK REMINDER] 任务提醒:")
            print(f"  类型: {reminder.reminder_type}")
            print(f"  患者: {patient_name} (床位 {reminder.bed_number})")
            print(f"  任务: {task.task_name}")
            print(f"  计划时间: {task.scheduled_time.strftime('%Y-%m-%d %H:%M')}")
            print(f"  优先级: {task.priority.value}")
            
            for callback in self._reminder_callbacks:
                try:
                    callback(task, reminder)
                except Exception as e:
                    print(f"[TASK SCHEDULER ERROR] 回调执行错误: {e}")
            
            self._notification_queue.put({
                'type': NotificationType.LOCAL,
                'task': task,
                'reminder': reminder,
                'recipient': task.assigned_nurse_name
            })
            
            if task.assigned_nurse_name:
                self._notification_queue.put({
                    'type': NotificationType.APP,
                    'task': task,
                    'reminder': reminder,
                    'recipient': task.assigned_nurse_name
                })
    
    def _check_overdue_tasks(self):
        now = datetime.now()
        overdue_threshold = now - timedelta(minutes=15)
        
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM nursing_tasks 
                WHERE status = ? AND scheduled_time <= ?
            ''', (TaskStatus.PENDING.value, overdue_threshold.isoformat()))
            
            rows = cursor.fetchall()
        
        for row in rows:
            task = self._row_to_task(row)
            
            if task.status == TaskStatus.PENDING:
                task.status = TaskStatus.OVERDUE
                
                with self.db_manager.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute('''
                        UPDATE nursing_tasks 
                        SET status = ?
                        WHERE task_id = ?
                    ''', (TaskStatus.OVERDUE.value, task.task_id))
                    conn.commit()
                
                patient = self.db_manager.get_patient(task.patient_id)
                patient_name = patient.name if patient else "未知"
                
                print(f"[TASK OVERDUE] 任务已过期:")
                print(f"  任务ID: {task.task_id}")
                print(f"  患者: {patient_name} (床位 {task.bed_number})")
                print(f"  任务: {task.task_name}")
                print(f"  计划时间: {task.scheduled_time.strftime('%Y-%m-%d %H:%M')}")
                
                self._notification_queue.put({
                    'type': NotificationType.LOCAL,
                    'task': task,
                    'reminder': None,
                    'recipient': task.assigned_nurse_name
                })
    
    def acknowledge_reminder(
        self,
        reminder_id: str,
        nurse_id: str,
        nurse_name: str
    ) -> bool:
        with self._lock:
            reminder = self._get_reminder_by_id(reminder_id)
            if not reminder:
                return False
            
            reminder.acknowledged = True
            reminder.acknowledged_by = f"{nurse_id} ({nurse_name})"
            reminder.acknowledged_at = datetime.now()
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE task_reminders 
                    SET acknowledged = 1, acknowledged_by = ?, acknowledged_at = ?
                    WHERE reminder_id = ?
                ''', (
                    reminder.acknowledged_by,
                    reminder.acknowledged_at.isoformat(),
                    reminder_id
                ))
                conn.commit()
            
            print(f"[TASK REMINDER] 提醒已确认: {reminder_id} (由 {nurse_name})")
            return True
    
    def get_upcoming_tasks(self, hours: int = 24) -> List[Dict[str, Any]]:
        now = datetime.now()
        cutoff = now + timedelta(hours=hours)
        
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM nursing_tasks 
                WHERE status = ? AND scheduled_time >= ? AND scheduled_time <= ?
                ORDER BY scheduled_time ASC
            ''', (TaskStatus.PENDING.value, now.isoformat(), cutoff.isoformat()))
            
            tasks = []
            for row in cursor.fetchall():
                task = self._row_to_task(row)
                patient = self.db_manager.get_patient(task.patient_id)
                
                tasks.append({
                    'task_id': task.task_id,
                    'patient_name': patient.name if patient else "未知",
                    'bed_number': task.bed_number,
                    'task_name': task.task_name,
                    'task_type': task.task_type,
                    'priority': task.priority,
                    'scheduled_time': task.scheduled_time,
                    'time_until': task.scheduled_time - now,
                    'assigned_nurse': task.assigned_nurse_name
                })
            
            return tasks
    
    def _get_task_by_id(self, task_id: str) -> Optional[NursingTask]:
        if task_id in self._tasks:
            return self._tasks[task_id]
        
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM nursing_tasks WHERE task_id = ?', (task_id,))
            row = cursor.fetchone()
            
            if row:
                task = self._row_to_task(row)
                self._tasks[task_id] = task
                return task
        
        return None
    
    def _get_reminder_by_id(self, reminder_id: str) -> Optional[TaskReminder]:
        if reminder_id in self._reminders:
            return self._reminders[reminder_id]
        
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM task_reminders WHERE reminder_id = ?', (reminder_id,))
            row = cursor.fetchone()
            
            if row:
                reminder = self._row_to_reminder(row)
                self._reminders[reminder_id] = reminder
                return reminder
        
        return None
    
    def _row_to_task(self, row) -> NursingTask:
        return NursingTask(
            task_id=row['task_id'],
            patient_id=row['patient_id'],
            bed_number=row['bed_number'],
            task_type=row['task_type'],
            task_name=row['task_name'],
            priority=TaskPriority(row['priority']),
            scheduled_time=datetime.fromisoformat(row['scheduled_time']),
            actual_time=datetime.fromisoformat(row['actual_time']) if row['actual_time'] else None,
            assigned_nurse_id=row['assigned_nurse_id'],
            assigned_nurse_name=row['assigned_nurse_name'],
            executed_nurse_id=row['executed_nurse_id'],
            executed_nurse_name=row['executed_nurse_name'],
            status=TaskStatus(row['status']),
            order_id=row['order_id'],
            notes=row['notes'],
            created_at=datetime.fromisoformat(row['created_at'])
        )
    
    def _row_to_reminder(self, row) -> TaskReminder:
        return TaskReminder(
            reminder_id=row['reminder_id'],
            task_id=row['task_id'],
            patient_id=row['patient_id'],
            bed_number=row['bed_number'],
            reminder_time=datetime.fromisoformat(row['reminder_time']),
            reminder_type=row['reminder_type'],
            is_sent=bool(row['is_sent']),
            sent_at=datetime.fromisoformat(row['sent_at']) if row['sent_at'] else None,
            acknowledged=bool(row['acknowledged']),
            acknowledged_by=row['acknowledged_by'],
            acknowledged_at=datetime.fromisoformat(row['acknowledged_at']) if row['acknowledged_at'] else None,
            notes=row['notes']
        )

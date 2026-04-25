import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple, Set
from threading import Lock

from models import (
    FamilyMember, AccessAuthorization, AccessLog,
    AccessPermission
)


class FamilyAccessManager:
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self._lock = Lock()
        self._auth_cache: Dict[str, AccessAuthorization] = {}
        
        self._init_database_tables()
    
    def _init_database_tables(self):
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS family_members (
                    family_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    relation TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    patient_id TEXT NOT NULL,
                    wechat_openid TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS access_authorizations (
                    auth_id TEXT PRIMARY KEY,
                    patient_id TEXT NOT NULL,
                    family_id TEXT NOT NULL,
                    permissions TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    granted_by TEXT NOT NULL,
                    granted_at TEXT NOT NULL,
                    notes TEXT,
                    FOREIGN KEY (patient_id) REFERENCES patients(patient_id),
                    FOREIGN KEY (family_id) REFERENCES family_members(family_id)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS access_logs (
                    log_id TEXT PRIMARY KEY,
                    auth_id TEXT NOT NULL,
                    family_id TEXT NOT NULL,
                    patient_id TEXT NOT NULL,
                    access_time TEXT NOT NULL,
                    access_type TEXT NOT NULL,
                    details TEXT,
                    ip_address TEXT,
                    FOREIGN KEY (auth_id) REFERENCES access_authorizations(auth_id)
                )
            ''')
            
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_family_patient ON family_members(patient_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_auth_patient ON access_authorizations(patient_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_auth_family ON access_authorizations(family_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_logs_auth ON access_logs(auth_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_logs_time ON access_logs(access_time)')
            
            conn.commit()
    
    def register_family_member(
        self,
        patient_id: str,
        name: str,
        relation: str,
        phone: str,
        wechat_openid: Optional[str] = None
    ) -> Optional[FamilyMember]:
        with self._lock:
            patient = self.db_manager.get_patient(patient_id)
            if not patient:
                print(f"[FAMILY ACCESS ERROR] 患者不存在: {patient_id}")
                return None
            
            family_member = FamilyMember(
                family_id=str(uuid.uuid4()),
                name=name,
                relation=relation,
                phone=phone,
                patient_id=patient_id,
                wechat_openid=wechat_openid,
                created_at=datetime.now()
            )
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO family_members (
                        family_id, name, relation, phone, patient_id, wechat_openid, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    family_member.family_id,
                    family_member.name,
                    family_member.relation,
                    family_member.phone,
                    family_member.patient_id,
                    family_member.wechat_openid,
                    family_member.created_at.isoformat()
                ))
                conn.commit()
            
            print(f"[FAMILY ACCESS] 已注册家属: {name} (与患者 {patient.name} 的关系: {relation})")
            return family_member
    
    def get_family_members(self, patient_id: str) -> List[FamilyMember]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM family_members 
                WHERE patient_id = ?
                ORDER BY created_at DESC
            ''', (patient_id,))
            
            return [self._row_to_family_member(row) for row in cursor.fetchall()]
    
    def grant_access(
        self,
        patient_id: str,
        family_id: str,
        permissions: List[AccessPermission],
        granted_by: str,
        duration_hours: Optional[int] = None,
        notes: str = ""
    ) -> Optional[AccessAuthorization]:
        with self._lock:
            patient = self.db_manager.get_patient(patient_id)
            if not patient:
                print(f"[FAMILY ACCESS ERROR] 患者不存在: {patient_id}")
                return None
            
            family_member = self._get_family_member_by_id(family_id)
            if not family_member:
                print(f"[FAMILY ACCESS ERROR] 家属不存在: {family_id}")
                return None
            
            if family_member.patient_id != patient_id:
                print(f"[FAMILY ACCESS ERROR] 家属不属于该患者")
                return None
            
            start_time = datetime.now()
            end_time = None
            if duration_hours:
                end_time = start_time + timedelta(hours=duration_hours)
            
            authorization = AccessAuthorization(
                auth_id=str(uuid.uuid4()),
                patient_id=patient_id,
                family_id=family_id,
                permissions=permissions,
                start_time=start_time,
                end_time=end_time,
                is_active=True,
                granted_by=granted_by,
                granted_at=datetime.now(),
                notes=notes
            )
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO access_authorizations (
                        auth_id, patient_id, family_id, permissions, start_time,
                        end_time, is_active, granted_by, granted_at, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    authorization.auth_id,
                    authorization.patient_id,
                    authorization.family_id,
                    ','.join([p.name for p in authorization.permissions]),
                    authorization.start_time.isoformat(),
                    authorization.end_time.isoformat() if authorization.end_time else None,
                    1 if authorization.is_active else 0,
                    authorization.granted_by,
                    authorization.granted_at.isoformat(),
                    authorization.notes
                ))
                conn.commit()
            
            self._auth_cache[authorization.auth_id] = authorization
            
            perm_names = ', '.join([p.value for p in permissions])
            print(f"[FAMILY ACCESS] 已授予访问权限:")
            print(f"  家属: {family_member.name}")
            print(f"  患者: {patient.name}")
            print(f"  权限: {perm_names}")
            if duration_hours:
                print(f"  有效期: {duration_hours} 小时")
            else:
                print(f"  有效期: 永久")
            
            return authorization
    
    def revoke_access(self, auth_id: str, revoked_by: str, reason: str = "") -> bool:
        with self._lock:
            auth = self._get_authorization_by_id(auth_id)
            if not auth:
                print(f"[FAMILY ACCESS ERROR] 授权不存在: {auth_id}")
                return False
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE access_authorizations 
                    SET is_active = 0, notes = COALESCE(notes, '') || ?
                    WHERE auth_id = ?
                ''', (
                    f"\n[已撤销] 原因: {reason}, 撤销人: {revoked_by}, 时间: {datetime.now().isoformat()}",
                    auth_id
                ))
                conn.commit()
            
            if auth_id in self._auth_cache:
                del self._auth_cache[auth_id]
            
            print(f"[FAMILY ACCESS] 已撤销授权: {auth_id}")
            return True
    
    def validate_access(
        self,
        family_id: str,
        patient_id: str,
        requested_permission: AccessPermission
    ) -> Tuple[bool, str]:
        with self._lock:
            active_auths = self._get_active_authorizations(family_id, patient_id)
            
            if not active_auths:
                return False, "没有有效的访问授权"
            
            now = datetime.now()
            for auth in active_auths:
                if auth.end_time and auth.end_time < now:
                    continue
                
                if AccessPermission.ALL in auth.permissions:
                    return True, "授权验证通过（全部权限）"
                
                if requested_permission in auth.permissions:
                    return True, f"授权验证通过（{requested_permission.value}）"
            
            return False, f"没有 {requested_permission.value} 的权限"
    
    def can_view_vital_signs(self, family_id: str, patient_id: str) -> Tuple[bool, str]:
        return self.validate_access(family_id, patient_id, AccessPermission.VITAL_SIGNS)
    
    def can_view_nursing_records(self, family_id: str, patient_id: str) -> Tuple[bool, str]:
        return self.validate_access(family_id, patient_id, AccessPermission.NURSING_RECORDS)
    
    def can_receive_alerts(self, family_id: str, patient_id: str) -> Tuple[bool, str]:
        return self.validate_access(family_id, patient_id, AccessPermission.ALERTS)
    
    def has_all_permissions(self, family_id: str, patient_id: str) -> Tuple[bool, str]:
        return self.validate_access(family_id, patient_id, AccessPermission.ALL)
    
    def validate_multiple_permissions(
        self,
        family_id: str,
        patient_id: str,
        requested_permissions: List[AccessPermission]
    ) -> Dict[AccessPermission, Tuple[bool, str]]:
        results = {}
        for permission in requested_permissions:
            results[permission] = self.validate_access(family_id, patient_id, permission)
        return results
    
    def get_family_permissions(
        self,
        family_id: str,
        patient_id: str
    ) -> List[AccessPermission]:
        with self._lock:
            active_auths = self._get_active_authorizations(family_id, patient_id)
            
            if not active_auths:
                return []
            
            all_permissions = set()
            now = datetime.now()
            
            for auth in active_auths:
                if auth.end_time and auth.end_time < now:
                    continue
                
                if AccessPermission.ALL in auth.permissions:
                    return [AccessPermission.ALL]
                
                all_permissions.update(auth.permissions)
            
            return list(all_permissions)
    
    def validate_authorization(self, auth_id: str) -> Tuple[bool, str]:
        with self._lock:
            auth = self._get_authorization_by_id(auth_id)
            if not auth:
                return False, "授权不存在"
            
            if not auth.is_active:
                return False, "授权已被撤销"
            
            now = datetime.now()
            if auth.end_time and auth.end_time < now:
                return False, "授权已过期"
            
            if auth.start_time > now:
                return False, "授权尚未生效"
            
            return True, "授权有效"
    
    def log_access(
        self,
        auth_id: str,
        access_type: str,
        details: Optional[str] = None,
        ip_address: Optional[str] = None
    ) -> Optional[AccessLog]:
        with self._lock:
            auth = self._get_authorization_by_id(auth_id)
            if not auth:
                print(f"[FAMILY ACCESS ERROR] 授权不存在: {auth_id}")
                return None
            
            access_log = AccessLog(
                log_id=str(uuid.uuid4()),
                auth_id=auth_id,
                family_id=auth.family_id,
                patient_id=auth.patient_id,
                access_time=datetime.now(),
                access_type=access_type,
                details=details,
                ip_address=ip_address
            )
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO access_logs (
                        log_id, auth_id, family_id, patient_id, access_time,
                        access_type, details, ip_address
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    access_log.log_id,
                    access_log.auth_id,
                    access_log.family_id,
                    access_log.patient_id,
                    access_log.access_time.isoformat(),
                    access_log.access_type,
                    access_log.details,
                    access_log.ip_address
                ))
                conn.commit()
            
            print(f"[FAMILY ACCESS LOG] 访问记录:")
            print(f"  类型: {access_type}")
            print(f"  时间: {access_log.access_time}")
            if ip_address:
                print(f"  IP: {ip_address}")
            
            return access_log
    
    def get_access_logs(
        self,
        patient_id: str,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT al.*, fm.name as family_name
                FROM access_logs al
                JOIN family_members fm ON al.family_id = fm.family_id
                WHERE al.patient_id = ?
                ORDER BY al.access_time DESC
                LIMIT ?
            ''', (patient_id, limit))
            
            logs = []
            for row in cursor.fetchall():
                logs.append({
                    'log_id': row['log_id'],
                    'family_name': row['family_name'],
                    'access_time': datetime.fromisoformat(row['access_time']),
                    'access_type': row['access_type'],
                    'details': row['details'],
                    'ip_address': row['ip_address']
                })
            
            return logs
    
    def get_active_authorizations(self, patient_id: str) -> List[Dict[str, Any]]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT aa.*, fm.name as family_name
                FROM access_authorizations aa
                JOIN family_members fm ON aa.family_id = fm.family_id
                WHERE aa.patient_id = ? AND aa.is_active = 1
                ORDER BY aa.granted_at DESC
            ''', (patient_id,))
            
            auths = []
            for row in cursor.fetchall():
                permissions = []
                if row['permissions']:
                    perm_names = row['permissions'].split(',')
                    for perm_name in perm_names:
                        try:
                            permissions.append(AccessPermission[perm_name])
                        except KeyError:
                            pass
                
                auths.append({
                    'auth_id': row['auth_id'],
                    'family_name': row['family_name'],
                    'permissions': permissions,
                    'start_time': datetime.fromisoformat(row['start_time']),
                    'end_time': datetime.fromisoformat(row['end_time']) if row['end_time'] else None,
                    'granted_by': row['granted_by'],
                    'granted_at': datetime.fromisoformat(row['granted_at']),
                    'notes': row['notes']
                })
            
            return auths
    
    def get_family_by_phone(self, phone: str) -> Optional[FamilyMember]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM family_members WHERE phone = ?', (phone,))
            row = cursor.fetchone()
            
            if row:
                return self._row_to_family_member(row)
        
        return None
    
    def get_family_by_wechat(self, wechat_openid: str) -> Optional[FamilyMember]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM family_members WHERE wechat_openid = ?', (wechat_openid,))
            row = cursor.fetchone()
            
            if row:
                return self._row_to_family_member(row)
        
        return None
    
    def update_family_info(
        self,
        family_id: str,
        name: Optional[str] = None,
        relation: Optional[str] = None,
        phone: Optional[str] = None,
        wechat_openid: Optional[str] = None
    ) -> bool:
        with self._lock:
            family = self._get_family_member_by_id(family_id)
            if not family:
                return False
            
            updates = []
            values = []
            
            if name is not None:
                updates.append("name = ?")
                values.append(name)
            if relation is not None:
                updates.append("relation = ?")
                values.append(relation)
            if phone is not None:
                updates.append("phone = ?")
                values.append(phone)
            if wechat_openid is not None:
                updates.append("wechat_openid = ?")
                values.append(wechat_openid)
            
            if not updates:
                return True
            
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                sql = f"UPDATE family_members SET {', '.join(updates)} WHERE family_id = ?"
                values.append(family_id)
                cursor.execute(sql, values)
                conn.commit()
            
            print(f"[FAMILY ACCESS] 家属信息已更新: {family_id}")
            return True
    
    def _get_family_member_by_id(self, family_id: str) -> Optional[FamilyMember]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM family_members WHERE family_id = ?', (family_id,))
            row = cursor.fetchone()
            
            if row:
                return self._row_to_family_member(row)
        
        return None
    
    def _get_authorization_by_id(self, auth_id: str) -> Optional[AccessAuthorization]:
        if auth_id in self._auth_cache:
            return self._auth_cache[auth_id]
        
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM access_authorizations WHERE auth_id = ?', (auth_id,))
            row = cursor.fetchone()
            
            if row:
                auth = self._row_to_authorization(row)
                self._auth_cache[auth_id] = auth
                return auth
        
        return None
    
    def _get_active_authorizations(
        self,
        family_id: str,
        patient_id: str
    ) -> List[AccessAuthorization]:
        with self.db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM access_authorizations 
                WHERE family_id = ? AND patient_id = ? AND is_active = 1
                ORDER BY granted_at DESC
            ''', (family_id, patient_id))
            
            return [self._row_to_authorization(row) for row in cursor.fetchall()]
    
    def _row_to_family_member(self, row) -> FamilyMember:
        return FamilyMember(
            family_id=row['family_id'],
            name=row['name'],
            relation=row['relation'],
            phone=row['phone'],
            patient_id=row['patient_id'],
            wechat_openid=row['wechat_openid'],
            created_at=datetime.fromisoformat(row['created_at'])
        )
    
    def _row_to_authorization(self, row) -> AccessAuthorization:
        permissions = []
        if row['permissions']:
            perm_names = row['permissions'].split(',')
            for perm_name in perm_names:
                try:
                    permissions.append(AccessPermission[perm_name])
                except KeyError:
                    pass
        
        return AccessAuthorization(
            auth_id=row['auth_id'],
            patient_id=row['patient_id'],
            family_id=row['family_id'],
            permissions=permissions,
            start_time=datetime.fromisoformat(row['start_time']),
            end_time=datetime.fromisoformat(row['end_time']) if row['end_time'] else None,
            is_active=bool(row['is_active']),
            granted_by=row['granted_by'],
            granted_at=datetime.fromisoformat(row['granted_at']),
            notes=row['notes']
        )

# 系统配置文件

# 体征数据安全阈值配置
VITAL_SIGN_THRESHOLDS = {
    'blood_pressure_systolic': {
        'min': 90,
        'max': 140,
        'unit': 'mmHg'
    },
    'blood_pressure_diastolic': {
        'min': 60,
        'max': 90,
        'unit': 'mmHg'
    },
    'heart_rate': {
        'min': 60,
        'max': 100,
        'unit': 'bpm'
    },
    'oxygen_saturation': {
        'min': 95,
        'max': 100,
        'unit': '%'
    },
    'temperature': {
        'min': 36.0,
        'max': 37.5,
        'unit': '°C'
    }
}

# 警报配置
ALARM_CONFIG = {
    'sound_volume': 80,
    'flash_duration': 5,
    'flash_interval': 500,
    'repeat_interval': 10,
    'max_repeats': 5
}

# 数据采集配置
DATA_COLLECTION_CONFIG = {
    'sample_interval': 5,
    'retain_days': 30,
    'database_path': 'patient_data.db'
}

# 护理操作类型
NURSING_OPERATIONS = [
    '给药',
    '输液',
    '翻身',
    '测体温',
    '换尿布',
    '伤口护理',
    '病情观察',
    '其他'
]

# 警报级别
ALARM_LEVELS = {
    'low': '低级',
    'medium': '中级',
    'high': '高级',
    'critical': '危急'
}

# 界面显示配置
DISPLAY_CONFIG = {
    'refresh_interval': 1000,
    'alarm_flash_interval': 500,
    'max_patients_per_page': 8
}

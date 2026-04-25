from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Tuple
from collections import defaultdict

from models import VitalSigns, TrendChartData, Patient


class TrendChartManager:
    def __init__(self, db_manager):
        self.db_manager = db_manager
    
    def get_vital_signs_by_time_range(
        self, 
        patient_id: str, 
        start_time: datetime, 
        end_time: datetime
    ) -> List[VitalSigns]:
        all_vitals = self.db_manager.get_vital_signs_history(patient_id)
        
        filtered = [
            vs for vs in all_vitals 
            if start_time <= vs.timestamp <= end_time
        ]
        
        return sorted(filtered, key=lambda x: x.timestamp)
    
    def generate_trend_data(
        self,
        patient_id: str,
        hours: int = 24,
        end_time: Optional[datetime] = None
    ) -> TrendChartData:
        if end_time is None:
            end_time = datetime.now()
        
        start_time = end_time - timedelta(hours=hours)
        
        patient = self.db_manager.get_patient(patient_id)
        if not patient:
            return TrendChartData(
                patient_id=patient_id,
                patient_name="未知",
                bed_number="未知",
                start_time=start_time,
                end_time=end_time
            )
        
        vital_signs_list = self.get_vital_signs_by_time_range(patient_id, start_time, end_time)
        
        trend_data = TrendChartData(
            patient_id=patient_id,
            patient_name=patient.name,
            bed_number=patient.bed_number,
            start_time=start_time,
            end_time=end_time
        )
        
        for vs in vital_signs_list:
            trend_data.timestamps.append(vs.timestamp)
            trend_data.blood_pressure_systolic.append(vs.blood_pressure_systolic)
            trend_data.blood_pressure_diastolic.append(vs.blood_pressure_diastolic)
            trend_data.heart_rate.append(vs.heart_rate)
            trend_data.oxygen_saturation.append(vs.oxygen_saturation)
            trend_data.temperature.append(vs.temperature)
        
        trend_data.calculate_stats()
        self._calculate_data_coverage(trend_data, hours)
        
        return trend_data
    
    def _calculate_data_coverage(self, trend_data: TrendChartData, hours: int):
        total_time_range = trend_data.end_time - trend_data.start_time
        total_minutes = total_time_range.total_seconds() / 60
        
        if not trend_data.timestamps:
            coverage_percentage = 0
        else:
            time_gaps = []
            for i in range(1, len(trend_data.timestamps)):
                gap = trend_data.timestamps[i] - trend_data.timestamps[i-1]
                time_gaps.append(gap.total_seconds() / 60)
            
            total_data_time = 0
            for i, ts in enumerate(trend_data.timestamps):
                if i < len(trend_data.timestamps) - 1:
                    next_ts = trend_data.timestamps[i+1]
                    data_interval = (next_ts - ts).total_seconds() / 60
                    total_data_time += data_interval
                else:
                    end_gap = (trend_data.end_time - ts).total_seconds() / 60
                    total_data_time += end_gap
            
            coverage_percentage = (total_data_time / total_minutes) * 100
        
        trend_data.stats['data_coverage'] = {
            'percentage': round(coverage_percentage, 1),
            'total_time_range_hours': round(hours, 1),
            'data_points': len(trend_data.timestamps),
            'time_gaps_count': len(trend_data.timestamps) - 1 if trend_data.timestamps else 0
        }
    
    def generate_comparison_data(
        self,
        patient_id: str,
        hours_list: List[int] = [24, 48, 72]
    ) -> Dict[int, Dict[str, Any]]:
        result = {}
        
        for hours in hours_list:
            trend_data = self.generate_trend_data(patient_id, hours=hours)
            result[hours] = {
                'stats': trend_data.stats,
                'data_points': len(trend_data.timestamps),
                'start_time': trend_data.start_time,
                'end_time': trend_data.end_time
            }
        
        return result
    
    def get_abnormal_periods(
        self,
        patient_id: str,
        hours: int = 24
    ) -> List[Dict[str, Any]]:
        from config import VITAL_SIGN_THRESHOLDS
        from alarm_system import ConfigValidator
        
        thresholds = ConfigValidator.validate_thresholds(VITAL_SIGN_THRESHOLDS)
        trend_data = self.generate_trend_data(patient_id, hours=hours)
        
        abnormal_periods = []
        
        for i, ts in enumerate(trend_data.timestamps):
            abnormal_params = []
            
            if trend_data.blood_pressure_systolic[i] is not None:
                sys = trend_data.blood_pressure_systolic[i]
                threshold = thresholds.get('blood_pressure_systolic')
                if threshold and (sys < threshold['min'] or sys > threshold['max']):
                    abnormal_params.append({
                        'parameter': 'blood_pressure_systolic',
                        'value': sys,
                        'min': threshold['min'],
                        'max': threshold['max'],
                        'unit': threshold['unit']
                    })
            
            if trend_data.blood_pressure_diastolic[i] is not None:
                dia = trend_data.blood_pressure_diastolic[i]
                threshold = thresholds.get('blood_pressure_diastolic')
                if threshold and (dia < threshold['min'] or dia > threshold['max']):
                    abnormal_params.append({
                        'parameter': 'blood_pressure_diastolic',
                        'value': dia,
                        'min': threshold['min'],
                        'max': threshold['max'],
                        'unit': threshold['unit']
                    })
            
            if trend_data.heart_rate[i] is not None:
                hr = trend_data.heart_rate[i]
                threshold = thresholds.get('heart_rate')
                if threshold and (hr < threshold['min'] or hr > threshold['max']):
                    abnormal_params.append({
                        'parameter': 'heart_rate',
                        'value': hr,
                        'min': threshold['min'],
                        'max': threshold['max'],
                        'unit': threshold['unit']
                    })
            
            if trend_data.oxygen_saturation[i] is not None:
                spo2 = trend_data.oxygen_saturation[i]
                threshold = thresholds.get('oxygen_saturation')
                if threshold and (spo2 < threshold['min'] or spo2 > threshold['max']):
                    abnormal_params.append({
                        'parameter': 'oxygen_saturation',
                        'value': spo2,
                        'min': threshold['min'],
                        'max': threshold['max'],
                        'unit': threshold['unit']
                    })
            
            if trend_data.temperature[i] is not None:
                temp = trend_data.temperature[i]
                threshold = thresholds.get('temperature')
                if threshold and (temp < threshold['min'] or temp > threshold['max']):
                    abnormal_params.append({
                        'parameter': 'temperature',
                        'value': temp,
                        'min': threshold['min'],
                        'max': threshold['max'],
                        'unit': threshold['unit']
                    })
            
            if abnormal_params:
                abnormal_periods.append({
                    'timestamp': ts,
                    'abnormal_parameters': abnormal_params
                })
        
        return abnormal_periods
    
    def export_chart_data(
        self,
        patient_id: str,
        hours: int = 24,
        format_type: str = 'json'
    ) -> Any:
        trend_data = self.generate_trend_data(patient_id, hours=hours)
        
        if format_type == 'json':
            return {
                'patient_id': trend_data.patient_id,
                'patient_name': trend_data.patient_name,
                'bed_number': trend_data.bed_number,
                'time_range': {
                    'start': trend_data.start_time.isoformat(),
                    'end': trend_data.end_time.isoformat()
                },
                'data': [
                    {
                        'timestamp': ts.isoformat(),
                        'blood_pressure_systolic': trend_data.blood_pressure_systolic[i],
                        'blood_pressure_diastolic': trend_data.blood_pressure_diastolic[i],
                        'heart_rate': trend_data.heart_rate[i],
                        'oxygen_saturation': trend_data.oxygen_saturation[i],
                        'temperature': trend_data.temperature[i]
                    }
                    for i, ts in enumerate(trend_data.timestamps)
                ],
                'statistics': trend_data.stats
            }
        
        elif format_type == 'csv':
            lines = ['时间,收缩压,舒张压,心率,血氧饱和度,体温']
            for i, ts in enumerate(trend_data.timestamps):
                lines.append(
                    f"{ts.strftime('%Y-%m-%d %H:%M:%S')},"
                    f"{trend_data.blood_pressure_systolic[i] or ''},"
                    f"{trend_data.blood_pressure_diastolic[i] or ''},"
                    f"{trend_data.heart_rate[i] or ''},"
                    f"{trend_data.oxygen_saturation[i] or ''},"
                    f"{trend_data.temperature[i] or ''}"
                )
            return '\n'.join(lines)
        
        return None

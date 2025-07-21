#!/usr/bin/env python3
"""
Proper Home Assistant Energy Import
Creates proper hourly statistics that match HA format exactly
"""

import sqlite3
import csv
from datetime import datetime, timezone
from collections import defaultdict

def get_tariff(timestamp):
    """Classify timestamp into tariff period"""
    hour = datetime.fromtimestamp(timestamp).hour
    if 23 <= hour or hour < 8:  # 23:00-08:00
        return 'night'
    elif 17 <= hour < 19:       # 17:00-19:00
        return 'peak'
    else:                       # 08:00-17:00, 19:00-23:00
        return 'offpeak'

def get_csv_date_range(csv_file):
    """Get first and last timestamp from CSV"""
    with open(csv_file, 'r') as file:
        reader = csv.reader(file)
        first_row = next(reader)
        first_ts = int(first_row[0])
        
        last_ts = first_ts
        for row in reader:
            last_ts = int(row[0])
    
    return first_ts, last_ts

def clean_existing_data(db_path, sensor_ids, start_ts, end_ts):
    """Remove existing data in date range from both statistics tables"""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print(f"🧹 Cleaning data from {datetime.fromtimestamp(start_ts)} to {datetime.fromtimestamp(end_ts)}")
    
    for sensor_id in sensor_ids:
        cursor.execute("SELECT id FROM statistics_meta WHERE statistic_id = ?", (sensor_id,))
        result = cursor.fetchone()
        
        if result:
            metadata_id = result[0]
            
            # Delete from both tables
            cursor.execute("""
                DELETE FROM statistics 
                WHERE metadata_id = ? AND start_ts >= ? AND start_ts <= ?
            """, (metadata_id, start_ts, end_ts))
            long_deleted = cursor.rowcount
            
            cursor.execute("""
                DELETE FROM statistics_short_term 
                WHERE metadata_id = ? AND start_ts >= ? AND start_ts <= ?
            """, (metadata_id, start_ts, end_ts))
            short_deleted = cursor.rowcount
            
            print(f"  {sensor_id}: deleted {long_deleted} long-term, {short_deleted} short-term records")
    
    conn.commit()
    conn.close()

def import_with_proper_hours(db_path, consumption_csv, solar_csv):
    """Import with proper hourly granularity like Home Assistant expects"""
    
    # Get date ranges and clean
    cons_start, cons_end = get_csv_date_range(consumption_csv)
    solar_start, solar_end = get_csv_date_range(solar_csv)
    
    all_sensors = [
        'sensor.energy_grid_import_peak',
        'sensor.energy_grid_import_offpeak', 
        'sensor.energy_grid_import_night',
        'sensor.emporia_mainstogrid_1d'
    ]
    
    clean_existing_data(db_path, all_sensors, 
                       min(cons_start, solar_start), 
                       max(cons_end, solar_end))
    
    print()
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    def get_metadata_id(sensor_id):
        cursor.execute("SELECT id FROM statistics_meta WHERE statistic_id = ?", (sensor_id,))
        result = cursor.fetchone()
        if result:
            return result[0]
        cursor.execute("""
            INSERT INTO statistics_meta 
            (statistic_id, source, unit_of_measurement, has_mean, has_sum)
            VALUES (?, 'recorder', 'kWh', 0, 1)
        """, (sensor_id,))
        conn.commit()
        return cursor.lastrowid
    
    def get_base_sum(metadata_id, before_ts):
        cursor.execute("""
            SELECT sum FROM statistics 
            WHERE metadata_id = ? AND start_ts < ? AND sum IS NOT NULL
            ORDER BY start_ts DESC LIMIT 1
        """, (metadata_id, before_ts))
        
        result = cursor.fetchone()
        return result[0] if result else 0.0
    
    # Import consumption data
    print("📊 Importing consumption with hourly precision...")
    
    sensors = {
        'peak': 'sensor.energy_grid_import_peak',
        'offpeak': 'sensor.energy_grid_import_offpeak',
        'night': 'sensor.energy_grid_import_night'
    }
    
    metadata_ids = {}
    base_sums = {}
    
    for tariff, sensor_id in sensors.items():
        metadata_id = get_metadata_id(sensor_id)
        metadata_ids[tariff] = metadata_id
        base_sums[tariff] = get_base_sum(metadata_id, cons_start)
        print(f"  {tariff}: base sum = {base_sums[tariff]:.6f} kWh")
    
    # Process consumption CSV - group by tariff AND hour
    tariff_hourly_data = defaultdict(lambda: defaultdict(float))
    
    with open(consumption_csv, 'r') as file:
        for row in csv.reader(file):
            timestamp = int(row[0])
            value = float(row[1])
            tariff = get_tariff(timestamp)
            
            # Round to hour boundary
            hour_ts = (timestamp // 3600) * 3600
            tariff_hourly_data[tariff][hour_ts] += value
    
    # Get all hours across all tariffs for proper sequencing
    all_hours = set()
    for tariff_data in tariff_hourly_data.values():
        all_hours.update(tariff_data.keys())
    all_hours = sorted(all_hours)
    
    print(f"  Processing {len(all_hours)} hours from {datetime.fromtimestamp(min(all_hours))} to {datetime.fromtimestamp(max(all_hours))}")
    
    # Track running sums per tariff
    running_sums = base_sums.copy()
    
    # Insert hour by hour for each tariff
    for hour_ts in all_hours:
        hour_dt = datetime.fromtimestamp(hour_ts, tz=timezone.utc)
        start_time = hour_dt.strftime('%Y-%m-%d %H:%M:%S+00:00')
        
        for tariff, sensor_id in sensors.items():
            metadata_id = metadata_ids[tariff]
            
            # Add this hour's consumption to running sum
            hourly_consumption = tariff_hourly_data[tariff].get(hour_ts, 0.0)
            running_sums[tariff] += hourly_consumption
            
            # Insert into both tables
            # Long-term statistics
            cursor.execute("""
                INSERT INTO statistics
                (created, start, metadata_id, start_ts, sum, state)
                VALUES (?, ?, ?, ?, ?, 0.0)
            """, (start_time, start_time, metadata_id, hour_ts, running_sums[tariff]))
            
            # Short-term statistics (for recent data)
            cursor.execute("""
                INSERT INTO statistics_short_term
                (created, start, metadata_id, start_ts, sum, state)
                VALUES (?, ?, ?, ?, ?, 0.0)
            """, (start_time, start_time, metadata_id, hour_ts, running_sums[tariff]))
    
    print("  ✅ Consumption imported with hourly precision")
    for tariff in sensors.keys():
        added = running_sums[tariff] - base_sums[tariff]
        print(f"    {tariff}: +{added:.6f} kWh (total: {running_sums[tariff]:.6f} kWh)")
    
    print()
    
    # Import grid export data (energy sent back to grid)
    print("🔌 Importing grid export with hourly precision...")
    
    sensor_id = 'sensor.emporia_mainstogrid_1d'
    metadata_id = get_metadata_id(sensor_id)
    base_sum = get_base_sum(metadata_id, solar_start)
    
    print(f"  Grid export base sum: {base_sum:.6f} kWh")
    
    # Process grid export CSV
    export_hourly_data = defaultdict(float)
    
    with open(solar_csv, 'r') as file:
        for row in csv.reader(file):
            timestamp = int(row[0])
            value = float(row[1])
            
            hour_ts = (timestamp // 3600) * 3600
            export_hourly_data[hour_ts] += value
    
    export_hours = sorted(export_hourly_data.keys())
    print(f"  Processing {len(export_hours)} grid export hours")
    
    running_sum = base_sum
    
    for hour_ts in export_hours:
        hour_dt = datetime.fromtimestamp(hour_ts, tz=timezone.utc)
        start_time = hour_dt.strftime('%Y-%m-%d %H:%M:%S+00:00')
        
        hourly_export = export_hourly_data[hour_ts]
        running_sum += hourly_export
        
        # Insert into both tables
        cursor.execute("""
            INSERT INTO statistics
            (created, start, metadata_id, start_ts, sum, state)
            VALUES (?, ?, ?, ?, ?, 0.0)
        """, (start_time, start_time, metadata_id, hour_ts, running_sum))
        
        cursor.execute("""
            INSERT INTO statistics_short_term
            (created, start, metadata_id, start_ts, sum, state)
            VALUES (?, ?, ?, ?, ?, 0.0)
        """, (start_time, start_time, metadata_id, hour_ts, running_sum))
    
    added_export = running_sum - base_sum
    print(f"  ✅ Grid export imported: +{added_export:.6f} kWh (total: {running_sum:.6f} kWh)")
    
    conn.commit()
    conn.close()

def main():
    db_file = "home-assistant_v2.db"
    consumption_file = "elec_feed_in_tariff_1_high_resolution.csv"
    solar_file = "elec_feed_out_tariff_1_high_resolution.csv"
    
    print("🏠 Proper Home Assistant Energy Import")
    print("Creates hour-by-hour statistics matching HA format")
    print()
    
    import_with_proper_hours(db_file, consumption_file, solar_file)
    
    print()
    print("🎉 Proper import complete!")
    print("📊 Data imported:")
    print("   • Consumption → peak/offpeak/night sensors (by time)")
    print("   • Grid export → sensor.emporia_mainstogrid_1d")
    print("🔄 Restart Home Assistant to see hourly data")

if __name__ == "__main__":
    main()
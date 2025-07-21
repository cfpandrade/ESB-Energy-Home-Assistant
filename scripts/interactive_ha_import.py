#!/usr/bin/env python3
"""
Interactive Home Assistant Energy Import
Asks user for sensor configuration and tariff periods
"""

import sqlite3
import csv
import json
from datetime import datetime, timezone
from collections import defaultdict
from pathlib import Path

class InteractiveHAImporter:
    def __init__(self, db_path):
        self.db_path = db_path
        self.connection = None
        self.cursor = None
        self.tariff_config = []
        self.export_sensor = None
        self.date_filter = None
        
    def connect(self):
        """Connect to Home Assistant database"""
        try:
            self.connection = sqlite3.connect(self.db_path)
            self.cursor = self.connection.cursor()
            print(f"✅ Connected to HA database: {self.db_path}")
            return True
        except Exception as e:
            print(f"❌ Database connection failed: {e}")
            return False
    
    def load_config(self):
        """Load saved configuration if it exists"""
        config_file = Path("tariff_config.json")
        if config_file.exists():
            try:
                with open(config_file, 'r') as f:
                    config = json.load(f)
                    self.tariff_config = config.get('tariff_periods', [])
                    self.export_sensor = config.get('export_sensor', None)
                    self.date_filter = config.get('date_filter', None)
                print("📋 Loaded previous configuration")
                return True
            except Exception as e:
                print(f"⚠️ Could not load config: {e}")
        return False
    
    def save_config(self):
        """Save configuration for future use"""
        config = {
            'tariff_periods': self.tariff_config,
            'export_sensor': self.export_sensor,
            'date_filter': self.date_filter
        }
        try:
            with open("tariff_config.json", 'w') as f:
                json.dump(config, f, indent=2)
            print("💾 Configuration saved for future use")
        except Exception as e:
            print(f"⚠️ Could not save config: {e}")
    
    def configure_tariffs(self):
        """Interactive configuration of tariff periods"""
        print("\n🕐 TARIFF CONFIGURATION")
        print("=" * 40)
        
        # Load existing config
        if self.load_config() and self.tariff_config:
            print("\nCurrent configuration:")
            for i, period in enumerate(self.tariff_config, 1):
                print(f"  {i}. {period['name']}: {period['start_hour']:02d}:00-{period['end_hour']:02d}:00 → {period['sensor']}")
            if self.export_sensor:
                print(f"  Export: {self.export_sensor}")
            if self.date_filter:
                if self.date_filter['enabled']:
                    print(f"  Date range: {self.date_filter['start_date']} to {self.date_filter['end_date']}")
                    if self.date_filter.get('hour_range'):
                        hr = self.date_filter['hour_range']
                        print(f"  Hour range: {hr['start']:02d}:00 to {hr['end']:02d}:00")
                else:
                    print(f"  Date filter: disabled (import all data)")
            
            while True:
                use_existing = input("\nUse existing configuration? (y/n): ").lower().strip()
                if use_existing in ['y', 'yes']:
                    return
                elif use_existing in ['n', 'no']:
                    break
                else:
                    print("Please enter 'y' or 'n'")
        
        # Get number of tariff periods
        while True:
            try:
                num_periods = int(input("\nHow many tariff periods do you have? (e.g., 2, 3, 4): "))
                if 1 <= num_periods <= 10:
                    break
                else:
                    print("Please enter a number between 1 and 10")
            except ValueError:
                print("Please enter a valid number")
        
        self.tariff_config = []
        
        # Configure each period
        for i in range(num_periods):
            print(f"\n📋 PERIOD {i+1}/{num_periods}")
            print("-" * 20)
            
            # Get period name
            while True:
                name = input(f"Period name (e.g., 'peak', 'night', 'standard'): ").strip()
                if name:
                    break
                print("Please enter a period name")
            
            # Get start hour
            while True:
                try:
                    start_hour = int(input(f"Start hour (0-23): "))
                    if 0 <= start_hour <= 23:
                        break
                    else:
                        print("Please enter an hour between 0 and 23")
                except ValueError:
                    print("Please enter a valid hour number")
            
            # Get end hour
            while True:
                try:
                    end_hour = int(input(f"End hour (0-23): "))
                    if 0 <= end_hour <= 23:
                        break
                    else:
                        print("Please enter an hour between 0 and 23")
                except ValueError:
                    print("Please enter a valid hour number")
            
            # Get sensor name
            while True:
                sensor = input(f"Home Assistant sensor name (e.g., sensor.energy_grid_import_peak): ").strip()
                if sensor:
                    # Validate sensor format
                    if not sensor.startswith('sensor.'):
                        sensor = 'sensor.' + sensor
                    break
                print("Please enter a sensor name")
            
            self.tariff_config.append({
                'name': name,
                'start_hour': start_hour,
                'end_hour': end_hour,
                'sensor': sensor
            })
        
        # Configure export sensor
        print(f"\n🔌 GRID EXPORT CONFIGURATION")
        print("-" * 30)
        export_sensor = input("Grid export sensor name (leave empty if none): ").strip()
        if export_sensor:
            if not export_sensor.startswith('sensor.'):
                export_sensor = 'sensor.' + export_sensor
            self.export_sensor = export_sensor
        else:
            self.export_sensor = None
        
        # Configure date and time filtering
        self.configure_date_filter()
        
        # Show summary
        print(f"\n📋 CONFIGURATION SUMMARY")
        print("=" * 30)
        for period in self.tariff_config:
            time_range = f"{period['start_hour']:02d}:00-{period['end_hour']:02d}:00"
            print(f"  {period['name']}: {time_range} → {period['sensor']}")
        if self.export_sensor:
            print(f"  Export: {self.export_sensor}")
        
        # Show filter summary
        if self.date_filter and self.date_filter['enabled']:
            print(f"\n📅 FILTERS:")
            if self.date_filter.get('date_range'):
                dr = self.date_filter['date_range']
                print(f"  Date range: {dr['start_date']} to {dr['end_date']}")
            else:
                print(f"  Date range: All available dates")
            
            if self.date_filter.get('hour_range'):
                hr = self.date_filter['hour_range']
                print(f"  Hour range: {hr['start']:02d}:00 to {hr['end']:02d}:00")
            else:
                print(f"  Hour range: All hours (00:00-23:59)")
        else:
            print(f"\n📅 FILTERS: None (importing all data)")
        
        # Confirm configuration
        while True:
            confirm = input("\nIs this configuration correct? (y/n): ").lower().strip()
            if confirm in ['y', 'yes']:
                self.save_config()
                break
            elif confirm in ['n', 'no']:
                print("Please run the script again to reconfigure")
                exit(1)
            else:
                print("Please enter 'y' or 'n'")
    
    def configure_date_filter(self):
        """Configure date and time range filtering"""
        print(f"\n📅 DATE & TIME FILTERING")
        print("-" * 30)
        print("You can filter the data to import only specific date ranges and hours.")
        
        while True:
            enable_filter = input("Enable date/time filtering? (y/n): ").lower().strip()
            if enable_filter in ['y', 'yes']:
                break
            elif enable_filter in ['n', 'no']:
                self.date_filter = {'enabled': False}
                return
            else:
                print("Please enter 'y' or 'n'")
        
        # Get CSV date range to show available data
        consumption_file = "elec_feed_in_tariff_1_high_resolution.csv"
        if Path(consumption_file).exists():
            start_ts, end_ts = self.get_csv_date_range(consumption_file)
            start_date = datetime.fromtimestamp(start_ts).strftime('%d/%m/%Y')
            end_date = datetime.fromtimestamp(end_ts).strftime('%d/%m/%Y')
            print(f"Available data range: {start_date} to {end_date}")
        
        # Configure date range
        print("\nDATE RANGE:")
        while True:
            import_all = input("Import all available dates? (y/n): ").lower().strip()
            if import_all in ['y', 'yes']:
                date_range = None
                break
            elif import_all in ['n', 'no']:
                # Get start date
                while True:
                    start_date_str = input("Start date (DD/MM/YYYY): ").strip()
                    try:
                        start_date = datetime.strptime(start_date_str, '%d/%m/%Y')
                        break
                    except ValueError:
                        print("Invalid date format. Please use DD/MM/YYYY (e.g., 18/06/2024)")
                
                # Get end date
                while True:
                    end_date_str = input("End date (DD/MM/YYYY): ").strip()
                    try:
                        end_date = datetime.strptime(end_date_str, '%d/%m/%Y')
                        if end_date >= start_date:
                            break
                        else:
                            print("End date must be after start date")
                    except ValueError:
                        print("Invalid date format. Please use DD/MM/YYYY (e.g., 19/06/2024)")
                
                date_range = {
                    'start_date': start_date.strftime('%d/%m/%Y'),
                    'end_date': end_date.strftime('%d/%m/%Y'),
                    'start_timestamp': int(start_date.timestamp()),
                    'end_timestamp': int((end_date.replace(hour=23, minute=59, second=59)).timestamp())
                }
                break
            else:
                print("Please enter 'y' or 'n'")
        
        # Configure hour range
        print("\nHOUR RANGE:")
        while True:
            import_all_hours = input("Import all hours of the day? (y/n): ").lower().strip()
            if import_all_hours in ['y', 'yes']:
                hour_range = None
                break
            elif import_all_hours in ['n', 'no']:
                # Get start hour
                while True:
                    try:
                        start_hour = int(input("Start hour (0-23): "))
                        if 0 <= start_hour <= 23:
                            break
                        else:
                            print("Please enter an hour between 0 and 23")
                    except ValueError:
                        print("Please enter a valid hour number")
                
                # Get end hour
                while True:
                    try:
                        end_hour = int(input("End hour (0-23): "))
                        if 0 <= end_hour <= 23:
                            break
                        else:
                            print("Please enter an hour between 0 and 23")
                    except ValueError:
                        print("Please enter a valid hour number")
                
                hour_range = {
                    'start': start_hour,
                    'end': end_hour
                }
                break
            else:
                print("Please enter 'y' or 'n'")
        
        # Save filter configuration
        self.date_filter = {
            'enabled': True,
            'date_range': date_range,
            'hour_range': hour_range
        }
        
        # Show summary
        print(f"\n📋 FILTER SUMMARY:")
        if date_range:
            print(f"  Date range: {date_range['start_date']} to {date_range['end_date']}")
        else:
            print(f"  Date range: All available dates")
        
        if hour_range:
            print(f"  Hour range: {hour_range['start']:02d}:00 to {hour_range['end']:02d}:00")
        else:
            print(f"  Hour range: All hours (00:00-23:59)")
    
    def should_include_timestamp(self, timestamp):
        """Check if timestamp should be included based on filters"""
        if not self.date_filter or not self.date_filter['enabled']:
            return True
        
        dt = datetime.fromtimestamp(timestamp)
        
        # Check date range
        if self.date_filter.get('date_range'):
            date_range = self.date_filter['date_range']
            if timestamp < date_range['start_timestamp'] or timestamp > date_range['end_timestamp']:
                return False
        
        # Check hour range
        if self.date_filter.get('hour_range'):
            hour_range = self.date_filter['hour_range']
            hour = dt.hour
            
            # Handle hour range that crosses midnight
            if hour_range['start'] > hour_range['end']:
                if not (hour >= hour_range['start'] or hour <= hour_range['end']):
                    return False
            else:
                if not (hour_range['start'] <= hour <= hour_range['end']):
                    return False
        
        return True
    
    def get_tariff_from_timestamp(self, timestamp):
        """Classify timestamp into tariff period"""
        dt = datetime.fromtimestamp(timestamp)
        hour = dt.hour
        
        # Check each configured tariff period
        for period in self.tariff_config:
            start_hour = period['start_hour']
            end_hour = period['end_hour']
            
            # Handle period that crosses midnight (e.g., 23:00-08:00)
            if start_hour > end_hour:
                if hour >= start_hour or hour < end_hour:
                    return period['name']
            else:
                if start_hour <= hour < end_hour:
                    return period['name']
        
        # If no period matches, assign to first period as fallback
        if self.tariff_config:
            print(f"⚠️ Warning: Hour {hour} doesn't match any tariff period, using '{self.tariff_config[0]['name']}'")
            return self.tariff_config[0]['name']
        
        return 'unknown'
    
    def get_csv_date_range(self, csv_file):
        """Get first and last timestamp from CSV"""
        with open(csv_file, 'r') as file:
            reader = csv.reader(file)
            first_row = next(reader)
            first_ts = int(first_row[0])
            
            last_ts = first_ts
            for row in reader:
                last_ts = int(row[0])
        
        return first_ts, last_ts
    
    def clean_existing_data(self, start_ts, end_ts):
        """Remove existing data in date range from both statistics tables"""
        print(f"🧹 Cleaning data from {datetime.fromtimestamp(start_ts)} to {datetime.fromtimestamp(end_ts)}")
        
        # Get all configured sensor IDs
        all_sensors = [period['sensor'] for period in self.tariff_config]
        if self.export_sensor:
            all_sensors.append(self.export_sensor)
        
        for sensor_id in all_sensors:
            self.cursor.execute("SELECT id FROM statistics_meta WHERE statistic_id = ?", (sensor_id,))
            result = self.cursor.fetchone()
            
            if result:
                metadata_id = result[0]
                
                # Delete from both tables
                self.cursor.execute("""
                    DELETE FROM statistics 
                    WHERE metadata_id = ? AND start_ts >= ? AND start_ts <= ?
                """, (metadata_id, start_ts, end_ts))
                long_deleted = self.cursor.rowcount
                
                self.cursor.execute("""
                    DELETE FROM statistics_short_term 
                    WHERE metadata_id = ? AND start_ts >= ? AND start_ts <= ?
                """, (metadata_id, start_ts, end_ts))
                short_deleted = self.cursor.rowcount
                
                print(f"  {sensor_id}: deleted {long_deleted} long-term, {short_deleted} short-term records")
        
        self.connection.commit()
    
    def get_metadata_id(self, sensor_id):
        """Get or create metadata_id for a statistic"""
        self.cursor.execute("SELECT id FROM statistics_meta WHERE statistic_id = ?", (sensor_id,))
        result = self.cursor.fetchone()
        if result:
            return result[0]
        
        self.cursor.execute("""
            INSERT INTO statistics_meta 
            (statistic_id, source, unit_of_measurement, has_mean, has_sum)
            VALUES (?, 'recorder', 'kWh', 0, 1)
        """, (sensor_id,))
        self.connection.commit()
        return self.cursor.lastrowid
    
    def get_base_sum(self, metadata_id, before_ts):
        """Get the last cumulative sum for a sensor before the given timestamp"""
        self.cursor.execute("""
            SELECT sum FROM statistics 
            WHERE metadata_id = ? AND start_ts < ? AND sum IS NOT NULL
            ORDER BY start_ts DESC LIMIT 1
        """, (metadata_id, before_ts))
        
        result = self.cursor.fetchone()
        return result[0] if result else 0.0
    
    def import_with_configuration(self, consumption_csv, export_csv):
        """Import with user-configured sensors and tariffs"""
        
        # Get date ranges and clean
        cons_start, cons_end = self.get_csv_date_range(consumption_csv)
        export_start, export_end = self.get_csv_date_range(export_csv)
        
        self.clean_existing_data(min(cons_start, export_start), max(cons_end, export_end))
        
        print()
        
        # Import consumption data
        print("📊 Importing consumption with custom tariff configuration...")
        
        # Create sensor mapping
        sensor_mapping = {period['name']: period['sensor'] for period in self.tariff_config}
        
        metadata_ids = {}
        base_sums = {}
        
        for tariff_name, sensor_id in sensor_mapping.items():
            metadata_id = self.get_metadata_id(sensor_id)
            metadata_ids[tariff_name] = metadata_id
            base_sums[tariff_name] = self.get_base_sum(metadata_id, cons_start)
            print(f"  {tariff_name}: {sensor_id} (base sum: {base_sums[tariff_name]:.6f} kWh)")
        
        # Process consumption CSV - group by tariff AND hour
        tariff_hourly_data = defaultdict(lambda: defaultdict(float))
        
        with open(consumption_csv, 'r') as file:
            for row in csv.reader(file):
                timestamp = int(row[0])
                value = float(row[1])
                
                # Apply date/time filters
                if not self.should_include_timestamp(timestamp):
                    continue
                
                tariff = self.get_tariff_from_timestamp(timestamp)
                
                # Round to hour boundary
                hour_ts = (timestamp // 3600) * 3600
                tariff_hourly_data[tariff][hour_ts] += value
        
        # Get all hours across all tariffs for proper sequencing
        all_hours = set()
        for tariff_data in tariff_hourly_data.values():
            all_hours.update(tariff_data.keys())
        all_hours = sorted(all_hours)
        
        if all_hours:
            print(f"  Processing {len(all_hours)} hours from {datetime.fromtimestamp(min(all_hours))} to {datetime.fromtimestamp(max(all_hours))}")
            if self.date_filter and self.date_filter['enabled']:
                print(f"  📅 Applied date/time filters")
        else:
            print("  ⚠️ No data to process after applying filters")
        
        # Track running sums per tariff
        running_sums = base_sums.copy()
        
        # Insert hour by hour for each tariff
        for hour_ts in all_hours:
            hour_dt = datetime.fromtimestamp(hour_ts, tz=timezone.utc)
            start_time = hour_dt.strftime('%Y-%m-%d %H:%M:%S+00:00')
            
            for tariff_name, sensor_id in sensor_mapping.items():
                metadata_id = metadata_ids[tariff_name]
                
                # Add this hour's consumption to running sum
                hourly_consumption = tariff_hourly_data[tariff_name].get(hour_ts, 0.0)
                running_sums[tariff_name] += hourly_consumption
                
                # Insert into both tables
                self.cursor.execute("""
                    INSERT INTO statistics
                    (created, start, metadata_id, start_ts, sum, state)
                    VALUES (?, ?, ?, ?, ?, 0.0)
                """, (start_time, start_time, metadata_id, hour_ts, running_sums[tariff_name]))
                
                self.cursor.execute("""
                    INSERT INTO statistics_short_term
                    (created, start, metadata_id, start_ts, sum, state)
                    VALUES (?, ?, ?, ?, ?, 0.0)
                """, (start_time, start_time, metadata_id, hour_ts, running_sums[tariff_name]))
        
        print("  ✅ Consumption imported with hourly precision")
        for tariff_name in sensor_mapping.keys():
            added = running_sums[tariff_name] - base_sums[tariff_name]
            print(f"    {tariff_name}: +{added:.6f} kWh (total: {running_sums[tariff_name]:.6f} kWh)")
        
        # Import export data if configured
        if self.export_sensor:
            print()
            print("🔌 Importing grid export data...")
            
            metadata_id = self.get_metadata_id(self.export_sensor)
            base_sum = self.get_base_sum(metadata_id, export_start)
            
            print(f"  Export sensor: {self.export_sensor} (base sum: {base_sum:.6f} kWh)")
            
            # Process export CSV
            export_hourly_data = defaultdict(float)
            
            with open(export_csv, 'r') as file:
                for row in csv.reader(file):
                    timestamp = int(row[0])
                    value = float(row[1])
                    
                    # Apply date/time filters
                    if not self.should_include_timestamp(timestamp):
                        continue
                    
                    hour_ts = (timestamp // 3600) * 3600
                    export_hourly_data[hour_ts] += value
            
            export_hours = sorted(export_hourly_data.keys())
            print(f"  Processing {len(export_hours)} export hours")
            
            running_sum = base_sum
            
            for hour_ts in export_hours:
                hour_dt = datetime.fromtimestamp(hour_ts, tz=timezone.utc)
                start_time = hour_dt.strftime('%Y-%m-%d %H:%M:%S+00:00')
                
                hourly_export = export_hourly_data[hour_ts]
                running_sum += hourly_export
                
                # Insert into both tables
                self.cursor.execute("""
                    INSERT INTO statistics
                    (created, start, metadata_id, start_ts, sum, state)
                    VALUES (?, ?, ?, ?, ?, 0.0)
                """, (start_time, start_time, metadata_id, hour_ts, running_sum))
                
                self.cursor.execute("""
                    INSERT INTO statistics_short_term
                    (created, start, metadata_id, start_ts, sum, state)
                    VALUES (?, ?, ?, ?, ?, 0.0)
                """, (start_time, start_time, metadata_id, hour_ts, running_sum))
            
            added_export = running_sum - base_sum
            print(f"  ✅ Grid export imported: +{added_export:.6f} kWh (total: {running_sum:.6f} kWh)")
        else:
            print("\n⏭️  No grid export sensor configured, skipping export data")
        
        self.connection.commit()
    
    def close(self):
        """Close database connection"""
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()

def main():
    db_file = "home-assistant_v2.db"
    consumption_file = "elec_feed_in_tariff_1_high_resolution.csv"
    export_file = "elec_feed_out_tariff_1_high_resolution.csv"
    
    print("🏠 Interactive Home Assistant Energy Import")
    print("=" * 50)
    print("This script will help you configure your tariff periods and sensors")
    print()
    
    # Check if CSV files exist
    if not Path(consumption_file).exists():
        print(f"❌ Consumption file not found: {consumption_file}")
        exit(1)
    
    if not Path(export_file).exists():
        print(f"❌ Export file not found: {export_file}")
        exit(1)
    
    importer = InteractiveHAImporter(db_file)
    
    try:
        if not importer.connect():
            exit(1)
        
        # Configure tariffs interactively
        importer.configure_tariffs()
        
        print()
        print("🚀 Starting import process...")
        
        # Import with user configuration
        importer.import_with_configuration(consumption_file, export_file)
        
        print()
        print("🎉 Interactive import completed successfully!")
        print("📊 Data imported using your custom configuration")
        print("🔄 Restart Home Assistant to see the new data")
        
    except KeyboardInterrupt:
        print("\n⚠️ Import interrupted by user")
        exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        exit(1)
    finally:
        importer.close()

if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""
CSV Import Script for Home Assistant Energy Data
Imports CSV files into a unified table in SQLite or MariaDB.

Based on the original ImportData.py from:
https://github.com/patrickvorgers/Home-Assistant-Import-Energy-Data

Fixed version for ESB Ireland data import.
"""

import argparse
import sqlite3
import csv
import os
import glob
import importlib
import sys
from pathlib import Path
from datetime import datetime
from types import ModuleType
from typing import Optional

# Import mysql.connector only if needed
mysql: Optional[ModuleType]
try:
    mysql = importlib.import_module("mysql.connector")
except ImportError:
    mysql = None

class EnergyDataImporter:
    def __init__(self, db_type, **db_config):
        self.db_type = db_type.lower()
        self.db_config = db_config
        self.connection = None
        self.cursor = None
        
    def connect(self):
        """Establish database connection"""
        try:
            if self.db_type == 'sqlite':
                db_path = self.db_config.get('sqlite_db', 'home-assistant_v2.db')
                self.connection = sqlite3.connect(db_path)
                print(f"✅ Connected to SQLite database: {db_path}")
                
            elif self.db_type == 'mariadb':
                if mysql is None:
                    raise ImportError("mysql-connector-python is required for MariaDB. Install with: pip install mysql-connector-python")
                    
                self.connection = mysql.connect(
                    host=self.db_config.get('host', 'localhost'),
                    user=self.db_config.get('user'),
                    password=self.db_config.get('password', ''),
                    database=self.db_config.get('database')
                )
                print(f"✅ Connected to MariaDB database: {self.db_config.get('database')}")
                
            else:
                raise ValueError(f"Unsupported database type: {self.db_type}")
                
            self.cursor = self.connection.cursor()
            return True
            
        except Exception as e:
            print(f"❌ Database connection failed: {e}")
            return False
    
    def create_temp_table(self, recreate=True):
        """Create temporary import table"""
        table_name = "temp_import_data"
        
        if recreate:
            # Drop table if exists
            if self.db_type == 'sqlite':
                self.cursor.execute(f"DROP TABLE IF EXISTS {table_name}")
            else:  # mariadb
                self.cursor.execute(f"DROP TABLE IF EXISTS {table_name}")
        
        # Create table based on database type
        if self.db_type == 'sqlite':
            create_sql = f"""
            CREATE TABLE IF NOT EXISTS {table_name} (
                id TEXT,
                resolution TEXT,
                timestamp INTEGER,
                value REAL,
                filename TEXT,
                PRIMARY KEY (id, resolution, timestamp)
            )
            """
        else:  # mariadb
            create_sql = f"""
            CREATE TABLE IF NOT EXISTS {table_name} (
                id VARCHAR(255),
                resolution VARCHAR(10),
                timestamp BIGINT,
                value DECIMAL(15,6),
                filename VARCHAR(255),
                PRIMARY KEY (id, resolution, timestamp)
            )
            """
        
        self.cursor.execute(create_sql)
        self.connection.commit()
        print(f"✅ Created temporary table: {table_name}")
    
    def parse_filename(self, filename):
        """Extract sensor ID and resolution from filename"""
        # Remove path and extension
        base_name = Path(filename).stem
        
        # ESB Ireland specific mapping
        if 'feed_in' in base_name:
            sensor_id = 'elec_feed_in_tariff_1'
        elif 'feed_out' in base_name:
            sensor_id = 'elec_feed_out_tariff_1'
        elif 'solar' in base_name:
            sensor_id = 'elec_solar'
        elif 'gas' in base_name:
            sensor_id = 'gas'
        elif 'water' in base_name:
            sensor_id = 'water'
        else:
            # Fallback: try to extract from filename
            parts = base_name.split('_')
            sensor_id = '_'.join(parts[:-2]) if len(parts) >= 3 else base_name
        
        # Determine resolution
        resolution = 'HIGH' if 'high_resolution' in base_name else 'LOW'
        
        return sensor_id, resolution
    
    def import_csv_file(self, csv_file):
        """Import a single CSV file"""
        if not os.path.exists(csv_file):
            print(f"❌ File not found: {csv_file}")
            return False
        
        sensor_id, resolution = self.parse_filename(csv_file)
        filename = os.path.basename(csv_file)
        
        print(f"📄 Importing {filename} → ID: {sensor_id}, Resolution: {resolution}")
        
        data_rows = []
        line_count = 0
        error_count = 0
        
        try:
            with open(csv_file, 'r', encoding='utf-8') as file:
                csv_reader = csv.reader(file)
                
                # Check if this is ESB HDF format (5 columns with header)
                first_row = next(csv_reader, None)
                if first_row and len(first_row) == 5 and 'MPRN' in first_row:
                    print("   📊 Detected ESB HDF format, converting to CSV files...")
                    return self.process_esb_hdf_file(csv_file)
                
                # Reset file pointer for standard 2-column CSV processing
                file.seek(0)
                csv_reader = csv.reader(file)
                
                for line_num, row in enumerate(csv_reader, 1):
                    if len(row) != 2:
                        error_count += 1
                        if error_count <= 5:  # Only show first 5 errors
                            print(f"   ⚠️ Line {line_num}: Expected 2 columns, got {len(row)}")
                        continue
                    
                    try:
                        timestamp = int(row[0])
                        value = float(row[1])
                        data_rows.append((sensor_id, resolution, timestamp, value, filename))
                        line_count += 1
                        
                    except (ValueError, IndexError) as e:
                        error_count += 1
                        if error_count <= 5:
                            print(f"   ⚠️ Line {line_num}: Data error - {e}")
            
            if not data_rows:
                print(f"   ❌ No valid data found in {filename}")
                return False
            
            # Insert data in batches
            batch_size = 1000
            inserted = 0
            
            if self.db_type == 'sqlite':
                insert_sql = """
                INSERT OR REPLACE INTO temp_import_data 
                (id, resolution, timestamp, value, filename) 
                VALUES (?, ?, ?, ?, ?)
                """
            else:  # mariadb
                insert_sql = """
                INSERT INTO temp_import_data 
                (id, resolution, timestamp, value, filename) 
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE value = VALUES(value)
                """
            
            for i in range(0, len(data_rows), batch_size):
                batch = data_rows[i:i + batch_size]
                self.cursor.executemany(insert_sql, batch)
                inserted += len(batch)
                
                if inserted % 5000 == 0:
                    print(f"   📊 Inserted {inserted:,} / {len(data_rows):,} records...")
            
            self.connection.commit()
            
            print(f"   ✅ Successfully imported {line_count:,} records")
            if error_count > 0:
                print(f"   ⚠️ Skipped {error_count} invalid lines")
            
            return True
            
        except Exception as e:
            print(f"   ❌ Error importing {filename}: {e}")
            return False
    
    def process_esb_hdf_file(self, hdf_file):
        """Convert ESB HDF format to separate CSV files for import/export"""
        try:
            import_data = []
            export_data = []
            
            with open(hdf_file, 'r', encoding='utf-8') as file:
                csv_reader = csv.reader(file)
                next(csv_reader)  # Skip header
                
                for row in csv_reader:
                    if len(row) != 5:
                        continue
                    
                    mprn, meter_serial, read_value, read_type, read_date_time = row
                    
                    try:
                        value = float(read_value)
                        # Parse datetime: "19-07-2025 03:00"
                        dt = datetime.strptime(read_date_time, "%d-%m-%Y %H:%M")
                        timestamp = int(dt.timestamp())
                        
                        if "Active Import" in read_type:
                            import_data.append((timestamp, value))
                        elif "Active Export" in read_type:
                            export_data.append((timestamp, value))
                    
                    except (ValueError, TypeError):
                        continue
            
            # Sort by timestamp
            import_data.sort(key=lambda x: x[0])
            export_data.sort(key=lambda x: x[0])
            
            # Create output directory
            output_dir = '../output'
            os.makedirs(output_dir, exist_ok=True)
            
            # Write import CSV
            import_file = os.path.join(output_dir, 'elec_feed_in_tariff_1_high_resolution.csv')
            with open(import_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerows(import_data)
            
            # Write export CSV
            export_file = os.path.join(output_dir, 'elec_feed_out_tariff_1_high_resolution.csv')
            with open(export_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerows(export_data)
            
            print(f"   ✅ Created {import_file} with {len(import_data)} import records")
            print(f"   ✅ Created {export_file} with {len(export_data)} export records")
            
            return True
            
        except Exception as e:
            print(f"   ❌ Error processing ESB HDF file: {e}")
            return False
    
    def import_csv_files(self, csv_pattern):
        """Import multiple CSV files matching pattern"""
        csv_files = glob.glob(csv_pattern)
        
        if not csv_files:
            print(f"❌ No CSV files found matching pattern: {csv_pattern}")
            return False
        
        print(f"📁 Found {len(csv_files)} CSV files to import")
        
        success_count = 0
        for csv_file in sorted(csv_files):
            if self.import_csv_file(csv_file):
                success_count += 1
        
        print(f"\n📈 Import Summary: {success_count}/{len(csv_files)} files imported successfully")
        return success_count > 0
    
    def show_import_summary(self):
        """Show summary of imported data"""
        try:
            # Count records by sensor and resolution
            self.cursor.execute("""
                SELECT id, resolution, COUNT(*) as count, 
                       MIN(timestamp) as min_ts, MAX(timestamp) as max_ts
                FROM temp_import_data 
                GROUP BY id, resolution 
                ORDER BY id, resolution
            """)
            
            results = self.cursor.fetchall()
            
            if results:
                print("\n📊 IMPORT SUMMARY")
                print("=" * 80)
                print(f"{'Sensor ID':<25} {'Resolution':<10} {'Records':<10} {'Date Range'}")
                print("-" * 80)
                
                for row in results:
                    sensor_id, resolution, count, min_ts, max_ts = row
                    
                    # Convert timestamps to readable dates
                    from datetime import datetime
                    min_date = datetime.fromtimestamp(min_ts).strftime('%Y-%m-%d')
                    max_date = datetime.fromtimestamp(max_ts).strftime('%Y-%m-%d')
                    date_range = f"{min_date} to {max_date}"
                    
                    print(f"{sensor_id:<25} {resolution:<10} {count:<10,} {date_range}")
                
                # Total count
                self.cursor.execute("SELECT COUNT(*) FROM temp_import_data")
                total = self.cursor.fetchone()[0]
                print("-" * 80)
                print(f"{'TOTAL':<25} {'':<10} {total:<10,}")
            else:
                print("\n📊 No data imported")
                
        except Exception as e:
            print(f"❌ Error generating summary: {e}")
    
    def cleanup_backup(self):
        """Remove backup files if requested"""
        backup_pattern = "*.backup"
        backup_files = glob.glob(backup_pattern)
        
        if backup_files:
            for backup_file in backup_files:
                try:
                    os.remove(backup_file)
                    print(f"🗑️ Removed backup file: {backup_file}")
                except Exception as e:
                    print(f"❌ Failed to remove {backup_file}: {e}")
        else:
            print("ℹ️ No backup files found to clean up")
    
    def close(self):
        """Close database connection"""
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()

def main():
    parser = argparse.ArgumentParser(
        description='Import CSV energy data into Home Assistant database',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # SQLite (default Home Assistant)
  python ImportData.py --db-type sqlite --csv-file "*.csv"
  
  # SQLite with specific database file
  python ImportData.py --db-type sqlite --sqlite-db /config/home-assistant_v2.db --csv-file "elec_*.csv"
  
  # MariaDB
  python ImportData.py --db-type mariadb --user homeassistant --password mypass --database homeassistant --csv-file "*.csv"
  
  # Clean up backup files
  python ImportData.py --cleanup-backup
        """
    )
    
    # Database type
    parser.add_argument('--db-type', choices=['sqlite', 'mariadb'], default='sqlite',
                       help='Database type (default: sqlite)')
    
    # SQLite options
    parser.add_argument('--sqlite-db', default='home-assistant_v2.db',
                       help='SQLite database file (default: home-assistant_v2.db)')
    
    # MariaDB options
    parser.add_argument('--host', default='localhost',
                       help='MariaDB host (default: localhost)')
    parser.add_argument('--user', help='MariaDB username')
    parser.add_argument('--password', default='', help='MariaDB password')
    parser.add_argument('--database', help='MariaDB database name')
    
    # CSV options
    parser.add_argument('--csv-file', default='*.csv',
                       help='CSV file pattern (default: *.csv)')
    
    # Table options
    parser.add_argument('--no-recreate-table', action='store_true',
                       help="Don't recreate the temporary table")
    
    # Cleanup
    parser.add_argument('--cleanup-backup', action='store_true',
                       help='Remove backup files and exit')
    
    args = parser.parse_args()
    
    # Handle cleanup and exit
    if args.cleanup_backup:
        importer = EnergyDataImporter('sqlite')  # Dummy instance for cleanup
        importer.cleanup_backup()
        return
    
    # Validate MariaDB arguments
    if args.db_type == 'mariadb':
        if not args.user or not args.database:
            print("❌ MariaDB requires --user and --database arguments")
            sys.exit(1)
    
    print("🔌 Home Assistant Energy Data Importer")
    print("=" * 50)
    
    # Create importer instance
    db_config = {
        'sqlite_db': args.sqlite_db,
        'host': args.host,
        'user': args.user,
        'password': args.password,
        'database': args.database
    }
    
    importer = EnergyDataImporter(args.db_type, **db_config)
    
    try:
        # Connect to database
        if not importer.connect():
            sys.exit(1)
        
        # Create temporary table
        importer.create_temp_table(recreate=not args.no_recreate_table)
        
        # Import CSV files
        if not importer.import_csv_files(args.csv_file):
            sys.exit(1)
        
        # Show summary
        importer.show_import_summary()
        
        print("\n🎉 Import completed successfully!")
        print("\n📋 Next steps:")
        print("1. Execute the SQL import script for your database type")
        print("2. Restart Home Assistant")
        print("3. Configure Energy Dashboard")
        
    except KeyboardInterrupt:
        print("\n⚠️ Import interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        sys.exit(1)
    finally:
        importer.close()

if __name__ == "__main__":
    main()

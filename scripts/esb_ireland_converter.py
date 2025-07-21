#!/usr/bin/env python3
"""
ESB Networks Ireland Data Converter for Home Assistant Energy Import
Converts ESB HDF energy data format to Home Assistant compatible CSV files

Based on the generic TemplateDataPrepare.py from:
https://github.com/patrickvorgers/Home-Assistant-Import-Energy-Data

Author: Adapted for ESB Networks Ireland HDF format
"""

import pandas as pd
import numpy as np
from datetime import datetime
import os
import sys
import argparse

class ESBIrelandConverter:
    def __init__(self, input_file, output_dir="./", debug=False):
        self.input_file = input_file
        self.output_dir = output_dir
        self.debug = debug
        self.data = None
        
    def log(self, message):
        """Simple logging function"""
        if self.debug:
            print(f"[DEBUG] {message}")
        
    def load_data(self):
        """Load and validate ESB HDF CSV file"""
        try:
            print(f"📂 Loading ESB data file: {self.input_file}")
            
            # Load CSV with proper encoding
            self.data = pd.read_csv(self.input_file, encoding='utf-8')
            
            print(f"✅ File loaded successfully: {len(self.data)} records")
            
            # Validate expected columns
            expected_columns = ['MPRN', 'Meter Serial Number', 'Read Value', 'Read Type', 'Read Date and End Time']
            missing_columns = [col for col in expected_columns if col not in self.data.columns]
            
            if missing_columns:
                raise ValueError(f"Missing expected columns: {missing_columns}")
                
            self.log(f"Columns validated: {list(self.data.columns)}")
            return True
            
        except Exception as e:
            print(f"❌ Error loading file: {e}")
            return False
    
    def convert_date_to_unix(self, date_str):
        """
        Convert ESB date format 'dd-mm-yyyy hh:mm' to Unix timestamp
        """
        try:
            # Parse ESB date format
            dt = datetime.strptime(date_str, '%d-%m-%Y %H:%M')
            return int(dt.timestamp())
        except Exception as e:
            self.log(f"Error converting date '{date_str}': {e}")
            return None
    
    def process_data(self):
        """Process and filter ESB data"""
        if self.data is None:
            print("❌ No data loaded. Call load_data() first.")
            return False
            
        print("🔄 Processing ESB energy data...")
        
        # Convert dates to Unix timestamps
        self.data['unix_timestamp'] = self.data['Read Date and End Time'].apply(self.convert_date_to_unix)
        
        # Remove invalid timestamps
        initial_count = len(self.data)
        self.data = self.data.dropna(subset=['unix_timestamp'])
        filtered_count = len(self.data)
        
        if initial_count != filtered_count:
            print(f"⚠️  Removed {initial_count - filtered_count} records with invalid dates")
        
        # Analyze data types
        read_types = self.data['Read Type'].unique()
        print(f"📊 Found read types: {list(read_types)}")
        
        # Count by type
        type_counts = self.data['Read Type'].value_counts()
        for read_type, count in type_counts.items():
            print(f"   - {read_type}: {count:,} records")
        
        # Sort by timestamp for correct chronological order
        self.data = self.data.sort_values('unix_timestamp')
        
        print(f"✅ Data processed: {len(self.data)} valid records")
        
        # Show date range
        first_date = self.data['Read Date and End Time'].iloc[0]
        last_date = self.data['Read Date and End Time'].iloc[-1]
        print(f"📅 Date range: {first_date} to {last_date}")
        
        return True
    
    def generate_csv_files(self):
        """Generate Home Assistant compatible CSV files"""
        if self.data is None:
            print("❌ No processed data available")
            return False
            
        print("📄 Generating Home Assistant CSV files...")
        
        # Create output directory if it doesn't exist
        os.makedirs(self.output_dir, exist_ok=True)
        
        files_created = []
        
        # Process different read types
        read_type_mapping = {
            'Active Import Interval (kWh)': 'elec_feed_in_tariff_1_high_resolution.csv',
            'Active Export Interval (kWh)': 'elec_feed_out_tariff_1_high_resolution.csv'
        }
        
        for read_type, filename in read_type_mapping.items():
            # Filter data for this read type
            filtered_data = self.data[self.data['Read Type'] == read_type].copy()
            
            if len(filtered_data) == 0:
                print(f"⚠️  No data found for {read_type}")
                continue
                
            # Create file path
            file_path = os.path.join(self.output_dir, filename)
            
            # Write CSV in Home Assistant format: timestamp,value
            with open(file_path, 'w', newline='') as f:
                for _, row in filtered_data.iterrows():
                    timestamp = int(row['unix_timestamp'])
                    value = row['Read Value']
                    f.write(f"{timestamp},{value}\n")
            
            files_created.append(filename)
            print(f"✅ Created: {filename} ({len(filtered_data):,} records)")
            
            # Show sample of the file
            print(f"   Sample data from {filename}:")
            with open(file_path, 'r') as f:
                sample_lines = f.readlines()[:3]
                for line in sample_lines:
                    print(f"     {line.strip()}")
        
        return files_created
    
    def generate_statistics(self):
        """Generate conversion statistics"""
        if self.data is None:
            return
            
        print("\n📈 CONVERSION STATISTICS")
        print("=" * 50)
        
        # Overall stats
        total_records = len(self.data)
        date_range = (
            self.data['Read Date and End Time'].min(),
            self.data['Read Date and End Time'].max()
        )
        
        print(f"Total records processed: {total_records:,}")
        print(f"Date range: {date_range[0]} to {date_range[1]}")
        
        # By read type
        for read_type in self.data['Read Type'].unique():
            type_data = self.data[self.data['Read Type'] == read_type]
            total_value = type_data['Read Value'].sum()
            avg_value = type_data['Read Value'].mean()
            
            print(f"\n{read_type}:")
            print(f"  - Records: {len(type_data):,}")
            print(f"  - Total: {total_value:.2f} kWh")
            print(f"  - Average: {avg_value:.4f} kWh per reading")
        
        # Data quality
        zero_values = len(self.data[self.data['Read Value'] == 0])
        print(f"\nData Quality:")
        print(f"  - Zero values: {zero_values:,} ({zero_values/total_records*100:.1f}%)")
        
        # Temporal analysis
        time_diff = self.data['unix_timestamp'].diff().dropna()
        common_interval = time_diff.mode().iloc[0] if len(time_diff) > 0 else 0
        print(f"  - Most common interval: {common_interval/60:.0f} minutes")

def main():
    parser = argparse.ArgumentParser(
        description='Convert ESB Networks Ireland HDF data to Home Assistant format'
    )
    parser.add_argument('input_file', help='Input ESB HDF CSV file')
    parser.add_argument('-o', '--output', default='./', help='Output directory (default: current)')
    parser.add_argument('-d', '--debug', action='store_true', help='Enable debug output')
    
    args = parser.parse_args()
    
    # Validate input file
    if not os.path.exists(args.input_file):
        print(f"❌ Input file not found: {args.input_file}")
        sys.exit(1)
    
    print("🇮🇪 ESB Networks Ireland → Home Assistant Converter")
    print("=" * 60)
    
    # Initialize converter
    converter = ESBIrelandConverter(
        input_file=args.input_file,
        output_dir=args.output,
        debug=args.debug
    )
    
    # Process data
    if not converter.load_data():
        sys.exit(1)
        
    if not converter.process_data():
        sys.exit(1)
    
    # Generate output files
    files_created = converter.generate_csv_files()
    
    if not files_created:
        print("❌ No output files were created")
        sys.exit(1)
    
    # Show statistics
    converter.generate_statistics()
    
    # Final instructions
    print("\n🎉 CONVERSION COMPLETED SUCCESSFULLY!")
    print("=" * 60)
    print("📋 Next steps:")
    print("1. Copy the generated CSV files to your Home Assistant Import project directory")
    print("2. Run: python ImportData.py")
    print("3. Execute the appropriate SQL script for your database")
    print("4. Restart Home Assistant and configure Energy Dashboard")
    print("\n⚠️  IMPORTANT: Backup your Home Assistant database before importing!")
    print(f"\n📁 Output files created in: {os.path.abspath(args.output)}")
    for filename in files_created:
        print(f"   - {filename}")

if __name__ == "__main__":
    # If no command line arguments, use default file for testing
    if len(sys.argv) == 1:
        # Default for interactive testing
        input_file = "HDF_calckWh_10308193595_20072025.csv"
        if os.path.exists(input_file):
            converter = ESBIrelandConverter(input_file, debug=True)
            if converter.load_data() and converter.process_data():
                converter.generate_csv_files()
                converter.generate_statistics()
        else:
            print("Usage: python esb_ireland_converter.py input_file.csv [-o output_dir] [-d]")
    else:
        main()

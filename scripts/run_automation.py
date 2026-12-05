#!/usr/bin/env python3
"""
Home Assistant Energy Data Automation
Automates the complete process from ESB HDF file to HA database import
"""

import os
import sys
import subprocess
import shlex
import shutil
from pathlib import Path

def run_command(cmd, description):
    """Run a command and handle errors"""
    print(f"🔄 {description}...")
    try:
        result = subprocess.run(shlex.split(cmd), check=True, capture_output=True, text=True)
        if result.stdout:
            print(f"   {result.stdout.strip()}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error: {e}")
        if e.stdout:
            print(f"   stdout: {e.stdout}")
        if e.stderr:
            print(f"   stderr: {e.stderr}")
        return False

def check_files():
    """Check if required files exist"""
    required_files = {
        '../input/HDF.csv': 'ESB HDF data file',
        '../backup/home-assistant_v2_original.db': 'Original HA database backup',
        'ImportData.py': 'ESB data converter script',
        'interactive_ha_import.py': 'Interactive HA database import script'
    }
    
    missing_files = []
    for file_path, description in required_files.items():
        if not Path(file_path).exists():
            missing_files.append(f"  ❌ {file_path} ({description})")
        else:
            print(f"  ✅ {file_path}")
    
    if missing_files:
        print("❌ Missing required files:")
        for file in missing_files:
            print(file)
        return False
    
    return True

def backup_database():
    """Create backup of current database"""
    if Path('../backup/home-assistant_v2_current.db').exists():
        print("🗄️ Removing old current backup...")
        Path('../backup/home-assistant_v2_current.db').unlink()
    
    if Path('home-assistant_v2.db').exists():
        print("💾 Backing up current database...")
        shutil.copy2('home-assistant_v2.db', '../backup/home-assistant_v2_current.db')
    
    print("📋 Restoring original database...")
    shutil.copy2('../backup/home-assistant_v2_original.db', 'home-assistant_v2.db')

def main():
    print("🏠 Home Assistant Energy Data Automation")
    print("=" * 50)
    
    # Change to scripts directory
    script_dir = Path(__file__).parent
    os.chdir(script_dir)
    
    print("📁 Checking required files...")
    if not check_files():
        sys.exit(1)
    
    print("\n💾 Database management...")
    backup_database()
    
    print("\n🔄 Step 1: Convert ESB HDF data to CSV files...")
    if not run_command("python3 ImportData.py --csv-file ../input/HDF.csv", 
                      "Converting HDF to CSV"):
        sys.exit(1)
    
    # Move generated CSV files to output directory
    csv_files = ['elec_feed_in_tariff_1_high_resolution.csv', 
                'elec_feed_out_tariff_1_high_resolution.csv']
    
    for csv_file in csv_files:
        if Path(csv_file).exists():
            destination = f"../output/{csv_file}"
            shutil.move(csv_file, destination)
            print(f"   📄 Moved {csv_file} to output/")
    
    print("\n🔄 Step 2: Import CSV data to Home Assistant database...")
    
    # Copy CSV files back for import script
    for csv_file in csv_files:
        shutil.copy2(f"../output/{csv_file}", csv_file)
    
    # Check if config file exists
    config_file = "tariff_config.json"
    if Path(config_file).exists():
        print(f"\n📋 Found configuration file: {config_file}")
        print("Using pre-configured settings. Edit tariff_config.json to modify settings.")
        cmd = f"python3 interactive_ha_import.py --config {config_file}"
    else:
        print("\n📋 No configuration file found. The import script will ask you to configure your tariff periods and sensors...")
        print("This is interactive - please follow the prompts.")
        cmd = "python3 interactive_ha_import.py"
    
    # Run interactive import (no capture_output for interactive prompts)
    try:
        subprocess.run(shlex.split(cmd), check=True)
        print("✅ Import completed successfully")
    except subprocess.CalledProcessError as e:
        print(f"❌ Import failed: {e}")
        sys.exit(1)
    
    # Clean up temporary CSV files
    for csv_file in csv_files:
        if Path(csv_file).exists():
            Path(csv_file).unlink()
    
    print("\n🎉 Automation completed successfully!")
    print("\n📋 Summary:")
    print("   • ESB HDF data converted to CSV")
    print("   • CSV files saved to output/")
    print("   • Data imported with your custom tariff configuration")
    print("   • Sensor configuration saved for future use")
    print("   • Original database backed up")
    print("\n🔄 Next steps:")
    print("   1. Copy home-assistant_v2.db back to your HA installation")
    print("   2. Restart Home Assistant")
    print("   3. Check Energy Dashboard for new tariff-based data")

if __name__ == "__main__":
    main()
# Home Assistant Energy Data Automation

Automates the import of ESB Ireland energy data into Home Assistant with customizable tariff classification.

## 📁 Folder Structure

```
ha-energy-automation/
├── README_EN.md                # This file (English)
├── README.md                   # Spanish version
├── input/                      # Place your ESB HDF.csv file here
├── output/                     # Generated CSV files will be saved here
├── backup/                     # Database backups
│   └── home-assistant_v2_original.db
├── scripts/
│   ├── ImportData.py           # ESB HDF to CSV converter
│   ├── interactive_ha_import.py # Interactive HA database importer
│   ├── proper_ha_import.py     # Legacy HA database importer (fixed config)
│   └── run_automation.py       # Full automation script
```

## 🚀 Quick Start

### Prerequisites
- Python 3.x
- Home Assistant database access
- ESB Ireland HDF data file

### Step 1: Setup
1. Copy your Home Assistant database to `backup/home-assistant_v2_original.db`
2. Download your ESB HDF file and place it as `input/HDF.csv`

### Step 2: Run Automation
```bash
cd scripts/
python3 run_automation.py
```

The script will interactively ask you to configure:
- **Number of tariff periods** (e.g., 2, 3, or 4 periods)
- **Time ranges** for each period (e.g., 17:00-19:00)
- **Home Assistant sensor names** for each period
- **Grid export sensor name** (if applicable)
- **Date range filtering** (optional - import specific date ranges)
- **Hour range filtering** (optional - import specific hours of the day)

### Step 3: Deploy
1. Copy `scripts/home-assistant_v2.db` back to your HA installation
2. Restart Home Assistant
3. Check Energy Dashboard for new data

## 📊 Interactive Configuration

When you run the automation, you'll be prompted to configure your tariff structure:

### Example Configuration:
```
How many tariff periods do you have? 3

Period 1:
  Start hour (0-23): 17
  End hour (0-23): 19
  Sensor name: sensor.energy_grid_import_peak

Period 2:
  Start hour (0-23): 23
  End hour (0-23): 8
  Sensor name: sensor.energy_grid_import_night

Period 3:
  Start hour (0-23): 8
  End hour (0-23): 17
  Sensor name: sensor.energy_grid_import_offpeak

Grid export sensor (leave empty if none): sensor.emporia_mainstogrid_1d

Enable date/time filtering? (y/n): y
Available data range: 20/07/2023 to 19/07/2025

Import all available dates? (y/n): n
Start date (DD/MM/YYYY): 18/06/2024
End date (DD/MM/YYYY): 19/06/2024

Import all hours of the day? (y/n): n
Start hour (0-23): 8
End hour (0-23): 22
```

## 🌍 Common Tariff Structures

### Ireland (ESB):
- **Peak**: 17:00-19:00
- **Night**: 23:00-08:00  
- **Standard**: 08:00-17:00, 19:00-23:00

### UK (Economy 7):
- **Day**: 07:00-00:00
- **Night**: 00:00-07:00

### Custom Configuration:
The script supports any number of tariff periods with custom time ranges.

## 📅 Date & Time Filtering

The script offers flexible filtering options to import only specific data:

### Use Cases:
- **Testing**: Import just a few days to test your configuration
- **Specific periods**: Import only summer months or specific billing periods
- **Peak analysis**: Import only peak hours to analyze high-usage periods
- **Incremental updates**: Import only new data since last import

### Filtering Options:
- **Date Range**: Import data between specific dates (e.g., 18/06/2024 to 19/06/2024)
- **Hour Range**: Import only specific hours of the day (e.g., 08:00 to 22:00)
- **Combined**: Use both date and hour filters together

### Examples:
```
# Import only June 2024 data
Start date: 01/06/2024
End date: 30/06/2024

# Import only daytime hours (avoid night tariff)
Start hour: 8
End hour: 22

# Import peak hours only for analysis
Start hour: 17
End hour: 19
```

## 🔧 Manual Steps

### Convert HDF to CSV only:
```bash
cd scripts/
python3 ImportData.py --csv-file ../input/HDF.csv
```

### Import CSV to HA database only:
```bash
cd scripts/
# Place CSV files in scripts/ directory

# Interactive import (recommended)
python3 interactive_ha_import.py

# OR legacy import with fixed configuration
python3 proper_ha_import.py
```

### Manual Configuration:
If you prefer to set up your configuration manually, create a `tariff_config.json` file in the scripts directory. See `tariff_config_example.json` for the format.

## 📝 Files Generated

### CSV Files (saved to `output/`):
- `elec_feed_in_tariff_1_high_resolution.csv` - Grid consumption data
- `elec_feed_out_tariff_1_high_resolution.csv` - Grid export data

### Database:
- `scripts/home-assistant_v2.db` - Updated HA database with energy data

## 🛡️ Backup Strategy

The automation automatically:
1. Backs up your current database to `backup/home-assistant_v2_current.db`
2. Restores from `backup/home-assistant_v2_original.db` for clean import
3. Generates new database with imported data

## ⚠️ Important Notes

- **Always backup** your Home Assistant database before running
- The script **replaces** existing data in the date range of your CSV files
- **Restart Home Assistant** after copying the updated database
- Data is imported with **hourly precision** for proper Energy Dashboard display
- **Sensor names** must match exactly with your Home Assistant configuration

## 🐛 Troubleshooting

### Common Issues:

1. **Missing HDF.csv**: Place your ESB download in `input/HDF.csv`
2. **Database errors**: Ensure HA is stopped before copying database
3. **Permission errors**: Check file permissions on database file
4. **Missing data**: Verify date ranges in CSV files match expected periods
5. **Sensor not found**: Ensure sensor names match exactly with your HA configuration

### Checking Your Sensor Names:
In Home Assistant, go to Developer Tools → States and search for your energy sensors:
- Grid import sensors typically contain "import", "consumption", or "usage"
- Grid export sensors typically contain "export", "feed", or "generation"

## 📈 Results

After successful import, your Home Assistant Energy Dashboard will show:
- **Hourly consumption** broken down by your custom tariff periods
- **Grid export** data (if configured)
- **Historical data** spanning the full date range of your ESB data
- **Cost calculations** based on your tariff periods

## 🔄 Regular Updates

To update with new ESB data:
1. Download new HDF file from ESB
2. Replace `input/HDF.csv`
3. Run `python3 run_automation.py`
4. Deploy updated database to Home Assistant

## 🌟 Contributing

This project is open source! Feel free to:
- Report issues
- Suggest improvements
- Add support for other energy providers
- Submit pull requests

## 📄 License

This project is provided as-is for educational and personal use. Please ensure compliance with your energy provider's terms of service when downloading and using energy data.

## 🙏 Acknowledgments

- ESB Ireland for providing detailed energy data
- Home Assistant community for energy management tools
- Contributors to the energy data import ecosystem
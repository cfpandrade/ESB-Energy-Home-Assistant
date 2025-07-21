# Home Assistant Energy Data Automation (Spanish)

Automatiza la importación de datos de energía de ESB Ireland a Home Assistant con clasificación de tarifas personalizable.

> **English version available in [README_EN.md](README_EN.md)**

## 📁 Folder Structure

```
ha-energy-automation/
├── README.md                   # This file
├── input/                      # Place your ESB HDF.csv file here
├── output/                     # Generated CSV files will be saved here
├── backup/                     # Database backups
│   └── home-assistant_v2_original.db
├── scripts/
│   ├── ImportData.py           # Convertidor de ESB HDF a CSV
│   ├── interactive_ha_import.py # Importador interactivo a HA
│   ├── proper_ha_import.py     # Importador legacy (configuración fija)
│   └── run_automation.py       # Script de automatización completa
```
n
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

El script te preguntará interactivamente por:
- **Número de períodos tarifarios** (ej: 2, 3, o 4 períodos)
- **Rangos horarios** para cada período (ej: 17:00-19:00)  
- **Nombres de sensores** de Home Assistant para cada período
- **Sensor de exportación** a la red (si aplica)
- **Filtrado por fechas** (opcional - importar rangos específicos)
- **Filtrado por horas** (opcional - importar horas específicas del día)

Esto realizará:
- ✅ Convertir datos ESB HDF a archivos CSV
- ✅ Importar datos de consumo clasificados por tarifa personalizada
- ✅ Importar datos de exportación a la red al sensor configurado
- ✅ Crear estadísticas horarias con formato compatible con HA
- ✅ Respaldar tu base de datos original

### Step 3: Deploy
1. Copy `scripts/home-assistant_v2.db` back to your HA installation
2. Restart Home Assistant
3. Check Energy Dashboard for new data

## 📊 Data Mapping

### Input Data
- **ESB HDF file**: Raw energy data from ESB Ireland
- **Feed In**: Grid consumption data
- **Feed Out**: Energy exported back to grid

### Home Assistant Sensors

#### Consumption (by tariff):
- **Peak** (17:00-19:00): `sensor.energy_grid_import_peak`
- **Night** (23:00-08:00): `sensor.energy_grid_import_night`
- **Offpeak** (rest): `sensor.energy_grid_import_offpeak`

#### Grid Export:
- **Export to Grid**: `sensor.emporia_mainstogrid_1d`

## 🕐 Tariff Schedule
- **Night**: 23:00-08:00
- **Peak**: 17:00-19:00
- **Offpeak**: 08:00-17:00 and 19:00-23:00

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
python3 proper_ha_import.py
```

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

## 🐛 Troubleshooting

### Common Issues:

1. **Missing HDF.csv**: Place your ESB download in `input/HDF.csv`
2. **Database errors**: Ensure HA is stopped before copying database
3. **Permission errors**: Check file permissions on database file
4. **Missing data**: Verify date ranges in CSV files match expected periods

### Log Output:
The automation provides detailed logging:
- ✅ Success indicators
- ❌ Error messages with details
- 📊 Data import summaries

## 📈 Results

After successful import, your Home Assistant Energy Dashboard will show:
- **Hourly consumption** broken down by tariff periods
- **Grid export** data for solar/battery systems
- **Historical data** spanning the full date range of your ESB data
- **Cost calculations** based on tariff periods

## 🔄 Regular Updates

To update with new ESB data:
1. Download new HDF file from ESB
2. Replace `input/HDF.csv`
3. Run `python3 run_automation.py`
4. Deploy updated database to Home Assistant
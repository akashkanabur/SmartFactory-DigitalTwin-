

https://github.com/user-attachments/assets/7fe16b99-e3a8-427a-9540-ecf6cb6cd085





# Smart Factory Intelligence & Digital Twin System

An Industry 4.0 research prototype integrating Industrial
IoT, machine learning, predictive maintenance, digital
twin visualization and industrial production analytics.

## Project Overview

Traditional industrial monitoring systems often rely on
reactive maintenance and manual equipment inspection.

This project demonstrates an intelligent virtual factory
that continuously generates machine telemetry, detects
abnormal operating conditions, estimates future critical
condition risk and visualizes equipment health through
an interactive digital twin.

## Key Features

- Five simulated industrial machines
- Real-time sensor telemetry generation
- Machine degradation and fault simulation
- MQTT-based Industrial IoT communication
- FastAPI REST API and WebSocket communication
- SQLite telemetry storage
- Isolation Forest anomaly detection
- Random Forest future critical-condition prediction
- Interactive 3D factory digital twin
- Machine health monitoring
- Overall Equipment Effectiveness (OEE)
- Energy consumption analytics
- Production and quality analytics
- Historical sensor visualization
- CSV data export
- Offline machine detection
- Automated fault and repair demonstrations

## System Architecture

```mermaid
flowchart TD
    A[Virtual Factory Simulator] --> B[Sensor Telemetry]
    B --> C[MQTT Publisher]
    C --> D[Mosquitto MQTT Broker]
    D --> E[FastAPI Backend]
    E --> F[SQLite Database]
    E --> G[Machine Learning Engine]
    F --> H[Industrial Analytics]
    G --> I[Digital Twin]
    H --> J[Streamlit Dashboard]
    I --> J
    E --> J
```

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Industrial Communication | MQTT |
| Message Broker | Eclipse Mosquitto |
| Backend | FastAPI |
| Real-Time Communication | WebSockets |
| Database | SQLite |
| ORM | SQLAlchemy |
| Machine Learning | Scikit-learn |
| Data Processing | NumPy, Pandas |
| Visualization | Plotly |
| Dashboard | Streamlit |
| Containerization | Docker Compose |
| Version Control | Git |

## Virtual Factory Equipment

| ID | Machine |
|---|---|
| M001 | CNC Milling Machine |
| M002 | Industrial Motor |
| M003 | Conveyor Belt |
| M004 | Air Compressor |
| M005 | Hydraulic Press |

## Sensor Telemetry

Each virtual machine generates:

- Temperature
- Vibration
- Rotational speed
- Power consumption
- Machine degradation
- Operating cycles
- Fault condition
- Machine status
- Production telemetry
- Energy consumption

## Machine Learning

### Isolation Forest

Detects abnormal sensor patterns using relative
deviations from machine-specific baseline readings.

### Random Forest

Estimates the risk of a machine reaching a simulated
critical condition within the next 100 operating cycles.

### Dataset Generation

- Five virtual machines
- Twenty independent simulation episodes
- Two thousand cycles per episode
- 200,000 expected synthetic telemetry records
- Random fault injection
- Progressive machine degradation
- Episode-based training and testing separation

Training uses episodes 0-15, while testing uses
episodes 16-19.

Future-risk training excludes already-critical machines
and records without sufficient future observations.

### Evaluation Metrics

- Precision
- Recall
- F1-score
- Confusion matrix
- ROC-AUC
- Average precision
- Feature importance

Evaluation reports are generated in the outputs folder.

## Industrial Analytics

The system calculates:

- Machine health score
- Availability
- Performance
- Quality
- Overall Equipment Effectiveness
- Uptime and downtime
- Simulated work units
- Rejected units
- Energy consumption

OEE = Availability x Performance x Quality

## Project Structure

```text
SmartFactory-DgittalTwin/
|
|-- config/
|   |-- machines.json
|   |-- factory_layout.json
|   |-- production.json
|   |-- mosquitto.conf
|
|-- src/
|   |-- analytics/
|   |-- backend/
|   |-- communication/
|   |-- database/
|   |-- digital_twin/
|   |-- ml/
|   |-- simulation/
|
|-- data/
|-- models/
|-- outputs/
|-- tests/
|
|-- app.py
|-- main.py
|-- docker-compose.yml
|-- requirements.txt
|-- README.md
|-- .gitignore
```

## Installation

### 1. Prerequisites

- Python 3.10 or later
- Docker Desktop
- Git

### 2. Create Virtual Environment

```bash
python -m venv .venv
```

Windows:

```cmd
.venv\Scripts\activate.bat
```

Linux or macOS:

```bash
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Generate Training Dataset

```bash
python -m src.ml.generate_dataset
```

### 5. Perform Exploratory Data Analysis

```bash
python -m src.ml.eda
```

### 6. Train Machine Learning Models

```bash
python -m src.ml.train_models
```

### 7. Initialize or Migrate Database

```bash
python -m src.database.migrate
```

### 8. Start MQTT Broker

```bash
docker compose up -d
```

### 9. Start FastAPI Backend

```bash
python -m uvicorn src.backend.api:app --host 127.0.0.1 --port 8000
```

### 10. Start Factory Simulator

Open another terminal with the virtual environment
activated.

```bash
python main.py
```

### 11. Start Streamlit Dashboard

Open another terminal with the virtual environment
activated.

```bash
python -m streamlit run app.py
```

Dashboard:

http://localhost:8501

API Documentation:

http://localhost:8000/docs

## API Endpoints

| Endpoint | Description |
|---|---|
| GET / | System status |
| GET /machines | Available machines |
| GET /telemetry/latest | Latest telemetry |
| GET /machines/{id}/latest | Individual machine telemetry |
| GET /machines/{id}/history | Historical telemetry |
| GET /statistics | System statistics |
| GET /predictions | Machine intelligence |
| GET /machines/{id}/prediction | Individual prediction |
| GET /analytics/factory | Factory analytics |
| GET /machines/{id}/analytics | Individual machine analytics |
| WS /ws/telemetry | Real-time telemetry stream |

## Current Development Status

Implemented components are undergoing integration testing.

Planned improvements:

- Intelligent alert management
- Maintenance recommendations
- Persistent maintenance history
- Automated integration testing
- Complete Docker deployment

## Research Scope and Limitations

This project is a simulation-based research prototype.

Sensor readings, machine degradation, fault conditions,
production rates and equipment dimensions are synthetic.

The ML risk score represents simulated future critical
conditions, not a validated real-world equipment failure
probability.

The digital twin uses simplified 3D equipment geometry.

The MQTT configuration is intended for local development
and is not suitable for direct public internet exposure.

## Author

Akash Kanabur
Computer Science and Engineering

GitHub: https://github.com/akashkanabur

## Project Domain

Industry 4.0 | Smart Manufacturing | Industrial IoT |
Digital Twin | Machine Learning | Predictive Maintenance

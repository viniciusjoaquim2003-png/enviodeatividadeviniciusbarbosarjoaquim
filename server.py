# server.py
import socket
import threading
import json
import sqlite3
import time
from datetime import datetime
from flask import Flask, render_template, jsonify
from collections import defaultdict

# --- Configurações Globais ---
HOST = '0.0.0.0'
TCP_PORT = 9999   # Porta para comunicação Cliente/Servidor (TCP)
WEB_PORT = 5000   
DB_NAME = 'sdma_monitoramento.db'

# Limiares de Alerta
THRESHOLDS = {
    "temp": 30.0, "humidity": 70.0, "noise": 80.0, "wind_speed": 100.0,
    "door_status": 0.5 # NOVO: Se o valor for maior que 0.5 (ou seja, 1), dispara o alerta.
}
WIND_THRESHOLDS = {
    "Tornado": 150.0, "Tempestade": 80.0, "Normal": 0.0
}
CRITICAL_ALERTS = defaultdict(lambda: defaultdict(bool))

# --- Funções de Lógica e BD ---

def get_wind_status(speed):
    """Classifica a velocidade do vento em texto."""
    if speed >= WIND_THRESHOLDS["Tornado"]:
        return {"status": "TORNADO EXTREMO", "class": "tornado"}
    elif speed >= WIND_THRESHOLDS["Tempestade"]:
        return {"status": "TEMPÊSTADE FORTE", "class": "storm"}
    else:
        return {"status": "Normal", "class": "normal"}

def get_door_status(status_value):
    """NOVO: Classifica o status binário da porta."""
    if status_value >= 1.0:
        return {"status": "PORTA ABERTA!", "class": "danger"}
    else:
        return {"status": "Fechada", "class": "normal"}

# --- (Restante das Funções init_db, log_alert, insert_data, get_latest_data, get_history_data permanecem o mesmo) ---

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            probe_id TEXT NOT NULL, data_type TEXT NOT NULL, value REAL NOT NULL, timestamp TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            probe_id TEXT NOT NULL, data_type TEXT NOT NULL, message TEXT NOT NULL, severity TEXT NOT NULL, timestamp TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

def log_alert(probe_id, data_type, value, threshold):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    message = f"Valor Crítico: {data_type.upper()} = {value} (Limite: {threshold})"
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO alerts (probe_id, data_type, message, severity, timestamp) VALUES (?, ?, ?, ?, ?)",
        (probe_id, data_type, message, "CRITICAL", timestamp))
    conn.commit()
    conn.close()
    CRITICAL_ALERTS[probe_id][data_type] = True
    print(f"!!! ALERTA CRÍTICO ATIVADO em {probe_id}: {message} !!!")

def insert_data(probe_id, data_type, value):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO data (probe_id, data_type, value, timestamp) VALUES (?, ?, ?, ?)",
        (probe_id, data_type, value, timestamp))
    conn.commit()
    conn.close()
    
    print(f"[{timestamp}] DADO RECEBIDO e SALVO: Sonda={probe_id}, Tipo={data_type}, Valor={value}")
    
    threshold = THRESHOLDS.get(data_type.lower())
    if threshold is not None:
        if value > threshold:
            if not CRITICAL_ALERTS[probe_id][data_type]:
                log_alert(probe_id, data_type, value, threshold)
        else:
            if CRITICAL_ALERTS[probe_id][data_type]:
                CRITICAL_ALERTS[probe_id][data_type] = False
                print(f"--- ALERTA DESATIVADO em {probe_id} para {data_type} (Valor normalizado). ---")

def get_latest_data():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    query = """
    SELECT probe_id, data_type, value, timestamp FROM data d1
    WHERE d1.timestamp = (SELECT MAX(d2.timestamp) FROM data d2 WHERE d2.probe_id = d1.probe_id AND d2.data_type = d1.data_type)
    ORDER BY probe_id, data_type;
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    conn.close()

    latest_data = {}
    temp_values = [] 
    for probe_id, data_type, value, timestamp in rows:
        if probe_id not in latest_data: latest_data[probe_id] = {}
        is_alert = CRITICAL_ALERTS[probe_id][data_type]
        
        # Lógica de Classificação do Status
        if data_type.lower() == "wind_speed":
            classification_status = get_wind_status(value)
        elif data_type.lower() == "door_status":
            classification_status = get_door_status(value)
        else:
            classification_status = None
        
        if data_type.lower() == "temp": temp_values.append(value)
        
        latest_data[probe_id][data_type] = {
            'value': value, 'timestamp': timestamp, 'is_alert': is_alert, 'status': classification_status
        }
    
    avg_temp = sum(temp_values) / len(temp_values) if temp_values else 20.0
    return latest_data, avg_temp

def get_history_data(probe_id, data_type, limit=50):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    query = """
    SELECT timestamp, value 
    FROM data 
    WHERE probe_id = ? AND data_type = ? 
    ORDER BY timestamp DESC 
    LIMIT ?
    """
    cursor.execute(query, (probe_id, data_type, limit))
    rows = cursor.fetchall()
    conn.close()
    return rows[::-1] 

# --- Listener TCP/IP e Flask (Permanecem os mesmos) ---

def handle_client(conn, addr):
    print(f"Conexão estabelecida com {addr}")
    try:
        data = conn.recv(1024)
        if not data: return
        
        try:
            payload = json.loads(data.decode('utf-8'))
            if isinstance(payload, list):
                for measurement in payload:
                    probe_id = measurement.get('id')
                    data_type = measurement.get('type')
                    value = measurement.get('value')
                    if probe_id and data_type and value is not None:
                        insert_data(probe_id, data_type, value)
        except json.JSONDecodeError:
            print(f"Erro ao decodificar JSON: {data.decode('utf-8')}")
    except ConnectionResetError:
        print(f"Conexão perdida com {addr}")
    except Exception as e:
        print(f"Erro no handler do cliente: {e}")
    finally:
        conn.close()
        print(f"Conexão finalizada com {addr}")

def tcp_listener():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1) 
        s.bind((HOST, TCP_PORT))
        s.listen()
        print(f"\n*** Servidor TCP/IP ouvindo em {HOST}:{TCP_PORT} ***\n")
        
        while True:
            conn, addr = s.accept()
            client_thread = threading.Thread(target=handle_client, args=(conn, addr))
            client_thread.start()

# --- Aplicação Web (Flask) ---
app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/data', methods=['GET'])
def api_data():
    data, avg_temp = get_latest_data()
    active_alerts = [{"probe": p, "type": t} for p, types in CRITICAL_ALERTS.items() for t, is_alert in types.items() if is_alert]
    return jsonify({"data": data, "alerts": active_alerts, "avg_temp": avg_temp})

@app.route('/api/history/<probe_id>/<data_type>', methods=['GET'])
def api_history(probe_id, data_type):
    limit = 50 
    history = get_history_data(probe_id, data_type, limit)
    
    timestamps = [row[0].split(' ')[1] for row in history]
    values = [row[1] for row in history]
    
    return jsonify({"labels": timestamps, "values": values, "probe": probe_id, "type": data_type})

# --- Execução Principal ---
if __name__ == '__main__':
    init_db()
    
    tcp_thread = threading.Thread(target=tcp_listener, daemon=True)
    tcp_thread.start()
    
    print(f"\n*** Dashboard Web rodando em http://127.0.0.1:{WEB_PORT} ***")
    app.run(host='0.0.0.0', port=WEB_PORT, debug=False, use_reloader=False)
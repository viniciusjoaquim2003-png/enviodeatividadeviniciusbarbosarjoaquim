# client_sim.py
import socket
import json
import time
import random

# --- Configurações do Servidor ---
SERVER_HOST = '127.0.0.1' 
SERVER_PORT = 9999        

def send_data(payload_list):
    """Envia a lista de medições para o servidor via socket TCP/IP."""
    
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect((SERVER_HOST, SERVER_PORT)) 
            
            payload_json = json.dumps(payload_list)
            s.sendall(payload_json.encode('utf-8'))
            
            print(f"ENVIADO via TCP -> {len(payload_list)} medições.")
            
    except ConnectionRefusedError:
        print(f"ERRO: Não foi possível conectar ao Servidor em {SERVER_HOST}:{SERVER_PORT}. Verifique se o 'server.py' está rodando.")
    except Exception as e:
        print(f"Ocorreu um erro durante o envio: {e}")

# --- Loop Principal de Simulação ---

if __name__ == '__main__':
    print(f"Iniciando simulação de Clientes para TCP/IP {SERVER_HOST}:{SERVER_PORT}...")
    
    cycle = 0 
    INTERVAL = 5 

    while True:
        payloads = []
        
        if cycle == 0:
            print("\n--- CICLO: NORMAL (Sem Alertas) ---")
            
            payloads.extend([
                {"id": "Rack-A01", "type": "temp", "value": round(random.uniform(20.0, 24.0), 2)},
                {"id": "Rack-A01", "type": "humidity", "value": round(random.uniform(45.0, 55.0), 2)},
                {"id": "Estacao-Meteo", "type": "wind_speed", "value": round(random.uniform(10.0, 40.0), 2)},
                {"id": "Estacao-Meteo", "type": "noise", "value": round(random.uniform(40.0, 60.0), 2)},
                {"id": "Lab-B02", "type": "door_status", "value": 0.0} # NOVO: Porta Fechada (0)
            ])

        elif cycle == 1:
            print("\n--- CICLO: ALERTA CRÍTICO (Temp/Tempestade/Porta) ---")

            payloads.extend([
                {"id": "Rack-A01", "type": "temp", "value": round(random.uniform(32.0, 35.0), 2)}, # ALERTA
                {"id": "Rack-A01", "type": "humidity", "value": round(random.uniform(75.0, 85.0), 2)}, # ALERTA
                {"id": "Estacao-Meteo", "type": "wind_speed", "value": round(random.uniform(85.0, 95.0), 2)}, # STATUS: Tempestade
                {"id": "Estacao-Meteo", "type": "noise", "value": round(random.uniform(60.0, 70.0), 2)},
                {"id": "Lab-B02", "type": "door_status", "value": 1.0} # NOVO: Porta ABERTA (1) -> ALERTA
            ])

        elif cycle == 2:
            print("\n--- CICLO: TORNADO EXTREMO e Ruído Crítico ---")

            payloads.extend([
                {"id": "Rack-A01", "type": "temp", "value": round(random.uniform(20.0, 24.0), 2)}, 
                {"id": "Rack-A01", "type": "humidity", "value": round(random.uniform(45.0, 55.0), 2)}, 
                {"id": "Estacao-Meteo", "type": "wind_speed", "value": round(random.uniform(155.0, 200.0), 2)}, # STATUS: Tornado
                {"id": "Estacao-Meteo", "type": "noise", "value": round(random.uniform(85.0, 95.0), 2)}, # ALERTA
                {"id": "Lab-B02", "type": "door_status", "value": 0.0} # NOVO: Porta Fechada (0)
            ])

        send_data(payloads)
        cycle = (cycle + 1) % 3
        time.sleep(INTERVAL)
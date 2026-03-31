import socket
import machine
import time
import network
from machine import Pin, ADC, PWM

# Настройка Wi-Fi
wifi = network.WLAN(network.STA_IF)
wifi.active(True)
wifi.connect("Wi-Fi", "password")	# Сеть Wi-Fi и пароль
while not wifi.isconnected():
    time.sleep(1)

ip = wifi.ifconfig()[0]
print("Device IP:", ip)

# Настройка датчика пламени (аналоговый вход GPIO 34)
flame_sensor = ADC(Pin(34), atten=ADC.ATTN_11DB)

# Настройка пищалки (GPIO 19)
buzzer = PWM(Pin(19))

# Порог срабатывания для обнаружения огня
FLAME_THRESHOLD = 1000
alarm_active = False

# Функция для проверки наличия огня
def check_flame():
    value = flame_sensor.read()
    fire_detected = value < FLAME_THRESHOLD
    return fire_detected, value

# Функция для управления пищалкой
def control_buzzer(fire_detected):
    global alarm_active
    if fire_detected and not alarm_active:
        alarm_active = True
        # Включаем прерывистый сигнал
        for _ in range(3):
            buzzer.freq(1000)
            buzzer.duty(512)
            time.sleep(0.2)
            buzzer.duty(0)
            time.sleep(0.1)
    elif not fire_detected and alarm_active:
        alarm_active = False
        buzzer.duty(0)

# HTML страница
html = """<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Детектор пламени</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            text-align: center;
            background-color: #f0f0f0;
            padding: 20px;
        }
        .container {
            background-color: white;
            border-radius: 10px;
            padding: 30px;
            max-width: 500px;
            margin: 0 auto;
            box-shadow: 0 4px 8px rgba(0,0,0,0.1);
        }
        h1 {
            color: #333;
        }
        .status {
            font-size: 24px;
            margin: 20px 0;
            padding: 20px;
            border-radius: 10px;
            transition: all 0.3s;
        }
        .safe {
            background-color: #d4edda;
            color: #155724;
            border: 2px solid #c3e6cb;
        }
        .danger {
            background-color: #f8d7da;
            color: #721c24;
            border: 2px solid #f5c6cb;
            animation: blink 1s infinite;
        }
        @keyframes blink {
            0% { opacity: 1; }
            50% { opacity: 0.7; }
            100% { opacity: 1; }
        }
        .value {
            font-size: 48px;
            font-weight: bold;
            margin: 20px 0;
        }
        .threshold {
            color: #666;
            font-size: 14px;
            margin-top: 20px;
        }
        .fire-emoji {
            font-size: 64px;
            margin: 10px 0;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>🔥 Детектор пламени 🔥</h1>
        <div class="fire-emoji" id="emoji">👀</div>
        <div class="status" id="status">Проверка...</div>
        <div class="value" id="sensorValue">---</div>
        <div class="threshold">
            Порог срабатывания: 1000<br>
            (Меньше значения = обнаружен огонь)
        </div>
    </div>
    <script>
        async function updateData() {
            try {
                let response = await fetch('/data');
                let data = await response.json();
                
                // Обновляем значение датчика
                document.getElementById("sensorValue").innerText = "Значение: " + data.flame_value;
                
                // Обновляем статус и стили
                const statusDiv = document.getElementById("status");
                const emojiDiv = document.getElementById("emoji");
                
                if (data.fire_detected) {
                    statusDiv.className = "status danger";
                    statusDiv.innerText = "🔴 ВНИМАНИЕ! ОБНАРУЖЕН ОГОНЬ!";
                    emojiDiv.innerText = "🔥🔥🔥";
                } else {
                    statusDiv.className = "status safe";
                    statusDiv.innerText = "✅ ВСЁ СПОКОЙНО";
                    emojiDiv.innerText = "😊";
                }
            } catch (error) {
                console.log("Ошибка обновления:", error);
            }
        }
        
        // Обновляем данные каждую секунду
        setInterval(updateData, 1000);
        updateData();
    </script>
</body>
</html>
"""

# Создаем сокет
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(('', 80))
s.listen(5)

print("\nСервер запущен!")
print("IP адрес устройства:", ip)
print("Откройте браузер и перейдите по адресу: http://" + ip)
print("\nНачинаем мониторинг...")

try:
    while True:
        conn, addr = s.accept()
        print("Подключение от:", addr)
        
        try:
            req = conn.recv(1024).decode()
            
            # Проверяем наличие огня
            fire_detected, flame_value = check_flame()
            
            # Управляем пищалкой
            control_buzzer(fire_detected)
            
            # Обработка запросов
            if "GET /data" in req:
                # Отправка JSON данных
                res = 'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n'
                res += '{{"fire_detected":{},"flame_value":{}}}'.format(
                    str(fire_detected).lower(), 
                    flame_value
                )
            else:
                # Отправка HTML страницы
                res = 'HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\n\r\n' + html
            
            conn.send(res.encode())
            
        except Exception as e:
            print("Ошибка обработки запроса:", e)
        finally:
            conn.close()
            
        time.sleep(0.1)  # Небольшая задержка
        
except KeyboardInterrupt:
    print("\nОстановка сервера...")
    buzzer.deinit()
    s.close()
    print("Сервер остановлен")
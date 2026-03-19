import socket
import threading
import sys
import time

# Конфигурация
HOST = '0.0.0.0'
PORT = 65432

# Пароль для остановки сервера
SHUTDOWN_PASSWORD = "secret_command5267"

# Хранилище данных
storage = {}
storage_lock = threading.Lock()

# Списки для отслеживания клиентов и потоков
clients = []
clients_lock = threading.Lock()

active_threads = []
threads_lock = threading.Lock()

thread_events = {}
events_lock = threading.Lock()

awaiting_password = {}
password_lock = threading.Lock()

# Флаг работы сервера
server_running = True

def handle_client(conn, addr):
    """Обработка подключения клиента"""
    global server_running
    print(f"[+] Подключен клиент: {addr}")
    
    # Создаем событие завершения для этого клиента
    disconnect_event = threading.Event()
    current_thread = threading.current_thread()
    
    with clients_lock:
        clients.append(conn)
    with threads_lock:
        active_threads.append(current_thread)
    with events_lock:
        thread_events[current_thread] = disconnect_event

    try:
        conn.sendall(b"Welcome to KV Cache Server! Commands: SET, GET, DELETE, SHUTDOWN, QUIT, HELP\n")
        
        while server_running:
            data = conn.recv(1024)
            if not data:
                break
            
            message = data.decode('utf-8').strip()
            if not message:
                continue

            parts = message.split(' ', 2)
            command = parts[0].upper()
            response = ""

            # КОМАНДА ОСТАНОВКИ СЕРВЕРА
            if command == "SHUTDOWN":
                with password_lock:
                    awaiting_password[conn] = True
                response = "PASSWORD_REQUIRED\n"
                conn.sendall(response.encode('utf-8'))
                
                password_data = conn.recv(1024)
                if password_data:
                    password = password_data.decode('utf-8').strip()
                    if password == SHUTDOWN_PASSWORD:
                        print("[*] Пароль принят. Завершение работы сервера...")
                        response = "PASSWORD_ACCEPTED. Server shutting down...\n"
                        conn.sendall(response.encode('utf-8'))
                        server_running = False
                        break
                    else:
                        print(f"[!] Неверный пароль от {addr}")
                        response = "PASSWORD_DENIED. Access denied.\n"
                        conn.sendall(response.encode('utf-8'))
                with password_lock:
                    if conn in awaiting_password:
                        del awaiting_password[conn]
                continue

            elif command == "SET":
                if len(parts) >= 3:
                    key = parts[1]
                    value = parts[2]
                    with storage_lock:
                        storage[key] = value
                    response = "OK\n"
                else:
                    response = "ERROR Usage: SET <key> <value>\n"

            elif command == "GET":
                if len(parts) >= 2:
                    key = parts[1]
                    with storage_lock:
                        val = storage.get(key)
                    if val is not None:
                        response = f"VALUE {val}\n"
                    else:
                        response = "NOT_FOUND\n"
                else:
                    response = "ERROR Usage: GET <key>\n"

            elif command == "DELETE":
                if len(parts) >= 2:
                    key = parts[1]
                    with storage_lock:
                        if key in storage:
                            del storage[key]
                            response = "OK\n"
                        else:
                            response = "NOT_FOUND\n"
                else:
                    response = "ERROR Usage: DELETE <key>\n"

            elif command == "QUIT":
                response = "GOODBYE\n"
                conn.sendall(response.encode('utf-8'))
                break
            
            elif command == "HELP":
                response = "Commands: SET, GET, DELETE, SHUTDOWN, QUIT, HELP\n"
            
            else:
                response = f"ERROR Unknown command: {command}\n"

            conn.sendall(response.encode('utf-8'))

    except ConnectionResetError:
        # Не показываем ошибку при плановом завершении сервера
        if server_running:
            print(f"[!] Клиент {addr} разорвал соединение аварийно.")
        
    except OSError as e:
        # Подавляем WinError 10053 при shutdown
        if server_running or "10053" not in str(e):
            print(f"[!] Ошибка при обработке клиента {addr}: {e}")
            
    except Exception as e:
        # Другие ошибки показываем всегда
        print(f"[!] Ошибка при обработке клиента {addr}: {e}")
        
    finally:
        with password_lock:
            if conn in awaiting_password:
                del awaiting_password[conn]
        try:
            conn.close()
        except:
            pass
        with clients_lock:
            if conn in clients:
                clients.remove(conn)
        with threads_lock:
            if current_thread in active_threads:
                active_threads.remove(current_thread)
        with events_lock:
            if current_thread in thread_events:
                del thread_events[current_thread]
        
        # Сигнализируем, что клиент полностью отключился
        disconnect_event.set()
        print(f"[-] Клиент отключен: {addr}")

def graceful_shutdown(server_sock):
    """Корректное завершение работы сервера"""
    global server_running
    server_running = False
    
    print("\n[*] Завершение работы сервера...")
    
    # 1. Закрываем все клиентские подключения
    with clients_lock:
        for conn in clients[:]:
            try:
                conn.sendall(b"Server is shutting down. Goodbye!\n")
                conn.close()
            except:
                pass
        clients.clear()
    
    # 2. Закрываем серверный сокет
    if server_sock:
        try:
            server_sock.close()
        except:
            pass
    
    # 3. Ждём завершения всех потоков
    print("[*] Ожидание завершения клиентских сессий...")
    with threads_lock:
        threads_copy = active_threads[:]
    
    for thread in threads_copy:
        thread.join(timeout=2.0)
    
    # 4. Ждём сигналов отключения от всех клиентов
    print("[*] Ожидание подтверждения отключения клиентов...")
    with events_lock:
        events_copy = list(thread_events.values())
    
    for event in events_copy:
        event.wait(timeout=1.0)
    
    # 5. Небольшая задержка для вывода сообщений
    time.sleep(0.1)
    
    # 6. Финальные сообщения
    print("[*] Все соединения закрыты.")
    print("[*] Сервер остановлен.")

server_socket = None

def main():
    global server_socket, server_running
    
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        server_socket.bind((HOST, PORT))
        server_socket.listen()
        print(f"[*] Сервер запущен на {HOST}:{PORT}")
        print("[*] Для остановки сервера подключитесь клиентом и введите: SHUTDOWN")
        print("[*] Затем введите пароль для подтверждения\n")
        
        while server_running:
            server_socket.settimeout(1.0)
            try:
                conn, addr = server_socket.accept()
                thread = threading.Thread(target=handle_client, args=(conn, addr))
                thread.start()
            except socket.timeout:
                continue
            except OSError:
                break
        
    except Exception as e:
        print(f"[!] Критическая ошибка: {e}")
    finally:
        graceful_shutdown(server_socket)

if __name__ == "__main__":
    main()

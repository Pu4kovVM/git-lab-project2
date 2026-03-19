import socket
import sys

DEFAULT_HOST = '127.0.0.1'
DEFAULT_PORT = 65432

def main():
    host = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_HOST
    port = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_PORT

    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try:
        client_socket.connect((host, port))
        print(f"[+] Подключено к серверу {host}:{port}")
        
        welcome = client_socket.recv(1024).decode('utf-8')
        print(welcome.strip())

        while True:
            try:
                command = input("kv-client> ")
                if not command:
                    continue
                
                client_socket.sendall((command + '\n').encode('utf-8'))

                if command.strip().upper() == "QUIT":
                    response = client_socket.recv(1024).decode('utf-8')
                    print(response.strip())
                    break
                
                # Обработка команды SHUTDOWN с паролем
                if command.strip().upper() == "SHUTDOWN":
                    response = client_socket.recv(1024).decode('utf-8').strip()
                    print(response)
                    
                    if "PASSWORD_REQUIRED" in response:
                        # Запрашиваем пароль у пользователя
                        password = input("Enter shutdown password: ")
                        client_socket.sendall((password + '\n').encode('utf-8'))
                        
                        # Получаем результат проверки пароля
                        response = client_socket.recv(1024).decode('utf-8').strip()
                        print(response)
                        
                        if "PASSWORD_ACCEPTED" in response:
                            print("[*] Сервер останавливается...")
                            break
                        else:
                            print("[!] Неверный пароль. Сервер продолжает работу.")
                            continue
                    break

                response = client_socket.recv(1024).decode('utf-8')
                if not response:
                    print("[!] Сервер разорвал соединение.")
                    break
                print(response.strip())

            except KeyboardInterrupt:
                print("\n[!] Прервано пользователем.")
                break
            except ConnectionResetError:
                print("[!] Соединение сброшено сервером.")
                break

    except ConnectionRefusedError:
        print(f"[!] Не удалось подключиться к {host}:{port}. Проверьте сервер.")
    except Exception as e:
        print(f"[!] Ошибка: {e}")
    finally:
        client_socket.close()
        print("[-] Соединение закрыто.")

if __name__ == "__main__":
    main()

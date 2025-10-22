import psycopg2
from typing import List, Optional


def create_db(conn):
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS clients(
                client_id SERIAL PRIMARY KEY,
                first_name VARCHAR(50) NOT NULL,
                last_name VARCHAR(50) NOT NULL,
                email VARCHAR(100) UNIQUE NOT NULL
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS phones(
                phone_id SERIAL PRIMARY KEY,
                client_id INTEGER NOT NULL REFERENCES clients(client_id) ON DELETE CASCADE,
                phone_number VARCHAR(20) UNIQUE NOT NULL
            );
        """)

        conn.commit()
        print("База данных создана успешно")


def add_client(conn, first_name: str, last_name: str, email: str, phones: Optional[List[str]] = None) -> int:
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO clients (first_name, last_name, email)
            VALUES (%s, %s, %s)
            RETURNING client_id;
        """, (first_name, last_name, email))

        client_id = cur.fetchone()[0]

        if phones:
            for phone in phones:
                add_phone(conn, client_id, phone)

        conn.commit()
        print(f"Клиент {first_name} {last_name} добавлен с ID: {client_id}")
        return client_id


def add_phone(conn, client_id: int, phone: str):
    with conn.cursor() as cur:
        try:
            cur.execute("""
                INSERT INTO phones (client_id, phone_number)
                VALUES (%s, %s);
            """, (client_id, phone))
            conn.commit()
            print(f"Телефон {phone} добавлен для клиента с ID: {client_id}")
        except psycopg2.IntegrityError:
            conn.rollback()
            print(f"Ошибка: телефон {phone} уже существует в базе")


def change_client(conn, client_id: int, first_name: Optional[str] = None,
                  last_name: Optional[str] = None, email: Optional[str] = None,
                  phones: Optional[List[str]] = None):
    with conn.cursor() as cur:
        updates = []
        params = []

        if first_name:
            updates.append("first_name = %s")
            params.append(first_name)
        if last_name:
            updates.append("last_name = %s")
            params.append(last_name)
        if email:
            updates.append("email = %s")
            params.append(email)

        if updates:
            params.append(client_id)
            cur.execute(f"""
                UPDATE clients 
                SET {', '.join(updates)}
                WHERE client_id = %s;
            """, params)

        if phones is not None:
            cur.execute("DELETE FROM phones WHERE client_id = %s;", (client_id,))

            for phone in phones:
                add_phone(conn, client_id, phone)

        conn.commit()
        print(f"Данные клиента с ID: {client_id} обновлены")


def delete_phone(conn, client_id: int, phone: str):
    with conn.cursor() as cur:
        cur.execute("""
            DELETE FROM phones 
            WHERE client_id = %s AND phone_number = %s;
        """, (client_id, phone))

        if cur.rowcount > 0:
            conn.commit()
            print(f"Телефон {phone} удален у клиента с ID: {client_id}")
        else:
            print(f"Телефон {phone} не найден у клиента с ID: {client_id}")


def delete_client(conn, client_id: int):
    with conn.cursor() as cur:
        cur.execute("DELETE FROM clients WHERE client_id = %s;", (client_id,))

        if cur.rowcount > 0:
            conn.commit()
            print(f"Клиент с ID: {client_id} удален")
        else:
            print(f"Клиент с ID: {client_id} не найден")


def find_client(conn, first_name: Optional[str] = None, last_name: Optional[str] = None,
                email: Optional[str] = None, phone: Optional[str] = None):
    with conn.cursor() as cur:
        query = """
            SELECT DISTINCT c.client_id, c.first_name, c.last_name, c.email, 
                   array_agg(p.phone_number) as phones
            FROM clients c
            LEFT JOIN phones p ON c.client_id = p.client_id
            WHERE 1=1
        """
        params = []

        conditions = []
        if first_name:
            conditions.append("c.first_name = %s")
            params.append(first_name)
        if last_name:
            conditions.append("c.last_name = %s")
            params.append(last_name)
        if email:
            conditions.append("c.email = %s")
            params.append(email)
        if phone:
            conditions.append("p.phone_number = %s")
            params.append(phone)

        if conditions:
            query += " AND " + " AND ".join(conditions)

        query += " GROUP BY c.client_id, c.first_name, c.last_name, c.email;"

        cur.execute(query, params)
        results = cur.fetchall()

        if results:
            print("Найденные клиенты:")
            for client in results:
                phones = [p for p in client[4] if p]  # Фильтруем None значения
                print(f"ID: {client[0]}, Имя: {client[1]}, Фамилия: {client[2]}, "
                      f"Email: {client[3]}, Телефоны: {phones}")
        else:
            print("Клиенты не найдены")

        return results


def get_client_info(conn, client_id: int):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT c.client_id, c.first_name, c.last_name, c.email, 
                   array_agg(p.phone_number) as phones
            FROM clients c
            LEFT JOIN phones p ON c.client_id = p.client_id
            WHERE c.client_id = %s
            GROUP BY c.client_id, c.first_name, c.last_name, c.email;
        """, (client_id,))

        result = cur.fetchone()
        if result:
            phones = [p for p in result[4] if p]
            print(f"ID: {result[0]}, Имя: {result[1]}, Фамилия: {result[2]}, "
                  f"Email: {result[3]}, Телефоны: {phones}")
            return result
        else:
            print(f"Клиент с ID {client_id} не найден")
            return None


def list_all_clients(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT c.client_id, c.first_name, c.last_name, c.email, 
                   array_agg(p.phone_number) as phones
            FROM clients c
            LEFT JOIN phones p ON c.client_id = p.client_id
            GROUP BY c.client_id, c.first_name, c.last_name, c.email
            ORDER BY c.client_id;
        """)

        results = cur.fetchall()
        print("\nСписок всех клиентов:")
        for client in results:
            phones = [p for p in client[4] if p]
            print(f"ID: {client[0]}, Имя: {client[1]}, Фамилия: {client[2]}, "
                  f"Email: {client[3]}, Телефоны: {phones}")
        return results


if __name__ == "__main__":
    try:
        with psycopg2.connect(
                database="clients_db",
                user="postgres",
                password="postgres",
                host="localhost",
                port="5432"
        ) as conn:
            print("Подключение к базе данных установлено")

            create_db(conn)

            print("\n" + "=" * 50)
            print("ДЕМОНСТРАЦИЯ РАБОТЫ ФУНКЦИЙ")
            print("=" * 50)

            print("\n1. Добавление клиентов:")
            client1_id = add_client(conn, "Иван", "Иванов", "ivan@mail.ru", ["+79161234567", "+79161234568"])
            client2_id = add_client(conn, "Петр", "Петров", "petr@mail.ru", ["+79161234569"])
            client3_id = add_client(conn, "Мария", "Сидорова", "maria@mail.ru")  # Без телефона

            list_all_clients(conn)

            print("\n2. Добавление телефона клиенту:")
            add_phone(conn, client3_id, "+79161234570")
            get_client_info(conn, client3_id)

            print("\n3. Изменение данных клиента:")
            change_client(conn, client1_id, first_name="Иван", last_name="Иванов",
                          email="ivan.new@mail.ru", phones=["+79161234567", "+79161234571"])
            get_client_info(conn, client1_id)

            print("\n4. Поиск клиентов:")
            print("По имени 'Иван':")
            find_client(conn, first_name="Иван")

            print("\nПо телефону '+79161234569':")
            find_client(conn, phone="+79161234569")

            print("\nПо email 'maria@mail.ru':")
            find_client(conn, email="maria@mail.ru")

            print("\n5. Удаление телефона:")
            delete_phone(conn, client1_id, "+79161234571")
            get_client_info(conn, client1_id)

            print("\n6. Удаление клиента:")
            delete_client(conn, client2_id)

            print("\n7. Финальный список клиентов:")
            list_all_clients(conn)

    except psycopg2.OperationalError as e:
        print(f"Ошибка подключения к базе данных: {e}")
        print("Убедитесь, что:")
        print("1. PostgreSQL запущен")
        print("2. База данных 'clients_db' существует")
        print("3. Правильно указаны параметры подключения")
    except Exception as e:
        print(f"Произошла ошибка: {e}")
    finally:
        if 'conn' in locals():
            conn.close()
            print("\nСоединение с базой данных закрыто")
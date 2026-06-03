import mysql.connector
import datetime

class Database:
    def __init__(self, db_name='banker.db'):
        self.db_name = db_name
        self.init_db()

    def get_connection(self):
        return mysql.connector.connect(
            host="13.212.150.216",
            port=3306,
            user="simpleprog",
            password="jf83hj032fjkldsa",
            database="simpleprog_db"
        )

    def init_db(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS hideaway_users (
                user_id BIGINT PRIMARY KEY,
                balance BIGINT DEFAULT 0,
                last_daily TEXT,
                last_dice TEXT,
                last_hf TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS hideaway_inventory (
                user_id BIGINT,
                item_name VARCHAR(255),
                quantity INT DEFAULT 1,
                PRIMARY KEY (user_id, item_name)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS hideaway_shop (
                item_name VARCHAR(255) PRIMARY KEY,
                price BIGINT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS hideaway_settings (
                setting_key VARCHAR(255) PRIMARY KEY,
                setting_value TEXT
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS hideaway_rewards (
                reward_type VARCHAR(255),
                target_id BIGINT,
                amount BIGINT,
                is_category BOOLEAN DEFAULT 0,
                PRIMARY KEY (reward_type, target_id)
            )
        ''')
        
        conn.commit()
        conn.close()

    # --- User Management ---

    def get_user_data(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT balance, last_daily, last_dice, last_hf FROM hideaway_users WHERE user_id = %s', (user_id,))
        row = cursor.fetchone()
        
        if row is None:
            cursor.execute('INSERT INTO hideaway_users (user_id, balance) VALUES (%s, 0)', (user_id,))
            conn.commit()
            row = (0, None, None, None)
        
        conn.close()
        return row

    def update_balance(self, user_id, amount):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('UPDATE hideaway_users SET balance = balance + %s WHERE user_id = %s', (amount, user_id))
        if cursor.rowcount == 0:
            cursor.execute('INSERT INTO hideaway_users (user_id, balance) VALUES (%s, %s)', (user_id, amount))
        conn.commit()
        conn.close()

    def set_balance(self, user_id, amount):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('UPDATE hideaway_users SET balance = %s WHERE user_id = %s', (amount, user_id))
        if cursor.rowcount == 0:
            cursor.execute('INSERT INTO hideaway_users (user_id, balance) VALUES (%s, %s)', (user_id, amount))
        conn.commit()
        conn.close()

    def update_daily_cooldown(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        now = datetime.datetime.utcnow().isoformat()
        cursor.execute('UPDATE hideaway_users SET last_daily = %s WHERE user_id = %s', (now, user_id))
        conn.commit()
        conn.close()

    def update_dice_cooldown(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        now = datetime.datetime.utcnow().isoformat()
        cursor.execute('UPDATE hideaway_users SET last_dice = %s WHERE user_id = %s', (now, user_id))
        conn.commit()
        conn.close()

    def update_hf_cooldown(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        now = datetime.datetime.utcnow().isoformat()
        cursor.execute('UPDATE hideaway_users SET last_hf = %s WHERE user_id = %s', (now, user_id))
        conn.commit()
        conn.close()

    def reset_cooldowns(self, user_id, game=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        if game == 'daily':
            cursor.execute('UPDATE hideaway_users SET last_daily = NULL WHERE user_id = %s', (user_id,))
        elif game == 'luckyhands':
            cursor.execute('UPDATE hideaway_users SET last_dice = NULL WHERE user_id = %s', (user_id,))
        elif game == 'hiddenfortune':
            cursor.execute('UPDATE hideaway_users SET last_hf = NULL WHERE user_id = %s', (user_id,))
        else:
            cursor.execute('UPDATE hideaway_users SET last_daily = NULL, last_dice = NULL, last_hf = NULL WHERE user_id = %s', (user_id,))
        conn.commit()
        conn.close()

    # --- Inventory Management ---

    def get_inventory(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT item_name, quantity FROM hideaway_inventory WHERE user_id = %s', (user_id,))
        items = cursor.fetchall()
        conn.close()
        return items

    def add_item(self, user_id, item_name, quantity=1):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO hideaway_inventory (user_id, item_name, quantity) 
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE quantity = quantity + VALUES(quantity)
        ''', (user_id, item_name, quantity))
        conn.commit()
        conn.close()

    def remove_item(self, user_id, item_name, quantity=1):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT quantity FROM hideaway_inventory WHERE user_id = %s AND item_name = %s', (user_id, item_name))
        row = cursor.fetchone()
        if row:
            if row[0] <= quantity:
                cursor.execute('DELETE FROM hideaway_inventory WHERE user_id = %s AND item_name = %s', (user_id, item_name))
            else:
                cursor.execute('UPDATE hideaway_inventory SET quantity = quantity - %s WHERE user_id = %s AND item_name = %s', (quantity, user_id, item_name))
            conn.commit()
        conn.close()

    # --- Shop Management ---

    def get_shop_items(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT item_name, price FROM hideaway_shop')
        items = cursor.fetchall()
        conn.close()
        return items

    def add_shop_item(self, item_name, price):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('REPLACE INTO hideaway_shop (item_name, price) VALUES (%s, %s)', (item_name, price))
        conn.commit()
        conn.close()

    def remove_shop_item(self, item_name):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM hideaway_shop WHERE item_name = %s', (item_name,))
        conn.commit()
        conn.close()

    # --- Leaderboards ---

    def get_richest(self, limit=10):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT user_id, balance FROM hideaway_users ORDER BY balance DESC LIMIT %s', (limit,))
        richest = cursor.fetchall()
        conn.close()
        return richest

    # --- Settings ---

    def get_setting(self, key, default=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT setting_value FROM hideaway_settings WHERE setting_key = %s', (key,))
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else default

    def set_setting(self, key, value):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('REPLACE INTO hideaway_settings (setting_key, setting_value) VALUES (%s, %s)', (key, str(value)))
        conn.commit()
        conn.close()

    # --- Rewards Management ---

    def add_reward(self, reward_type, target_id, amount, is_category=False):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            REPLACE INTO hideaway_rewards (reward_type, target_id, amount, is_category) 
            VALUES (%s, %s, %s, %s)
        ''', (reward_type, target_id, amount, 1 if is_category else 0))
        conn.commit()
        conn.close()

    def get_rewards(self, reward_type=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        if reward_type:
            cursor.execute('SELECT target_id, amount, is_category FROM hideaway_rewards WHERE reward_type = %s', (reward_type,))
        else:
            cursor.execute('SELECT reward_type, target_id, amount, is_category FROM hideaway_rewards')
        rows = cursor.fetchall()
        conn.close()
        return rows

    def remove_reward(self, reward_type, target_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM hideaway_rewards WHERE reward_type = %s AND target_id = %s', (reward_type, target_id))
        conn.commit()
        conn.close()

"""
数据库模块 - SQLite 本地存储
"""
import sqlite3
import os
from datetime import datetime, timedelta


class Database:
    def __init__(self, db_path='data/game.db'):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self.init_db()

    def get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def init_db(self):
        """初始化数据库表结构"""
        conn = self.get_conn()
        c = conn.cursor()

        c.executescript('''
            CREATE TABLE IF NOT EXISTS characters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL DEFAULT '未命名角色',
                age INTEGER DEFAULT 20,
                gender TEXT DEFAULT '女',
                personality TEXT DEFAULT '',
                appearance TEXT DEFAULT '',
                background TEXT DEFAULT '',
                speaking_style TEXT DEFAULT '',
                likes TEXT DEFAULT '',
                dislikes TEXT DEFAULT '',
                minefield TEXT DEFAULT '',
                initial_greeting TEXT DEFAULT '你好呀！很高兴认识你~',
                avatar_path TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS user_save (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL UNIQUE,
                affection INTEGER DEFAULT 20,
                affection_max INTEGER DEFAULT 100,
                dating_unlocked INTEGER DEFAULT 0,
                last_login TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                affection_change INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS affection_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL,
                change_amount INTEGER NOT NULL,
                reason TEXT DEFAULT '',
                new_total INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS gifts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                affection_bonus INTEGER DEFAULT 10,
                icon_path TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS gift_inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL,
                gift_id INTEGER NOT NULL,
                quantity INTEGER DEFAULT 1,
                UNIQUE(character_id, gift_id),
                FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE,
                FOREIGN KEY (gift_id) REFERENCES gifts(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS photos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL,
                category TEXT NOT NULL DEFAULT 'date_low',
                title TEXT DEFAULT '',
                file_path TEXT DEFAULT '',
                unlock_affection INTEGER DEFAULT 0,
                is_generated INTEGER DEFAULT 0,
                prompt TEXT DEFAULT '',
                negative_prompt TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS date_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL,
                date_type TEXT NOT NULL DEFAULT 'low',
                scene TEXT DEFAULT '',
                affection_earned INTEGER DEFAULT 0,
                scene_description TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS image_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                photo_id INTEGER NOT NULL,
                status TEXT DEFAULT 'pending',
                retry_count INTEGER DEFAULT 0,
                max_retries INTEGER DEFAULT 3,
                error_message TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (photo_id) REFERENCES photos(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL,
                title TEXT NOT NULL DEFAULT '',
                description TEXT DEFAULT '',
                affection_change INTEGER DEFAULT 0,
                event_type TEXT DEFAULT 'daily',
                is_triggered INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
            );
        ''')

        # 为旧表添加新列（不破坏已有数据）
        try:
            conn.execute("ALTER TABLE user_save ADD COLUMN is_blocked INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE user_save ADD COLUMN block_reason TEXT DEFAULT ''")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE user_save ADD COLUMN milestone INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass

        # 里程碑事件表
        c.execute('''
            CREATE TABLE IF NOT EXISTS milestone_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL,
                milestone INTEGER NOT NULL,
                triggered INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
            );
        ''')

        # 角色写真好感映射表（配图用）
        c.execute('''
            CREATE TABLE IF NOT EXISTS photo_unlocks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL,
                milestone INTEGER NOT NULL DEFAULT 0,
                label TEXT DEFAULT '',
                file_path TEXT DEFAULT '',
                FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
            );
        ''')

        # 相亲失败/拉黑记录表
        c.execute('''
            CREATE TABLE IF NOT EXISTS failure_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id INTEGER NOT NULL,
                final_affection INTEGER NOT NULL DEFAULT 0,
                failure_reason TEXT DEFAULT '',
                chat_analysis TEXT DEFAULT '',
                is_blocked INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
            );
        ''')

        # 插入默认设置
        defaults = [
            ('api_url', 'https://api.deepseek.com/v1/chat/completions'),
            ('api_key', ''),
            ('model_name', 'deepseek-chat'),
            ('admin_password', 'admin123'),
            ('decay_enabled', '1'),
            ('decay_days', '7'),
            ('decay_amount', '20'),
            ('minefield_penalty', '30'),
            ('affection_level_1', '200'),
            ('affection_level_2', '400'),
            ('affection_level_3', '600'),
            ('affection_level_4', '800'),
        ]
        c.executemany(
            'INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)',
            defaults
        )

        # 插入默认礼物
        default_gifts = [
            ('玫瑰花束', '一束鲜艳的红玫瑰，经典浪漫之选', 15),
            ('巧克力礼盒', '精美手工巧克力，甜蜜的爱的告白', 12),
            ('香水', '淡雅花香调香水，优雅迷人', 18),
            ('毛绒玩具', '软萌可爱的泰迪熊，温暖治愈', 10),
            ('项链', '精致的银色心形吊坠项链', 25),
            ('手写信', '一笔一划写下的真挚心意', 20),
            ('情侣手链', '一对刻有名字的定制手链', 22),
            ('音乐盒', '旋转木马音乐盒，播放着浪漫旋律', 16),
            ('星空投影灯', '把整个星空带到房间里', 14),
            ('围巾', '亲手织的温暖围巾，满满心意', 13),
            ('照片相册', '装满共同回忆的精美相册', 20),
            ('定制马克杯', '印有特别文字的日常马克杯', 8),
        ]
        c.executemany(
            'INSERT OR IGNORE INTO gifts (name, description, affection_bonus) VALUES (?, ?, ?)',
            default_gifts
        )

        # 插入默认角色
        c.execute('SELECT COUNT(*) FROM characters')
        if c.fetchone()[0] == 0:
            default_chars = [
                (
                    '苏小暖', 22, '女',
                    '温柔体贴的邻家女孩，大学刚毕业在设计公司实习。性格开朗但不张扬，有时会有点小害羞。喜欢小动物和烘焙，周末喜欢去咖啡馆看书。内心深处渴望一段真挚的感情，但因为曾经受过伤，对爱情既期待又害怕。',
                    '身高165cm，长发及肩，常扎低马尾。皮肤白皙，眼睛大而有神，笑起来有两个浅浅的酒窝。日常穿搭简约清新风，偏爱浅色系连衣裙。',
                    '在南方小城长大，父母是普通工薪阶层。大学学的是视觉传达设计，毕业后留在了大城市。独自租住一间小公寓，养了一只叫团子的猫咪。',
                    '语气温软，说话时经常带"呢""呀""哦"等语气词，偶尔会用颜文字。开心时会不自觉地哼歌，害羞时会小声说话。',
                    '烘焙、猫咪、雨天、老电影、手写信、薰衣草香味、星星',
                    '撒谎、冷漠、大声争吵、虫子、苦瓜、过度自恋',
                    '提及前女友或比较感情经历会让她非常不安；随意评价她的外表或穿着会让她自卑；打断她说话会让她沉默。',
                    '嗨~ 你好呀！我是小暖，很高兴认识你呢 (｡･ω･｡) 你叫什么名字呀？'
                ),
                (
                    '林若晴', 25, '女',
                    '知性优雅的职场精英，在一家知名互联网公司担任产品经理。独立自信，思维敏锐但不失温柔。工作之余热爱旅行和摄影，去过十几个国家。表面强大内心柔软，渴望被理解和呵护。',
                    '身高170cm，干练的短发微卷。五官精致立体，眼神坚定而温暖。日常穿搭商务休闲风，会议时西装外套，休息时简约针织衫配长裤。',
                    '独生女，父母都是大学教授。从小成绩优异，保送名校。毕业后选择进入互联网行业，靠自己的努力做到了产品总监。独居在市中心的高级公寓，阳台上种满了花草。',
                    '说话简洁有条理，喜欢用比喻。工作中严肃认真，私下幽默风趣。偶尔会说冷笑话，自己先笑起来。会照顾对方的感受，不会咄咄逼人。',
                    '摄影、红酒、古典音乐、旅行、园艺、深夜读书、手工咖啡',
                    '无意义的闲聊、不守时、不尊重女性、烟味、甜腻的食物',
                    '批评她的专业能力；在公共场合让她难堪；未经允许翻看她手机；说她"太强势"。',
                    '你好，我是若晴。很高兴在这里遇见你。希望我们能有愉快的交谈。'
                ),
            ]
            c.executemany(
                '''INSERT INTO characters
                (name, age, gender, personality, appearance, background,
                 speaking_style, likes, dislikes, minefield, initial_greeting)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                default_chars
            )

            # 为默认角色创建5档初始写真槽位
            for char_id in [1, 2]:
                photo_categories = [
                    ('normal', 'Normal Photo', 'masterpiece, best quality, 1girl, solo, casual outfit, daily life, cozy room, afternoon light, natural relaxed pose, gentle smile', '', 200),
                    ('advanced', 'Advanced Photo', 'masterpiece, best quality, 1girl, solo, elegant dress, date scene, romantic restaurant, candlelight, beautiful atmosphere, slight blush', '', 400),
                    ('ambiguous', 'Ambiguous Photo', 'masterpiece, best quality, 1girl, solo, intimate close-up, charming outfit, warm romantic atmosphere, shy blush, tender expression, cinematic depth of field', '', 600),
                    ('passionate', 'Passionate Photo', 'masterpiece, best quality, 1girl, solo, stunning dress, passionate loving gaze, night scenery, starry sky, magical atmosphere, cinematic lighting', '', 800),
                    ('ultimate', 'Ultimate Photo', 'masterpiece, best quality, 1girl, solo, ultimate portrait, wedding dress or goddess attire, divine radiance, tears of joy, emotional peak, ethereal god rays, 8k, absolute masterpiece', '', 1000),
                ]
                for cat, title, prompt, neg, unlock in photo_categories:
                    c.execute(
                        '''INSERT INTO photos
                        (character_id, category, title, prompt, negative_prompt, unlock_affection)
                        VALUES (?, ?, ?, ?, ?, ?)''',
                        (char_id, cat, title, prompt, neg, unlock)
                    )

        conn.commit()
        conn.close()

    # ==================== 角色操作 ====================

    def get_all_characters(self):
        conn = self.get_conn()
        rows = conn.execute('SELECT * FROM characters ORDER BY id').fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_character(self, char_id):
        conn = self.get_conn()
        row = conn.execute('SELECT * FROM characters WHERE id = ?', (char_id,)).fetchone()
        conn.close()
        return dict(row) if row else None

    def create_character(self, data):
        conn = self.get_conn()
        c = conn.cursor()
        c.execute('''INSERT INTO characters
            (name, age, gender, personality, appearance, background,
             speaking_style, likes, dislikes, minefield, initial_greeting)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
            (data.get('name', ''), data.get('age', 20), data.get('gender', '女'),
             data.get('personality', ''), data.get('appearance', ''),
             data.get('background', ''), data.get('speaking_style', ''),
             data.get('likes', ''), data.get('dislikes', ''),
             data.get('minefield', ''), data.get('initial_greeting', '你好！')))
        char_id = c.lastrowid
        conn.commit()
        conn.close()

        return char_id

    def update_character(self, char_id, data):
        conn = self.get_conn()
        conn.execute('''UPDATE characters SET
            name=?, age=?, gender=?, personality=?, appearance=?,
            background=?, speaking_style=?, likes=?, dislikes=?,
            minefield=?, initial_greeting=?
            WHERE id=?''',
            (data.get('name', ''), data.get('age', 20), data.get('gender', '女'),
             data.get('personality', ''), data.get('appearance', ''),
             data.get('background', ''), data.get('speaking_style', ''),
             data.get('likes', ''), data.get('dislikes', ''),
             data.get('minefield', ''), data.get('initial_greeting', '你好！'),
             char_id))
        conn.commit()
        conn.close()

    def delete_character(self, char_id):
        conn = self.get_conn()
        conn.execute('DELETE FROM characters WHERE id = ?', (char_id,))
        conn.commit()
        conn.close()

    # ==================== 存档操作 ====================

    def get_or_create_save(self, char_id):
        conn = self.get_conn()
        row = conn.execute('SELECT * FROM user_save WHERE character_id = ?', (char_id,)).fetchone()
        if not row:
            conn.execute(
                'INSERT INTO user_save (character_id, affection, affection_max, last_login) VALUES (?, 20, 100, ?)',
                (char_id, datetime.now().isoformat())
            )
            conn.commit()
            row = conn.execute('SELECT * FROM user_save WHERE character_id = ?', (char_id,)).fetchone()
        else:
            conn.execute(
                'UPDATE user_save SET last_login = ? WHERE character_id = ?',
                (datetime.now().isoformat(), char_id)
            )
            conn.commit()
            row = conn.execute('SELECT * FROM user_save WHERE character_id = ?', (char_id,)).fetchone()
        conn.close()
        return dict(row)

    def update_save(self, char_id, **kwargs):
        conn = self.get_conn()
        sets = ', '.join(f'{k}=?' for k in kwargs)
        values = list(kwargs.values()) + [char_id]
        conn.execute(f'UPDATE user_save SET {sets} WHERE character_id=?', values)
        conn.commit()
        conn.close()

    def reset_save(self, char_id):
        conn = self.get_conn()
        conn.execute('DELETE FROM user_save WHERE character_id=?', (char_id,))
        conn.execute('DELETE FROM chat_history WHERE character_id=?', (char_id,))
        conn.execute('DELETE FROM affection_log WHERE character_id=?', (char_id,))
        conn.execute('DELETE FROM date_records WHERE character_id=?', (char_id,))
        conn.execute('DELETE FROM gift_inventory WHERE character_id=?', (char_id,))
        conn.commit()
        conn.close()

    def unlock_dating(self, char_id):
        conn = self.get_conn()
        conn.execute(
            'UPDATE user_save SET dating_unlocked=1, affection_max=1000 WHERE character_id=?',
            (char_id,)
        )
        conn.commit()
        conn.close()

    # ==================== 聊天记录 ====================

    def add_chat_message(self, char_id, role, content, affection_change=0):
        conn = self.get_conn()
        conn.execute(
            'INSERT INTO chat_history (character_id, role, content, affection_change) VALUES (?, ?, ?, ?)',
            (char_id, role, content, affection_change)
        )
        conn.commit()
        conn.close()

    def get_chat_history(self, char_id, limit=50):
        conn = self.get_conn()
        rows = conn.execute(
            'SELECT * FROM chat_history WHERE character_id=? ORDER BY created_at DESC LIMIT ?',
            (char_id, limit)
        ).fetchall()
        conn.close()
        return [dict(r) for r in reversed(rows)]

    def count_chats(self, char_id):
        conn = self.get_conn()
        row = conn.execute('SELECT COUNT(*) as c FROM chat_history WHERE character_id=?', (char_id,)).fetchone()
        conn.close()
        return row['c'] if row else 0

    # ==================== 好感度记录 ====================

    def add_affection_log(self, char_id, change_amount, reason, new_total):
        conn = self.get_conn()
        conn.execute(
            'INSERT INTO affection_log (character_id, change_amount, reason, new_total) VALUES (?, ?, ?, ?)',
            (char_id, change_amount, reason, new_total)
        )
        conn.commit()
        conn.close()

    def get_affection_log(self, char_id, limit=30):
        conn = self.get_conn()
        rows = conn.execute(
            'SELECT * FROM affection_log WHERE character_id=? ORDER BY created_at DESC LIMIT ?',
            (char_id, limit)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # ==================== 礼物操作 ====================

    def get_all_gifts(self):
        conn = self.get_conn()
        rows = conn.execute('SELECT * FROM gifts ORDER BY id').fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_gift(self, gift_id):
        conn = self.get_conn()
        row = conn.execute('SELECT * FROM gifts WHERE id=?', (gift_id,)).fetchone()
        conn.close()
        return dict(row) if row else None

    def create_gift(self, data):
        conn = self.get_conn()
        c = conn.cursor()
        c.execute(
            'INSERT INTO gifts (name, description, affection_bonus) VALUES (?, ?, ?)',
            (data.get('name', ''), data.get('description', ''), data.get('affection_bonus', 10))
        )
        gid = c.lastrowid
        conn.commit()
        conn.close()
        return gid

    def update_gift(self, gift_id, data):
        conn = self.get_conn()
        conn.execute(
            'UPDATE gifts SET name=?, description=?, affection_bonus=? WHERE id=?',
            (data.get('name', ''), data.get('description', ''), data.get('affection_bonus', 10), gift_id)
        )
        conn.commit()
        conn.close()

    def delete_gift(self, gift_id):
        conn = self.get_conn()
        conn.execute('DELETE FROM gifts WHERE id=?', (gift_id,))
        conn.commit()
        conn.close()

    def get_gift_inventory(self, char_id):
        conn = self.get_conn()
        rows = conn.execute(
            '''SELECT gi.*, g.name, g.description, g.affection_bonus
               FROM gift_inventory gi JOIN gifts g ON gi.gift_id=g.id
               WHERE gi.character_id=?''',
            (char_id,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def add_gift_to_inventory(self, char_id, gift_id, quantity=1):
        conn = self.get_conn()
        row = conn.execute(
            'SELECT * FROM gift_inventory WHERE character_id=? AND gift_id=?',
            (char_id, gift_id)
        ).fetchone()
        if row:
            conn.execute(
                'UPDATE gift_inventory SET quantity=quantity+? WHERE character_id=? AND gift_id=?',
                (quantity, char_id, gift_id)
            )
        else:
            conn.execute(
                'INSERT INTO gift_inventory (character_id, gift_id, quantity) VALUES (?, ?, ?)',
                (char_id, gift_id, quantity)
            )
        conn.commit()
        conn.close()

    def count_gifts_given(self, char_id):
        conn = self.get_conn()
        row = conn.execute(
            'SELECT COALESCE(SUM(quantity), 0) as c FROM gift_inventory WHERE character_id=?',
            (char_id,)
        ).fetchone()
        conn.close()
        return row['c'] if row else 0

    # ==================== 写真/相册操作 ====================

    def get_photos(self, char_id):
        conn = self.get_conn()
        rows = conn.execute(
            'SELECT * FROM photos WHERE character_id=? ORDER BY unlock_affection ASC',
            (char_id,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_all_photos_raw(self):
        conn = self.get_conn()
        rows = conn.execute(
            '''SELECT p.*, c.name as character_name
               FROM photos p JOIN characters c ON p.character_id=c.id
               ORDER BY p.character_id, p.unlock_affection'''
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_unlocked_photos(self, char_id, affection):
        conn = self.get_conn()
        rows = conn.execute(
            'SELECT * FROM photos WHERE character_id=? AND unlock_affection <= ? ORDER BY unlock_affection ASC',
            (char_id, affection)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def check_photo_unlocks(self, char_id, new_affection):
        """检查新解锁的写真"""
        conn = self.get_conn()
        rows = conn.execute(
            '''SELECT * FROM photos WHERE character_id=?
               AND unlock_affection > 0 AND unlock_affection <= ?
               AND is_generated=0
               ORDER BY unlock_affection ASC''',
            (char_id, new_affection)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def add_photo(self, char_id, category, title, prompt, negative_prompt, unlock_affection):
        conn = self.get_conn()
        c = conn.cursor()
        c.execute(
            '''INSERT INTO photos (character_id, category, title, prompt, negative_prompt, unlock_affection)
               VALUES (?, ?, ?, ?, ?, ?)''',
            (char_id, category, title, prompt, negative_prompt, unlock_affection)
        )
        pid = c.lastrowid
        conn.commit()
        conn.close()
        return pid

    def update_photo_prompt(self, photo_id, prompt, negative_prompt, title=None):
        conn = self.get_conn()
        if title is not None:
            conn.execute(
                'UPDATE photos SET prompt=?, negative_prompt=?, title=? WHERE id=?',
                (prompt, negative_prompt, title, photo_id)
            )
        else:
            conn.execute(
                'UPDATE photos SET prompt=?, negative_prompt=? WHERE id=?',
                (prompt, negative_prompt, photo_id)
            )
        conn.commit()
        conn.close()

    def update_photo_path(self, photo_id, file_path):
        conn = self.get_conn()
        conn.execute(
            'UPDATE photos SET file_path=?, is_generated=1 WHERE id=?',
            (file_path, photo_id)
        )
        conn.commit()
        conn.close()

    def get_photo(self, photo_id):
        conn = self.get_conn()
        row = conn.execute('SELECT * FROM photos WHERE id=?', (photo_id,)).fetchone()
        conn.close()
        return dict(row) if row else None

    def get_photo_by_character_category(self, character_id, category):
        """按角色和分类查找写真（用于upsert去重）"""
        conn = self.get_conn()
        row = conn.execute(
            'SELECT * FROM photos WHERE character_id=? AND category=? ORDER BY id LIMIT 1',
            (character_id, category)
        ).fetchone()
        conn.close()
        return dict(row) if row else None

    def delete_photo(self, photo_id):
        """删除写真记录，返回文件路径以便删除磁盘文件"""
        conn = self.get_conn()
        row = conn.execute('SELECT file_path FROM photos WHERE id=?', (photo_id,)).fetchone()
        file_path = row['file_path'] if row else None
        # 先删除关联的队列记录
        conn.execute('DELETE FROM image_queue WHERE photo_id=?', (photo_id,))
        # 删除写真记录
        conn.execute('DELETE FROM photos WHERE id=?', (photo_id,))
        conn.commit()
        conn.close()
        return file_path

    def delete_empty_prompt_photos(self):
        """删除所有空Prompt的无用写真记录，返回 (id, file_path) 列表供磁盘清理"""
        conn = self.get_conn()
        rows = conn.execute(
            "SELECT id, file_path FROM photos WHERE prompt = '' OR prompt IS NULL"
        ).fetchall()
        conn.close()

        results = []
        for row in rows:
            fp = row['file_path']
            self.delete_photo(row['id'])
            results.append((row['id'], fp))
        return results

    def reset_chat_and_affection(self, char_id):
        """仅清零聊天记录和好感度，保留约会解锁状态和礼物背包"""
        conn = self.get_conn()
        conn.execute('DELETE FROM chat_history WHERE character_id=?', (char_id,))
        conn.execute('DELETE FROM affection_log WHERE character_id=?', (char_id,))
        # 重置好感度为初始值20，上限恢复100
        conn.execute(
            'UPDATE user_save SET affection=20, affection_max=100, dating_unlocked=0 WHERE character_id=?',
            (char_id,)
        )
        conn.commit()
        conn.close()

    # ==================== 拉黑/好感度检查 ====================

    def block_character(self, char_id, reason=''):
        """拉黑角色，记录失败原因"""
        conn = self.get_conn()
        save = conn.execute('SELECT * FROM user_save WHERE character_id=?', (char_id,)).fetchone()
        if save:
            conn.execute(
                'UPDATE user_save SET is_blocked=1, block_reason=? WHERE character_id=?',
                (reason, char_id)
            )
        conn.commit()
        conn.close()

    def is_blocked(self, char_id):
        """检查是否已被拉黑"""
        conn = self.get_conn()
        row = conn.execute('SELECT is_blocked FROM user_save WHERE character_id=?', (char_id,)).fetchone()
        conn.close()
        return row and row['is_blocked'] == 1

    def add_failure_record(self, char_id, final_affection, failure_reason, chat_analysis='', is_blocked=0):
        """添加相亲失败记录"""
        conn = self.get_conn()
        conn.execute(
            'INSERT INTO failure_records (character_id, final_affection, failure_reason, chat_analysis, is_blocked) VALUES (?, ?, ?, ?, ?)',
            (char_id, final_affection, failure_reason, chat_analysis, is_blocked)
        )
        conn.commit()
        conn.close()

    def get_failure_record(self, char_id):
        """获取最近的失败记录"""
        conn = self.get_conn()
        row = conn.execute(
            'SELECT * FROM failure_records WHERE character_id=? ORDER BY created_at DESC LIMIT 1',
            (char_id,)
        ).fetchone()
        conn.close()
        return dict(row) if row else None

    def reset_block_and_affection(self, char_id):
        """重置拉黑状态和好感度"""
        conn = self.get_conn()
        conn.execute(
            'UPDATE user_save SET is_blocked=0, block_reason="", affection=20, affection_max=100, dating_unlocked=0 WHERE character_id=?',
            (char_id,)
        )
        conn.execute('DELETE FROM chat_history WHERE character_id=?', (char_id,))
        conn.execute('DELETE FROM affection_log WHERE character_id=?', (char_id,))
        conn.execute('DELETE FROM date_records WHERE character_id=?', (char_id,))
        conn.execute('DELETE FROM gift_inventory WHERE character_id=?', (char_id,))
        conn.commit()
        conn.close()

    # ==================== 里程碑系统 ====================

    def get_milestone(self, char_id):
        """获取当前已触发的最高里程碑"""
        conn = self.get_conn()
        row = conn.execute(
            'SELECT milestone FROM user_save WHERE character_id=?', (char_id,)
        ).fetchone()
        conn.close()
        return row['milestone'] if row else 0

    def set_milestone(self, char_id, milestone):
        """更新已触发的里程碑"""
        conn = self.get_conn()
        conn.execute(
            'UPDATE user_save SET milestone=? WHERE character_id=?',
            (milestone, char_id)
        )
        conn.commit()
        conn.close()

    def record_milestone_event(self, char_id, milestone):
        """记录一次里程碑事件"""
        conn = self.get_conn()
        conn.execute(
            'INSERT INTO milestone_events (character_id, milestone, triggered) VALUES (?, ?, 1)',
            (char_id, milestone)
        )
        conn.commit()
        conn.close()

    def get_photo_unlock(self, char_id, milestone):
        """获取某个里程碑对应的写真"""
        conn = self.get_conn()
        row = conn.execute(
            'SELECT * FROM photo_unlocks WHERE character_id=? AND milestone=? LIMIT 1',
            (char_id, milestone)
        ).fetchone()
        conn.close()
        return dict(row) if row else None

    def set_photo_unlock(self, char_id, milestone, label, file_path=''):
        """设置里程碑写真映射"""
        conn = self.get_conn()
        existing = conn.execute(
            'SELECT id FROM photo_unlocks WHERE character_id=? AND milestone=?',
            (char_id, milestone)
        ).fetchone()
        if existing:
            conn.execute(
                'UPDATE photo_unlocks SET label=?, file_path=? WHERE id=?',
                (label, file_path, existing['id'])
            )
        else:
            conn.execute(
                'INSERT INTO photo_unlocks (character_id, milestone, label, file_path) VALUES (?, ?, ?, ?)',
                (char_id, milestone, label, file_path)
            )
        conn.commit()
        conn.close()

    def get_photo_unlocks(self, char_id):
        """获取角色所有写真解锁映射"""
        conn = self.get_conn()
        rows = conn.execute(
            'SELECT * FROM photo_unlocks WHERE character_id=? ORDER BY milestone ASC',
            (char_id,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # ==================== 约会记录 ====================

    def add_date_record(self, char_id, date_type, scene, affection_earned, description=''):
        conn = self.get_conn()
        conn.execute(
            '''INSERT INTO date_records (character_id, date_type, scene, affection_earned, scene_description)
               VALUES (?, ?, ?, ?, ?)''',
            (char_id, date_type, scene, affection_earned, description)
        )
        conn.commit()
        conn.close()

    def get_date_history(self, char_id):
        conn = self.get_conn()
        rows = conn.execute(
            'SELECT * FROM date_records WHERE character_id=? ORDER BY created_at DESC LIMIT 20',
            (char_id,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def count_dates(self, char_id):
        conn = self.get_conn()
        row = conn.execute('SELECT COUNT(*) as c FROM date_records WHERE character_id=?', (char_id,)).fetchone()
        conn.close()
        return row['c'] if row else 0

    # ==================== 设置操作 ====================

    def get_setting(self, key, default=''):
        conn = self.get_conn()
        row = conn.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
        conn.close()
        return row['value'] if row else default

    def set_setting(self, key, value):
        conn = self.get_conn()
        conn.execute('INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)', (key, value))
        conn.commit()
        conn.close()

    def get_all_settings(self):
        conn = self.get_conn()
        rows = conn.execute('SELECT * FROM settings ORDER BY key').fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # ==================== 事件操作 ====================

    def add_event(self, char_id, title, description, affection_change, event_type='daily'):
        conn = self.get_conn()
        conn.execute(
            'INSERT INTO events (character_id, title, description, affection_change, event_type) VALUES (?, ?, ?, ?, ?)',
            (char_id, title, description, affection_change, event_type)
        )
        conn.commit()
        conn.close()

    def get_today_event(self, char_id):
        conn = self.get_conn()
        row = conn.execute(
            '''SELECT * FROM events WHERE character_id=?
               AND is_triggered=0 AND date(created_at)=date('now')
               ORDER BY RANDOM() LIMIT 1''',
            (char_id,)
        ).fetchone()
        if row:
            conn.execute('UPDATE events SET is_triggered=1 WHERE id=?', (row['id'],))
            conn.commit()
        conn.close()
        return dict(row) if row else None

    # ==================== 生图队列 ====================

    def add_to_image_queue(self, photo_id):
        conn = self.get_conn()
        c = conn.cursor()
        c.execute('INSERT INTO image_queue (photo_id, status) VALUES (?, ?)', (photo_id, 'pending'))
        qid = c.lastrowid
        conn.commit()
        conn.close()
        return qid

    def get_image_queue(self):
        conn = self.get_conn()
        rows = conn.execute(
            '''SELECT iq.*, p.title, p.category, c.name as character_name
               FROM image_queue iq
               JOIN photos p ON iq.photo_id=p.id
               JOIN characters c ON p.character_id=c.id
               ORDER BY iq.created_at DESC'''
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def update_queue_status(self, queue_id, status, error=''):
        conn = self.get_conn()
        conn.execute(
            'UPDATE image_queue SET status=?, error_message=? WHERE id=?',
            (status, error, queue_id)
        )
        conn.commit()
        conn.close()

    def get_failed_queue_items(self):
        conn = self.get_conn()
        rows = conn.execute(
            'SELECT * FROM image_queue WHERE status=? AND retry_count < max_retries',
            ('failed',)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_pending_queue_count(self):
        conn = self.get_conn()
        row = conn.execute(
            "SELECT COUNT(*) as c FROM image_queue WHERE status='pending' OR status='processing'"
        ).fetchone()
        conn.close()
        return row['c'] if row else 0

    def increment_retry(self, queue_id):
        conn = self.get_conn()
        conn.execute('UPDATE image_queue SET retry_count=retry_count+1 WHERE id=?', (queue_id,))
        conn.commit()
        conn.close()

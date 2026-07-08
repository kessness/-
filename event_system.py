"""
事件系统 - 日常支线事件触发
"""
import random
from datetime import datetime


class EventSystem:
    DAILY_EVENTS = [
        {
            'title': '🌅 晨间问候',
            'description': '早上好！今天阳光很好，想和你一起吃早餐呢。',
            'affection_range': (2, 5),
            'type': 'daily',
        },
        {
            'title': '🍰 烘焙时光',
            'description': '今天试着做了新的甜点，想让你第一个尝尝！',
            'affection_range': (3, 7),
            'type': 'daily',
        },
        {
            'title': '📖 读书分享',
            'description': '最近在读一本很有趣的书，想和你分享里面的故事。',
            'affection_range': (2, 5),
            'type': 'daily',
        },
        {
            'title': '🎬 电影推荐',
            'description': '看了一部超棒的电影，觉得你一定会喜欢，一起看吗？',
            'affection_range': (3, 6),
            'type': 'daily',
        },
        {
            'title': '🌧️ 雨天心情',
            'description': '外面下雨了...这种天气最适合窝在一起聊天了。',
            'affection_range': (2, 4),
            'type': 'daily',
        },
        {
            'title': '🎵 心动旋律',
            'description': '偶然听到一首歌，旋律让我想起了你...',
            'affection_range': (4, 8),
            'type': 'daily',
        },
        {
            'title': '⭐ 星空夜话',
            'description': '今晚星星好亮！要是能和你一起看就好了...',
            'affection_range': (5, 10),
            'type': 'special',
        },
        {
            'title': '💌 秘密信件',
            'description': '其实...有些话一直想对你说，但总是说不出口...',
            'affection_range': (5, 12),
            'type': 'special',
        },
        {
            'title': '🎁 小惊喜',
            'description': '路过一家小店，看到了一个很适合你的东西，就买下来了...',
            'affection_range': (4, 9),
            'type': 'special',
        },
        {
            'title': '🌸 季节变化',
            'description': '换季了，记得多穿点衣服哦。感冒的话我会心疼的。',
            'affection_range': (3, 6),
            'type': 'daily',
        },
        {
            'title': '😴 晚安时刻',
            'description': '有点困了...但在睡觉之前还想再和你聊一会儿。',
            'affection_range': (2, 5),
            'type': 'daily',
        },
        {
            'title': '🐱 宠物趣事',
            'description': '今天我家猫咪做了件特别搞笑的事，笑死我了！',
            'affection_range': (2, 4),
            'type': 'daily',
        },
    ]

    MINE_EVENTS = [
        {
            'title': '💔 心情低落',
            'description': '今天发生了一些不太开心的事...能听我说说吗？',
            'affection_range': (-10, -3),
            'type': 'mine',
        },
        {
            'title': '😞 小小误会',
            'description': '刚才那句话让我有点难过...你可能不是故意的，但我确实有点在意。',
            'affection_range': (-8, -2),
            'type': 'mine',
        },
        {
            'title': '🌧️ 情绪低谷',
            'description': '今天不知道为什么，心情特别不好。不是因为你，只是...需要一些安慰。',
            'affection_range': (-5, -1),
            'type': 'mine',
        },
    ]

    def __init__(self, db):
        self.db = db

    def check_daily_event(self, char_id):
        """检查并触发日常事件"""
        # 30%概率触发
        if random.random() < 0.3:
            return self._trigger_random_event(char_id)
        return None

    def _trigger_random_event(self, char_id):
        """触发随机事件"""
        # 80%正面事件，20%负面事件
        if random.random() < 0.8:
            event = random.choice(self.DAILY_EVENTS)
        else:
            event = random.choice(self.MINE_EVENTS)

        affection_change = random.randint(*event['affection_range'])

        # 记录到数据库
        self.db.add_event(
            char_id, event['title'], event['description'],
            affection_change, event['type']
        )

        # 应用好感变化
        if affection_change != 0:
            save = self.db.get_or_create_save(char_id)
            new_affection = save['affection'] + affection_change
            new_affection = max(0, min(save['affection_max'], new_affection))
            self.db.update_save(char_id, affection=new_affection)
            self.db.add_affection_log(
                char_id, affection_change,
                f"随机事件：{event['title']}",
                new_affection
            )

        return {
            **event,
            'affection_change': affection_change,
        }

    def trigger_special_event(self, char_id, event_type='special'):
        """手动触发特殊事件"""
        specials = [e for e in self.DAILY_EVENTS if e['type'] == event_type]
        if not specials:
            specials = self.DAILY_EVENTS

        event = random.choice(specials)
        affection_change = random.randint(*event['affection_range'])

        self.db.add_event(
            char_id, event['title'], event['description'],
            affection_change, event_type
        )

        return {**event, 'affection_change': affection_change}

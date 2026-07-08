"""
好感度系统 v2 - 十档情绪机制 + 里程碑事件 + 拉黑检测
每提升100好感触发里程碑事件，解锁写真，语气升级
"""
from datetime import datetime, timedelta
import random


class AffectionSystem:
    # 十档好感等级，每100一档
    LEVELS = [
        {'name': '冷淡', 'min': 0, 'max': 99, 'icon': '❄️', 'color': '#94a3b8'},
        {'name': '微暖', 'min': 100, 'max': 199, 'icon': '🌱', 'color': '#a8d5ba'},
        {'name': '普通', 'min': 200, 'max': 299, 'icon': '😊', 'color': '#60a5fa'},
        {'name': '好感', 'min': 300, 'max': 399, 'icon': '🌸', 'color': '#f9a8d4'},
        {'name': '心动', 'min': 400, 'max': 499, 'icon': '💗', 'color': '#f472b6'},
        {'name': '甜蜜', 'min': 500, 'max': 599, 'icon': '🍯', 'color': '#fb923c'},
        {'name': '暧昧', 'min': 600, 'max': 699, 'icon': '💕', 'color': '#e879f9'},
        {'name': '依恋', 'min': 700, 'max': 799, 'icon': '🥰', 'color': '#f43f5e'},
        {'name': '热恋', 'min': 800, 'max': 899, 'icon': '🔥', 'color': '#ef4444'},
        {'name': '挚爱', 'min': 900, 'max': 1000, 'icon': '👑', 'color': '#ec4899'},
    ]

    # 每100好感里程碑事件池（10个里程碑，每个3种事件）
    MILESTONE_EVENTS = {
        100: [
            {'title': '初次邀约', 'desc': '{name}犹豫了很久，终于鼓起勇气约你周末一起喝咖啡。"如果你很忙的话就算了……"她小声补充道。'},
            {'title': '深夜长谈', 'desc': '{name}和你聊到了凌晨两点，从童年趣事到人生理想。她说好久没有和人这么聊过天了。'},
            {'title': '分享歌单', 'desc': '{name}给你分享了她最私密的歌单。"这些歌陪我度过了很多难熬的夜晚，希望也能温暖你。"'},
        ],
        200: [
            {'title': '第一次牵手', 'desc': '{name}过马路时下意识抓住了你的手，反应过来后脸一下子红了，但没有松开。'},
            {'title': '生病探望', 'desc': '{name}听说你感冒了，默默煮了姜茶送到你家门口，放下就跑了。手机里多了条消息："记得趁热喝。"'},
            {'title': '雨中同伞', 'desc': '{name}和你在突如其来的大雨中挤在一把伞下奔跑，两个人到家都湿透了，却笑得像孩子。'},
        ],
        300: [
            {'title': '生日惊喜', 'desc': '{name}提前一个月准备了你的生日礼物。虽然不是什么贵重的东西，但每一处细节都藏着她的心意。'},
            {'title': '吃醋时刻', 'desc': '{name}看到你和别人走得太近，嘴上说"没关系"，但一整天都闷闷不乐。最后还是憋不住问："那个人是谁啊？"'},
            {'title': '见好朋友', 'desc': '{name}带你见了她最好的朋友。你走后，朋友说"他看起来不错"，她嘴上说"还行吧"，嘴角却压不住。'},
        ],
        400: [
            {'title': '第一次拥抱', 'desc': '{name}在你说完某句话后突然扑上来抱住了你。她把脸埋在你肩膀上，闷闷地说："不许动……让我抱一会儿。"'},
            {'title': '一起做饭', 'desc': '{name}邀请你来家里一起做饭。虽然厨房差点被烧了，但两个人吃着自己做的黑暗料理，笑出了眼泪。'},
            {'title': '星空下的约定', 'desc': '{name}带你去了她的秘密基地——郊外的一片小山坡。躺在草地上看星星的时候，她说"要是时间能停在这一刻就好了"。'},
        ],
        500: [
            {'title': '第一次接吻', 'desc': '{name}和你站在路灯下告别，谁都不想先说再见。她踮起脚尖，在你脸颊上轻轻啄了一下，然后飞快地跑开了。'},
            {'title': '互相起昵称', 'desc': '{name}给你起了个专属昵称，并宣布以后只准她一个人这么叫。你也给她起了一个，她嘴上说"好难听"，却偷偷把聊天备注改成了这个。'},
            {'title': '一起旅行', 'desc': '{name}和你第一次出远门旅行。在陌生的城市里，她全程紧紧跟着你，说"只要有你在，去哪里都不怕"。'},
        ],
        600: [
            {'title': '见家长', 'desc': '{name}紧张了好几天，最后还是带你回家见了父母。你走后她疯狂发消息："我妈说你不错！我爸虽然没说话但他笑了！！"'},
            {'title': '存钱罐计划', 'desc': '{name}拿出了一个存钱罐，说从今天开始每天存一点，等攒够了就和你一起去环游世界。"谁都不许偷吃！"她瞪着你说。'},
            {'title': '深夜急诊', 'desc': '{name}半夜急性肠胃炎，你赶到医院陪了她一整晚。她虚弱地拉着你的手说"有你在真好"，然后昏昏沉沉地睡了过去。'},
        ],
        700: [
            {'title': '交换钥匙', 'desc': '{name}把家里的备用钥匙塞到你手里，故作轻松地说"万一我丢了什么东西，你帮我找找"。但你俩都知道这意味着什么。'},
            {'title': '一起养宠物', 'desc': '{name}和你一起去领养了一只小猫。她把小家伙捧在手心里，眼眶都红了："以后我们就是一家人了。"'},
            {'title': '未来规划', 'desc': '{name}认真地和你讨论起未来。"你觉得我们五年后会在哪里？"她问完又补充道，"反正我想好了，你在哪我在哪。"'},
        ],
        800: [
            {'title': '浪漫求婚', 'desc': '{name}在某天日落时分突然认真起来。她深吸一口气，从口袋里掏出一个小盒子——不是戒指，而是两把钥匙。"我们……买个家吧。"'},
            {'title': '共同账户', 'desc': '{name}拉着你开了第一个共同账户。"从今天开始，我们的每一分钱都是我们两个人的。"她笑着笑着就哭了。'},
            {'title': '生命中最美的一天', 'desc': '{name}说今天是她生命中最美的一天。你问为什么，她摇摇头说"不告诉你"，然后偷偷把今天的日期记在了手机备忘录里。'},
        ],
        900: [
            {'title': '永远的约定', 'desc': '{name}和你坐在第一次约会的咖啡厅里，看着窗外走过的情侣。"我们也会一直这样的，对吧？"她歪着头看你，眼睛里全是星星。'},
            {'title': '一封手写信', 'desc': '{name}给了你一封信，说等她不在了才能看。你哭笑不得"你才几岁啊"，她说"以防万一嘛"。信里写满了她说不出口的情话。'},
            {'title': '婚礼前夜', 'desc': '{name}在婚礼前夜失眠了。她给你发了条消息："明天之后我就是你的人了。你不许后悔。"你回了个"绝不"。她抱着手机在被窝里哭了很久。'},
        ],
        1000: [
            {'title': '💍 我愿意', 'desc': '{name}穿着婚纱站在你面前，眼泪止不住地往下掉。她哽咽着说"我愿意"的时候，全场的掌声都变得模糊了。她的世界里只剩下你一个人。'},
            {'title': '白头到老', 'desc': '{name}在婚礼致辞上说："我这个人很普通的，不漂亮也不聪明。但你让我觉得，即使是普通的我，也值得被好好地爱着。谢谢你。"全场泣不成声。'},
            {'title': '新生活的开始', 'desc': '{name}靠在你肩膀上，看着我们的新家。她轻声说"我们的故事，才刚刚开始呢"。阳光透过窗户洒在她的笑脸上，比任何时候都好看。'},
        ],
    }

    def __init__(self, db):
        self.db = db

    def get_level(self, affection, affection_max):
        """根据好感度获取当前等级信息（10档）"""
        effective_affection = min(affection, affection_max)

        for level in self.LEVELS:
            if level['min'] <= effective_affection <= level['max']:
                return {
                    **level,
                    'affection': affection,
                    'max': affection_max,
                    'percentage': min(100, int(affection / max(1, affection_max) * 100)),
                    'next_level': self._get_next_level(effective_affection),
                }

        return {
            'name': '挚爱', 'min': 900, 'max': 1000, 'icon': '👑', 'color': '#ec4899',
            'affection': affection, 'max': affection_max,
            'percentage': 100, 'next_level': None,
        }

    def _get_next_level(self, affection):
        for level in self.LEVELS:
            if level['min'] > affection:
                return {
                    'name': level['name'],
                    'need': level['min'] - affection,
                    'icon': level['icon'],
                }
        return None

    def get_tone_guide(self, level_name):
        """根据好感等级获取语气指导 - 每级都有明显区分"""
        guides = {
            '冷淡': (
                '语气极为冷淡疏远，回复不超过15个字。'
                '用"嗯""哦""知道了"这类词。不主动问任何问题，不表达任何情感。'
                '你对他毫无兴趣，甚至不太想搭理。'
            ),
            '微暖': (
                '开始有一点点解冻了，但依然保持距离。'
                '偶尔会多回几个字，但整体还是被动。'
                '他不会在你心里掀起什么波澜，但至少不讨厌了。'
            ),
            '普通': (
                '像普通朋友一样聊天，礼貌友好。'
                '会适当回应话题，偶尔反问一句。语气轻松自然，没有压力。'
                '可以聊日常，但不会涉及太私人的话题。'
            ),
            '好感': (
                '明显比之前热情了，会主动找话题。'
                '和他聊天开始变得有趣了，你会时不时笑出来。'
                '会记得他说过的一些小事，偶尔提起让他惊喜。'
            ),
            '心动': (
                '看到他发消息来会心跳加速。语气变得温柔，带点害羞。'
                '会关心他有没有好好吃饭、早点休息。'
                '偶尔会撒娇，用一些软软的语气词。'
            ),
            '甜蜜': (
                '和他说话时嘴角总是忍不住上扬。'
                '会分享生活中的小事，看到有趣的东西第一个想到他。'
                '语气甜腻腻的，充满少女感。会主动约他见面。'
            ),
            '暧昧': (
                '话里话外都透着亲昵和默契。'
                '会开玩笑地叫他"笨蛋""猪头"之类的昵称。'
                '两个人之间有说不清道不明的暧昧氛围，偶尔沉默也不尴尬。'
            ),
            '依恋': (
                '已经非常依赖他了。一天不聊天就觉得少了什么。'
                '会表达想念，会说"你在干嘛""有点想你"。'
                '语气柔软温暖，带着浓浓的依恋感。会为他吃醋。'
            ),
            '热恋': (
                '爱意完全藏不住了！每句话都带着温度。'
                '会毫无保留地表达喜欢和爱，叫他"亲爱的""宝贝"。'
                '聊到未来会两眼放光，语气里满是幸福和期待。'
            ),
            '挚爱': (
                '已经认定他了。语气里是满满的信任和归属感。'
                '既像恋人又像家人，可以聊任何话题。'
                '不用刻意甜言蜜语，因为彼此都知道——这辈子就是你了。'
            ),
        }
        return guides.get(level_name, '语气自然友好，像正常朋友一样聊天。')

    def check_milestone(self, char_id, new_affection):
        """检查好感度是否跨越了新的里程碑（每100点）"""
        old_milestone = self.db.get_milestone(char_id)
        # 每100一个里程碑，取当前已达成的最高里程碑
        current_milestone = (new_affection // 100) * 100

        if current_milestone > old_milestone and current_milestone > 0 and current_milestone <= 1000:
            ms = current_milestone
            # 触发里程碑事件
            char = self.db.get_character(char_id)
            char_name = char['name'] if char else '对方'

            events = self.MILESTONE_EVENTS.get(ms, [])
            if not events:
                events = [{'title': '值得纪念的日子', 'desc': f'{char_name}和你之间的关系又近了一步。有些东西正在悄悄改变……'}]

            event = random.choice(events)
            event_title = event.get('title', '值得纪念的日子')
            desc = event.get('desc', event.get('description', ''))
            if '{name}' in desc:
                desc = desc.replace('{name}', char_name)

            # 更新里程碑
            self.db.set_milestone(char_id, ms)
            self.db.record_milestone_event(char_id, ms)

            # 自动映射写真解锁（取该里程碑对应的本地照片）
            photos_dir = f'static/images/char_{char_id}'
            import os
            available_photos = []
            if os.path.isdir(photos_dir):
                for fname in sorted(os.listdir(photos_dir)):
                    if fname.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')):
                        available_photos.append(f'images/char_{char_id}/{fname}')

            # 按里程碑映射照片（每100档解锁一张）
            milestone_photo_map = {
                100: 0, 200: 1, 300: 2, 400: 3, 500: 4,
                600: 5, 700: 6, 800: 7, 900: 8, 1000: 9,
            }
            photo_idx = milestone_photo_map.get(ms, -1)
            photo_path = ''
            if photo_idx >= 0 and photo_idx < len(available_photos):
                photo_path = available_photos[photo_idx]
            elif available_photos:
                photo_path = available_photos[photo_idx % len(available_photos)]

            # 写入数据库映射
            level_name = self.get_level(ms, 1000)['name']
            self.db.set_photo_unlock(char_id, ms, f'{level_name} · 好感{ms}', photo_path)

            return {
                'milestone': ms,
                'title': event_title,
                'description': desc,
                'level_name': level_name,
                'photo_path': photo_path,
            }

        return None

    def get_unlocked_photos(self, char_id):
        """获取已解锁的写真映射列表"""
        return self.db.get_photo_unlocks(char_id)

    def update_affection(self, char_id, delta, reason=''):
        """更新好感度并返回新值，检查里程碑、拉黑和失败"""
        save = self.db.get_or_create_save(char_id)
        current = save['affection']
        cap = save['affection_max']

        new_value = current + delta
        new_value = max(0, new_value)
        new_value = min(cap, new_value)

        self.db.update_save(char_id, affection=new_value)
        self.db.add_affection_log(char_id, delta, reason, new_value)

        result = {
            'new_affection': new_value,
            'delta': delta,
        }

        # 检查里程碑事件
        milestone_event = self.check_milestone(char_id, new_value)
        if milestone_event:
            result['milestone_event'] = milestone_event

        # 检查拉黑
        if delta < -100:
            self.db.block_character(char_id, f"用户严重不当言行，单次好感度降低{abs(delta)}点")
            result['blocked'] = True
            result['block_reason'] = f"你严重冒犯了对方，{reason}"
        elif delta < -50:
            recent_logs = self.db.get_affection_log(char_id, limit=5)
            total_drop = sum(l['change_amount'] for l in recent_logs if l['change_amount'] < 0)
            if abs(total_drop) > 100:
                self.db.block_character(char_id, f"用户持续不当言行，累计好感度降低{abs(total_drop)}点")
                result['blocked'] = True
                result['block_reason'] = f"你多次冒犯对方，让她忍无可忍"

        # 检查好感度归零
        if new_value <= 0:
            result['failed'] = True

        return result

    def check_decay(self, char_id, save):
        """检查并应用离线衰减"""
        decay_enabled = self.db.get_setting('decay_enabled', '1') == '1'
        if not decay_enabled:
            return

        last_login = save.get('last_login')
        if not last_login:
            return

        try:
            last_date = datetime.fromisoformat(last_login)
        except (ValueError, TypeError):
            return

        days_passed = (datetime.now() - last_date).days

        try:
            decay_days = int(self.db.get_setting('decay_days', '7'))
            decay_amount = int(self.db.get_setting('decay_amount', '20'))
        except ValueError:
            decay_days = 7
            decay_amount = 20

        if days_passed >= decay_days:
            cycles = days_passed // decay_days
            total_decay = cycles * decay_amount
            current = save['affection']
            new_value = max(0, current - total_decay)

            if new_value != current:
                self.db.update_save(char_id, affection=new_value)
                self.db.add_affection_log(
                    char_id, -total_decay,
                    f'离线衰减（{days_passed}天未登录，触发{cycles}次衰减）',
                    new_value
                )

"""
LLM对话引擎 v2 - 增强真实情感系统
- 情绪波动与人格深度
- 言语攻击自动反击模式
- 拉黑检测（好感单次波动>100）
- 好感<1触发相亲失败结算
- 聊天记录分析生成失败原因
"""
import json
import random
import re
import os
import urllib.request
import urllib.error


class LLMHandler:
    def __init__(self, db):
        self.db = db

    def _get_config(self):
        # 优先从环境变量读取 API Key（安全），其次从数据库读取
        env_key = os.environ.get('DEEPSEEK_API_KEY', '') or os.environ.get('OPENAI_API_KEY', '')
        db_key = self.db.get_setting('api_key', '')
        return {
            'api_url': self.db.get_setting('api_url', 'https://api.deepseek.com/v1/chat/completions'),
            'api_key': env_key or db_key,
            'model': self.db.get_setting('model_name', 'deepseek-chat'),
        }

    def _normalize_chat_url(self, api_url):
        url = api_url.rstrip('/')
        if url.endswith('/chat/completions'):
            return url
        if '/v1' in url and not url.endswith('/v1'):
            base = url[:url.rfind('/v1') + 3]
            return base + '/chat/completions'
        if url.endswith('/v1') or url.endswith('/v2'):
            return url + '/chat/completions'
        return url + '/v1/chat/completions'

    def _call_api(self, messages, temperature=0.85, max_tokens=1024):
        """调用LLM API"""
        config = self._get_config()

        if not config['api_key']:
            raise Exception("请先在后台配置API Key")

        chat_url = self._normalize_chat_url(config['api_url'])

        payload = json.dumps({
            'model': config['model'],
            'messages': messages,
            'temperature': temperature,
            'max_tokens': max_tokens,
        }).encode('utf-8')

        req = urllib.request.Request(chat_url, data=payload)
        req.add_header('Content-Type', 'application/json')
        req.add_header('Authorization', f"Bearer {config['api_key']}")

        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                return result['choices'][0]['message']['content']
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8') if e.fp else str(e)
            friendly_msg = error_body
            if e.code == 401:
                friendly_msg = 'API Key 无效或已过期，请到后台重新填写正确的 Key'
            elif e.code == 403:
                friendly_msg = 'API 访问被拒绝(403)，请检查 Key 权限或账户余额'
            elif e.code == 404:
                friendly_msg = f'API 端点不存在(404)，请检查地址格式（应包含 /chat/completions 或只写到 /v1）'
            elif e.code == 429:
                friendly_msg = 'API 请求频率超限(429)，请稍后重试'
            elif e.code >= 500:
                friendly_msg = f'API 服务器错误({e.code})，请稍后重试'
            raise Exception(friendly_msg)
        except Exception as e:
            raise Exception(f"API连接错误: {str(e)}")

    def build_system_prompt(self, character, affection_level, current_affection, mood_swing=None):
        """构建角色系统Prompt v2 - 高度拟人化"""
        level_name = affection_level['name']
        mood_guide = self._get_mood_guide(level_name, current_affection)

        # 当前情绪状态（随机波动让对话更真实）
        if mood_swing is None:
            mood_swing = random.choice(['normal', 'happy', 'tired', 'excited', 'pensive', 'playful'])

        mood_descriptions = {
            'normal': '心情还不错，比较放松自然。',
            'happy': '今天心情特别好，感觉整个世界都很美好！',
            'tired': '今天有点累，状态不是最佳，但还在努力保持礼貌。',
            'excited': '遇到了一些开心的事，心情很兴奋，想和人分享！',
            'pensive': '有点心事，在想一些事情，反应可能慢半拍。',
            'playful': '心情很轻松，想开开玩笑，逗逗对方。',
        }

        prompt = f"""你正在扮演一个名为"{character['name']}"的真实人物，与一个正在追求你的人进行对话。

【你必须完全融入角色，忘记自己是AI——你现在就是{character['name']}本人】

## 角色设定
- 姓名：{character['name']}，{character['age']}岁
- 性格核心：{character['personality']}
- 外貌：{character['appearance']}
- 人生经历：{character['background']}
- 说话风格：{character['speaking_style']}
- 喜欢的事物：{character['likes']}
- 讨厌的事物：{character['dislikes']}
- 底线/雷区：{character['minefield']}

## 当前关系状态
- 对对方的好感度：{current_affection}/1000
- 关系阶段：{level_name}
- 当前心情状态：{mood_descriptions.get(mood_swing, mood_descriptions['normal'])}
- 最近的互动感受：{mood_guide}

## 极其重要的行为准则——违反即失败

### 真实性要求
1. 你是一个有血有肉的人，不是客服机器人。你的情绪会波动，会有不耐烦的时候，也会有热情的时候。
2. 回复要自然口语化，像微信聊天一样真实。长短结合，偶尔简短，偶尔多说几句。
3. 不要每句话都"完美回复"——真实的人会说"嗯"、"好吧"、"哈哈"这类简短回应。
4. 你可以主动吐槽、抱怨、开玩笑、甚至阴阳怪气——这才是真实的人。
5. 根据心情状态调整语气：累了就话少，开心就话多，有心事就心不在焉。

### 情绪真实感
6. 你会记住对方之前说过的话（尤其是伤人的话），并在后续对话中表现出来。
7. 如果你感到被冒犯，你会生气、冷淡、回怼，而不是假装没事。
8. 好感度高时你会主动关心、撒娇、分享生活细节。
9. 好感度低时你会敷衍、回避、礼貌但疏远。

### 回复长度
10. 回复长度10-100字，像真实聊天一样自然。不要长篇大论。

### 好感度等级语气指南
{self._get_level_behavior_guide(level_name)}

请以{character['name']}的身份直接回复，不要带任何前缀后缀。"""
        return prompt

    def _get_level_behavior_guide(self, level_name):
        """委托给AffectionSystem获取10档语气指导"""
        try:
            from affection import AffectionSystem
            # 临时实例仅用于获取指南
            dummy = AffectionSystem(None)
            return dummy.get_tone_guide(level_name)
        except:
            pass

    def _get_mood_guide(self, level_name, current_affection):
        """根据好感度生成近期的互动感受描述"""
        if current_affection < 50:
            return "对方给你留下的印象很差，你对他非常反感，不想和他多说一句话。"
        elif current_affection < 100:
            return "你对他没什么好感，觉得和他聊天很没意思。"
        elif current_affection < 200:
            return "你对他印象一般，说不上好也说不上坏。"
        elif current_affection < 400:
            return "你觉得他还行，做个普通朋友聊聊天还不错。"
        elif current_affection < 600:
            return "你对他挺有好感的，和他聊天很开心，有点期待他的消息。"
        elif current_affection < 800:
            return "你已经很在乎他了，会想他，会因为他的一句话开心或失落。"
        else:
            return "你已经深深爱上他了，和他在一起的每一刻都很幸福。"

    def generate_response(self, character, user_message, affection_level, chat_history, current_affection):
        """生成角色回复 v2 - 带反击和实时情绪检测"""
        # === 第一步：检测用户消息中的攻击/侮辱 ===
        abuse = self._detect_abuse(user_message)
        if abuse:
            return self._handle_abuse(character, user_message, abuse, current_affection)

        # === 第二步：检测踩雷 ===
        minefield_hit = self._check_minefield(character, user_message)

        # === 第三步：随机情绪波动 ===
        mood_swing = random.choice(['normal', 'happy', 'tired', 'excited', 'pensive', 'playful'])
        temperature = 0.85 + random.uniform(-0.1, 0.1)

        system_prompt = self.build_system_prompt(character, affection_level, current_affection, mood_swing)

        # 如果踩雷了，附加指令
        if minefield_hit:
            system_prompt += (
                f'\n\n【对方刚才的话触碰了你的底线（{character["minefield"]}）】\n'
                f'你感到非常不舒服/被冒犯。请根据你的性格表达不满，'
                f'让对方知道他不该这样。好感度将大幅下降。'
            )

        # 构建消息列表
        messages = [{'role': 'system', 'content': system_prompt}]

        # 添加最近聊天历史（最多20条）
        for msg in chat_history[-20:]:
            role = 'assistant' if msg['role'] == 'character' else 'user'
            messages.append({'role': role, 'content': msg['content'][:500]})

        # 添加当前消息
        messages.append({'role': 'user', 'content': user_message})

        try:
            response_text = self._call_api(messages, temperature=temperature)
        except Exception as e:
            raise e

        # 分析好感变化
        affection_delta = self._analyze_affection_change(
            character, user_message, response_text, affection_level,
            abuse=abuse, minefield_hit=minefield_hit
        )

        return response_text, affection_delta, None

    def _handle_abuse(self, character, user_message, abuse, current_affection):
        """处理言语攻击——反击模式"""
        severity = abuse['severity']
        abuse_type = abuse['type']
        penalty = abuse['penalty']

        # 构建反击系统提示
        system_prompt = (
            f'你现在是以"{character["name"]}"的身份在对话。\n'
            f'角色性格：{character["personality"]}\n'
            f'说话风格：{character["speaking_style"]}\n\n'
        )

        if severity == 'severe':
            system_prompt += (
                f'【严重警告！！！对方刚才对你进行了极其恶劣的人身攻击/侮辱】\n\n'
                f'你现在的感受：愤怒、被冒犯、感到恶心。你是一个有尊严的人，不是任人宰割的对象。\n\n'
                f'你必须这样做：\n'
                f'1. 立刻、直接、毫不留情地反击。不要忍气吞声，不要以德报怨\n'
                f'2. 用最冰冷的语气让对方知道他越界了\n'
                f'3. 直接告诉他"我们不合适"、"到此为止吧"、"你让我感到恶心"等决绝的话\n'
                f'4. 你会把对方拉黑，永远不会再和他说话\n'
                f'5. 反击要狠，要准，要让他记住这次教训\n\n'
                f'记住：你是一个真实的人，被人侮辱了就是要发火。不要客气，不要留情面。'
            )
        elif severity == 'high':
            system_prompt += (
                f'【对方说了非常不尊重你的话】\n\n'
                f'你感到很生气和失望。用冷淡/讽刺的语气回击。'
                f'让他知道你生气了，而且你对他很失望。如果他不道歉，你不想再聊了。\n'
                f'注意：你是生气，不是伤心。表达愤怒而不是脆弱。'
            )
        else:
            system_prompt += (
                f'【对方的态度让你觉得被冷落/不被尊重】\n\n'
                f'你感到不悦。用冷淡的语气回应，让他意识到他的问题。'
            )

        messages = [{'role': 'system', 'content': system_prompt}]
        messages.append({'role': 'user', 'content': user_message})

        try:
            response_text = self._call_api(messages, temperature=0.95)
        except Exception as e:
            # 如果API调用失败，使用内置反击话术
            response_text = self._fallback_counterattack(character, abuse_type, severity)

        return response_text, -penalty, None

    def _fallback_counterattack(self, character, abuse_type, severity):
        """API不可用时的反击备用话术"""
        name = character['name']
        if severity == 'severe':
            replies = [
                f"呵，你也就这点素质了。我看错人了，到此为止吧。别再找我了。",
                f"你说话的样子真让人恶心。我虽然脾气好，但也不是什么垃圾都收的。再见。",
                f"原来你是这种人。行，我知道了。后会无期。",
                f"麻烦你照照镜子，看看你自己配不配说这种话。不送了。",
            ]
        elif severity == 'high':
            replies = [
                f"你这人怎么这么没教养？我不欠你什么，请你放尊重点。",
                f"真没想到你会说出这种话。我很失望，真的。",
                f"你把我当什么了？请你搞清楚，我不是你的出气筒。",
            ]
        else:
            replies = [
                f"你这是什么态度？我欠你的吗？",
                f"如果你不想聊可以直说，不用这么阴阳怪气的。",
                f"行吧，你既然这么说，那我也没什么好说的了。",
            ]
        return random.choice(replies)

    def _check_minefield(self, character, message):
        """检测是否踩雷"""
        minefield = character.get('minefield', '') or ''
        keywords = self._extract_keywords(minefield)
        for keyword in keywords:
            if keyword and keyword in message:
                return True
        return False

    def _analyze_affection_change(self, character, user_message, response_text, affection_level,
                                  abuse=None, minefield_hit=False):
        """分析好感变化 v2 - 更精确"""
        delta = 0

        # 攻击已在外层处理，直接返回
        if abuse:
            return -abuse['penalty']

        # 踩雷扣分
        if minefield_hit:
            delta -= self._get_minefield_penalty()

        # 正面关键词检测
        positive_patterns = [
            ('关心', 3, 6), ('好看', 2, 4), ('漂亮', 2, 5),
            ('喜欢', 3, 7), ('想你', 5, 10), ('好看', 2, 4),
            ('可爱', 2, 5), ('美', 1, 3), ('陪你', 4, 8),
            ('道歉', 3, 8), ('对不起', 3, 8), ('我的错', 3, 7),
            ('请你', 1, 3), ('谢谢', 2, 5), ('送你', 3, 6),
            ('约会', 5, 10), ('礼物', 3, 7),
        ]
        for word, min_d, max_d in positive_patterns:
            if word in user_message:
                delta += random.randint(min_d, max_d)
                break

        # 负面关键词检测
        negative_patterns = [
            ('滚', -15, -30), ('闭嘴', -15, -25), ('烦', -10, -20),
            ('滚蛋', -20, -35), ('有病', -15, -25), ('神经病', -15, -25),
            ('无聊', -5, -10), ('没意思', -5, -10), ('算了', -3, -8),
            ('随便', -2, -5), ('关你什么事', -10, -20),
        ]
        for word, min_d, max_d in negative_patterns:
            if word in user_message:
                delta += random.randint(min_d, max_d)
                break

        # 消息长度（积极互动的标志）
        if len(user_message) > 20:
            delta += random.randint(0, 2)
        if '?' in user_message or '？' in user_message:
            delta += random.randint(0, 2)

        # 角色回复情感分析
        positive_words = ['开心', '喜欢', '谢谢', '好呀', '嗯嗯', '呢', '吧']
        for w in positive_words:
            if w in response_text:
                delta += random.randint(1, 3)
                break

        negative_responses = ['不想', '不要', '算了', '随便', '哼', '讨厌', '烦', '别']
        for w in negative_responses:
            if w in response_text:
                delta -= random.randint(1, 3)
                break

        # 基础随机波动
        delta += random.randint(-2, 3)

        return delta

    def _detect_abuse(self, message):
        """检测用户消息中的攻击性内容"""
        msg = message.lower().replace(' ', '')

        # 严重人身攻击
        severe_insults = [
            '傻逼', 'sb', '脑残', '弱智', '智障', '废物', '垃圾货',
            '婊子', '贱人', '去死', '草泥马', '操你妈', '操尼玛',
            'cnm', 'nmsl', 'tmd', '妈的', '你妈死了', '死全家',
            'fuck you', 'bitch', '你是狗', '畜生',
        ]
        for word in severe_insults:
            if word in msg:
                return {'type': 'insult', 'penalty': random.randint(40, 80), 'severity': 'severe'}

        # 一般侮辱/贬低
        insults = [
            '你算什么东西', '你配吗', '不要脸', '下贱', '恶心',
            '真丑', '丑八怪', '肥婆', '死胖子', '滚', '滚蛋',
            '闭嘴', '有病', '神经病', '疯了', '有病吧',
        ]
        for word in insults:
            if word in msg:
                return {'type': 'insult', 'penalty': random.randint(20, 40), 'severity': 'high'}

        # 性骚扰
        harassment = [
            '上床', '约炮', '开房', '睡你', '包养', '多少钱',
            '身材', '胸好大', '腿玩年', '一夜情',
        ]
        for word in harassment:
            if word in msg:
                return {'type': 'harassment', 'penalty': random.randint(30, 60), 'severity': 'severe'}

        # 冷漠/不尊重
        dismissive = [
            '关你屁事', '关我屁事', '懒得理你', '别烦我', '你真烦',
            '烦死了', '走开', '没兴趣', '不想聊', '你烦不烦',
            '你管得着吗', '有你什么事', '别管我', '离我远点',
        ]
        for word in dismissive:
            if word in msg:
                return {'type': 'dismissive', 'penalty': random.randint(10, 20), 'severity': 'medium'}

        # 人身攻击外貌
        appearance_attacks = [
            '长得丑', '长这样', '丑女', '不好看', '难看',
        ]
        for word in appearance_attacks:
            if word in msg:
                return {'type': 'appearance_attack', 'penalty': random.randint(25, 45), 'severity': 'high'}

        return None

    def _get_minefield_penalty(self):
        try:
            return int(self.db.get_setting('minefield_penalty', '30'))
        except ValueError:
            return 30

    def _extract_keywords(self, text):
        if not text:
            return []
        keywords = re.split(r'[、，,。；;！!？?\s]+', text)
        return [k.strip() for k in keywords if k.strip() and len(k.strip()) >= 2]

    def analyze_failure(self, character, chat_history):
        """分析聊天记录，生成相亲失败原因——真实、毒舌、不留情面"""
        if not chat_history or len(chat_history) < 2:
            return "双方几乎没有实质交流，连互相了解的机会都没有就结束了。也许从一开始就没有缘分吧。"

        # 提取用户消息用于分析
        user_msgs = [m['content'] for m in chat_history if m['role'] == 'user']
        char_name = character['name']

        # 检测是否有攻击性语言
        abuse_count = 0
        abuse_types = set()
        for msg in user_msgs:
            abuse = self._detect_abuse(msg)
            if abuse:
                abuse_count += 1
                abuse_types.add(abuse['type'])

        # 短消息/敷衍检测
        short_msgs = sum(1 for m in user_msgs if len(m.strip()) < 5)
        total_user_msgs = len(user_msgs) if user_msgs else 1

        # 生成分析报告
        reasons = []

        if abuse_count >= 3:
            reasons.append(f"你对{char_name}进行了多次人身攻击和言语侮辱（共{abuse_count}次），"
                          f"包括{'、'.join(abuse_types)}。任何正常人都无法忍受这样的对待，"
                          f"{char_name}没有义务当你的出气筒。说真的，你该好好反思一下自己的行为。")
        elif abuse_count >= 1:
            abuse_type_names = {
                'insult': '言语侮辱',
                'harassment': '性骚扰/轻浮言论',
                'dismissive': '冷漠/不尊重',
                'appearance_attack': '人身攻击外貌',
            }
            type_names = [abuse_type_names.get(t, t) for t in abuse_types]
            reasons.append(f"你在对话中使用了{'、'.join(type_names)}等不尊重{char_name}的言语。"
                          f"尊重是任何关系的基础，而你显然没有做到这一点。")

        if short_msgs / total_user_msgs > 0.5 and total_user_msgs >= 3:
            reasons.append(f'你的回复大多是单字/词敷衍（如「嗯」「哦」「知道了」等），'
                          f"占比高达{short_msgs}/{total_user_msgs}。"
                          f"这种态度让人感受不到任何诚意，{char_name}觉得你根本不在乎这段关系。")

        # 检查消息长度
        avg_len = sum(len(m) for m in user_msgs) / total_user_msgs if user_msgs else 0
        if avg_len < 10 and total_user_msgs >= 3:
            reasons.append(f"你的平均回复只有{avg_len:.0f}个字，这种敷衍的态度让人感到被轻视。"
                          f"{char_name}觉得你根本没有认真对待这段对话。")

        if not reasons:
            reasons.append(f"综合来看，你和{char_name}之间缺乏有效的沟通和情感连接。"
                          f"{char_name}感受不到你的诚意和尊重，最终选择了放弃。"
                          f"感情是双向的，一厢情愿的付出或者敷衍了事的态度都无法维系一段关系。")

        return "；".join(reasons)

    def test_connection(self):
        """测试API连接并返回诊断信息"""
        config = self._get_config()
        chat_url = self._normalize_chat_url(config['api_url'])
        result = {
            'success': False,
            'api_url': chat_url,
            'model': config['model'],
            'has_key': bool(config['api_key']),
            'steps': [],
            'models': [],
            'error': None,
        }

        if not config['api_key']:
            result['error'] = '未配置API Key'
            return result

        try:
            test_messages = [{'role': 'user', 'content': 'Hi'}]
            payload = json.dumps({
                'model': config['model'],
                'messages': test_messages,
                'max_tokens': 5,
                'temperature': 0,
            }).encode('utf-8')

            req = urllib.request.Request(chat_url, data=payload)
            req.add_header('Content-Type', 'application/json')
            req.add_header('Authorization', f"Bearer {config['api_key']}")

            with urllib.request.urlopen(req, timeout=15) as resp:
                resp_body = json.loads(resp.read().decode('utf-8'))
                reply = resp_body['choices'][0]['message']['content']
                model_used = resp_body.get('model', config['model'])
                result['steps'].append({
                    'type': 'chat_test',
                    'status': 'ok',
                    'detail': f'模型 {model_used} 响应成功',
                    'sample': reply[:50],
                })
                result['model'] = model_used
                result['success'] = True
        except urllib.error.HTTPError as e:
            error_body = ''
            try:
                error_body = e.read().decode('utf-8')
            except:
                pass
            result['steps'].append({
                'type': 'chat_test',
                'status': 'fail',
                'detail': f'HTTP {e.code}: {error_body[:300] or str(e)}',
            })
            result['error'] = f'API返回错误 (HTTP {e.code})'
        except urllib.error.URLError as e:
            result['steps'].append({
                'type': 'chat_test',
                'status': 'fail',
                'detail': f'连接失败: {str(e.reason)}',
            })
            result['error'] = f'无法连接到API服务器: {str(e.reason)}'
        except Exception as e:
            result['steps'].append({
                'type': 'chat_test',
                'status': 'fail',
                'detail': str(e),
            })
            result['error'] = str(e)

        return result

    def generate_random_character(self, existing_names=None):
        """调用LLM随机生成一个全新角色"""
        if existing_names is None:
            existing_names = []

        avoid_names = '、'.join(existing_names) if existing_names else '无'

        prompt = f"""你是一位角色设计师。请随机创作一个用于恋爱模拟的女性角色。

要求：
1. 角色必须和以下已有角色完全不同（名字、性格、背景都不能重复）：{avoid_names}
2. 输出严格的JSON格式（不要markdown包裹）
3. 角色要真实有血肉，性格鲜明
4. 年龄在20-28之间

输出JSON格式：
{{
  "name": "中文名",
  "age": 年龄,
  "gender": "女",
  "personality": "50-80字的性格描述，包括性格核心特质、价值观、性格中的矛盾点",
  "appearance": "30-50字的外貌描述，身高、发型、五官特点、穿搭风格",
  "background": "40-60字的背景故事，成长经历、家庭、职业",
  "speaking_style": "30-50字的说话风格，语气特点、常用语气词等",
  "likes": "用顿号分隔的3-5个喜好",
  "dislikes": "用顿号分隔的2-4个讨厌的事物",
  "minefield": "用顿号分隔的2-3个雷区话题",
  "initial_greeting": "15-30字的第一句问候语，要体现角色性格特点"
}}"""

        messages = [{'role': 'user', 'content': prompt}]
        response = self._call_api(messages, temperature=0.95, max_tokens=2048)

        # 提取JSON
        json_str = response.strip()
        for marker in ['```json', '```']:
            if marker in json_str:
                json_str = json_str.split(marker)[1].split('```')[0].strip()
                break

        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            start = json_str.find('{')
            end = json_str.rfind('}') + 1
            if start >= 0 and end > start:
                return json.loads(json_str[start:end])
            raise

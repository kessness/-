"""
相亲模拟 - 主应用入口（部署版）
移除ComfyUI，角色写真使用文件夹静态图片
增加管理员认证、相亲失败结算、拉黑机制
"""
import os
import json
import random
import time
from datetime import datetime, timedelta
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, session, send_from_directory
from database import Database
from llm_handler import LLMHandler
from affection import AffectionSystem
from event_system import EventSystem
from gift_system import GiftSystem

load_dotenv()  # 从 .env 文件加载环境变量

app = Flask(__name__)
app.secret_key = 'dating_sim_secret_key_2024'
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024

# 初始化各系统
db = Database('data/game.db')
llm = LLMHandler(db)
affection_sys = AffectionSystem(db)
event_sys = EventSystem(db)
gift_sys = GiftSystem(db)

# ==================== 辅助函数 ====================

def get_admin_password():
    return db.get_setting('admin_password', 'admin123')

def check_admin():
    """检查当前会话是否为管理员"""
    return session.get('is_admin', False)

def get_character_photos(char_id):
    """从static/images/char_{char_id}/目录获取角色写真"""
    photo_dir = os.path.join('static', 'images', f'char_{char_id}')
    photo_list = []
    if os.path.isdir(photo_dir):
        for fname in sorted(os.listdir(photo_dir)):
            if fname.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')):
                photo_list.append({
                    'file_path': f'images/char_{char_id}/{fname}',
                    'title': os.path.splitext(fname)[0],
                    'filename': fname,
                })
    return photo_list

# ==================== 用户登录 ====================

def get_username():
    return session.get('username', '')

@app.route('/api/login', methods=['POST'])
def api_login():
    """用户输入名字登录 - 每次登录自动重置所有角色的拉黑状态"""
    data = request.json
    name = data.get('name', '').strip()
    if not name:
        return jsonify({'success': False, 'error': '请输入名字'}), 400
    if len(name) > 20:
        return jsonify({'success': False, 'error': '名字太长，请控制在20字以内'}), 400

    session['username'] = name

    # 每次登录自动重置所有拉黑状态，让用户重新开始
    characters = db.get_all_characters()
    reset_count = 0
    for char in characters:
        if db.is_blocked(char['id']):
            db.reset_block_and_affection(char['id'])
            reset_count += 1

    return jsonify({'success': True, 'name': name, 'reset_count': reset_count})

@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.pop('username', None)
    return jsonify({'success': True})

@app.route('/api/check-login', methods=['GET'])
def api_check_login():
    name = session.get('username', '')
    return jsonify({'logged_in': bool(name), 'name': name})

# ==================== 页面路由 ====================

@app.route('/')
def index():
    """角色选角大厅 - 游客可访问"""
    characters = db.get_all_characters()
    char_data = []
    for char in characters:
        save = db.get_or_create_save(char['id'])
        photos = get_character_photos(char['id'])
        portrait = photos[0] if photos else None
        is_blocked = db.is_blocked(char['id'])
        char_data.append({
            **char,
            'save': save,
            'portrait': portrait,
            'is_blocked': is_blocked,
        })
    return render_template('index.html', characters=char_data)

@app.route('/character/<int:char_id>')
def character_page(char_id):
    """角色主页"""
    character = db.get_character(char_id)
    if not character:
        return "角色不存在", 404

    save = db.get_or_create_save(char_id)
    affection_sys.check_decay(char_id, save)

    # 检查是否被拉黑
    blocked = db.is_blocked(char_id)
    failure = db.get_failure_record(char_id) if blocked else None

    affection_level = affection_sys.get_level(save['affection'], save['affection_max'])
    daily_event = event_sys.check_daily_event(char_id)

    photos = get_character_photos(char_id)
    unlocked_photos = photos  # 所有照片都可见

    stats = {
        'total_chats': db.count_chats(char_id),
        'total_dates': db.count_dates(char_id),
        'total_gifts': db.count_gifts_given(char_id)
    }

    return render_template('character.html',
                         character=character,
                         save=save,
                         affection_level=affection_level,
                         daily_event=daily_event,
                         unlocked_photos=unlocked_photos,
                         all_photos=photos,
                         stats=stats,
                         is_blocked=blocked,
                         failure=failure)

@app.route('/chat/<int:char_id>')
def chat_page(char_id):
    """聊天对话页"""
    character = db.get_character(char_id)
    if not character:
        return "角色不存在", 404

    # 检查是否被拉黑
    if db.is_blocked(char_id):
        failure = db.get_failure_record(char_id)
        return render_template('chat.html',
                             character=character,
                             save=db.get_or_create_save(char_id),
                             affection_level=affection_sys.get_level(0, 1000),
                             chat_history=[],
                             gifts=[],
                             gift_inventory=[],
                             is_blocked=True,
                             failure=failure)

    save = db.get_or_create_save(char_id)
    affection_sys.check_decay(char_id, save)
    affection_level = affection_sys.get_level(save['affection'], save['affection_max'])
    chat_history = db.get_chat_history(char_id, limit=50)
    gifts = db.get_all_gifts()
    gift_inventory = db.get_gift_inventory(char_id)

    return render_template('chat.html',
                         character=character,
                         save=save,
                         affection_level=affection_level,
                         chat_history=chat_history,
                         gifts=gifts,
                         gift_inventory=gift_inventory,
                         is_blocked=False,
                         failure=None)

@app.route('/album/<int:char_id>')
def album_page(char_id):
    """角色相册"""
    character = db.get_character(char_id)
    if not character:
        return "角色不存在", 404

    save = db.get_or_create_save(char_id)
    photos = get_character_photos(char_id)
    affection = save['affection']
    unlocked_photos_list = affection_sys.get_unlocked_photos(char_id)

    return render_template('album.html',
                         character=character,
                         save=save,
                         photos=photos,
                         affection=affection,
                         affection_sys=affection_sys,
                         unlocked_photos=unlocked_photos_list)

@app.route('/dating/<int:char_id>')
def dating_page(char_id):
    """约会场景页"""
    character = db.get_character(char_id)
    if not character:
        return "角色不存在", 404

    save = db.get_or_create_save(char_id)
    dating_unlocked = save['dating_unlocked'] == 1

    if not dating_unlocked:
        return render_template('dating.html',
                             character=character,
                             save=save,
                             dating_unlocked=False,
                             reason="好感度不足100，约会功能已锁定")

    date_history = db.get_date_history(char_id)
    return render_template('dating.html',
                         character=character,
                         save=save,
                         dating_unlocked=dating_unlocked,
                         date_history=date_history)

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    """管理员登录"""
    if request.method == 'POST':
        data = request.get_json(force=True, silent=True)
        if data is None:
            data = request.form
        password = data.get('password', '')
        if password == get_admin_password():
            session['is_admin'] = True
            return jsonify({'success': True})
        return jsonify({'success': False, 'error': '密码错误'}), 403

    return render_template('admin_login.html')

@app.route('/admin')
def admin_page():
    """后台管理页 - 需管理员权限"""
    if not check_admin():
        return render_template('admin_login.html')

    characters = db.get_all_characters()
    gifts = db.get_all_gifts()

    # 获取每个角色的本地写真列表
    photos = []
    for char in characters:
        char_photos = get_character_photos(char['id'])
        for p in char_photos:
            photos.append({**p, 'character_id': char['id'], 'character_name': char['name']})

    settings = db.get_all_settings()

    return render_template('admin.html',
                         characters=characters,
                         gifts=gifts,
                         photos=photos,
                         settings=settings)

@app.route('/admin/logout')
def admin_logout():
    session.pop('is_admin', None)
    return render_template('admin_login.html')

# ==================== API 路由 ====================

@app.route('/api/chat/send', methods=['POST'])
def api_chat_send():
    """发送聊天消息"""
    data = request.json
    char_id = data.get('char_id')
    message = data.get('message')

    if not char_id or not message:
        return jsonify({'error': '参数不完整'}), 400

    # 检查是否被拉黑
    if db.is_blocked(char_id):
        failure = db.get_failure_record(char_id)
        return jsonify({
            'error': 'blocked',
            'message': '该角色已将你拉黑，无法继续聊天',
            'failure': failure
        }), 403

    character = db.get_character(char_id)
    save = db.get_or_create_save(char_id)

    # 好感度归零检查
    if save['affection'] <= 0:
        # 生成失败分析
        chat_history = db.get_chat_history(char_id, limit=100)
        analysis = llm.analyze_failure(character, chat_history)
        # 使用local_reason先做备用
        local_reason = "你们之间的关系已经无法挽回了"
        db.add_failure_record(char_id, 0, local_reason, analysis, is_blocked=1)
        db.block_character(char_id, local_reason)
        return jsonify({
            'error': 'failed',
            'message': local_reason,
            'failure_analysis': analysis
        }), 403

    affection_level = affection_sys.get_level(save['affection'], save['affection_max'])

    # 保存用户消息
    db.add_chat_message(char_id, 'user', message)

    # 调用LLM获取回复
    chat_history = db.get_chat_history(char_id, limit=30)

    try:
        response_text, affection_delta, triggered_event = llm.generate_response(
            character=character,
            user_message=message,
            affection_level=affection_level,
            chat_history=chat_history,
            current_affection=save['affection']
        )
    except Exception as e:
        response_text = f"（连接失败，请检查API配置）\n错误：{str(e)}"
        abuse = llm._detect_abuse(message)
        if abuse:
            affection_delta = -abuse['penalty']
        else:
            affection_delta = 0
        triggered_event = None

    # 保存角色回复
    db.add_chat_message(char_id, 'character', response_text, affection_delta)

    # 更新好感度
    update_result = affection_sys.update_affection(char_id, affection_delta, f"对话互动")
    new_affection = update_result['new_affection']

    # 里程碑事件
    milestone_event = update_result.get('milestone_event')

    # 检查拉黑
    if update_result.get('blocked'):
        block_reason = update_result.get('block_reason', '对方将你拉黑')
        # 生成失败分析
        chat_history = db.get_chat_history(char_id, limit=100)
        analysis = llm.analyze_failure(character, chat_history)
        db.add_failure_record(char_id, new_affection, block_reason, analysis, is_blocked=1)
        return jsonify({
            'blocked': True,
            'block_reason': block_reason,
            'response': response_text,
            'affection_delta': affection_delta,
            'new_affection': new_affection,
            'affection_level': affection_sys.get_level(new_affection, save['affection_max']),
            'failure_analysis': analysis,
        })

    # 检查好感归零（相亲失败）
    if update_result.get('failed') or new_affection <= 0:
        chat_history = db.get_chat_history(char_id, limit=100)
        analysis = llm.analyze_failure(character, chat_history)
        local_reason = "好感度已经完全归零，对方对你失望透顶"
        db.add_failure_record(char_id, 0, local_reason, analysis, is_blocked=1)
        db.block_character(char_id, local_reason)
        return jsonify({
            'failed': True,
            'failure_analysis': analysis,
            'response': response_text,
            'affection_delta': affection_delta,
            'new_affection': 0,
            'affection_level': affection_sys.get_level(0, save['affection_max']),
        })

    new_level = affection_sys.get_level(new_affection, save['affection_max'])

    # 获取已解锁写真列表（里程碑对应）
    unlocked_photos = affection_sys.get_unlocked_photos(char_id)

    return jsonify({
        'response': response_text,
        'affection_delta': affection_delta,
        'new_affection': new_affection,
        'affection_level': new_level,
        'milestone_event': milestone_event,
        'unlocked_photos': unlocked_photos,
    })

@app.route('/api/gift/send', methods=['POST'])
def api_gift_send():
    """赠送礼物"""
    data = request.json
    char_id = data.get('char_id')
    gift_id = data.get('gift_id')

    if db.is_blocked(char_id):
        return jsonify({'error': 'blocked', 'message': '已被拉黑，无法赠送礼物'}), 403

    gift = db.get_gift(gift_id)
    if not gift:
        return jsonify({'error': '礼物不存在'}), 404

    db.add_gift_to_inventory(char_id, gift_id)
    new_affection = affection_sys.update_affection(char_id, gift['affection_bonus'], f"赠送礼物：{gift['name']}")
    new_affection_val = new_affection['new_affection']

    save = db.get_or_create_save(char_id)
    new_level = affection_sys.get_level(new_affection_val, save['affection_max'])

    # 检查约会解锁
    dating_unlocked_msg = ''
    if new_affection_val >= 100 and save['dating_unlocked'] == 0:
        db.unlock_dating(char_id)
        dating_unlocked_msg = '\n\n💕 好感度达到100！约会功能已解锁！'
        save = db.get_or_create_save(char_id)
        new_level = affection_sys.get_level(new_affection_val, save['affection_max'])

    # 生成LLM回应
    character = db.get_character(char_id)
    chat_history = db.get_chat_history(char_id, limit=20)
    affection_level = affection_sys.get_level(new_affection_val, save['affection_max'])

    try:
        gift_response, _, _ = llm.generate_response(
            character=character,
            user_message=f"[系统]用户送了一个礼物：{gift['name']}（{gift['description']}）。请自然地回应收到这个礼物的感受，表达开心。",
            affection_level=affection_level,
            chat_history=chat_history,
            current_affection=new_affection_val
        )
    except:
        gift_response = f"谢谢你送的{gift['name']}！我很喜欢！💝"

    if dating_unlocked_msg:
        gift_response += dating_unlocked_msg

    return jsonify({
        'response': gift_response,
        'affection_bonus': gift['affection_bonus'],
        'new_affection': new_affection_val,
        'affection_level': new_level,
        'gift_name': gift['name']
    })

@app.route('/api/gift/unlock-all', methods=['POST'])
def api_gift_unlock_all():
    """一键解锁全部礼物"""
    data = request.json
    char_id = data.get('char_id')

    gifts = db.get_all_gifts()
    for gift in gifts:
        db.add_gift_to_inventory(char_id, gift['id'], quantity=999)

    return jsonify({'success': True, 'message': f'已解锁{len(gifts)}种礼物，每种999个'})

@app.route('/api/dating/start', methods=['POST'])
def api_dating_start():
    """开始约会"""
    data = request.json
    char_id = data.get('char_id')
    date_type = data.get('date_type', 'low')

    save = db.get_or_create_save(char_id)

    if save['affection'] < 100:
        return jsonify({'error': '好感度不足，无法约会'}), 403

    character = db.get_character(char_id)
    affection_level = affection_sys.get_level(save['affection'], save['affection_max'])

    scenes_low = ['咖啡厅', '公园散步', '电影院', '书店', '甜品店', '游乐园', '水族馆']
    scenes_high = ['星空观测', '温泉旅行', '高级餐厅', '海边日落', '私人影院', '热气球', '游艇晚餐']
    scene = random.choice(scenes_high if date_type == 'high' else scenes_low)

    chat_history = db.get_chat_history(char_id, limit=20)

    try:
        scene_desc, affection_earned, _ = llm.generate_dating_scene(
            character=character,
            date_type=date_type,
            scene=scene,
            affection_level=affection_level,
            chat_history=chat_history,
            current_affection=save['affection']
        )
    except:
        affection_earned = random.randint(10, 20) if date_type == 'high' else random.randint(5, 10)
        scene_desc = f"你们一起去了{scene}，度过了{'浪漫而难忘' if date_type == 'high' else '愉快'}的时光。"

    db.add_date_record(char_id, date_type, scene, affection_earned)
    update_result = affection_sys.update_affection(char_id, affection_earned, f"{'高级' if date_type == 'high' else '普通'}约会：{scene}")
    new_affection = update_result['new_affection']

    new_level = affection_sys.get_level(new_affection, save['affection_max'])

    return jsonify({
        'scene': scene,
        'scene_desc': scene_desc,
        'affection_earned': affection_earned,
        'new_affection': new_affection,
        'affection_level': new_level,
        'date_type': date_type,
    })

# ==================== 管理后台API ====================

@app.route('/api/admin/save-settings', methods=['POST'])
def api_save_settings():
    """保存后台设置"""
    if not check_admin():
        return jsonify({'error': '无权限'}), 403
    data = request.json
    for key, value in data.items():
        db.set_setting(key, str(value))
    return jsonify({'success': True})

@app.route('/api/admin/save-character', methods=['POST'])
def api_save_character():
    """保存角色人设"""
    if not check_admin():
        return jsonify({'error': '无权限'}), 403
    data = request.json
    char_id = data.get('id')

    character_data = {
        'name': data.get('name'),
        'age': data.get('age'),
        'gender': data.get('gender'),
        'personality': data.get('personality'),
        'appearance': data.get('appearance'),
        'background': data.get('background'),
        'speaking_style': data.get('speaking_style'),
        'likes': data.get('likes'),
        'dislikes': data.get('dislikes'),
        'minefield': data.get('minefield'),
        'initial_greeting': data.get('initial_greeting')
    }

    if char_id:
        db.update_character(char_id, character_data)
    else:
        char_id = db.create_character(character_data)

    return jsonify({'success': True, 'character_id': char_id})

@app.route('/api/admin/generate-character', methods=['POST'])
def api_generate_character():
    """LLM随机生成全新角色"""
    if not check_admin():
        return jsonify({'error': '无权限'}), 403

    # 获取已有角色名，确保不重复
    existing = db.get_all_characters()
    existing_names = [c['name'] for c in existing if c.get('name')]

    try:
        result = llm.generate_random_character(existing_names)
        # 校验是否重名
        if result.get('name') in existing_names:
            result['name'] = result.get('name', '') + str(random.randint(1, 999))
        return jsonify({'success': True, 'character': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/admin/save-gift', methods=['POST'])
def api_save_gift():
    if not check_admin():
        return jsonify({'error': '无权限'}), 403
    data = request.json
    gift_id = data.get('id')
    if gift_id:
        db.update_gift(gift_id, data)
    else:
        gift_id = db.create_gift(data)
    return jsonify({'success': True, 'gift_id': gift_id})

@app.route('/api/admin/delete-character', methods=['POST'])
def api_delete_character():
    if not check_admin():
        return jsonify({'error': '无权限'}), 403
    data = request.json
    char_id = data.get('char_id')
    db.delete_character(char_id)
    return jsonify({'success': True})

@app.route('/api/admin/test-connection', methods=['POST'])
def api_test_connection():
    """测试LLM API连接"""
    if not check_admin():
        return jsonify({'error': '无权限'}), 403
    try:
        result = llm.test_connection()
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/admin/get-character', methods=['GET'])
def api_get_character():
    if not check_admin():
        return jsonify({'error': '无权限'}), 403
    char_id = request.args.get('char_id')
    character = db.get_character(char_id)
    if not character:
        return jsonify({'error': '角色不存在'}), 404
    return jsonify(character)

@app.route('/api/admin/get-gift', methods=['GET'])
def api_get_gift():
    if not check_admin():
        return jsonify({'error': '无权限'}), 403
    gift_id = request.args.get('gift_id')
    gift = db.get_gift(gift_id)
    if not gift:
        return jsonify({'error': '礼物不存在'}), 404
    return jsonify(gift)

@app.route('/api/admin/delete-gift', methods=['POST'])
def api_delete_gift():
    if not check_admin():
        return jsonify({'error': '无权限'}), 403
    data = request.json
    gift_id = data.get('gift_id')
    db.delete_gift(gift_id)
    return jsonify({'success': True})

@app.route('/api/admin/upload-photo', methods=['POST'])
def api_upload_photo():
    """上传角色写真"""
    if not check_admin():
        return jsonify({'error': '无权限'}), 403
    char_id = request.form.get('char_id')
    if not char_id:
        return jsonify({'error': '缺少角色ID'}), 400

    if 'photo' not in request.files:
        return jsonify({'error': '未选择文件'}), 400

    file = request.files['photo']
    if file.filename == '':
        return jsonify({'error': '未选择文件'}), 400

    # 确保目录存在
    char_dir = os.path.join('static', 'images', f'char_{char_id}')
    os.makedirs(char_dir, exist_ok=True)

    # 按上传顺序自动重命名文件（001、002...）
    existing = sorted([
        f for f in os.listdir(char_dir)
        if f.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp'))
    ])
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ('.png', '.jpg', '.jpeg', '.gif', '.webp'):
        ext = '.png'
    next_num = len(existing) + 1
    new_filename = f'{next_num:03d}{ext}'
    filepath = os.path.join(char_dir, new_filename)
    file.save(filepath)

    return jsonify({'success': True, 'message': '照片已上传', 'filename': os.path.basename(filepath)})

@app.route('/api/admin/delete-photo', methods=['POST'])
def api_delete_photo():
    """删除写真"""
    if not check_admin():
        return jsonify({'error': '无权限'}), 403
    data = request.json
    char_id = data.get('char_id')
    filename = data.get('filename')
    if not char_id or not filename:
        return jsonify({'error': '参数不完整'}), 400

    filepath = os.path.join('static', 'images', f'char_{char_id}', filename)
    if os.path.exists(filepath):
        os.remove(filepath)

    return jsonify({'success': True, 'message': '照片已删除'})

@app.route('/api/admin/change-password', methods=['POST'])
def api_change_password():
    """修改管理员密码"""
    if not check_admin():
        return jsonify({'error': '无权限'}), 403
    data = request.json
    old_pwd = data.get('old_password', '')
    new_pwd = data.get('new_password', '')

    if old_pwd != get_admin_password():
        return jsonify({'success': False, 'error': '原密码错误'}), 403
    if len(new_pwd) < 4:
        return jsonify({'success': False, 'error': '密码长度至少4位'}), 400

    db.set_setting('admin_password', new_pwd)
    return jsonify({'success': True, 'message': '密码已修改'})

@app.route('/api/affection/stats', methods=['GET'])
def api_affection_stats():
    char_id = request.args.get('char_id')
    log = db.get_affection_log(char_id, limit=30)
    save = db.get_or_create_save(char_id)
    return jsonify({
        'current': save['affection'],
        'max': save['affection_max'],
        'level': affection_sys.get_level(save['affection'], save['affection_max']),
        'history': log
    })

@app.route('/api/chat/reset', methods=['POST'])
def api_chat_reset():
    """一键清零聊天记录和好感度（游客也可使用）"""
    data = request.json
    char_id = data.get('char_id')
    if not char_id:
        return jsonify({'error': '参数不完整'}), 400

    db.reset_block_and_affection(char_id)

    save = db.get_or_create_save(char_id)
    affection_level = affection_sys.get_level(save['affection'], save['affection_max'])

    return jsonify({
        'success': True,
        'message': '聊天记录和好感度已重置',
        'new_affection': save['affection'],
        'affection_level': affection_level,
        'affection_max': save['affection_max'],
    })

@app.route('/api/admin/reset-character', methods=['POST'])
def api_reset_character():
    """管理后台重置角色状态（解除拉黑+清零）"""
    if not check_admin():
        return jsonify({'error': '无权限'}), 403
    data = request.json
    char_id = data.get('char_id')
    db.reset_block_and_affection(char_id)
    return jsonify({'success': True, 'message': '角色状态已重置'})

@app.route('/api/admin/list-photos', methods=['GET'])
def api_list_photos():
    """列出角色本地写真文件"""
    if not check_admin():
        return jsonify({'error': '无权限'}), 403
    char_id = request.args.get('char_id')
    if not char_id:
        return jsonify({'error': '参数不完整'}), 400
    photos = get_character_photos(char_id)
    return jsonify({'success': True, 'photos': photos})

# 静态文件服务
@app.route('/static/images/<path:filename>')
def serve_image(filename):
    return send_from_directory('static/images', filename)

# ==================== 启动应用 ====================

if __name__ == '__main__':
    os.makedirs('data', exist_ok=True)
    os.makedirs('static/images', exist_ok=True)

    # 为已有角色创建图片目录
    for char in db.get_all_characters():
        os.makedirs(f'static/images/char_{char["id"]}', exist_ok=True)

    print("Dating Sim v2 - Starting server...")
    print(f"Data: {os.path.abspath('data/game.db')}")
    print(f"Images: {os.path.abspath('static/images')}")
    print("Frontend: http://127.0.0.1:5000")
    print("Admin: http://127.0.0.1:5000/admin")

    from werkzeug.serving import run_simple
    run_simple('127.0.0.1', 5000, app, use_reloader=False, use_debugger=False)
